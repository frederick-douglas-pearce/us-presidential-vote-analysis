"""The ruled-cases literal, the detector and the ruling checks (#787, D141 (10), D147).

Synthetic editions only. ``tests/fixtures/clerk/editions/synthetic/1960`` prints party
columns Democratic (John Doe), Republican (Richard Roe) and Others (no candidate); notes
on Alabama's and Arizona's Others cells (Arizona's on the first figure of a two-figure
cell) and on Alaska's name; Alaska's and the District's Others cells are empty. The
electoral-vote recipients are passed in, as the spine will pass them (D024 §5). Every
expected value is a hand-written literal.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Collection, Mapping
from pathlib import Path

import pytest

from usvote import transcription as tr
from usvote.getters import EC_GETTERS_WITHOUT_POPULAR_VOTE
from usvote.transcription import Note, Transcription
from usvote.transcription_headings import HeadingEntry
from usvote.transcription_rulings import (
    CLERK_RULED_CASES,
    LOCUS_KINDS,
    NOTE_GRAINS,
    OUTCOMES,
    Locus,
    RuledCase,
    flag_loci,
    mapped_cells,
    note_loci,
    offline_ruling_problems,
    ruled_case_shape_problems,
    ruling_problems,
)

SYNTHETIC = (
    Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "clerk" / "editions"
) / "synthetic"

CITE = "Synthetic edition, p. 6"
DOE, ROE, BYRD = "John Doe", "Richard Roe", "Harry Byrd"

#: The pinned no-figure literal (D141 (10), AC1): hand-written, never read from the
#: literal it pins. Each transcription story adds its no-figure entries here and to
#: ``CLERK_RULED_CASES`` in the same change.
PINNED_NO_FIGURE: frozenset[tuple[int, str, str]] = frozenset(
    {
        (2004, "Minnesota", "John Edwards"),
        (2016, "Hawaii", "Bernie Sanders"),
        (2016, "Texas", "Ron Paul"),
        (2016, "Texas", "John Kasich"),
        (2016, "Washington", "Colin Powell"),
        (2016, "Washington", "Faith Spotted Eagle"),
    }
)

MAP_1960: dict[tuple[int, str], HeadingEntry] = {
    (1960, "Democratic"): HeadingEntry(frozenset({"democratic"}), "p. 5"),
    (1960, "Republican"): HeadingEntry(frozenset({"republican"}), "p. 5"),
    (1960, "Others"): HeadingEntry(frozenset(), "p. 5"),
}
MAP_1920: dict[tuple[int, str], HeadingEntry] = {
    (1920, "Rep."): HeadingEntry(frozenset({"republican"}), "p. 9"),
    (1920, "Dem."): HeadingEntry(frozenset({"democratic"}), "p. 9"),
    (1920, "Soc."): HeadingEntry(frozenset(), "p. 9"),
}


def _case(
    state: str,
    kind: str,
    locus: str,
    outcome: str,
    grain: str = "none",
    candidate: str = "",
    year: int = 1960,
) -> RuledCase:
    return RuledCase(year, state, kind, locus, outcome, grain, CITE, candidate)


#: The entries the 1960 notes need: each noted cell and the noted state name.
NOTED = (
    _case("Alabama", "cell", "Others", "state_total"),
    _case("Alaska", "state_name", "", "state_total", "state_total_note"),
    _case("Arizona", "cell", "Others", "state_total"),
)
#: One recipient per state: nothing for (c) or (d) to flag.
ONE_EACH: dict[str, frozenset[str]] = {
    "Alabama": frozenset({DOE}),
    "Alaska": frozenset({ROE}),
    "Arizona": frozenset({ROE}),
    "District of Columbia": frozenset({DOE}),
}
#: C4's shape (1956 Alabama): the nominee and another recipient with no cell of his own.
#: (C1, 1960 Alabama, has the same shape with the counts reversed; the detector takes
#: no counts.)
BYRD_IN_ALABAMA = {**ONE_EACH, "Alabama": frozenset({DOE, BYRD})}
DOE_NOTE = _case("Alabama", "cell", "Democratic", "candidate", "figure_note", DOE)
BYRD_NO_FIGURE = _case("Alabama", "no_figure_candidate", BYRD, "no_figure")
#: C3's shape (1948 Tennessee): both recipients have their own cell.
ROE_IN_ALABAMA = {**ONE_EACH, "Alabama": frozenset({DOE, ROE})}
ROE_CELL = _case("Alabama", "cell", "Republican", "candidate", "none", ROE)


def _read() -> Transcription:
    return tr.read_transcription(SYNTHETIC / "1960")


def _full(
    cases: tuple[RuledCase, ...],
    recipients: Mapping[str, Collection[str]],
    skip: Collection[tuple[int, str]] = (),
    t: Transcription | None = None,
) -> list[str]:
    return ruling_problems(
        t or _read(),
        heading_map=MAP_1960,
        cases=cases,
        ev_recipients=recipients,
        skip=skip,
    )


def _with_notes(t: Transcription, *notes: Note) -> Transcription:
    return dataclasses.replace(t, notes=(*t.notes, *notes))


def _emptied(t: Transcription, state: str, column_id: str) -> Transcription:
    rows = tuple(
        dataclasses.replace(r, cells={**r.cells, column_id: ()})
        if r.state == state
        else r
        for r in t.rows
    )
    return dataclasses.replace(t, rows=rows)


# --------------------------------------------------------------- the literal


def test_the_pinned_no_figure_literal_matches_the_getters_without_popular_vote() -> (
    None
):
    """An independent record ties the pin (D148 (5)): every committed year's
    Electoral College recipient whom the Archives list with no popular-vote figure has a
    no-figure entry, and no other recipient has one."""
    assert {(year, name) for year, _, name in PINNED_NO_FIGURE} == {
        (year, name)
        for year, name in EC_GETTERS_WITHOUT_POPULAR_VOTE
        if year in tr.TRANSCRIBED_YEARS
    }


def test_the_pinned_no_figure_literal_equals_the_literal_s_no_figure_set() -> None:
    assert {
        (c.year, c.state, c.locus)
        for c in CLERK_RULED_CASES
        if c.outcome == "no_figure"
    } == PINNED_NO_FIGURE


def test_the_vocabularies_are_pinned() -> None:
    assert LOCUS_KINDS == ("cell", "state_name", "no_figure_candidate")
    assert OUTCOMES == ("candidate", "state_total", "no_figure")
    assert NOTE_GRAINS == ("figure_note", "state_total_note", "none")


# ------------------------------------------------------------------ the shape


def _label(c: RuledCase) -> str:
    return f"ruled case ({c.year}, {c.state!r}, {c.locus_kind}, {c.locus!r})"


def test_the_example_entries_pass_the_shape_rules() -> None:
    assert ruled_case_shape_problems((*NOTED, DOE_NOTE, BYRD_NO_FIGURE, ROE_CELL)) == []


def test_a_third_kind_locus_with_another_outcome_fails() -> None:
    """AC1."""
    bad = _case("Alabama", "no_figure_candidate", BYRD, "state_total")
    assert ruled_case_shape_problems((bad, DOE_NOTE)) == [
        f"{_label(bad)}: a candidate with no figure takes the outcome no_figure"
    ]


def test_a_no_figure_outcome_on_another_locus_kind_fails() -> None:
    """AC1."""
    bad = _case("Alabama", "cell", "Others", "no_figure")
    assert ruled_case_shape_problems((bad, DOE_NOTE)) == [
        f"{_label(bad)}: only a candidate with no figure takes the outcome no_figure"
    ]


def test_a_no_figure_entry_with_a_note_grain_fails() -> None:
    """AC1. Its grain also makes it a figure note on no candidate's figure."""
    bad = _case("Alabama", "no_figure_candidate", BYRD, "no_figure", "figure_note")
    assert ruled_case_shape_problems((bad,)) == [
        f"{_label(bad)}: a no-figure entry carries no note of its own",
        f"{_label(bad)}: a figure note is on a figure a candidate is given",
    ]


def test_a_no_figure_entry_with_no_noted_companion_fails() -> None:
    """AC1: its (year, state) has no other entry carrying a note."""
    others_unnoted = _case("Alabama", "cell", "Others", "state_total")
    elsewhere = dataclasses.replace(DOE_NOTE, state="Alaska")
    for companions in ((), (others_unnoted,), (elsewhere,)):
        assert ruled_case_shape_problems((BYRD_NO_FIGURE, *companions)) == [
            f"{_label(BYRD_NO_FIGURE)}: no other entry for 1960 'Alabama' carries a "
            "note recording the other electoral votes"
        ]


def test_a_no_figure_companion_in_another_year_does_not_count() -> None:
    other_year = dataclasses.replace(DOE_NOTE, year=1964)
    assert ruled_case_shape_problems((BYRD_NO_FIGURE, other_year)) == [
        f"{_label(BYRD_NO_FIGURE)}: no other entry for 1960 'Alabama' carries a "
        "note recording the other electoral votes"
    ]


@pytest.mark.parametrize(
    ("case", "problem"),
    [
        (
            _case("Alabama", "cell", "total", "candidate", "figure_note", DOE),
            "only a popular-vote cell goes to a candidate (D141 (1))",
        ),
        (
            _case("Alabama", "state_name", "", "candidate", "figure_note", DOE),
            "only a popular-vote cell goes to a candidate (D141 (1))",
        ),
    ],
)
def test_a_candidate_outcome_off_a_popular_vote_cell_fails(
    case: RuledCase, problem: str
) -> None:
    """D147 (3): the state's total and a note on its name never go to a candidate."""
    expected = [f"{_label(case)}: {problem}"]
    if case.locus == "total":
        expected.append(
            f"{_label(case)}: the state's total cell stays the state's total"
        )
    else:
        expected.append(
            f"{_label(case)}: a note on the state's name rules the state's total"
        )
    assert ruled_case_shape_problems((case,)) == expected


@pytest.mark.parametrize(
    ("case", "problem"),
    [
        (
            _case("Alabama", "cell", "total", "no_figure"),
            "the state's total cell stays the state's total",
        ),
        (
            _case("Alabama", "state_name", "", "no_figure"),
            "a note on the state's name rules the state's total",
        ),
    ],
)
def test_the_total_cell_and_a_state_name_rule_the_state_s_total(
    case: RuledCase, problem: str
) -> None:
    """D147 (3), against the one other outcome."""
    assert ruled_case_shape_problems((case, DOE_NOTE)) == [
        f"{_label(case)}: only a candidate with no figure takes the outcome no_figure",
        f"{_label(case)}: {problem}",
    ]


@pytest.mark.parametrize(
    ("case", "problem"),
    [
        (
            _case("Alabama", "cell", "Others", "state_total", "figure_note"),
            "a figure note is on a figure a candidate is given",
        ),
        (
            _case(
                "Alabama", "cell", "Democratic", "candidate", "state_total_note", DOE
            ),
            "a state-total note is on the state's total",
        ),
        (
            _case("Alabama", "cell", "Democratic", "candidate"),
            "a candidate is named for outcome candidate only",
        ),
        (
            _case("Alabama", "cell", "Others", "state_total", candidate=DOE),
            "a candidate is named for outcome candidate only",
        ),
        (
            _case("Alabama", "state_name", "Note 2", "state_total"),
            "a state-name locus names nothing",
        ),
        (_case("Alabama", "cell", " ", "state_total"), "the locus is empty"),
        (_case(" ", "cell", "Others", "state_total"), "no state"),
        (
            _case("Alabama", "row", "Others", "state_total"),
            "locus kind not in ('cell', 'state_name', 'no_figure_candidate')",
        ),
        (
            _case("Alabama", "cell", "Others", "nobody"),
            "outcome 'nobody' not in ('candidate', 'state_total', 'no_figure')",
        ),
        (
            _case("Alabama", "cell", "Others", "state_total", "footnote"),
            "note grain 'footnote' not in ('figure_note', 'state_total_note', 'none')",
        ),
    ],
)
def test_an_entry_breaking_another_shape_rule_fails(
    case: RuledCase, problem: str
) -> None:
    assert ruled_case_shape_problems((case,)) == [f"{_label(case)}: {problem}"]


def test_an_entry_with_no_citation_fails() -> None:
    case = dataclasses.replace(NOTED[0], citation=" ")
    assert ruled_case_shape_problems((case,)) == [f"{_label(case)}: no citation"]


def test_an_entry_named_twice_fails() -> None:
    twice = dataclasses.replace(NOTED[0], outcome="candidate", candidate=DOE)
    assert ruled_case_shape_problems((NOTED[0], twice)) == [
        f"{_label(twice)} appears twice"
    ]


# ------------------------------------------------------ the mapping (D147 (4))


def test_each_cell_maps_to_its_column_s_candidate() -> None:
    """Non-empty popular-vote cells only; the total cell is never mapped."""
    assert mapped_cells(_read(), ()) == {
        "Alabama": {"dem": DOE, "rep": ROE, "others": ""},
        "Alaska": {"dem": DOE, "rep": ROE},
        "Arizona": {"dem": DOE, "rep": ROE, "others": ""},
        "District of Columbia": {"dem": DOE, "rep": ROE},
    }


def test_a_cell_entry_overrides_the_column_s_candidate() -> None:
    to_byrd = _case("Alabama", "cell", "Others", "candidate", "figure_note", BYRD)
    to_total = _case("Arizona", "cell", "Democratic", "state_total")
    other_year = dataclasses.replace(to_total, state="Alaska", year=1964)
    mapped = mapped_cells(_read(), (to_byrd, to_total, other_year))
    assert mapped["Alabama"] == {"dem": DOE, "rep": ROE, "others": BYRD}
    assert mapped["Arizona"] == {"dem": "", "rep": ROE, "others": ""}
    assert mapped["Alaska"] == {"dem": DOE, "rep": ROE}


# --------------------------------------------------------------- the detector


def test_the_detector_flags_noted_cells_and_state_names() -> None:
    """(a), (b): a note on one figure of Arizona's two-figure cell flags the cell."""
    assert note_loci(_read()) == {
        Locus("Alabama", "cell", "Others"),
        Locus("Alaska", "state_name", ""),
        Locus("Arizona", "cell", "Others"),
    }


def test_a_note_on_the_total_cell_flags_it_under_its_reserved_name() -> None:
    t = _with_notes(_read(), Note("9", "Alabama", "cell", "total", None, "x", 6))
    assert Locus("Alabama", "cell", "total") in note_loci(t)


def test_notes_on_electoral_vote_cells_and_the_total_row_are_not_flagged() -> None:
    """D147 (4)(a)'s narrowing of D141 (10)'s "every cell": neither is ever a figure."""
    t = _with_notes(
        _read(),
        Note("8", "Alabama", "cell", "ev_doe", None, "x", 6),
        Note("9", "TOTAL", "cell", "dem", None, "x", 6),
        Note("9", "TOTAL", "state_name", "", None, "x", 6),
    )
    assert note_loci(t) == note_loci(_read())


def test_a_heading_note_is_not_a_locus() -> None:
    """D148: a note on a column's heading is a record of the print. The second note
    names a state, which the validator refuses; the detector still flags nothing, so
    the test pins the explicit ``cell`` branch rather than the state filter."""
    t = _with_notes(
        _read(),
        Note("9", "", "heading", "others", None, "x", 6),
        Note("9", "Alabama", "heading", "rep", None, "x", 6),
    )
    assert note_loci(t) == note_loci(_read())


def test_the_detector_flags_a_split_state_and_a_recipient_with_no_figure() -> None:
    """(c), (d) on C4's shape, plus a recipient whose only cell is empty."""
    t = _emptied(_read(), "District of Columbia", "dem")
    assert flag_loci(t, cases=(), ev_recipients=BYRD_IN_ALABAMA, skip=()) == {
        Locus("Alabama", "cell", "Others"),
        Locus("Alaska", "state_name", ""),
        Locus("Arizona", "cell", "Others"),
        Locus("Alabama", "cell", "Democratic"),
        Locus("Alabama", "no_figure_candidate", BYRD),
        Locus("District of Columbia", "no_figure_candidate", DOE),
    }


def test_a_split_state_flags_every_recipient_s_cell() -> None:
    """(d) on C3's shape: each recipient's own cell."""
    flagged = flag_loci(_read(), cases=(), ev_recipients=ROE_IN_ALABAMA, skip=())
    assert flagged - note_loci(_read()) == {
        Locus("Alabama", "cell", "Democratic"),
        Locus("Alabama", "cell", "Republican"),
    }


def test_a_pair_the_edition_prints_no_figure_for_is_skipped() -> None:
    """(c) skips D140 (4)'s pairs; another year's pair does not."""
    recipients = {**ONE_EACH, "Hawaii": frozenset({DOE})}
    assert flag_loci(
        _read(), cases=(), ev_recipients=recipients, skip={(1960, "Hawaii")}
    ) == note_loci(_read())
    assert flag_loci(
        _read(), cases=(), ev_recipients=recipients, skip={(1964, "Hawaii")}
    ) == {*note_loci(_read()), Locus("Hawaii", "no_figure_candidate", DOE)}


def test_a_recipient_credited_through_a_ruled_cell_has_a_figure() -> None:
    """D147 (4): a ruled cell maps to its candidate, so he is not flagged as having no
    figure; his cell is flagged instead, as a split state's."""
    to_byrd = _case("Alabama", "cell", "Others", "candidate", "figure_note", BYRD)
    flagged = flag_loci(
        _read(), cases=(to_byrd,), ev_recipients=BYRD_IN_ALABAMA, skip=()
    )
    assert Locus("Alabama", "no_figure_candidate", BYRD) not in flagged
    assert Locus("Alabama", "cell", "Others") in flagged
    assert _full((*NOTED[1:], to_byrd, DOE_NOTE), BYRD_IN_ALABAMA) == []


def test_a_ruled_cell_taken_from_a_recipient_leaves_him_with_no_figure() -> None:
    to_total = _case("Alabama", "cell", "Democratic", "state_total")
    flagged = flag_loci(_read(), cases=(to_total,), ev_recipients=ONE_EACH, skip=())
    assert Locus("Alabama", "no_figure_candidate", DOE) in flagged


# ----------------------------------------------------- the offline check


def test_the_offline_check_passes_with_every_note_ruled() -> None:
    assert offline_ruling_problems(_read(), heading_map=MAP_1960, cases=NOTED) == []


def test_a_noted_cell_with_no_entry_fails() -> None:
    """AC2."""
    assert offline_ruling_problems(_read(), heading_map=MAP_1960, cases=NOTED[1:]) == [
        "1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))"
    ]


def test_a_noted_state_name_with_no_entry_fails() -> None:
    cases = (NOTED[0], NOTED[2])
    assert offline_ruling_problems(_read(), heading_map=MAP_1960, cases=cases) == [
        "1960 'Alaska': the note on the state's name needs a ruled case (D141 (10))"
    ]


@pytest.mark.parametrize(
    "case",
    [
        _case("Alabama", "cell", "Liberal", "state_total"),
        _case("Alaska", "cell", "Others", "state_total"),
        _case("Alabama", "state_name", "", "state_total"),
        _case("Hawaii", "cell", "Democratic", "state_total"),
        _case("TOTAL", "cell", "Democratic", "state_total"),
        _case("Alabama", "cell", "John Doe (Democrat)", "state_total"),
    ],
    ids=[
        "no-such-cell",
        "empty-cell",
        "no-state-name-note",
        "no-row",
        "total-row",
        "electoral-vote-heading",
    ],
)
def test_an_entry_that_resolves_to_no_transcribed_locus_fails(case: RuledCase) -> None:
    """AC2: an entry for a cell that does not exist (or is empty, D141 (1)), or a
    state name with no note."""
    assert offline_ruling_problems(
        _read(), heading_map=MAP_1960, cases=(*NOTED, case)
    ) == [f"{_label(case)}: the 1960 edition has no such locus, or the cell is empty"]


def test_an_entry_the_detector_does_not_require_is_allowed() -> None:
    """A documented outcome on an unnoted cell, and on the total cell."""
    extra = (
        _case("Alaska", "cell", "Democratic", "candidate", "figure_note", DOE),
        _case("Alaska", "cell", "total", "state_total", "state_total_note"),
    )
    assert (
        offline_ruling_problems(_read(), heading_map=MAP_1960, cases=(*NOTED, *extra))
        == []
    )


def test_entries_for_other_years_are_checked_for_shape_only() -> None:
    other = dataclasses.replace(NOTED[0], year=1964, locus="Liberal")
    assert (
        offline_ruling_problems(_read(), heading_map=MAP_1960, cases=(*NOTED, other))
        == []
    )
    bad = dataclasses.replace(other, citation="")
    assert offline_ruling_problems(
        _read(), heading_map=MAP_1960, cases=(*NOTED, bad)
    ) == [f"{_label(bad)}: no citation"]


def test_the_offline_check_runs_the_heading_map_both_ways() -> None:
    assert offline_ruling_problems(_read(), heading_map={}, cases=NOTED) == [
        "1960 heading 'Democratic' is printed and has no heading-map entry",
        "1960 heading 'Others' is printed and has no heading-map entry",
        "1960 heading 'Republican' is printed and has no heading-map entry",
    ]


def test_a_popular_vote_heading_named_total_is_refused() -> None:
    t = _read()
    columns = tuple(
        dataclasses.replace(c, heading="total") if c.column_id == "others" else c
        for c in t.columns
    )
    t = dataclasses.replace(t, columns=columns)
    heading_map = {**MAP_1960, (1960, "total"): HeadingEntry(frozenset(), "p. 5")}
    del heading_map[(1960, "Others")]
    assert offline_ruling_problems(t, heading_map=heading_map, cases=NOTED) == [
        "a popular-vote heading 'total' would collide with the state's total cell "
        "in a ruled case",
        "1960 'Alabama': the 'total' cell needs a ruled case (D141 (10))",
        "1960 'Arizona': the 'total' cell needs a ruled case (D141 (10))",
        f"{_label(NOTED[0])}: the 1960 edition has no such locus, or the cell is empty",
        f"{_label(NOTED[2])}: the 1960 edition has no such locus, or the cell is empty",
    ]


def test_a_total_entry_needs_a_printed_total() -> None:
    """A ``total`` entry resolves only to a non-empty total cell: an empty one, or an
    edition with no total column (the synthetic 1920, ``derived``), fails."""
    entry = _case("Alaska", "cell", "total", "state_total")
    problem = (
        f"{_label(entry)}: the 1960 edition has no such locus, or the cell is empty"
    )
    t = _emptied(_read(), "Alaska", "total")
    assert offline_ruling_problems(t, heading_map=MAP_1960, cases=(*NOTED, entry)) == [
        problem
    ]
    no_total = _case("Alabama", "cell", "total", "state_total", year=1920)
    assert offline_ruling_problems(
        tr.read_transcription(SYNTHETIC / "1920"),
        heading_map=MAP_1920,
        cases=(no_total,),
    ) == [
        f"{_label(no_total)}: the 1920 edition has no such locus, or the cell is empty"
    ]


def test_another_year_s_entry_does_not_rule_a_locus() -> None:
    """Entries are scoped to the edition's year: a 1964 entry at the same (state,
    locus) leaves the 1960 locus unruled, in the offline and the full check."""
    other_year = dataclasses.replace(NOTED[0], year=1964)
    assert offline_ruling_problems(
        _read(), heading_map=MAP_1960, cases=(other_year, *NOTED[1:])
    ) == ["1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))"]
    byrd_1964 = dataclasses.replace(BYRD_NO_FIGURE, year=1964)
    doe_1964 = dataclasses.replace(DOE_NOTE, year=1964)
    assert _full((*NOTED, DOE_NOTE, byrd_1964, doe_1964), BYRD_IN_ALABAMA) == [
        "1960 'Alabama': 'Harry Byrd', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))"
    ]


# ------------------------------------------------------------- the full check


def test_the_full_check_passes_with_one_recipient_each() -> None:
    assert _full(NOTED, ONE_EACH) == []


def test_the_full_check_includes_the_offline_check() -> None:
    """D147 (6): one call for E17-S14."""
    assert _full(NOTED[1:], ONE_EACH) == [
        "1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))"
    ]


def test_the_c4_shape_passes_with_its_two_entries() -> None:
    assert _full((*NOTED, DOE_NOTE, BYRD_NO_FIGURE), BYRD_IN_ALABAMA) == []


def test_removing_the_no_figure_entry_fails() -> None:
    """AC2, C4's shape (1956 Alabama): the one-elector recipient has no cell."""
    assert _full((*NOTED, DOE_NOTE), BYRD_IN_ALABAMA) == [
        "1960 'Alabama': 'Harry Byrd', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))"
    ]


def test_removing_the_nominee_s_figure_note_in_the_c4_shape_fails() -> None:
    assert _full((*NOTED, BYRD_NO_FIGURE), BYRD_IN_ALABAMA) == [
        f"{_label(BYRD_NO_FIGURE)}: no other entry for 1960 'Alabama' carries a note "
        "recording the other electoral votes",
        "1960 'Alabama': the 'Democratic' cell needs a ruled case (D141 (10))",
    ]


def test_the_c3_shape_passes_with_both_cells_ruled() -> None:
    assert _full((*NOTED, DOE_NOTE, ROE_CELL), ROE_IN_ALABAMA) == []


@pytest.mark.parametrize(
    ("removed", "heading"), [(DOE_NOTE, "Democratic"), (ROE_CELL, "Republican")]
)
def test_removing_either_c3_entry_fails(removed: RuledCase, heading: str) -> None:
    """AC2, C3's shape (1948 Tennessee): the one-elector recipient has his own cell,
    so removing the nominee's entry or his fails."""
    kept = tuple(c for c in (DOE_NOTE, ROE_CELL) if c != removed)
    assert _full((*NOTED, *kept), ROE_IN_ALABAMA) == [
        f"1960 'Alabama': the {heading!r} cell needs a ruled case (D141 (10))"
    ]


def test_a_no_figure_entry_must_name_a_recipient_with_no_figure() -> None:
    not_a_recipient = _case("Alaska", "no_figure_candidate", BYRD, "no_figure")
    has_a_figure = _case("Alaska", "no_figure_candidate", ROE, "no_figure")
    assert _full((*NOTED, not_a_recipient, has_a_figure), ONE_EACH) == [
        f"{_label(not_a_recipient)}: 'Harry Byrd' received no electoral votes in "
        "'Alaska', or has a figure there",
        f"{_label(has_a_figure)}: 'Richard Roe' received no electoral votes in "
        "'Alaska', or has a figure there",
    ]


def test_a_candidate_outcome_must_name_a_recipient_of_the_year() -> None:
    """D147 (6): a misspelled candidate fails."""
    typo = _case("Alaska", "cell", "Democratic", "candidate", "figure_note", "Jon Doe")
    assert _full((*NOTED, typo), ONE_EACH) == [
        f"{_label(typo)}: 'Jon Doe' received no electoral votes in 1960"
    ]


def test_a_state_row_missing_from_the_recipients_fails() -> None:
    """D147 (6): a partial mapping would make (c) and (d) flag nothing; another
    year's prints-no-figure pair excuses nothing."""
    partial = {k: v for k, v in ONE_EACH.items() if k != "Arizona"}
    assert _full(NOTED, partial) == [
        "no electoral-vote recipients given for ['Arizona']"
    ]
    assert _full(NOTED, partial, skip={(1960, "Arizona")}) == []
    assert _full(NOTED, partial, skip={(1964, "Arizona")}) == [
        "no electoral-vote recipients given for ['Arizona']"
    ]


def test_an_empty_recipient_set_counts_as_missing() -> None:
    """D147 (6): a state row given no recipients would let (c) and (d) flag nothing."""
    assert _full(NOTED, {**ONE_EACH, "Arizona": frozenset()}) == [
        "no electoral-vote recipients given for ['Arizona']"
    ]


def test_recipients_for_a_state_with_no_row_fail_unless_skipped() -> None:
    """D147 (6), the other direction."""
    recipients = {**ONE_EACH, "Hawaii": frozenset({DOE})}
    assert _full(NOTED, recipients) == [
        "electoral-vote recipients given for ['Hawaii'], which have no row in the "
        "1960 edition and are not in the prints-no-figure set",
        "1960 'Hawaii': 'John Doe', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))",
    ]
    assert _full(NOTED, recipients, skip={(1960, "Hawaii")}) == []
    assert _full(NOTED, recipients, skip={(1964, "Hawaii")}) == _full(NOTED, recipients)
