import random
from collections.abc import Sequence

# Same checksums as the backend's validation rules (validation/domain.py).
_INN10 = (2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_1 = (7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_INN12_2 = (3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8)
_UNP = (29, 23, 19, 17, 13, 7, 5, 3)


def _check(digits: str, weights: Sequence[int]) -> int:
    return sum(int(d) * w for d, w in zip(digits, weights, strict=True)) % 11 % 10


def _digits(rng: random.Random, count: int) -> str:
    return str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(count - 1))


def inn10(rng: random.Random) -> str:
    body = _digits(rng, 9)
    return body + str(_check(body, _INN10))


def inn12(rng: random.Random) -> str:
    body = _digits(rng, 10)
    body += str(_check(body, _INN12_1))
    return body + str(_check(body, _INN12_2))


def unp(rng: random.Random) -> str:
    while True:
        body = _digits(rng, 8)
        check = sum(int(d) * w for d, w in zip(body, _UNP, strict=True)) % 11
        if check < 10:  # a remainder of 10 is never issued
            return body + str(check)


def vat_id(rng: random.Random, country: str) -> str:
    return country + "".join(str(rng.randint(0, 9)) for _ in range(9))


def break_checksum(tax_id: str) -> str:
    return tax_id[:-1] + str((int(tax_id[-1]) + 1) % 10)
