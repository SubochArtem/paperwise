import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from app.modules.extraction.public import Contract, DocType, Invoice

MANIFEST = "manifest.jsonl"
OPTIONS = "dataset.json"
MIME_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg"}
MIME_TYPES[".jpeg"] = MIME_TYPES[".jpg"]
# Manifest keys that describe the sample rather than the expected result.
ATTRIBUTE_KEYS = ("profile", "variant", "template", "pages", "defects", "source")


class DatasetError(Exception):
    pass


@dataclass(frozen=True)
class Sample:
    id: str
    file: str
    path: Path
    mime_type: str
    doc_type: DocType
    invoice: Invoice | None
    expected_issues: list[str]
    attributes: dict[str, Any]
    contract: Contract | None = None

    @property
    def document(self) -> Invoice | Contract | None:
        return self.contract if self.doc_type is DocType.CONTRACT else self.invoice

    @property
    def variant(self) -> str | None:
        variant = self.attributes.get("variant")
        return str(variant) if variant is not None else None


@dataclass(frozen=True)
class Dataset:
    name: str
    path: Path
    options: dict[str, Any]
    samples: list[Sample]

    @property
    def reference_date(self) -> date | None:
        """Generated dates are relative to it, so date rules must use it as "today"."""
        value = self.options.get("reference_date")
        return date.fromisoformat(value) if value else None


def load_dataset(path: Path) -> Dataset:
    """A directory with `manifest.jsonl` (one sample per line) and optional `dataset.json`."""
    manifest = path / MANIFEST
    if not manifest.is_file():
        raise DatasetError(f"{manifest} not found")
    options_file = path / OPTIONS
    options = json.loads(options_file.read_text()) if options_file.is_file() else {}
    lines = manifest.read_text(encoding="utf-8").splitlines()
    samples = [
        _sample(path, json.loads(line), number)
        for number, line in enumerate(lines, start=1)
        if line.strip()
    ]
    return Dataset(name=path.resolve().name, path=path, options=options, samples=samples)


def _sample(root: Path, entry: dict[str, Any], number: int) -> Sample:
    try:
        file = str(entry["file"])
        mime_type = MIME_TYPES.get(Path(file).suffix.lower())
        if mime_type is None:
            raise DatasetError(f"unsupported file type: {file}")
        doc_type = DocType(entry["doc_type"])
        invoice = entry.get("invoice")
        contract = entry.get("contract")
        return Sample(
            id=str(entry["id"]),
            file=file,
            path=root / file,
            mime_type=mime_type,
            doc_type=doc_type,
            invoice=Invoice.model_validate(invoice) if invoice is not None else None,
            contract=Contract.model_validate(contract) if contract is not None else None,
            expected_issues=list(entry.get("expected_issues", [])),
            attributes={key: entry[key] for key in ATTRIBUTE_KEYS if key in entry},
        )
    except (KeyError, ValueError, DatasetError) as e:
        raise DatasetError(f"{MANIFEST} line {number}: {e}") from e
