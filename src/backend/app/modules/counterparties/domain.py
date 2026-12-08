import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum
from uuid import UUID

# Below this, two names are treated as different companies: "romashka" vs "romashka plus" is 0.76.
FUZZY_MATCH_THRESHOLD = 0.85

_LEGAL_FORM_PHRASES = (
    "общество с ограниченной ответственностью",
    "общество с дополнительной ответственностью",
    "открытое акционерное общество",
    "закрытое акционерное общество",
    "публичное акционерное общество",
    "непубличное акционерное общество",
    "акционерное общество",
    "индивидуальный предприниматель",
    "частное производственное унитарное предприятие",
    "частное торговое унитарное предприятие",
    "частное унитарное предприятие",
    "унитарное предприятие",
    "limited liability company",
)
_LEGAL_FORM_TOKENS = frozenset(
    {
        "ооо", "одо", "оао", "зао", "пао", "нао", "ао", "ип", "чуп", "чтуп", "чпуп", "уп",
        "ooo", "oao", "zao", "pao", "ip",
        "llc", "ltd", "limited", "inc", "corp", "gmbh", "plc", "co",
    }
)  # fmt: skip


class MatchMethod(StrEnum):
    TAX_ID = "tax_id"
    NAME = "name"
    FUZZY_NAME = "fuzzy_name"


@dataclass(frozen=True)
class Candidate:
    id: UUID
    name: str
    tax_id: str | None
    name_keys: Sequence[str]


@dataclass(frozen=True)
class CounterpartyMatch:
    counterparty_id: UUID
    name: str
    tax_id: str | None
    method: MatchMethod
    score: float
    # Found by name, but the registry has a different tax ID for it.
    tax_id_conflict: bool = False


def tax_id_key(tax_id: str | None) -> str | None:
    if tax_id is None:
        return None
    return re.sub(r"[\s.-]", "", tax_id).upper() or None


def name_key(name: str | None) -> str | None:
    """Normalizes a company name: case, punctuation, legal form and word order are ignored."""
    if name is None:
        return None
    text = " ".join(re.sub(r"[^\w]|_", " ", name.casefold().replace("ё", "е")).split())
    stripped = f" {text} "
    for phrase in _LEGAL_FORM_PHRASES:
        stripped = stripped.replace(f" {phrase} ", " ")
    words = [w for w in stripped.split() if w not in _LEGAL_FORM_TOKENS]
    # A name that is only a legal form ("OOO") still has to be matchable.
    words = words or text.split()
    return " ".join(sorted(words)) or None


def name_keys(name: str, aliases: Iterable[str]) -> list[str]:
    keys: list[str] = []
    for value in (name, *aliases):
        key = name_key(value)
        if key and key not in keys:
            keys.append(key)
    return keys


def clean_aliases(name: str, aliases: Iterable[str]) -> list[str]:
    """Drops blanks and aliases that normalize to the name or to an earlier alias."""
    seen = {name_key(name)}
    result: list[str] = []
    for raw in aliases:
        alias = " ".join(raw.split())
        key = name_key(alias)
        if key and key not in seen:
            seen.add(key)
            result.append(alias)
    return result


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def match_counterparty(
    name: str | None, tax_id: str | None, candidates: Iterable[Candidate]
) -> CounterpartyMatch | None:
    """Finds the registry entry for a party: by tax ID first, then by (fuzzy) name."""
    candidates = list(candidates)
    tax_key = tax_id_key(tax_id)
    if tax_key:
        for c in candidates:
            if tax_id_key(c.tax_id) == tax_key:
                return CounterpartyMatch(c.id, c.name, c.tax_id, MatchMethod.TAX_ID, 1.0)

    key = name_key(name)
    if key is None:
        return None
    best: tuple[float, bool, Candidate] | None = None
    for c in candidates:
        score = max((similarity(key, k) for k in c.name_keys), default=0.0)
        if score < FUZZY_MATCH_THRESHOLD:
            continue
        candidate_tax_key = tax_id_key(c.tax_id)
        conflict = bool(tax_key and candidate_tax_key and candidate_tax_key != tax_key)
        # On equal scores an entry without a conflicting tax ID wins.
        if best is None or (score, not conflict) > (best[0], not best[1]):
            best = (score, conflict, c)
    if best is None:
        return None
    score, conflict, c = best
    method = MatchMethod.NAME if score == 1.0 else MatchMethod.FUZZY_NAME
    return CounterpartyMatch(c.id, c.name, c.tax_id, method, round(score, 3), conflict)


@dataclass(frozen=True)
class LearnedChanges:
    aliases: list[str]
    tax_id: str | None

    @property
    def changed(self) -> bool:
        return bool(self.aliases) or self.tax_id is not None


def learn_from_party(
    counterparty_name: str,
    counterparty_tax_id: str | None,
    aliases: Sequence[str],
    party_name: str | None,
    party_tax_id: str | None,
) -> LearnedChanges:
    """What an approved document teaches about a known counterparty.

    A new spelling of the name becomes an alias; a missing tax ID is filled in.
    """
    new_aliases = clean_aliases(counterparty_name, [*aliases, party_name or ""])[len(aliases) :]
    tax_id = None
    if counterparty_tax_id is None and tax_id_key(party_tax_id):
        tax_id = (party_tax_id or "").strip()
    return LearnedChanges(new_aliases, tax_id)
