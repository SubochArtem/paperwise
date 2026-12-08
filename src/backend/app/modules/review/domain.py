import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any

# Auto-approvals go through review like manual ones, so approved data always lives in one place.
SYSTEM_APPROVER = "system"

MAX_REJECTION_REASON_LENGTH = 500


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Correction:
    field_path: str
    old_value: str | None
    new_value: str | None


def flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Maps leaf paths such as `supplier.name` or `lines[0].quantity` to their values."""
    flat: dict[str, Any] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, Mapping):
            flat.update(flatten(value, path))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                item_path = f"{path}[{index}]"
                if isinstance(item, Mapping):
                    flat.update(flatten(item, item_path))
                else:
                    flat[item_path] = item
        else:
            flat[path] = value
    return flat


def diff_fields(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[Correction]:
    """Field-level corrections between two documents; equal amounts like 1.0 and 1.00 match."""
    old_flat, new_flat = flatten(old), flatten(new)
    corrections = []
    for path in sorted(old_flat.keys() | new_flat.keys(), key=_path_sort_key):
        old_value, new_value = (
            _blank_to_none(old_flat.get(path)),
            _blank_to_none(new_flat.get(path)),
        )
        if old_value != new_value:
            corrections.append(Correction(path, _render(old_value), _render(new_value)))
    return corrections


def clean_strings(value: Any) -> Any:
    """Strips submitted strings and turns blank ones into None."""
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, Mapping):
        return {key: clean_strings(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean_strings(item) for item in value]
    return value


def _blank_to_none(value: Any) -> Any:
    return None if isinstance(value, str) and not value.strip() else value


def _render(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _path_sort_key(path: str) -> str:
    # lines[10] must sort after lines[2].
    return re.sub(r"\[(\d+)\]", lambda m: f"[{int(m[1]):06d}]", path)
