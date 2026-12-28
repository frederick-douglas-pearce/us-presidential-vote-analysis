"""The Clerk heading map and its two-way check (#787, D141 (9), D147).

Synthetic editions only: ``tests/fixtures/clerk/editions/synthetic/1960`` prints party
columns (Democratic, Republican, Others), ``.../1920`` candidate columns whose headings
print the parties Rep., Dem. and Soc. Every expected value is a hand-written literal.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from usvote import transcription as tr
from usvote.transcription import Column, Transcription
from usvote.transcription_headings import (
    CLERK_HEADING_MAP,
    SINGLE_PARTY_CODES,
    HeadingEntry,
    heading_entry_problems,
    heading_map_problems,
    printed_heading_keys,
)

SYNTHETIC = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "clerk" / "editions"
) / "synthetic"

CITE = "Synthetic edition, p. 5"

MAP_1960: dict[tuple[int, str], HeadingEntry] = {
    (1960, "Democratic"): HeadingEntry(frozenset({"democratic"}), CITE),
    (1960, "Republican"): HeadingEntry(frozenset({"republican"}), CITE),
    (1960, "Others"): HeadingEntry(frozenset(), CITE),
}
MAP_1920: dict[tuple[int, str], HeadingEntry] = {
    (1920, "Rep."): HeadingEntry(frozenset({"republican"}), CITE),
    (1920, "Dem."): HeadingEntry(frozenset({"democratic"}), CITE),
    (1920, "Soc."): HeadingEntry(frozenset(), CITE),
}


def _read(year: int) -> Transcription:
    return tr.read_transcription(SYNTHETIC / str(year))


def test_the_single_codes_are_pinned() -> None:
    """The codes an entry may hold: every vocabulary code that joins no parties,
    without ``no_nomination``, as a hand-written literal."""
    assert (
        frozenset(
            {
                "democratic_republican",
                "national_republican",
                "democratic",
                "anti_masonic",
                "whig",
                "american",
                "republican",
                "southern_democratic",
                "constitutional_union",
                "liberal_republican",
                "populist",
                "progressive_1912",
                "progressive_1924",
                "states_rights_democratic",
                "american_independent",
                "libertarian",
            }
        )
        == SINGLE_PARTY_CODES
    )


# ----------------------------------------------------------------- the keys


def test_a_party_column_edition_keys_on_each_popular_heading() -> None:
    """Others included; the electoral-vote headings take no key."""
    assert printed_heading_keys(_read(1960)) == frozenset(
        {"Democratic", "Republican", "Others"}
    )


def test_a_candidate_column_edition_keys_on_the_party_each_heading_prints() -> None:
    assert printed_heading_keys(_read(1920)) == frozenset({"Rep.", "Dem.", "Soc."})


def _with_column(t: Transcription, column: Column) -> Transcription:
    return dataclasses.replace(t, columns=(*t.columns, column))


def test_a_candidate_column_printing_no_party_takes_no_key() -> None:
    """1932's Scattering: D139 (4) stores a NULL party there and checks none (D147 (2))."""
    t = _with_column(
        _read(1920), Column("scat", "Scattering", 9, "popular", "", "", "")
    )
    assert printed_heading_keys(t) == frozenset({"Rep.", "Dem.", "Soc."})


def test_two_columns_printing_one_party_take_one_key() -> None:
    t = _with_column(
        _read(1920), Column("doe_d", "Doe (Dem.)", 9, "popular", "Dem.", "", "")
    )
    assert printed_heading_keys(t) == frozenset({"Rep.", "Dem.", "Soc."})


# --------------------------------------------------------- both ways (AC3)


@pytest.mark.parametrize(("year", "heading_map"), [(1960, MAP_1960), (1920, MAP_1920)])
def test_a_full_map_passes(
    year: int, heading_map: dict[tuple[int, str], HeadingEntry]
) -> None:
    assert heading_map_problems(_read(year), heading_map) == []


def test_a_printed_heading_with_no_entry_fails() -> None:
    partial = {k: v for k, v in MAP_1960.items() if k != (1960, "Others")}
    assert heading_map_problems(_read(1960), partial) == [
        "1960 heading 'Others' is printed and has no heading-map entry"
    ]


def test_an_entry_for_a_heading_never_printed_fails() -> None:
    stale = {**MAP_1960, (1960, "Liberal"): HeadingEntry(frozenset(), CITE)}
    assert heading_map_problems(_read(1960), stale) == [
        "heading map (1960, 'Liberal'): the 1960 edition prints no such heading"
    ]


def test_removing_one_entry_and_adding_one_unprinted_entry_each_fail() -> None:
    """AC3's test: one change of each kind, both reported."""
    edited = {k: v for k, v in MAP_1920.items() if k != (1920, "Dem.")}
    edited[(1920, "Democrat")] = HeadingEntry(frozenset({"democratic"}), CITE)
    assert heading_map_problems(_read(1920), edited) == [
        "1920 heading 'Dem.' is printed and has no heading-map entry",
        "heading map (1920, 'Democrat'): the 1920 edition prints no such heading",
    ]


def test_entries_for_other_years_are_checked_for_shape_only() -> None:
    other = {(1964, "Democrat"): HeadingEntry(frozenset({"democratic"}), CITE)}
    assert heading_map_problems(_read(1960), {**MAP_1960, **other}) == []
    bad = {(1964, "Democrat"): HeadingEntry(frozenset({"democratic"}), "")}
    assert heading_map_problems(_read(1960), {**MAP_1960, **bad}) == [
        "heading map (1964, 'Democrat'): no citation"
    ]


def test_the_check_fails_with_an_empty_map() -> None:
    assert heading_map_problems(_read(1960), {}) == [
        "1960 heading 'Democratic' is printed and has no heading-map entry",
        "1960 heading 'Others' is printed and has no heading-map entry",
        "1960 heading 'Republican' is printed and has no heading-map entry",
    ]


# ------------------------------------------------------------------ the shape


@pytest.mark.parametrize(
    ("entry", "problem"),
    [
        (
            HeadingEntry(frozenset({"democratic", "populist"}), CITE),
            "more than one code and no cited note",
        ),
        (
            HeadingEntry(frozenset({"no_nomination"}), CITE),
            "no_nomination is not a heading's party",
        ),
        (
            HeadingEntry(frozenset({"democratic_populist"}), CITE),
            "['democratic_populist'] join two parties; list their single codes instead",
        ),
        (
            HeadingEntry(frozenset({"socialist"}), CITE),
            "['socialist'] are not vocabulary codes",
        ),
        (HeadingEntry(frozenset(), " "), "no citation"),
    ],
)
def test_an_entry_breaking_a_shape_rule_fails(
    entry: HeadingEntry, problem: str
) -> None:
    assert heading_entry_problems({(1896, "Democrat"): entry}) == [
        f"heading map (1896, 'Democrat'): {problem}"
    ]


def test_more_than_one_code_with_a_cited_note_passes() -> None:
    entry = HeadingEntry(
        frozenset({"democratic", "populist"}), CITE, note="Fusion line, p. 5 note 2."
    )
    assert heading_entry_problems({(1896, "Democrat"): entry}) == []


@pytest.mark.parametrize("heading", ["", "Two  spaces", " Democrat"])
def test_a_heading_not_on_one_spaced_line_fails(heading: str) -> None:
    entry = HeadingEntry(frozenset(), CITE)
    assert heading_entry_problems({(1896, heading): entry}) == [
        f"heading map (1896, {heading!r}): the heading is empty or not on one "
        "spaced line"
    ]


#: D148 (6)'s rule for the 2000–2024 editions, hand-written: these headings map to
#: these codes, and every other heading those editions print maps to the empty set.
D148_HEADING_CODES: dict[str, frozenset[str]] = {
    "Democratic": frozenset({"democratic"}),
    "Republican": frozenset({"republican"}),
    "Libertarian": frozenset({"libertarian"}),
}


def test_the_2000_2024_heading_codes_follow_d148() -> None:
    entries = {k: v for k, v in CLERK_HEADING_MAP.items() if 2000 <= k[0] <= 2024}
    assert entries, "no 2000–2024 heading-map entry"
    assert {
        (year, heading): entry.codes for (year, heading), entry in entries.items()
    } == {
        (year, heading): D148_HEADING_CODES.get(heading, frozenset())
        for (year, heading) in entries
    }


#: D150 (4)'s rule for 1976 and 1980, which S10b (#807) and S10c (#808) extend to
#: 1984–1992 and S10d (#833) is expected to extend to 1996, hand-written: these
#: headings map to these codes, and every other heading maps to the empty set.
#: "American" and "American Independent" take none: the vocabulary's ``american`` is
#: the 1856 party and ``american_independent`` the 1968 one, and no citation ties a
#: 1980 party of either name to them. 1976 prints candidate columns with no party, so
#: it takes no key at all (D139 (4)).
D150_HEADING_CODES: dict[str, frozenset[str]] = {
    "Democrat": frozenset({"democratic"}),
    "Democratic": frozenset({"democratic"}),
    "Republican": frozenset({"republican"}),
    "Libertarian": frozenset({"libertarian"}),
}


def test_the_1976_1996_heading_codes_follow_d150() -> None:
    entries = {k: v for k, v in CLERK_HEADING_MAP.items() if 1976 <= k[0] <= 1996}
    assert entries, "no 1976–1996 heading-map entry"
    assert {k[0] for k in entries} >= {1980, 1984, 1988, 1992}
    assert not {k for k in entries if k[0] == 1976}
    assert {
        (year, heading): entry.codes for (year, heading), entry in entries.items()
    } == {
        (year, heading): D150_HEADING_CODES.get(heading, frozenset())
        for (year, heading) in entries
    }
    assert entries[(1980, "American")].codes == frozenset()
    assert entries[(1980, "American Independent")].codes == frozenset()
    for heading in ("Populist", "American", "Other Parties",
                    "Other (Scattering, Write-ins, etc.)"):
        assert entries[(1984, heading)].codes == frozenset(), heading
