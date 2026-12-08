from uuid import uuid7

import pytest

from app.modules.counterparties.domain import (
    Candidate,
    MatchMethod,
    clean_aliases,
    learn_from_party,
    match_counterparty,
    name_key,
    name_keys,
    tax_id_key,
)


def candidate(name: str, tax_id: str | None = None, aliases: tuple[str, ...] = ()) -> Candidate:
    return Candidate(uuid7(), name, tax_id, name_keys(name, aliases))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('ООО "Ромашка"', "ромашка"),
        ("Общество с ограниченной ответственностью «Ромашка»", "ромашка"),
        ("ромашка, ооо", "ромашка"),
        ("OOO Romashka", "romashka"),
        ("Acme Ltd.", "acme"),
        ("Торговый дом Ёлка", "дом елка торговый"),
        ("ООО", "ооо"),
        ("  ", None),
        (None, None),
    ],
)
def test_name_key(raw: str | None, expected: str | None) -> None:
    assert name_key(raw) == expected


def test_tax_id_key() -> None:
    assert tax_id_key(" 7707-083 893 ") == "7707083893"
    assert tax_id_key("de123456789") == "DE123456789"
    assert tax_id_key(" - ") is None
    assert tax_id_key(None) is None


def test_clean_aliases_drops_blanks_and_repeats_of_the_name() -> None:
    assert clean_aliases('ООО "Ромашка"', ["Ромашка", " ", "Romashka", "romashka  ООО"]) == [
        "Romashka"
    ]


def test_match_by_tax_id_wins_over_name() -> None:
    by_name = candidate("Ромашка")
    by_tax = candidate("Совсем другое", "7707083893")

    found = match_counterparty("ООО Ромашка", "7707 083893", [by_name, by_tax])

    assert found is not None
    assert (found.counterparty_id, found.method, found.score) == (by_tax.id, MatchMethod.TAX_ID, 1)


def test_match_by_exact_name_or_alias() -> None:
    entry = candidate("Ромашка", aliases=("Romashka",))

    for name in ('ООО "Ромашка"', "Romashka LLC"):
        found = match_counterparty(name, None, [entry])
        assert found is not None
        assert (found.counterparty_id, found.method) == (entry.id, MatchMethod.NAME)


def test_fuzzy_match_tolerates_typos() -> None:
    entry = candidate("Ромашка")

    found = match_counterparty("ООО Ромашко", None, [entry])

    assert found is not None
    assert found.method == MatchMethod.FUZZY_NAME
    assert 0.85 <= found.score < 1


def test_different_names_do_not_match() -> None:
    assert match_counterparty("Ромашка Плюс", None, [candidate("Ромашка")]) is None
    assert match_counterparty(None, None, [candidate("Ромашка")]) is None


def test_name_match_with_another_tax_id_is_a_conflict() -> None:
    entry = candidate("Ромашка", "7707083893")

    found = match_counterparty("Ромашка", "500100732259", [entry])

    assert found is not None
    assert (found.method, found.tax_id_conflict) == (MatchMethod.NAME, True)


def test_name_match_prefers_entry_without_conflict() -> None:
    conflicting = candidate("Ромашка", "7707083893")
    without_tax = candidate("Ромашка")

    found = match_counterparty("Ромашка", "500100732259", [conflicting, without_tax])

    assert found is not None
    assert (found.counterparty_id, found.tax_id_conflict) == (without_tax.id, False)


def test_learn_new_spelling_and_missing_tax_id() -> None:
    changes = learn_from_party("Ромашка", None, ["Romashka"], 'ООО "Ромашко"', " 7707083893 ")

    assert changes.aliases == ['ООО "Ромашко"']
    assert changes.tax_id == "7707083893"
    assert changes.changed


def test_learn_nothing_from_a_known_spelling() -> None:
    changes = learn_from_party("Ромашка", "7707083893", ["Romashka"], "Romashka LLC", "1234567890")

    assert changes.aliases == []
    assert changes.tax_id is None
    assert not changes.changed
