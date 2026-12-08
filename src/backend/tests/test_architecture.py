import shutil
import subprocess
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent

# A fake `app` package with the real layout, so the contracts in pyproject.toml can be
# checked against known violations without touching the real code.
BASE_TREE = {
    "app/__init__.py": "",
    "app/main.py": "",
    "app/worker.py": "",
    "app/bot.py": "",
    "app/eval.py": "",
    "app/db_models.py": "",
    "app/shared/__init__.py": "",
    "app/shared/db.py": "",
    "app/infrastructure/__init__.py": "",
    "app/infrastructure/s3.py": "",
    "app/modules/__init__.py": "",
    **{
        f"app/modules/{name}/{file}": ""
        for name in ("alpha", "beta")
        for file in (
            "__init__.py",
            "public.py",
            "events.py",
            "models.py",
            "domain.py",
            "features/__init__.py",
            "features/slice.py",
        )
    },
}


def lint(tmp_path: Path, imports: dict[str, str]) -> subprocess.CompletedProcess[str]:
    for path, content in (BASE_TREE | imports).items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
    shutil.copy(BACKEND_DIR / "pyproject.toml", tmp_path / "pyproject.toml")
    lint_imports = shutil.which("lint-imports")
    assert lint_imports is not None
    return subprocess.run(
        [lint_imports, "--no-cache"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        env={"PYTHONPATH": str(tmp_path)},
    )


@pytest.mark.parametrize(
    "imports",
    [
        pytest.param({}, id="empty"),
        pytest.param(
            {
                "app/modules/alpha/features/slice.py": (
                    "from app.modules.beta import public, events\n"
                    "from app.modules.alpha import models, domain\n"
                    "from app.shared import db\n"
                ),
                "app/modules/beta/public.py": "from app.modules.beta import models\n",
            },
            id="public-and-events",
        ),
        pytest.param(
            {
                "app/modules/alpha/features/slice.py": "from app.modules.beta import events\n",
                "app/modules/beta/features/slice.py": "from app.modules.alpha import events\n",
            },
            id="two-way-event-subscriptions",
        ),
        pytest.param({"app/main.py": "from app.modules.alpha import models\n"}, id="entrypoint"),
    ],
)
def test_allowed_imports(tmp_path: Path, imports: dict[str, str]) -> None:
    result = lint(tmp_path, imports)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("imports", "broken_contract"),
    [
        pytest.param(
            {"app/modules/alpha/features/slice.py": "from app.modules.beta import models\n"},
            "only through public.py and events.py",
            id="other-module-internals",
        ),
        pytest.param(
            {
                "app/modules/alpha/features/slice.py": "from app.modules.beta import public\n",
                "app/modules/beta/public.py": "from app.modules.alpha import domain\n",
            },
            "only through public.py and events.py",
            id="internals-through-public",
        ),
        pytest.param(
            {
                "app/modules/alpha/public.py": "from app.modules.beta import public\n",
                "app/modules/beta/public.py": "from app.modules.alpha import public\n",
            },
            "No dependency cycles",
            id="public-cycle",
        ),
        pytest.param(
            {"app/shared/db.py": "from app.modules.alpha import public\n"},
            "Shared kernel",
            id="shared-imports-module",
        ),
        pytest.param(
            {"app/infrastructure/s3.py": "from app.modules.alpha import public\n"},
            "Adapters do not depend on modules",
            id="adapter-imports-module",
        ),
        pytest.param(
            {"app/modules/alpha/domain.py": "from app import worker\n"},
            "do not depend on entrypoints",
            id="module-imports-entrypoint",
        ),
    ],
)
def test_forbidden_imports(tmp_path: Path, imports: dict[str, str], broken_contract: str) -> None:
    result = lint(tmp_path, imports)

    assert result.returncode != 0
    broken_lines = [line for line in result.stdout.splitlines() if " BROKEN" in line]
    assert any(broken_contract in line for line in broken_lines), result.stdout
