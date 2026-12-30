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
from usvote import transcription_rulings
from usvote.getters import EC_GETTERS_WITHOUT_POPULAR_VOTE
from usvote.transcription import TOTAL_COLUMN, Note, Transcription
from usvote.transcription_headings import HeadingEntry
from usvote.transcription_rulings import (
    CLERK_CREDITED_LINES,
    CLERK_MIT_DECIDED_DROPS,
    CLERK_RULED_CASES,
    LOCUS_KINDS,
    NOTE_GRAINS,
    OUTCOMES,
    TIES,
    CreditedLine,
    DecidedDrop,
    Locus,
    RuledCase,
    credited_line_shape_problems,
    decided_drop_problems,
    decided_drop_shape_problems,
    flag_loci,
    mapped_cells,
    note_loci,
    offline_ruling_problems,
    outcome_problems,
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
        (1976, "Washington", "Ronald Reagan"),
        (1988, "West Virginia", "Lloyd Bentsen"),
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
        credited=(),
        drops=(),
        ev_recipients=recipients,
        skip=skip,
    )


def _offline(
    t: Transcription,
    *,
    heading_map: Mapping[tuple[int, str], HeadingEntry],
    cases: tuple[RuledCase, ...],
) -> list[str]:
    """The offline check with no credited line; the credited-line tests pass their
    own."""
    return offline_ruling_problems(
        t, heading_map=heading_map, cases=cases, credited=(), drops=()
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
    assert _offline(_read(), heading_map=MAP_1960, cases=NOTED) == []


def test_a_noted_cell_with_no_entry_fails() -> None:
    """AC2."""
    assert _offline(_read(), heading_map=MAP_1960, cases=NOTED[1:]) == [
        "1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))"
    ]


def test_a_noted_state_name_with_no_entry_fails() -> None:
    cases = (NOTED[0], NOTED[2])
    assert _offline(_read(), heading_map=MAP_1960, cases=cases) == [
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
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, case)) == [
        f"{_label(case)}: the 1960 edition has no such locus, or the cell is empty"
    ]


def test_an_entry_the_detector_does_not_require_is_allowed() -> None:
    """A documented outcome on an unnoted cell, and on the total cell. (A figure note on
    an unnoted cell needs its reason, D149:
    ``test_a_figure_note_on_an_unnoted_cell_with_no_credited_line_fails``.)"""
    extra = (
        _case("Alaska", "cell", "Democratic", "candidate", "none", DOE),
        _case("Alaska", "cell", "total", "state_total", "state_total_note"),
    )
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, *extra)) == []


def test_entries_for_other_years_are_checked_for_shape_only() -> None:
    other = dataclasses.replace(NOTED[0], year=1964, locus="Liberal")
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, other)) == []
    bad = dataclasses.replace(other, citation="")
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, bad)) == [
        f"{_label(bad)}: no citation"
    ]


def test_the_offline_check_runs_the_heading_map_both_ways() -> None:
    assert _offline(_read(), heading_map={}, cases=NOTED) == [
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
    assert _offline(t, heading_map=heading_map, cases=NOTED) == [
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
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED, entry)) == [problem]
    no_total = _case("Alabama", "cell", "total", "state_total", year=1920)
    assert _offline(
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
    assert _offline(_read(), heading_map=MAP_1960, cases=(other_year, *NOTED[1:])) == [
        "1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))"
    ]
    byrd_1964 = dataclasses.replace(BYRD_NO_FIGURE, year=1964)
    doe_1964 = dataclasses.replace(DOE_NOTE, year=1964)
    assert _full((*NOTED, DOE_NOTE, byrd_1964, doe_1964), BYRD_IN_ALABAMA) == [
        f"{_label(DOE_NOTE)}: a figure note on a cell with no note of its own needs a "
        "credited line, or D141 (7)'s pair in the state",
        "1960 'Alabama': 'Harry Byrd', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))",
    ]


# ------------------------------------------- an outcome against its column (D155)


def _without_note(t: Transcription, state: str, column_id: str) -> Transcription:
    notes = tuple(n for n in t.notes if (n.state, n.column_id) != (state, column_id))
    return dataclasses.replace(t, notes=notes)


DEM_NOTE = Note("9", "Alabama", "cell", "dem", None, "Unpledged line.", 6)


REP_NOTE = Note("9", "Alaska", "cell", "rep", None, "Includes a fusion line.", 6)


@pytest.mark.parametrize("noted", [True, False], ids=["noted", "unnoted"])
def test_r1_a_candidate_outcome_on_another_candidate_s_column_fails(
    noted: bool,
) -> None:
    """R1: the Republican column names Roe, so its figure is not Doe's, noted or not:
    a note on the cell is no exception (D155 (4))."""
    t = _with_notes(_read(), REP_NOTE) if noted else _read()
    wrong = _case("Alaska", "cell", "Republican", "candidate", "none", DOE)
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED, wrong)) == [
        f"{_label(wrong)}: the column names {ROE!r}, so its figure is not {DOE!r}'s "
        "(R1, D155)"
    ]
    right = dataclasses.replace(wrong, candidate=ROE)
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED, right)) == []


def test_r1_reads_a_misspelled_candidate_on_his_own_column() -> None:
    typo = _case("Alaska", "cell", "Democratic", "candidate", "none", "Jon Doe")
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, typo)) == [
        f"{_label(typo)}: the column names {DOE!r}, so its figure is not 'Jon Doe''s "
        "(R1, D155)"
    ]


def test_r2_a_candidate_outcome_on_a_column_naming_none_needs_a_figure_note() -> None:
    """R2: Alabama's noted Others cell given to Roe carries a figure note."""
    bare = _case("Alabama", "cell", "Others", "candidate", "none", ROE)
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED[1:], bare)) == [
        f"{_label(bare)}: a figure given to a candidate from a column that names none "
        "carries a figure note (R2, D155)"
    ]
    noted = dataclasses.replace(bare, note_grain="figure_note")
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED[1:], noted)) == []


def test_r2_reads_an_unnoted_cell_too() -> None:
    """R2 on Alabama's Others with its note dropped. The figure-note twin is checked by
    ``outcome_problems`` alone, since the offline check adds D149 (3)'s problem for a
    figure note on a cell with no note of its own."""
    t = _without_note(_read(), "Alabama", "others")
    bare = _case("Alabama", "cell", "Others", "candidate", "none", ROE)
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED[1:], bare)) == [
        f"{_label(bare)}: a figure given to a candidate from a column that names none "
        "carries a figure note (R2, D155)"
    ]
    noted = dataclasses.replace(bare, note_grain="figure_note")
    assert outcome_problems(t, (noted,)) == []


@pytest.mark.parametrize("noted", [True, False], ids=["noted", "unnoted"])
def test_r3_a_figure_taken_out_of_a_candidate_s_column_needs_a_state_total_note(
    noted: bool,
) -> None:
    """R3 (b): noted or not, one message: R3 (a) does not read a candidate's column."""
    t = _with_notes(_read(), DEM_NOTE) if noted else _read()
    taken = _case("Alabama", "cell", "Democratic", "state_total")
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED, taken)) == [
        f"{_label(taken)}: a figure taken out of {DOE!r}'s column carries a "
        "state-total note (R3, D155)"
    ]
    with_note = dataclasses.replace(taken, note_grain="state_total_note")
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED, with_note)) == []


def test_r3_an_entry_with_no_note_on_an_unnoted_total_cell_fails() -> None:
    """R3 (a) on the total cell. With its note (state_total_note) it is allowed:
    ``test_an_entry_the_detector_does_not_require_is_allowed``."""
    stray = _case("Alaska", "cell", "total", "state_total")
    assert _offline(_read(), heading_map=MAP_1960, cases=(*NOTED, stray)) == [
        f"{_label(stray)}: an entry with no note of its own stands only on a noted "
        "locus (R3, D155)"
    ]


def test_r3_an_entry_with_no_note_on_an_unnoted_column_naming_none_fails() -> None:
    """R3 (a) on a column that names no candidate: Arizona's Others with its note
    dropped. With the note it passes
    (``test_the_offline_check_passes_with_every_note_ruled``)."""
    t = _without_note(_read(), "Arizona", "others")
    assert _offline(t, heading_map=MAP_1960, cases=NOTED) == [
        f"{_label(NOTED[2])}: an entry with no note of its own stands only on a noted "
        "locus (R3, D155)"
    ]


def test_the_total_cell_names_no_candidate_whatever_a_column_is_headed() -> None:
    """A ``total``-cell entry reads R3 (a), never R3 (b), even beside a popular-vote
    column headed ``total`` that names a candidate (the offline check refuses such a
    heading separately; ``outcome_problems`` must not read the total cell as it)."""
    t = _read()
    columns = tuple(
        dataclasses.replace(c, heading=TOTAL_COLUMN, candidate=ROE)
        if c.column_id == "others"
        else c
        for c in t.columns
    )
    t = dataclasses.replace(t, columns=columns)
    stray = _case("Alaska", "cell", TOTAL_COLUMN, "state_total")
    assert outcome_problems(t, (stray,)) == [
        f"{_label(stray)}: an entry with no note of its own stands only on a noted "
        "locus (R3, D155)"
    ]


def test_a_line_printed_apart_on_an_unnoted_cell_is_allowed() -> None:
    """D148 (8): R3 (a) reads grain none only."""
    t = _without_note(_read(), "Arizona", "others")
    apart = dataclasses.replace(NOTED[2], note_grain="state_total_note")
    assert _offline(t, heading_map=MAP_1960, cases=(*NOTED[:2], apart)) == []


def test_the_outcome_rules_read_neither_a_no_figure_entry_nor_another_year() -> None:
    """A no-figure-kind entry is refused by its shape and the full check, never by
    R1–R3, even where its locus spells a column; another year's entry is not read."""
    odd = _case("Alaska", "no_figure_candidate", "Republican", "candidate", "none", DOE)
    other_year = _case(
        "Alaska", "cell", "Republican", "candidate", "none", DOE, year=1964
    )
    assert outcome_problems(_read(), (odd, other_year)) == []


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
    """AC2, C4's shape (1956 Alabama): the one-elector recipient has no cell. The
    nominee's note then lacks its reason too (D149)."""
    assert _full((*NOTED, DOE_NOTE), BYRD_IN_ALABAMA) == [
        f"{_label(DOE_NOTE)}: a figure note on a cell with no note of its own needs a "
        "credited line, or D141 (7)'s pair in the state",
        "1960 'Alabama': 'Harry Byrd', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))",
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
    bare = (
        [
            f"{_label(DOE_NOTE)}: a figure note on a cell with no note of its own "
            "needs a credited line, or D141 (7)'s pair in the state"
        ]
        if removed == ROE_CELL
        else []
    )
    assert _full((*NOTED, *kept), ROE_IN_ALABAMA) == [
        *bare,
        f"1960 'Alabama': the {heading!r} cell needs a ruled case (D141 (10))",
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
    """D147 (6): a misspelled candidate fails. On a column that names no candidate, so
    R1 (D155) does not read it and this rule is the one that fails."""
    typo = _case("Alabama", "cell", "Others", "candidate", "figure_note", "Jon Doe")
    assert _full((*NOTED[1:], typo), ONE_EACH) == [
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


# ------------------------------------------------------------ credited lines (D149)

#: The credited lines (D149), pinned by a hand-written literal, never read from the
#: literal it pins: (year, state, candidate, figure). 1984 and 1988 are #807's, 1992's
#: #808's.
PINNED_CREDITED: frozenset[tuple[int, str, str, int]] = frozenset(
    {
        (1984, "New York", "Ronald Reagan", 288244),
        (1984, "New York", "Walter F. Mondale", 118324),
        (1988, "New York", "George Bush", 243457),
        (1988, "New York", "Michael S. Dukakis", 92395),
        (1992, "New York", "George Bush", 177000),
        (1992, "New York", "George Bush", 127959),
        (1992, "New York", "William J. Clinton", 97556),
        (2004, "New York", "George W. Bush", 155574),
        (2004, "New York", "John F. Kerry", 133525),
        (2012, "New York", "Mitt Romney", 262035),
        (2012, "New York", "Barack Obama", 147643),
        (2016, "New York", "Donald J. Trump", 292392),
        (2016, "New York", "Hillary Clinton", 140041),
        (2016, "New York", "Hillary Clinton", 36294),
        (2020, "New York", "Donald J. Trump", 295657),
        (2020, "New York", "Joseph R. Biden Jr.", 386010),
        (2024, "New York", "Donald J. Trump", 321733),
        (2024, "New York", "Kamala D. Harris", 277820),
    }
)
#: The decided drops (D149 (4), (5), (8)): (year, state, candidate, figure).
PINNED_DROPS: frozenset[tuple[int, str, str, int]] = frozenset(
    {
        (1980, "New York", "Ronald Reagan", 256131),
        (2016, "Maryland", "Donald J. Trump", 259),
        (2016, "Maryland", "Hillary Clinton", 78),
    }
)

CONSERVATIVE = "Conservative (Republican Party Candidate)"
LIBERAL = "Liberal (Democratic Party Candidate)"
#: Roe's Conservative line, printed inside Alabama's Others cell (20).
LINE = CreditedLine(
    1960, "Alabama", "Others", CONSERVATIVE, 15, ROE, "candidate_list", CITE
)
ROE_NOTE = _case("Alabama", "cell", "Republican", "candidate", "figure_note", ROE)
DOE_LINE_NOTE = _case("Alabama", "cell", "Democratic", "candidate", "figure_note", DOE)


def _with_line(
    lines: str = f"{CONSERVATIVE} 15 + Scattering 5",
    note: str = f"Includes 15 for {CONSERVATIVE}.",
    status: str = "second_reading",
) -> Transcription:
    """The 1960 edition with Alabama's Others reading listing ``lines`` and its note
    printing ``note``."""
    t = _read()
    readings = tuple(
        dataclasses.replace(r, lines=lines, status=status)
        if (r.state, r.column_id) == ("Alabama", "others")
        else r
        for r in t.readings
    )
    notes = tuple(
        dataclasses.replace(n, text=note)
        if (n.state, n.column_id) == ("Alabama", "others")
        else n
        for n in t.notes
    )
    return dataclasses.replace(t, readings=readings, notes=notes)


def _credited(
    t: Transcription,
    credited: tuple[CreditedLine, ...] = (LINE,),
    cases: tuple[RuledCase, ...] = (*NOTED, ROE_NOTE),
    drops: tuple[DecidedDrop, ...] = (),
    heading_map: Mapping[tuple[int, str], HeadingEntry] = MAP_1960,
) -> list[str]:
    return offline_ruling_problems(
        t, heading_map=heading_map, cases=cases, credited=credited, drops=drops
    )


def _line_label(c: CreditedLine) -> str:
    return f"credited line ({c.year}, {c.state!r}, {c.heading!r}, {c.line!r})"


def test_the_credited_lines_are_pinned_both_ways() -> None:
    assert {
        (c.year, c.state, c.candidate, c.figure) for c in CLERK_CREDITED_LINES
    } == PINNED_CREDITED
    assert len(CLERK_CREDITED_LINES) == len(PINNED_CREDITED)


#: The credited lines tied by citation (D149 (4), D152): (year, state, line, the
#: official record each citation must name).
PINNED_CITED: dict[tuple[int, str, str], str] = {
    (1984, "New York", "Conservative"): "FEC, Federal Elections 84, p. 15",
    (1984, "New York", "Liberal"): "FEC, Federal Elections 84, p. 15",
    (1988, "New York", "Conservative"): "FEC, Federal Elections 88, p. 17",
    (1988, "New York", "Liberal"): "FEC, Federal Elections 88, p. 17",
    (1992, "New York", "Conservative"): "FEC, Federal Elections 92, p. 29",
    (1992, "New York", "Right-To-Life"): "FEC, Federal Elections 92, p. 29",
    (1992, "New York", "Liberal"): "FEC, Federal Elections 92, p. 29",
}


def test_every_cited_credited_line_is_pinned_and_names_its_record() -> None:
    cited = {
        (c.year, c.state, c.line): c.citation
        for c in CLERK_CREDITED_LINES
        if c.tie == "cited"
    }
    assert cited.keys() == PINNED_CITED.keys()
    for key, record in PINNED_CITED.items():
        # The citation's last part names the record exactly: "p. 29" never passes as
        # "p. 290".
        assert cited[key].split("; ")[-1] == f"{record} (D149 (4))", key
    assert {c.tie for c in CLERK_CREDITED_LINES if c.year >= 2000} == {
        "candidate_list"
    }


def test_the_decided_drops_are_pinned_both_ways() -> None:
    assert {
        (d.year, d.state, d.candidate, d.figure) for d in CLERK_MIT_DECIDED_DROPS
    } == PINNED_DROPS
    assert len(CLERK_MIT_DECIDED_DROPS) == len(PINNED_DROPS)


def test_the_tie_vocabulary_is_pinned() -> None:
    assert TIES == ("candidate_list", "cited")


def test_a_credited_line_borne_out_passes() -> None:
    assert _credited(_with_line()) == []


def test_the_full_check_passes_a_credited_line() -> None:
    assert (
        ruling_problems(
            _with_line(),
            heading_map=MAP_1960,
            cases=(*NOTED, ROE_NOTE),
            credited=(LINE,),
            drops=(),
            ev_recipients=ONE_EACH,
            skip=(),
        )
        == []
    )


def test_a_credited_line_in_a_cell_that_goes_to_a_candidate_fails() -> None:
    """The cell's figure would count twice: once as Doe's, once as Roe's line."""
    to_doe = _case("Alabama", "cell", "Others", "candidate", "figure_note", DOE)
    assert _credited(_with_line(), cases=(*NOTED[1:], to_doe, ROE_NOTE)) == [
        f"{_line_label(LINE)}: the cell goes to {DOE!r}, so the line would count twice"
    ]


def test_a_figure_the_reading_does_not_list_fails() -> None:
    wrong = dataclasses.replace(LINE, figure=14)
    assert _credited(_with_line(note=f"Includes 14 for {CONSERVATIVE}."), (wrong,)) == [
        f"{_line_label(wrong)}: the cell's reading lists no line {CONSERVATIVE!r} of 14"
    ]


def test_a_reading_that_is_not_a_second_reading_fails() -> None:
    assert _credited(_with_line(lines="", status="eye_check")) == [
        f"{_line_label(LINE)}: the cell's reading is not a second reading"
    ]


def test_a_reading_whose_lines_do_not_add_up_to_the_cell_fails() -> None:
    t = _with_line(lines=f"{CONSERVATIVE} 15 + Scattering 6")
    assert _credited(t) == [
        f"{_line_label(LINE)}: the cell's reading adds up to 21, not 20"
    ]


def test_a_reading_with_an_unsummed_term_is_not_added_up() -> None:
    assert _credited(_with_line(lines=f"{CONSERVATIVE} 15 + all other lines")) == []


def test_a_note_that_does_not_print_the_line_fails() -> None:
    assert _credited(_with_line(note="Independent line.")) == [
        f"{_line_label(LINE)}: note 1 on the cell does not print 15 for 'Conservative'"
    ]


def test_a_note_printing_the_figure_with_separators_passes() -> None:
    big = dataclasses.replace(LINE, figure=1500)
    t = _with_line(
        lines=f"{CONSERVATIVE} 1500 + Scattering 5", note="1,500 for Conservative"
    )
    rows = tuple(
        dataclasses.replace(r, cells={**r.cells, "others": (1505,)})
        if r.state == "Alabama"
        else r
        for r in t.rows
    )
    assert _credited(dataclasses.replace(t, rows=rows), (big,)) == []


def test_lines_credited_beyond_the_cell_fail() -> None:
    lines = f"{CONSERVATIVE} 15 + {LIBERAL} 10 + others"
    liberal = CreditedLine(
        1960, "Alabama", "Others", LIBERAL, 10, DOE, "candidate_list", CITE
    )
    t = _with_line(lines=lines, note="15 for Conservative; 10 for Liberal")
    assert _credited(t, (LINE, liberal), (*NOTED, ROE_NOTE, DOE_LINE_NOTE)) == [
        "1960 'Alabama': the lines credited out of the 'Others' cell add up to 25, "
        "more than its 20"
    ]


def test_a_candidate_heading_no_popular_column_fails() -> None:
    """Byrd's figure-note companion sits on Roe's Republican column, so R1 (D155)
    refuses it too."""
    byrd = dataclasses.replace(LINE, candidate=BYRD)
    byrd_note = _case("Alabama", "cell", "Republican", "candidate", "figure_note", BYRD)
    assert _credited(_with_line(), (byrd,), (*NOTED, byrd_note)) == [
        f"{_line_label(byrd)}: {BYRD!r} heads no popular-vote column of the 1960 "
        "edition",
        f"{_label(byrd_note)}: the column names {ROE!r}, so its figure is not "
        f"{BYRD!r}'s (R1, D155)",
    ]


def test_a_label_naming_another_party_s_candidate_fails() -> None:
    label = "Conservative (Democratic Party Candidate)"
    wrong = dataclasses.replace(LINE, line=label)
    t = _with_line(lines=f"{label} 15 + Scattering 5")
    assert _credited(t, (wrong,)) == [
        f"{_line_label(wrong)}: the label names the Democratic party's candidate, and "
        f"{ROE!r} heads no column printing that party"
    ]


def test_a_cited_tie_needs_no_party_in_its_label() -> None:
    cited = dataclasses.replace(LINE, line="Conservative", tie="cited")
    t = _with_line(lines="Conservative 15 + Scattering 5")
    assert _credited(t, (cited,)) == []


def test_a_credited_line_in_no_such_column_fails() -> None:
    moved = dataclasses.replace(LINE, heading="Liberal")
    assert _credited(_with_line(), (moved,)) == [
        f"{_line_label(moved)}: the 1960 edition has no such cell, or it is empty"
    ]


def test_a_credited_line_in_an_empty_cell_fails() -> None:
    """Alaska's Others cell is empty: one problem, and no one-figure check after it."""
    moved = dataclasses.replace(LINE, state="Alaska")
    note = _case("Alaska", "cell", "Republican", "candidate", "figure_note", ROE)
    assert _credited(_with_line(), (moved,), (*NOTED, note)) == [
        f"{_line_label(moved)}: the 1960 edition has no such cell, or it is empty"
    ]


def test_a_credited_line_in_a_state_with_no_row_fails() -> None:
    moved = dataclasses.replace(LINE, state="Ohio")
    assert _credited(_with_line(), (moved,), NOTED) == [
        f"{_line_label(moved)}: the 1960 edition has no such cell, or it is empty",
        f"1960 'Ohio': {ROE!r} is credited a line and has no figure_note entry on a "
        "cell of that candidate's (D149)",
    ]


def test_a_credited_line_whose_cell_has_no_reading_fails() -> None:
    t = _with_line()
    readings = tuple(
        r for r in t.readings if (r.state, r.column_id) != ("Alabama", "others")
    )
    assert _credited(dataclasses.replace(t, readings=readings)) == [
        f"{_line_label(LINE)}: the cell's reading is not a second reading"
    ]


def test_a_line_in_a_two_figure_cell_fails() -> None:
    arizona = dataclasses.replace(LINE, state="Arizona")
    note = _case("Arizona", "cell", "Republican", "candidate", "figure_note", ROE)
    assert _credited(_read(), (arizona,), (*NOTED, note)) == [
        f"{_line_label(arizona)}: a line is credited out of a one-figure cell only"
    ]


def test_a_credited_line_with_no_figure_note_fails() -> None:
    assert _credited(_with_line(), cases=NOTED) == [
        f"1960 'Alabama': {ROE!r} is credited a line and has no figure_note entry on "
        "a cell of that candidate's (D149)"
    ]


def test_a_figure_note_on_an_unnoted_cell_with_no_credited_line_fails() -> None:
    assert _credited(_read(), ()) == [
        f"{_label(ROE_NOTE)}: a figure note on a cell with no note of its own needs a "
        "credited line, or D141 (7)'s pair in the state"
    ]


def test_another_year_s_credited_line_backs_nothing() -> None:
    other = dataclasses.replace(LINE, year=1964)
    assert _credited(_with_line(), (other,)) == [
        f"{_label(ROE_NOTE)}: a figure note on a cell with no note of its own needs a "
        "credited line, or D141 (7)'s pair in the state"
    ]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"tie": "label"}, f"tie 'label' not in {TIES}"),
        ({"citation": " "}, "no citation"),
        ({"candidate": ""}, "no candidate"),
        ({"heading": "total"}, "a line is credited out of a popular-vote cell"),
        ({"figure": 0}, "the figure must be positive"),
        (
            {"line": "Conservative"},
            "a candidate-list tie needs a label naming the party's candidate, "
            "'(<Party> Party Candidate)'",
        ),
        (
            {"line": f"{CONSERVATIVE} 2"},
            "a candidate-list tie needs a label naming the party's candidate, "
            "'(<Party> Party Candidate)'",
        ),
    ],
)
def test_a_credited_line_breaking_a_shape_rule_fails(
    change: dict[str, object], message: str
) -> None:
    bad = dataclasses.replace(LINE, **change)  # type: ignore[arg-type]
    assert f"{_line_label(bad)}: {message}" in credited_line_shape_problems((bad,))


def test_a_credited_line_named_twice_fails() -> None:
    assert credited_line_shape_problems((LINE, LINE)) == [
        f"{_line_label(LINE)} appears twice"
    ]


def test_the_offline_check_runs_the_credited_line_shape_rules() -> None:
    bad = dataclasses.replace(LINE, year=1964, citation="")
    assert _credited(_with_line(), (LINE, bad)) == [f"{_line_label(bad)}: no citation"]


DROP = DecidedDrop(
    2016, "Maryland", "Donald J. Trump", "Write-in (Republican)", 259, "D149 (5)"
)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"decision": ""}, "no decision"),
        ({"line": ""}, "no line"),
        ({"figure": -1}, "the figure must be positive"),
    ],
)
def test_a_decided_drop_breaking_a_shape_rule_fails(
    change: dict[str, object], message: str
) -> None:
    bad = dataclasses.replace(DROP, **change)  # type: ignore[arg-type]
    label = f"decided drop ({bad.year}, {bad.state!r}, {bad.candidate!r}, {bad.line!r})"
    assert f"{label}: {message}" in decided_drop_shape_problems((bad,))


def test_a_decided_drop_named_twice_fails() -> None:
    assert decided_drop_shape_problems((DROP, DROP)) == [
        "decided drop (2016, 'Maryland', 'Donald J. Trump', 'Write-in (Republican)') "
        "appears twice"
    ]


def test_the_committed_literals_pass_their_shape_rules() -> None:
    assert credited_line_shape_problems(CLERK_CREDITED_LINES) == []
    assert decided_drop_shape_problems(CLERK_MIT_DECIDED_DROPS) == []


def test_two_bare_figure_notes_do_not_pair_with_each_other() -> None:
    """New York's shape (#804's review, ge.1): both nominees' figure notes on un-noted cells, with no
    credited line, each need one; neither is the other's D141 (7) pair."""
    bare = (
        "a figure note on a cell with no note of its own needs a credited line, or "
        "D141 (7)'s pair in the state"
    )
    assert _credited(_read(), (), (*NOTED, ROE_NOTE, DOE_LINE_NOTE)) == [
        f"{_label(ROE_NOTE)}: {bare}",
        f"{_label(DOE_LINE_NOTE)}: {bare}",
    ]


@pytest.mark.parametrize(
    ("note", "figure", "party"),
    [
        ("Includes 15 for Independence.", 15, "Conservative"),
        ("Includes 16 for Conservative.", 15, "Conservative"),
        ("Includes 150 for Conservative.", 15, "Conservative"),
    ],
)
def test_a_note_missing_the_figure_or_the_party_fails(
    note: str, figure: int, party: str
) -> None:
    """Each half of the note check, and the figure as a whole number (#804's review,
    ge.2)."""
    assert _credited(_with_line(note=note)) == [
        f"{_line_label(LINE)}: note 1 on the cell does not print {figure} for {party!r}"
    ]


def test_the_right_figure_under_another_label_is_no_line() -> None:
    t = _with_line(lines="Liberal (Republican Party Candidate) 15 + Scattering 5")
    assert _credited(t) == [
        f"{_line_label(LINE)}: the cell's reading lists no line {CONSERVATIVE!r} of 15"
    ]


def test_a_figure_that_prefixes_the_listed_one_is_no_line() -> None:
    one = dataclasses.replace(LINE, figure=1)
    t = _with_line(note=f"Includes 1 for {CONSERVATIVE}.")
    assert _credited(t, (one,)) == [
        f"{_line_label(one)}: the cell's reading lists no line {CONSERVATIVE!r} of 1"
    ]


def test_lines_that_fill_the_cell_exactly_pass() -> None:
    liberal = CreditedLine(
        1960, "Alabama", "Others", LIBERAL, 5, DOE, "candidate_list", CITE
    )
    t = _with_line(
        lines=f"{CONSERVATIVE} 15 + {LIBERAL} 5 + others",
        note="15 for Conservative; 5 for Liberal",
    )
    assert _credited(t, (LINE, liberal), (*NOTED, ROE_NOTE, DOE_LINE_NOTE)) == []


def test_another_year_s_figure_note_backs_no_credited_line() -> None:
    other = dataclasses.replace(ROE_NOTE, year=1964)
    assert _credited(_with_line(), cases=(*NOTED, other)) == [
        f"1960 'Alabama': {ROE!r} is credited a line and has no figure_note entry on "
        "a cell of that candidate's (D149)"
    ]


def _with_rep_column(**change: str) -> Transcription:
    t = _with_line()
    columns = tuple(
        dataclasses.replace(c, **change)  # type: ignore[arg-type]
        if c.column_id == "rep"
        else c
        for c in t.columns
    )
    return dataclasses.replace(t, columns=columns)


def test_the_party_is_matched_against_the_printed_party_not_the_heading() -> None:
    """#804's review, ge.7: a column headed "Rep." that prints the Republican party passes ..."""
    heading_map = {
        **{k: v for k, v in MAP_1960.items() if k != (1960, "Republican")},
        (1960, "Rep."): HeadingEntry(frozenset({"republican"}), "p. 5"),
    }
    note = dataclasses.replace(ROE_NOTE, locus="Rep.")
    t = _with_rep_column(heading="Rep.")
    assert _credited(t, (LINE,), (*NOTED, note), heading_map=heading_map) == []


def test_a_column_printing_another_party_fails_the_pairing() -> None:
    """... and one headed "Republican" that prints another party fails."""
    t = _with_rep_column(party_printed="Union")
    assert _credited(t) == [
        f"{_line_label(LINE)}: the label names the Republican party's candidate, and "
        f"{ROE!r} heads no column printing that party"
    ]


def test_a_cited_tie_is_not_paired_by_its_label() -> None:
    label = "Conservative (Democratic Party Candidate)"
    cited = dataclasses.replace(LINE, line=label, tie="cited")
    t = _with_line(lines=f"{label} 15 + Scattering 5")
    assert _credited(t, (cited,)) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"state": ""}, "no state"),
        ({"heading": " "}, "no heading"),
        ({"line": ""}, "no line"),
    ],
)
def test_a_credited_line_with_an_empty_field_fails(
    change: dict[str, str], message: str
) -> None:
    bad = dataclasses.replace(LINE, **change)  # type: ignore[arg-type]
    assert f"{_line_label(bad)}: {message}" in credited_line_shape_problems((bad,))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"state": ""}, "no state"),
        ({"candidate": " "}, "no candidate"),
        ({"figure": 0}, "the figure must be positive"),
    ],
)
def test_a_decided_drop_with_an_empty_field_fails(
    change: dict[str, object], message: str
) -> None:
    bad = dataclasses.replace(DROP, **change)  # type: ignore[arg-type]
    label = f"decided drop ({bad.year}, {bad.state!r}, {bad.candidate!r}, {bad.line!r})"
    assert f"{label}: {message}" in decided_drop_shape_problems((bad,))


#: A decided drop of Alabama's printed Independent line (15), which the 1960 edition's
#: Others reading lists ("Independent 15 + Scattering 5").
DROP_1960 = DecidedDrop(1960, "Alabama", ROE, "Independent", 15, "a decision")


def _drop_label(d: DecidedDrop) -> str:
    return f"decided drop ({d.year}, {d.state!r}, {d.candidate!r}, {d.line!r})"


#: The 1960 edition with Alabama's Others note printing the dropped line's figure.
def _drop_read() -> Transcription:
    return _with_line(
        lines="Independent 15 + Scattering 5", note="Includes 15 for Independent."
    )


def test_a_decided_drop_the_edition_lists_passes() -> None:
    assert decided_drop_problems(_drop_read(), drops=(DROP_1960,)) == []
    assert _credited(_drop_read(), (), NOTED, drops=(DROP_1960,)) == []


def test_a_decided_drop_whose_cell_note_does_not_print_it_fails() -> None:
    """D150 (1): a note on the cell that lists the line must print the dropped
    figure and the line's party, so a drop whose figure was changed in both the
    reading and the literal is caught by the page's own note (the 1960 fixture's note
    is "Independent line.", which prints no figure)."""
    assert decided_drop_problems(_read(), drops=(DROP_1960,)) == [
        f"{_drop_label(DROP_1960)}: note 1 on the cell does not print 15 for "
        "'Independent'"
    ]
    t = _with_line(
        lines="Independent 16 + Scattering 4", note="Includes 15 for Independent."
    )
    moved = dataclasses.replace(DROP_1960, figure=16)
    assert decided_drop_problems(t, drops=(moved,)) == [
        f"{_drop_label(moved)}: note 1 on the cell does not print 16 for 'Independent'"
    ]
    other_party = _with_line(
        lines="Independent 15 + Scattering 5", note="Includes 15 for Scattering."
    )
    assert decided_drop_problems(other_party, drops=(DROP_1960,)) == [
        f"{_drop_label(DROP_1960)}: note 1 on the cell does not print 15 for "
        "'Independent'"
    ]


def test_a_decided_drop_on_lines_that_do_not_all_carry_a_figure_fails() -> None:
    t = _with_line(
        lines="Independent 15 + all other lines", note="Includes 15 for Independent."
    )
    assert decided_drop_problems(t, drops=(DROP_1960,)) == [
        f"{_drop_label(DROP_1960)}: the 'others' reading's lines do not all carry a "
        "figure, so they cannot be added up against the cell"
    ]


@pytest.mark.parametrize(
    "change",
    [{"figure": 14}, {"figure": 1}, {"line": "Liberal"}, {"state": "Arizona"}],
)
def test_a_decided_drop_the_edition_does_not_list_fails(
    change: dict[str, object],
) -> None:
    bad = dataclasses.replace(DROP_1960, **change)  # type: ignore[arg-type]
    assert decided_drop_problems(_read(), drops=(bad,)) == [
        f"{_drop_label(bad)}: no second reading in the 1960 edition's {bad.state!r} "
        f"row lists the line '{bad.line} {bad.figure}'"
    ]


def test_a_decided_drop_on_a_reading_that_is_not_second_fails() -> None:
    t = _with_line(lines="Independent 15 + Scattering 5", status="eye_check")
    assert decided_drop_problems(t, drops=(DROP_1960,)) == [
        f"{_drop_label(DROP_1960)}: no second reading in the 1960 edition's "
        "'Alabama' row lists the line 'Independent 15'"
    ]


def test_another_year_s_decided_drop_is_not_checked_against_the_edition() -> None:
    other = dataclasses.replace(DROP_1960, year=1964, figure=99)
    assert decided_drop_problems(_read(), drops=(other,)) == []


def test_the_offline_check_runs_the_decided_drop_checks() -> None:
    bad = dataclasses.replace(DROP_1960, figure=14)
    shape = dataclasses.replace(DROP_1960, year=1964, decision="")
    assert _credited(_read(), (), NOTED, drops=(bad, shape)) == [
        f"{_drop_label(shape)}: no decision",
        f"{_drop_label(bad)}: no second reading in the 1960 edition's 'Alabama' row "
        "lists the line 'Independent 14'",
    ]


def test_a_d141_7_pair_in_another_state_excuses_nothing() -> None:
    """A cell ruled to another candidate in Alaska is no pair for a bare figure note in
    Alabama: the pair must be in the note's own state."""
    alaska = _case("Alaska", "cell", "Democratic", "candidate", "none", DOE)
    assert _credited(_read(), (), (*NOTED, ROE_NOTE, alaska)) == [
        f"{_label(ROE_NOTE)}: a figure note on a cell with no note of its own needs a "
        "credited line, or D141 (7)'s pair in the state"
    ]


def test_the_offline_check_reads_one_shot_iterables_whole() -> None:
    """``credited`` and ``drops`` may be single-pass iterables: the shape rules must not
    use them up before the edition checks read them."""
    wrong = dataclasses.replace(LINE, figure=14)
    bad_drop = dataclasses.replace(DROP_1960, figure=14)
    problems = offline_ruling_problems(
        _with_line(note=f"Includes 14 for {CONSERVATIVE}."),
        heading_map=MAP_1960,
        cases=(*NOTED, ROE_NOTE),
        credited=iter((wrong,)),
        drops=iter((bad_drop,)),
    )
    assert problems == [
        f"{_line_label(wrong)}: the cell's reading lists no line {CONSERVATIVE!r} of 14",
        f"{_drop_label(bad_drop)}: no second reading in the 1960 edition's 'Alabama' "
        "row lists the line 'Independent 14'",
    ]


def test_the_full_check_runs_the_decided_drop_checks() -> None:
    bad_drop = dataclasses.replace(DROP_1960, figure=14)
    assert ruling_problems(
        _read(),
        heading_map=MAP_1960,
        cases=NOTED,
        credited=(),
        drops=(bad_drop,),
        ev_recipients=ONE_EACH,
        skip=(),
    ) == [
        f"{_drop_label(bad_drop)}: no second reading in the 1960 edition's 'Alabama' "
        "row lists the line 'Independent 14'"
    ]


_RULINGS_SOURCE = Path(transcription_rulings.__file__).read_text(encoding="utf-8")


def _import_with(old: str, new: str) -> None:
    """Execute the module's source with ``old`` replaced by ``new``, as an import
    would, so its import-time shape check runs on the edited literal. The executed
    source defines its own ``RuledCaseError`` class, so the tests match it by name."""
    assert _RULINGS_SOURCE.count(old) == 1
    source = _RULINGS_SOURCE.replace(old, new)
    namespace = {"__name__": transcription_rulings.__name__}
    exec(compile(source, transcription_rulings.__file__, "exec"), namespace)


def test_the_module_imports_with_its_committed_literals() -> None:
    """Non-vacuity for the two tests below: the unedited source executes cleanly."""
    _import_with("_IMPORT_PROBLEMS = [", "_IMPORT_PROBLEMS = [")


def test_a_malformed_credited_line_fails_at_import() -> None:
    old = "CLERK_CREDITED_LINES: tuple[CreditedLine, ...] = ("
    bad = 'CreditedLine(2004, "New York", "Other Parties", "L", 0, "C", "cited", "c"),'
    with pytest.raises(Exception, match="the figure must be positive") as raised:
        _import_with(old, f"{old}\n    {bad}")
    assert type(raised.value).__name__ == "RuledCaseError"


def test_a_malformed_decided_drop_fails_at_import() -> None:
    old = "CLERK_MIT_DECIDED_DROPS: tuple[DecidedDrop, ...] = ("
    bad = 'DecidedDrop(2016, "Maryland", "C", "L", 1, ""),'
    with pytest.raises(Exception, match="no decision") as raised:
        _import_with(old, f"{old}\n    {bad}")
    assert type(raised.value).__name__ == "RuledCaseError"


#: Every 1976 and 1980 ruled case (D150 (7)), hand-written: (state, locus_kind, locus,
#: outcome, candidate, grain). The shape rules and the offline coverage check cannot
#: see a wrong outcome or the wrong companion cell (an Other cell ruled to a nominee,
#: Washington's figure note moved to Carter), so the entries are pinned both ways.
PINNED_RULED_1976_1980: frozenset[tuple[int, str, str, str, str, str, str]] = frozenset(
    {
        *(
            (1976, state, "cell", "Other", "state_total", "", "none")
            for state in (
                "Alabama",
                "Alaska",
                "Arizona",
                "Connecticut",
                "Florida",
                "Illinois",
                "Iowa",
                "Minnesota",
                "Missouri",
                "New Hampshire",
                "Oregon",
                "South Carolina",
                "Tennessee",
                "Texas",
                "Vermont",
                "Wyoming",
                "District of Columbia",
            )
        ),
        (
            1976,
            "Washington",
            "cell",
            "Ford",
            "candidate",
            "Gerald R. Ford",
            "figure_note",
        ),
        (
            1976,
            "Washington",
            "no_figure_candidate",
            "Ronald Reagan",
            "no_figure",
            "",
            "none",
        ),
        *(
            (1980, state, "cell", "Other", "state_total", "", "none")
            for state in ("California", "Kentucky", "New Jersey", "North Dakota")
        ),
        (1980, "New York", "cell", "Other", "state_total", "", "state_total_note"),
    }
)


#: The 1984 and 1988 ruled cases (D152), hand-written.
PINNED_RULED_1984_1988: frozenset[tuple[int, str, str, str, str, str, str]] = frozenset(
    {
        *(
            (1984, state, "cell", "Other Parties", "state_total", "", "none")
            for state in ("Arkansas", "Iowa", "Kentucky", "New York")
        ),
        (1984, "New York", "cell", "Democratic", "candidate", "Walter F. Mondale",
         "figure_note"),
        (1984, "New York", "cell", "Republican", "candidate", "Ronald Reagan",
         "figure_note"),
        *(
            (1988, state, "cell", "Other Parties", "state_total", "", "none")
            for state in (
                "Alaska", "Arkansas", "Colorado", "Hawaii", "Illinois", "Iowa",
                "Louisiana", "Minnesota", "New Jersey", "New Mexico", "New York",
                "North Dakota", "Pennsylvania", "Rhode Island", "South Carolina",
                "Utah", "Vermont", "Washington", "District of Columbia",
            )
        ),
        (1988, "New York", "cell", "Democratic", "candidate", "Michael S. Dukakis",
         "figure_note"),
        (1988, "New York", "cell", "Republican", "candidate", "George Bush",
         "figure_note"),
        (1988, "West Virginia", "cell", "Democratic", "candidate",
         "Michael S. Dukakis", "figure_note"),
        (1988, "West Virginia", "no_figure_candidate", "Lloyd Bentsen", "no_figure",
         "", "none"),
    }
)


def test_the_1984_1988_ruled_cases_are_pinned_both_ways() -> None:
    assert {
        (c.year, c.state, c.locus_kind, c.locus, c.outcome, c.candidate, c.note_grain)
        for c in CLERK_RULED_CASES
        if c.year in (1984, 1988)
    } == PINNED_RULED_1984_1988


#: The 1992 ruled cases (D153), hand-written.
PINNED_RULED_1992: frozenset[tuple[int, str, str, str, str, str, str]] = frozenset(
    {
        *(
            (1992, state, "cell", "Other Parties", "state_total", "", "none")
            for state in (
                "California", "Colorado", "Iowa", "Louisiana", "Massachusetts",
                "Michigan", "Minnesota", "Nevada", "New Jersey", "New Mexico",
                "New York", "Rhode Island", "South Carolina", "Utah", "Vermont",
                "Wisconsin", "District of Columbia",
            )
        ),
        (1992, "New York", "cell", "Democratic", "candidate", "William J. Clinton",
         "figure_note"),
        (1992, "New York", "cell", "Republican", "candidate", "George Bush",
         "figure_note"),
    }
)


def test_the_1992_ruled_cases_are_pinned_both_ways() -> None:
    assert {
        (c.year, c.state, c.locus_kind, c.locus, c.outcome, c.candidate, c.note_grain)
        for c in CLERK_RULED_CASES
        if c.year == 1992
    } == PINNED_RULED_1992


#: The 1996 ruled cases (D154), hand-written: (state, column) of each noted cell that
#: stays in the state's total, then the nominees' own noted cells.
PINNED_RULED_1996: frozenset[tuple[int, str, str, str, str, str, str]] = frozenset(
    {
        *(
            (1996, state, "cell", column, "state_total", "", "none")
            for state, column in (
                ("Alabama", "Independent"),
                ("Arkansas", "Other Parties"),
                ("California", "Other Parties"),
                ("California", "U.S. Taxpayers/Taxpayers"),
                ("Colorado", "Other Parties"),
                ("Colorado", "Socialist Workers"),
                ("Colorado", "U.S. Taxpayers/Taxpayers"),
                ("Connecticut", "U.S. Taxpayers/Taxpayers"),
                ("Delaware", "Reform"),
                ("Kansas", "Independent"),
                ("Louisiana", "Green"),
                ("Minnesota", "Other Parties"),
                ("Mississippi", "Independent"),
                ("Nevada", "U.S. Taxpayers/Taxpayers"),
                ("New Jersey", "Independent"),
                ("New York", "Reform"),
                ("New York", "U.S. Taxpayers/Taxpayers"),
                ("North Dakota", "U.S. Taxpayers/Taxpayers"),
                ("Oregon", "Green"),
                ("Pennsylvania", "U.S. Taxpayers/Taxpayers"),
                ("South Carolina", "Reform"),
                ("South Dakota", "Independent"),
                ("Tennessee", "Independent"),
                ("Texas", "Independent"),
                ("Utah", "American"),
                ("Utah", "Other Parties"),
                ("Vermont", "Green"),
                ("Vermont", "Socialist"),
                ("Washington", "Independent"),
                ("Wisconsin", "Independent"),
                ("Wyoming", "Independent"),
            )
        ),
        (1996, "Minnesota", "cell", "Democratic", "candidate", "William J. Clinton",
         "figure_note"),
        (1996, "New York", "cell", "Democratic", "candidate", "William J. Clinton",
         "figure_note"),
        (1996, "New York", "cell", "Republican", "candidate", "Robert Dole",
         "figure_note"),
    }
)


def test_the_1996_ruled_cases_are_pinned_both_ways() -> None:
    assert {
        (c.year, c.state, c.locus_kind, c.locus, c.outcome, c.candidate, c.note_grain)
        for c in CLERK_RULED_CASES
        if c.year == 1996
    } == PINNED_RULED_1996


def test_the_1976_1980_ruled_cases_are_pinned_both_ways() -> None:
    assert {
        (c.year, c.state, c.locus_kind, c.locus, c.outcome, c.candidate, c.note_grain)
        for c in CLERK_RULED_CASES
        if c.year in (1976, 1980)
    } == PINNED_RULED_1976_1980
