import re
from collections.abc import Sequence


def is_valid_tax_id(tax_id: str) -> bool | None:
    """Checks the checksum of a Russian INN (10/12 digits) or Belarusian UNP (9 digits).

    Returns None for formats it does not know (VAT IDs with a country prefix, etc.).
    """
    digits = re.sub(r"[\s.-]", "", tax_id)
    if not digits.isdigit():
        return None
    match len(digits):
        case 10:
            return _inn_check(digits, (2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(digits[9])
        case 12:
            return _inn_check(digits, (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(
                digits[10]
            ) and _inn_check(digits, (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)) == int(digits[11])
        case 9:
            # A remainder of 10 is never issued as a UNP.
            check = _weighted_sum(digits, (29, 23, 19, 17, 13, 7, 5, 3)) % 11
            return check == int(digits[8])
        case _:
            return None


def _weighted_sum(digits: str, weights: Sequence[int]) -> int:
    return sum(int(d) * w for d, w in zip(digits, weights, strict=False))


def _inn_check(digits: str, weights: Sequence[int]) -> int:
    return _weighted_sum(digits, weights) % 11 % 10
