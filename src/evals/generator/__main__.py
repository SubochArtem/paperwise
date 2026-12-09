import os
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from generator.dataset import DEFAULT_VARIANTS, Options, generate
from generator.model import Variant

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "generated"

app = typer.Typer(add_completion=False)


@app.command()
def main(
    name: Annotated[str, typer.Option(help="Dataset directory name under data/generated")] = (
        "synthetic"
    ),
    count: Annotated[int, typer.Option(min=1)] = 100,
    seed: Annotated[int, typer.Option()] = 1,
    reference_date: Annotated[
        str | None, typer.Option(help="Latest issue date (ISO), default today")
    ] = None,
    variants: Annotated[
        str | None, typer.Option(help="Comma-separated subset of text,scan,photo")
    ] = None,
    defect_rate: Annotated[float, typer.Option(min=0, max=1)] = 0.25,
    other_rate: Annotated[float, typer.Option(min=0, max=1)] = 0.05,
    suppliers: Annotated[
        int, typer.Option(min=0, help="Reuse this many suppliers across samples (0: all unique)")
    ] = 0,
    workers: Annotated[int, typer.Option(min=1)] = max(1, (os.cpu_count() or 2) // 2),
    out: Annotated[Path, typer.Option(help="Base output directory")] = DEFAULT_OUT,
) -> None:
    """Generates synthetic invoices with ground truth for extraction evals."""
    selected = DEFAULT_VARIANTS
    if variants:
        keys = {Variant(v.strip()) for v in variants.split(",")}
        selected = {v: w for v, w in DEFAULT_VARIANTS.items() if v in keys}
    options = Options(
        count=count,
        seed=seed,
        reference_date=date.fromisoformat(reference_date) if reference_date else date.today(),
        variants=selected,
        defect_rate=defect_rate,
        other_rate=other_rate,
        supplier_pool=suppliers,
    )
    out_dir = out / name
    truths = generate(options, out_dir, workers)
    summary = Counter(f"{t['profile']}/{t['variant']}/{t['template']}" for t in truths)
    defects = Counter(d for t in truths for d in t["defects"])
    typer.echo(f"{len(truths)} samples in {out_dir}")
    for key, n in sorted(summary.items()):
        typer.echo(f"  {key}: {n}")
    typer.echo(f"defects: {dict(defects) or 'none'}")


if __name__ == "__main__":
    app()
