"""The Clerk's full ruling check bound to the committed literals (#803, D147 (7)).

Synthetic editions only: ``tests/fixtures/clerk/editions/synthetic/1960`` prints
Democratic (John Doe), Republican (Richard Roe) and Others, with notes on Alabama's and
Arizona's Others cells and on Alaska's name (``test_transcription_rulings.py`` describes
it). The recipients are hand-written here, as the spine will pass them; no real
per-state recipients are committed (D147 (7)). The module's literals are pointed at
test-local 1960 entries, as ``patch_cli_rulings`` points ``clerk check`` at its own.
"""

from __future__ import annotations

import shutil
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

import pytest

from usvote import transcription_headings, transcription_rulings
from usvote.clerk import rulings
from usvote.transcription import Pin
from usvote.transcription_headings import HeadingEntry
from usvote.transcription_rulings import RuledCase

SYNTHETIC = Path(__file__).resolve().parents[1] / "fixtures" / "clerk" / "editions"
SYNTHETIC = SYNTHETIC / "synthetic"
PINS = {1960: Pin("a" * 64, "https://clerk.house.gov/synthetic/1960.pdf", 10)}
DOE, ROE, BYRD = "John Doe", "Richard Roe", "Harry Byrd"
CITE = "Test input, not a ruling: synthetic 1960, p. 6"

MAP_1960: dict[tuple[int, str], HeadingEntry] = {
    (1960, "Democratic"): HeadingEntry(frozenset({"democratic"}), CITE),
    (1960, "Republican"): HeadingEntry(frozenset({"republican"}), CITE),
    (1960, "Others"): HeadingEntry(frozenset(), CITE),
}
#: The entries the 1960 notes need: each noted cell and the noted state name.
NOTED: tuple[RuledCase, ...] = (
    RuledCase(1960, "Alabama", "cell", "Others", "state_total", "none", CITE),
    RuledCase(
        1960, "Alaska", "state_name", "", "state_total", "state_total_note", CITE
    ),
    RuledCase(1960, "Arizona", "cell", "Others", "state_total", "none", CITE),
)
ONE_EACH: dict[str, frozenset[str]] = {
    "Alabama": frozenset({DOE}),
    "Alaska": frozenset({ROE}),
    "Arizona": frozenset({ROE}),
    "District of Columbia": frozenset({DOE}),
}
BYRD_UNRULED = (
    "1960 'Alabama': 'Harry Byrd', who has electoral votes and no figure, needs a "
    "ruled case (D141 (10))"
)


@pytest.fixture(autouse=True)
def _test_literals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rulings, "CLERK_HEADING_MAP", MAP_1960)
    monkeypatch.setattr(rulings, "CLERK_RULED_CASES", NOTED)
    monkeypatch.setattr(rulings, "CLERK_CREDITED_LINES", ())
    monkeypatch.setattr(rulings, "CLERK_MIT_DECIDED_DROPS", ())


def _run(
    counted: Mapping[str, Collection[str]],
    cast: Mapping[str, Collection[str]] | None = None,
    *,
    path: Path = SYNTHETIC / "1960",
    year: int = 1960,
) -> rulings.RulingsRun:
    return rulings.run_rulings(
        path,
        year=year,
        pins=PINS,
        counted=counted,
        cast=counted if cast is None else cast,
        skip=(),
    )


def test_a_clean_edition_passes() -> None:
    assert _run(ONE_EACH) == rulings.RulingsRun(
        year=1960, states=4, cast_agrees=True, splits=(), problems=()
    )


def test_a_state_with_no_recipient_fails() -> None:
    counted = {s: n for s, n in ONE_EACH.items() if s != "Alaska"}
    assert _run(counted).problems == (
        "no electoral-vote recipients given for ['Alaska']",
    )


def test_an_unruled_noted_cell_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rulings, "CLERK_RULED_CASES", NOTED[1:])
    assert _run(ONE_EACH).problems == (
        "1960 'Alabama': the 'Others' cell needs a ruled case (D141 (10))",
    )


def test_the_check_runs_on_the_counted_measure() -> None:
    """Byrd is a recipient on the cast measure only: the counted run is clean, and the
    one problem is the disagreement. On the cast measure Byrd would be unruled."""
    cast = {**ONE_EACH, "Alabama": frozenset({DOE, BYRD})}
    run = _run(ONE_EACH, cast)
    assert run.cast_agrees is False
    assert run.splits == ()
    assert run.problems == (
        "1960 Alabama: the electoral-vote recipients differ between the counted "
        "measure ['John Doe'] and the cast measure ['Harry Byrd', 'John Doe']; this "
        "needs an owner ruling, documented as the electoral-vote count-status "
        "differences are",
    )


def test_a_counted_recipient_absent_from_cast_is_checked_and_reported() -> None:
    counted = {**ONE_EACH, "Alabama": frozenset({DOE, BYRD})}
    run = _run(counted, ONE_EACH)
    assert run.splits == ("Alabama",)
    assert run.problems[:2] == (
        "1960 'Alabama': the 'Democratic' cell needs a ruled case (D141 (10))",
        BYRD_UNRULED,
    )
    assert len(run.problems) == 3
    assert "differ between the counted measure" in run.problems[2]


def test_recipients_of_the_same_number_but_different_names_are_a_difference() -> None:
    """The comparison is of names, not of how many recipients each measure has."""
    cast = {**ONE_EACH, "Alabama": frozenset({ROE})}
    run = _run(ONE_EACH, cast)
    assert run.cast_agrees is False
    assert run.problems == (
        "1960 Alabama: the electoral-vote recipients differ between the counted "
        "measure ['John Doe'] and the cast measure ['Richard Roe']; this needs an owner "
        "ruling, documented as the electoral-vote count-status differences are",
    )


def test_a_state_with_cast_recipients_only_is_a_difference() -> None:
    """The comparison reads both measures' states, not only the counted ones."""
    cast = {**ONE_EACH, "Extra": frozenset({BYRD})}
    run = _run(ONE_EACH, cast)
    assert run.states == 4
    assert run.cast_agrees is False
    assert run.problems == (
        "1960 Extra: the electoral-vote recipients differ between the counted measure "
        "[] and the cast measure ['Harry Byrd']; this needs an owner ruling, "
        "documented as the electoral-vote count-status differences are",
    )


def test_a_state_with_counted_recipients_only_is_checked_and_a_difference() -> None:
    counted = {**ONE_EACH, "Extra": frozenset({BYRD})}
    run = _run(counted, ONE_EACH)
    assert run.states == 5
    assert run.cast_agrees is False
    assert run.problems == (
        "electoral-vote recipients given for ['Extra'], which have no row in the 1960 "
        "edition and are not in the prints-no-figure set",
        "1960 'Extra': 'Harry Byrd', who has electoral votes and no figure, needs a "
        "ruled case (D141 (10))",
        "1960 Extra: the electoral-vote recipients differ between the counted measure "
        "['Harry Byrd'] and the cast measure []; this needs an owner ruling, "
        "documented as the electoral-vote count-status differences are",
    )


def test_no_recipients_at_all_says_the_warehouse_has_no_rows() -> None:
    assert _run({}).problems == ("the warehouse has no EC state rows for 1960",)


def test_a_structural_problem_stops_before_the_rulings(tmp_path: Path) -> None:
    edition = tmp_path / "1960"
    shutil.copytree(SYNTHETIC / "1960", edition)
    table = edition / "table.tsv"
    table.write_text(table.read_text().replace("\t500\t", "\t501\t"))
    run = _run({}, path=edition)
    assert run.problems
    assert all("warehouse" not in p for p in run.problems)


def test_an_edition_of_another_year_is_refused() -> None:
    run = _run(ONE_EACH, year=1964)
    assert run.problems == (f"{SYNTHETIC / '1960'} holds the 1960 edition, not 1964's",)


def test_the_committed_literals_reach_the_full_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The four committed literals are passed by identity (the one-off this replaces
    broke when ``credited`` and ``drops`` were added)."""
    monkeypatch.undo()
    seen: dict[str, Any] = {}

    def spy(t: object, **kwargs: Any) -> list[str]:
        seen.update(kwargs)
        return []

    monkeypatch.setattr(rulings, "ruling_problems", spy)
    skip = ((1964, "District of Columbia"),)
    t: Any = object()
    rulings.clerk_ruling_problems(t, ev_recipients=ONE_EACH, skip=skip)
    assert seen["heading_map"] is transcription_headings.CLERK_HEADING_MAP
    assert seen["cases"] is transcription_rulings.CLERK_RULED_CASES
    assert seen["credited"] is transcription_rulings.CLERK_CREDITED_LINES
    assert seen["drops"] is transcription_rulings.CLERK_MIT_DECIDED_DROPS
    assert seen["ev_recipients"] is ONE_EACH
    assert seen["skip"] is skip


def test_the_prints_no_figure_set_is_empty_until_d140_4_exists() -> None:
    """Every committed edition (2000–2024) prints a figure for every state. One of
    #770's acceptance criteria makes D140 (4)'s set this constant."""
    assert rulings.PRINTS_NO_FIGURE == ()
