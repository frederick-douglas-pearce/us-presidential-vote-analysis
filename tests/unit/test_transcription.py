"""The Clerk transcription format, its structural validator and its locator (#764).

The fixtures are under ``tests/fixtures/clerk/editions/``: two synthetic editions
(``synthetic/1960``, a ``printed`` party-column edition; ``synthetic/1920``, a
``derived`` candidate-column edition) with invented figures, and the 1932 national
table as the Clerk printed it (``1932/``), the real-edition fixture #786 reuses.
Each structural check has a mutation of a synthetic edition (a row of ``MUTATIONS``,
or a test of its own for the reader's errors) whose problem list is asserted exactly:
the check's own message, and any other message the mutation must also raise. The
non-UTF-8 and unreadable-file tests match the message's start, since its tail is the
codec's or the csv module's own text.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Mapping
from pathlib import Path

import pytest

from tests.clerk_test_rulings import (
    HEADING_MAP_1932,
    RULED_CASES_1932,
    patch_cli_rulings,
)
from usvote import transcription as tr
from usvote.clerk.__main__ import main as clerk_main
from usvote.clerk.sources import CLERK_EDITIONS, EDITIONS_BY_YEAR
from usvote.transcription import (
    Pin,
    Transcription,
    TranscriptionError,
    assert_transcription_valid,
    clerk_data_dir,
    committed_years,
    pins_from_catalog,
    read_transcription,
    validate_transcription,
)
from usvote.transcription_checks import CLERK_CORRECTIONS, load_checked_edition
from usvote.transcription_headings import CLERK_HEADING_MAP, HeadingEntry
from usvote.transcription_rulings import (
    CLERK_CREDITED_LINES,
    CLERK_MIT_DECIDED_DROPS,
    CLERK_RULED_CASES,
    CreditedLine,
    DecidedDrop,
    RuledCase,
    offline_ruling_problems,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures"
EDITIONS = FIXTURES / "clerk" / "editions"
SYNTHETIC = EDITIONS / "synthetic"
REAL_1932 = EDITIONS / "1932"

SYNTHETIC_PINS = {
    1960: Pin("a" * 64, "https://clerk.house.gov/synthetic/1960.pdf", 10),
    1920: Pin("b" * 64, "https://clerk.house.gov/synthetic/1920.pdf", 10),
}
CATALOG_PINS = pins_from_catalog(CLERK_EDITIONS)


def _copy(year: int, tmp_path: Path) -> Path:
    dest = tmp_path / str(year)
    shutil.copytree(SYNTHETIC / str(year), dest)
    return dest


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} must occur once in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


# --------------------------------------------------------------------- clean editions


@pytest.mark.parametrize("year", [1960, 1920])
def test_each_synthetic_edition_is_valid(year: int) -> None:
    assert validate_transcription(SYNTHETIC / str(year), pins=SYNTHETIC_PINS) == []


def test_the_1932_edition_is_valid_against_the_catalog_pin() -> None:
    t = assert_transcription_valid(REAL_1932, pins=CATALOG_PINS)
    assert t.edition.year == 1932
    assert t.edition.sha256 == EDITIONS_BY_YEAR[1932].sha256


# --------------------------------------------------------------------- what is read


def test_a_two_figure_cell_reads_as_two_parts_in_print_order() -> None:
    t = read_transcription(REAL_1932)
    by_state = {r.state: r for r in t.rows}
    assert by_state["Pennsylvania"].cells["scat"] == (725, 34)
    assert by_state["Texas"].cells["scat"] == (104, 34)
    assert by_state["Alabama"].cells["reynolds_sl"] == ()


def test_a_part_note_attaches_to_its_part() -> None:
    t = read_transcription(REAL_1932)
    jobless = [n for n in t.notes if n.marker == "5"]
    assert [(n.state, n.column_id, n.part, n.text) for n in jobless] == [
        ("Pennsylvania", "scat", 1, "Jobless.")
    ]


def test_the_1932_new_york_state_year_note_is_quoted() -> None:
    """AC2's example: 1932 New York, "Void and scattering", against its state-year."""
    t = read_transcription(REAL_1932)
    ny = [n for n in t.notes if n.state == "New York"]
    assert [(n.column_id, n.text, n.page) for n in ny] == [
        ("scat", "Void and scattering.", 43)
    ]


def test_the_1932_metadata_quotes_the_heading_and_states_no_wording() -> None:
    e = read_transcription(REAL_1932).edition
    assert e.measure_heading.startswith(
        "Showing the Highest Vote for Presidential Elector of Each Political Party"
    )
    assert e.measure_heading_page == 1
    assert e.denominator_wording == ""
    assert e.denominator_none
    assert e.denominator_kind == "printed"
    assert e.denominator_rule == ""
    assert e.table_pages == (42, 43)
    assert e.source_url == EDITIONS_BY_YEAR[1932].source_url


def test_the_1932_rows_carry_their_pages() -> None:
    t = read_transcription(REAL_1932)
    pages = {r.state: r.page for r in t.rows}
    assert pages["New York"] == 42
    assert pages["North Carolina"] == 43
    assert t.total_row.page == 43
    assert t.total_row.state_printed == "Grand total"


def test_the_derived_edition_has_no_total_column() -> None:
    t = read_transcription(SYNTHETIC / "1920")
    assert not t.has_total_column
    assert "total" not in t.figure_columns


# ------------------------------------------------- the column-to-candidate mapping


def _witness(name: str, year: int) -> object:
    data = json.loads((FIXTURES / name).read_text())
    return data["years"][str(year)]


def _assert_spine_spellings(t: Transcription, *, exact: bool) -> None:
    """D145 (3), (4): every ``state`` is the state dimension's full name and every
    mapped ``candidate`` is spelled as the Archives spell the spine candidate. Checked
    against the committed witnesses (test input only, D006). ``exact`` also requires
    every roster state and every getter to appear; a committed edition is checked for
    containment only, since a getter with no figure there (D141 (10)) and roster
    completeness (#770) are other stories' checks."""
    year = t.edition.year
    roster = _witness("ec_state_roster_by_year.json", year)
    getters = set(_witness("ec_getters_by_year.json", year))  # type: ignore[call-overload]
    states = [r.state for r in t.rows]
    mapped = {c.candidate for c in t.columns if c.candidate}
    assert isinstance(roster, dict)
    if exact:
        assert states == roster["states"]
        assert mapped == getters
    else:
        assert set(states) <= set(roster["states"]), set(states) - set(roster["states"])
        assert mapped <= getters, mapped - getters


def test_the_1932_states_and_candidates_are_spelled_as_the_spine_spells_them() -> None:
    _assert_spine_spellings(read_transcription(REAL_1932), exact=True)


#: D148 (1)'s pairing, hand-written from each edition's electoral-vote headings and the
#: nominees' nominating parties: (year, popular column) → (candidate, electoral column).
#: Never derived from ``columns.tsv``, which it checks.
PAIRED_NOMINEES: dict[tuple[int, str], tuple[str, str]] = {
    # 1976 prints candidate columns: the column names its candidate, with no
    # electoral-column pairing (D141 (1), D150).
    (1976, "carter"): ("Jimmy Carter", ""),
    (1976, "ford"): ("Gerald R. Ford", ""),
    (1980, "dem"): ("Jimmy Carter", "ev_carter"),
    (1980, "rep"): ("Ronald Reagan", "ev_reagan"),
    (1984, "dem"): ("Walter F. Mondale", "ev_mondale"),
    (1984, "rep"): ("Ronald Reagan", "ev_reagan"),
    (1988, "dem"): ("Michael S. Dukakis", "ev_dukakis"),
    (1988, "rep"): ("George Bush", "ev_bush"),
    (1992, "dem"): ("William J. Clinton", "ev_clinton"),
    (1992, "rep"): ("George Bush", "ev_bush"),
    (1996, "dem"): ("William J. Clinton", "ev_clinton"),
    (1996, "rep"): ("Robert Dole", "ev_dole"),
    (2000, "dem"): ("Albert Gore Jr.", "ev_gore"),
    (2000, "rep"): ("George W. Bush", "ev_bush"),
    (2004, "dem"): ("John F. Kerry", "ev_kerry"),
    (2004, "rep"): ("George W. Bush", "ev_bush"),
    (2008, "dem"): ("Barack Obama", "ev_obama"),
    (2008, "rep"): ("John McCain", "ev_mccain"),
    (2012, "dem"): ("Barack Obama", "ev_obama"),
    (2012, "rep"): ("Mitt Romney", "ev_romney"),
    (2016, "dem"): ("Hillary Clinton", "ev_clinton"),
    (2016, "rep"): ("Donald J. Trump", "ev_trump"),
    (2020, "dem"): ("Joseph R. Biden Jr.", "ev_biden"),
    (2020, "rep"): ("Donald J. Trump", "ev_trump"),
    (2024, "dem"): ("Kamala D. Harris", "ev_harris"),
    (2024, "rep"): ("Donald J. Trump", "ev_trump"),
}


def test_every_committed_party_column_names_the_nominee_d148_pairs_it_with() -> None:
    """Both ways: each committed edition's candidate-naming columns are exactly the
    pinned ones (a party-column edition's Democratic and Republican columns, each with
    the electoral column D148 (1) pairs it with; 1976's Carter and Ford candidate
    columns, D139 (4), with none), so a swapped or added pairing fails."""
    committed = {
        (year, c.column_id): (c.candidate, c.ev_column_id)
        for year in tr.TRANSCRIBED_YEARS
        for c in read_transcription(tr.edition_dir(year)).columns
        if c.candidate
    }
    assert committed == PAIRED_NOMINEES


@pytest.mark.parametrize("year", sorted(tr.TRANSCRIBED_YEARS))
def test_every_committed_edition_spells_states_and_candidates_as_the_spine(
    year: int,
) -> None:
    _assert_spine_spellings(read_transcription(tr.edition_dir(year)), exact=False)


def test_electoral_cells_are_kept_apart_from_the_popular_cells() -> None:
    """D145 (5) as clarified: ``Row.cells`` never holds an electoral-vote cell, so a
    popular-vote reader cannot pick one up; ``Row.electoral_cells`` keeps the print."""
    t = read_transcription(REAL_1932)
    alabama = t.rows[0]
    assert "ev" not in alabama.cells
    assert alabama.electoral_cells == {"ev": (11,)}
    assert "ev" not in t.figure_columns
    assert t.total_row.electoral_cells == {"ev": (531,)}


def test_a_party_column_maps_through_its_electoral_vote_heading() -> None:
    t = read_transcription(SYNTHETIC / "1960")
    cols = {c.column_id: c for c in t.columns}
    assert cols["dem"].candidate == "John Doe"
    assert cols["dem"].ev_column_id == "ev_doe"
    assert cols["ev_doe"].vote_kind == "electoral"
    assert cols["ev_doe"].heading == "John Doe (Democrat)"
    assert cols["others"].candidate == ""


# ------------------------------------------------------- each check, by mutation

E, C, T, N, R = (
    tr.EDITION_FILE,
    tr.COLUMNS_FILE,
    tr.TABLE_FILE,
    tr.NOTES_FILE,
    tr.READINGS_FILE,
)

#: (year, the edits as (file, old, new), the exact problem list it must produce).
#: A mutation that must also raise another check's message lists it, so a check that
#: fires for the wrong reason, or a second check that starts firing, turns the row red.
MUTATIONS = [
    pytest.param(
        1960,
        [
            (
                E,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
            )
        ],
        [
            "sha256 cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc differs from the pin aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        ],
        id="sha256",
    ),
    pytest.param(
        1960,
        [
            (
                E,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
            )
        ],
        [
            "sha256 AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA differs from the pin aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "sha256 is not 64 lower-case hex digits",
        ],
        id="sha256-format",
    ),
    pytest.param(
        1960,
        [
            (
                E,
                "source_url\thttps://clerk.house.gov/synthetic/1960.pdf",
                "source_url\thttps://clerk.house.gov/x.pdf",
            )
        ],
        [
            "source_url https://clerk.house.gov/x.pdf differs from the pin https://clerk.house.gov/synthetic/1960.pdf",
            "citation does not carry the edition's source_url (D138 (c))",
        ],
        id="source-url",
    ),
    pytest.param(
        1960,
        [
            (
                E,
                "clerk.house.gov, https://clerk.house.gov/synthetic/1960.pdf\n",
                "clerk.house.gov\n",
            )
        ],
        ["citation does not carry the edition's source_url (D138 (c))"],
        id="citation-no-url",
    ),
    pytest.param(
        1960,
        [(E, "Office of the Clerk", "Clerk")],
        [
            "citation does not credit ['Office of the Clerk, U.S. House of Representatives'] (D138 (c))"
        ],
        id="citation-no-office",
    ),
    pytest.param(
        1920,
        [(E, "; clerk.house.gov, https://clerk.house.gov/synthetic/1920.pdf", "")],
        [
            "citation does not credit ['clerk.house.gov'] (D138 (c))",
            "citation does not carry the edition's source_url (D138 (c))",
        ],
        id="citation-no-host",
    ),
    pytest.param(
        1960,
        [(E, "\t5-6\n", "\t5-11\n")],
        ["table_pages 5-11 fall outside the edition's 10 pages"],
        id="pages-past-pin",
    ),
    pytest.param(
        1960,
        [(E, "\t5-6\n", "\t0-6\n")],
        ["table_pages 0-6 fall outside the edition's 10 pages"],
        id="pages-from-zero",
    ),
    pytest.param(
        1960,
        [(E, "\t5-6\n", "\t5 to 6\n")],
        ["edition.tsv: table_pages '5 to 6' is not a page or a first-last range"],
        id="table-pages-format",
    ),
    pytest.param(
        1960,
        [(E, "table_title_page\t5", "table_title_page\t50")],
        ["table_title_page 50 is past the edition's 10 pages"],
        id="title-page-past-pin",
    ),
    pytest.param(
        1960,
        [(E, "measure_heading_page\t1", "measure_heading_page\t50")],
        ["measure_heading_page 50 is past the edition's 10 pages"],
        id="measure-page-past-pin",
    ),
    pytest.param(
        1960,
        [(E, "denominator_page\t6", "denominator_page\t50")],
        ["denominator_page 50 is past the edition's 10 pages"],
        id="denominator-page-past-pin",
    ),
    pytest.param(
        1960,
        [(E, "table_title\tSynthetic national table", "table_title\t")],
        ["table_title is empty"],
        id="empty-title",
    ),
    pytest.param(
        1960,
        [
            (
                E,
                "measure_heading\tShowing the highest vote for presidential electors",
                "measure_heading\t",
            )
        ],
        ["measure_heading is empty"],
        id="empty-measure",
    ),
    pytest.param(
        1960,
        [(E, "\tparty\n", "\tstate\n")],
        [
            "column_type 'state' is not one of ('candidate', 'party')",
            "column 'dem': ev_column_id in a candidate-column edition",
            "column 'rep': ev_column_id in a candidate-column edition",
        ],
        id="column-type",
    ),
    pytest.param(
        1960,
        [(E, "printed\n", "printing\n")],
        ["denominator_kind 'printing' is not one of ('printed', 'derived')"],
        id="kind-vocabulary",
    ),
    pytest.param(
        1960,
        [(E, "denominator_rule\t\n", "denominator_rule\tA total is a sum.\n")],
        ["a printed edition carries no denominator_rule"],
        id="printed-with-rule",
    ),
    pytest.param(
        1920,
        [
            (
                E,
                "denominator_rule\tA state's total is the sum of every popular-vote cell its national-table row prints.\n",
                "denominator_rule\t\n",
            )
        ],
        ["a derived edition needs its rule in one sentence"],
        id="derived-without-rule",
    ),
    pytest.param(
        1920,
        [
            (
                E,
                "every popular-vote cell its national-table row prints.",
                "every cell. It adds them.",
            )
        ],
        ["a derived edition needs its rule in one sentence"],
        id="derived-rule-two-sentences",
    ),
    pytest.param(
        1920,
        [
            (E, "\tderived\n", "\tprinted\n"),
            (
                E,
                "denominator_rule\tA state's total is the sum of every popular-vote cell its national-table row prints.\n",
                "denominator_rule\t\n",
            ),
        ],
        ["a printed edition has no total column"],
        id="printed-no-total",
    ),
    pytest.param(
        1960,
        [
            (E, "\tprinted\n", "\tderived\n"),
            (E, "denominator_rule\t\n", "denominator_rule\tA total is a sum.\n"),
        ],
        ["a derived edition has a printed total column"],
        id="derived-with-total",
    ),
    pytest.param(
        1960,
        [(E, "denominator_none\t\n", "denominator_none\tNone printed.\n")],
        ["denominator_none is set although wording is quoted"],
        id="wording-and-none",
    ),
    pytest.param(
        1920,
        [
            (
                E,
                "denominator_none\tThe edition prints no state total and no wording on what a total counts.",
                "denominator_none\t",
            )
        ],
        [
            "denominator_wording is empty and denominator_none does not state that the edition prints none"
        ],
        id="no-wording-no-statement",
    ),
    pytest.param(
        1960,
        [(E, "denominator_page\t6", "denominator_page\t")],
        ["denominator_wording has no denominator_page"],
        id="wording-without-page",
    ),
    pytest.param(
        1920,
        [(E, "denominator_note\t\n", "denominator_note\tnote 1\n")],
        ["denominator_page or denominator_note set with no wording"],
        id="note-without-wording",
    ),
    pytest.param(
        1960,
        [(E, "denominator_wording\tBlank", "denominator_wording\t Blank")],
        ["denominator_wording has leading or trailing whitespace"],
        id="whitespace-padded",
    ),
    pytest.param(
        1920,
        [(E, "denominator_wording\t\n", "denominator_wording\t \n")],
        ["denominator_wording has leading or trailing whitespace"],
        id="whitespace-only-wording",
    ),
    pytest.param(
        1960,
        [(E, "column_type\tparty\n", "column_type\tparty\ncolumn_type\tparty\n")],
        ["edition.tsv: key 'column_type' appears twice"],
        id="edition-key-twice",
    ),
    pytest.param(
        1960,
        [(C, "\tpopular\tDemocratic", "\tvotes\tDemocratic")],
        [
            "column 'dem': vote_kind 'votes' not in ('popular', 'electoral')",
            "column 'dem': candidate or party on a non-popular column",
            "column 'dem': ev_column_id on a non-popular column",
        ],
        id="vote-kind",
    ),
    pytest.param(
        1960,
        [
            (
                C,
                "ev_doe\tJohn Doe (Democrat)\t5\telectoral\t\t\t",
                "ev_doe\tJohn Doe (Democrat)\t5\telectoral\tDemocratic\t\t",
            )
        ],
        ["column 'ev_doe': candidate or party on a non-popular column"],
        id="party-on-electoral",
    ),
    pytest.param(
        1960,
        [
            (
                C,
                "ev_doe\tJohn Doe (Democrat)\t5\telectoral\t\t\t",
                "ev_doe\tJohn Doe (Democrat)\t5\telectoral\t\tJohn Doe\t",
            )
        ],
        ["column 'ev_doe': candidate or party on a non-popular column"],
        id="candidate-on-electoral",
    ),
    pytest.param(
        1960,
        [(C, "\tev_doe\n", "\tdem\n")],
        ["column 'dem': ev_column_id names no electoral column"],
        id="ev-not-electoral",
    ),
    pytest.param(
        1920,
        [(C, "John Smith\t\n", "John Smith\tev\n")],
        ["column 'smith_r': ev_column_id in a candidate-column edition"],
        id="ev-in-candidate-edition",
    ),
    pytest.param(
        1960,
        [
            (
                C,
                "ev_roe\tRichard Roe (Republican)\t5\telectoral\t\t\t",
                "ev_roe\tRichard Roe (Republican)\t5\telectoral\t\t\tev_doe",
            )
        ],
        [
            "column 'ev_roe': ev_column_id on a non-popular column",
            "column 'ev_roe': ev_column_id set but no candidate",
        ],
        id="ev-on-electoral",
    ),
    pytest.param(
        1960,
        [(C, "\tDemocratic\tJohn Doe\tev_doe", "\tDemocratic\t\tev_doe")],
        ["column 'dem': ev_column_id set but no candidate"],
        id="ev-without-candidate",
    ),
    pytest.param(
        1960,
        [(C, "\tJohn Doe\tev_doe", "\tJohn Doe\t")],
        [
            "column 'dem': a party column maps to its candidate only through ev_column_id (D141 (1))"
        ],
        id="party-candidate-without-ev",
    ),
    pytest.param(
        1960,
        [(C, "Others\t5", "Republican\t5")],
        ["popular-vote headings printed twice: ['Republican']"],
        id="duplicate-heading",
    ),
    pytest.param(
        1960,
        [(C, "Others\t5", "Others  (x)\t5")],
        ["column 'others': heading empty or not on one spaced line"],
        id="heading-spacing",
    ),
    pytest.param(
        1960,
        [(C, "others\tOthers\t5", "others\tOthers\t7")],
        ["column 'others': page 7 outside table_pages"],
        id="column-page",
    ),
    pytest.param(
        1960,
        [
            (C, "ev_roe\tRichard", "Ev_roe\tRichard"),
            (C, "\tev_roe\n", "\tEv_roe\n"),
            (T, "\tev_roe\t", "\tEv_roe\t"),
        ],
        ["column 'Ev_roe': not a valid, unreserved column id"],
        id="invalid-column-id",
    ),
    pytest.param(
        1960,
        [
            (C, "ev_roe\tRichard", "state_printed\tRichard"),
            (C, "\tev_roe\n", "\tstate_printed\n"),
            (T, "\tev_roe\t", "\tstate_printed\t"),
        ],
        ["column 'state_printed': not a valid, unreserved column id"],
        id="reserved-column-id",
    ),
    pytest.param(
        1920,
        [
            (C, "brown_s\tBrown (Soc.)", "jones_d\tBrown (Soc.)"),
            (T, "\tbrown_s\n", "\tjones_d\n"),
        ],
        [
            "column 'jones_d' appears twice",
            "reading 'Alabama' 'brown_s' part 1: no such popular-vote figure in a state row",
            "reading 'Arizona' 'jones_d' part 1: no such popular-vote figure in a state row",
        ],
        id="duplicate-column-id",
    ),
    pytest.param(
        1960,
        [(T, "\tothers\ttotal", "\tother\ttotal")],
        [
            "table.tsv header is ['state', 'state_printed', 'page', 'ev_doe', 'ev_roe', 'dem', 'rep', 'other', 'total']; expected state, state_printed, page, then columns.tsv's column ids in its order ['ev_doe', 'ev_roe', 'dem', 'rep', 'others'], then total where the edition prints row totals"
        ],
        id="grid-column-not-in-columns",
    ),
    pytest.param(
        1960,
        [(T, "Alaska\t\t5", "Alabama\t\t5")],
        [
            "states listed twice: ['Alabama']",
            "note '1' on 'Alabama' 'others': the cell is empty",
            "note '2' on 'Alaska' '': no such state",
            "reading 'Alaska' 'dem' part 1: no such popular-vote figure in a state row",
            "reading 'Alaska' 'rep' part 1: no such popular-vote figure in a state row",
            "reading 'Alaska' 'total' part 1: no such popular-vote figure in a state row",
        ],
        id="duplicate-state",
    ),
    pytest.param(
        1960,
        [(T, "Arizona\t\t6", "Arizona\t\t7")],
        ["row 'Arizona': page 7 outside table_pages"],
        id="row-page",
    ),
    pytest.param(
        1960,
        [(T, "\t12;3\t", "\t12;x\t")],
        ["table.tsv line 4 others: 'x' is not a whole number"],
        id="bad-part",
    ),
    pytest.param(
        1960,
        [(T, "Alabama\t\t5\t10", "Alabama\t\t5\t4;6")],
        ["row 'Alabama' ev_doe: more than one figure"],
        id="two-part-electoral",
    ),
    pytest.param(
        1960,
        [
            (
                T,
                "District of Columbia\tDist. of Col.",
                "District of Columbia\tDistrict of Columbia",
            )
        ],
        ["row 'District of Columbia': state_printed repeats state"],
        id="state-printed-repeat",
    ),
    pytest.param(
        1960,
        [(T, "TOTAL\tGrand total", "Total\tGrand total")],
        ["table.tsv must end with exactly one TOTAL row (found 0)"],
        id="no-total-row",
    ),
    pytest.param(
        1920,
        [
            (
                T,
                "Arizona\t\t9\t3\t370\t295\t\nTOTAL\tTotal\t9\t15\t1070\t1895\t20\n",
                "TOTAL\tTotal\t9\t15\t1070\t1895\t20\nArizona\t\t9\t3\t370\t295\t\n",
            )
        ],
        ["table.tsv must end with exactly one TOTAL row (found 1)"],
        id="total-row-not-last",
    ),
    pytest.param(
        1920,
        [
            (
                T,
                "TOTAL\tTotal\t9\t15\t1070\t1895\t20\n",
                "TOTAL\tTotal\t9\t15\t1070\t1895\t20\nTOTAL\tTotal\t9\t15\t1070\t1895\t20\n",
            )
        ],
        ["table.tsv must end with exactly one TOTAL row (found 2)"],
        id="two-total-rows",
    ),
    pytest.param(
        1920,
        [(T, "Arizona\t\t9\t3\t370\t295\t\n", "Arizona\t\t9\t3\t370\t295\n")],
        ["table.tsv line 3: 6 fields, the header has 7"],
        id="short-row",
    ),
    pytest.param(
        1920,
        [
            (T, "Arizona\t\t9", "\t\t9"),
            (R, "Arizona\tsmith_r", "\tsmith_r"),
            (R, "Arizona\tjones_d", "\tjones_d"),
        ],
        ["a row has no state"],
        id="row-without-state",
    ),
    pytest.param(
        1960,
        [(N, "Alabama\tcell\tothers", "Alaska\tcell\tothers")],
        ["note '1' on 'Alaska' 'others': the cell is empty"],
        id="note-on-empty-cell",
    ),
    pytest.param(
        1960,
        [(N, "Alabama\tcell\tothers\t", "Alabama\tcell\tothers\t1")],
        [
            "note '1' on 'Alabama' 'others': a part names a figure of a cell printing "
            "more than one"
        ],
        id="note-part-on-a-one-figure-cell",
    ),
    pytest.param(
        1960,
        [(N, "Arizona\tcell\tothers\t1", "Arizona\tcell\tothers\t3")],
        ["note '4' on 'Arizona' 'others': the cell has no part 3"],
        id="note-part-missing",
    ),
    pytest.param(
        1960,
        [(N, "Alabama\tcell\tothers", "Alabama\tcell\tgreens")],
        ["note '1' on 'Alabama' 'greens': no such cell"],
        id="note-no-cell",
    ),
    pytest.param(
        1960,
        [(N, "Alaska\tstate_name\t", "Alaska\tstate_name\tdem")],
        ["note '2' on 'Alaska' 'dem': a state-name note names a column or part"],
        id="state-note-with-column",
    ),
    pytest.param(
        1960,
        [(N, "Alaska\tstate_name\t\t\t", "Alaska\tstate_name\t\t1\t")],
        ["note '2' on 'Alaska' '': a state-name note names a column or part"],
        id="state-note-with-part",
    ),
    pytest.param(
        1960,
        [(N, "Alaska\tstate_name", "Utah\tstate_name")],
        ["note '2' on 'Utah' '': no such state"],
        id="state-note-unknown-state",
    ),
    pytest.param(
        1960,
        [(N, "Alaska\tstate_name", "Alaska\tfootnote")],
        [
            "note '2' on 'Alaska' '': locus 'footnote' not in "
            "('cell', 'state_name', 'heading')"
        ],
        id="note-locus",
    ),
    # A note on a popular-vote column's heading (D148).
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\t\theading\tothers\t")],
        [],
        id="heading-note",
    ),
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\tAlaska\theading\tothers\t")],
        ["note '2' on 'Alaska' 'others': a heading note names a state or part"],
        id="heading-note-with-state",
    ),
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\t\theading\tothers\t1")],
        ["note '2' on '' 'others': a heading note names a state or part"],
        id="heading-note-with-part",
    ),
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\t\theading\tev_doe\t")],
        ["note '2' on '' 'ev_doe': no such popular-vote column"],
        id="heading-note-on-an-electoral-column",
    ),
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\t\theading\tnope\t")],
        ["note '2' on '' 'nope': no such popular-vote column"],
        id="heading-note-on-no-such-column",
    ),
    pytest.param(
        1960,
        [(N, "2\tAlaska\tstate_name\t\t", "2\t\theading\tdem\t")],
        [
            "note '2' on '' 'dem': a heading note on a column that names a candidate "
            "needs an owner ruling"
        ],
        id="heading-note-on-a-candidate-s-column",
    ),
    pytest.param(
        1960,
        [(N, "4\tArizona", "1\tArizona")],
        ["note marker '1' has two texts on page 6"],
        id="marker-two-texts",
    ),
    pytest.param(
        1960,
        [(N, "Independent line.", "")],
        ["note '1' on 'Alabama' 'others': marker or text empty"],
        id="note-empty-text",
    ),
    pytest.param(
        1960,
        [(N, "1\tAlabama\tcell", "\tAlabama\tcell")],
        ["note '' on 'Alabama' 'others': marker or text empty"],
        id="note-empty-marker",
    ),
    pytest.param(
        1960,
        [(N, "Independent line.\t6", "Independent line.\t7")],
        ["note '1' on 'Alabama' 'others': page 7 outside table_pages"],
        id="note-page",
    ),
    pytest.param(
        1960,
        [(R, "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n", "")],
        ["1 figures have no reading status: Alaska rep part 1"],
        id="figure-without-reading",
    ),
    pytest.param(
        1960,
        [(R, "Alaska\trep\t1\t", "Alaska\tothers\t1\t")],
        [
            "reading 'Alaska' 'others' part 1: no such popular-vote figure in a state row",
            "1 figures have no reading status: Alaska rep part 1",
        ],
        id="reading-without-figure",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\nTOTAL\tdem\t1\tsingle\t\t\t\t\tPrinted total.\n",
            )
        ],
        ["reading 'TOTAL' 'dem' part 1: no such popular-vote figure in a state row"],
        id="reading-on-total-row",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\nAlabama\tev_doe\t1\tsingle\t\t\t\t\tElectoral.\n",
            )
        ],
        [
            "reading 'Alabama' 'ev_doe' part 1: no such popular-vote figure in a state row"
        ],
        id="reading-on-electoral-cell",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
                "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\nAlaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
            )
        ],
        ["reading 'Alaska' 'rep' part 1 appears twice"],
        id="reading-twice",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2",
                "Alabama\tdem\t1\tsecond_reading\t\t2",
            )
        ],
        ["reading 'Alabama' 'dem' part 1: a second reading names no printing and page"],
        id="second-reading-no-printing",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2",
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t",
            )
        ],
        ["reading 'Alabama' 'dem' part 1: a second reading names no printing and page"],
        id="second-reading-no-page",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2",
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t20",
            )
        ],
        [
            "reading 'Alabama' 'dem' part 1: printing_page 20 is past the edition's 10 pages"
        ],
        id="printing-page-past-pin",
    ),
    pytest.param(
        1960,
        [(R, "Not found in the state section.", "")],
        ["reading 'Arizona' 'others' part 2: a reading of status single must be named"],
        id="single-unnamed",
    ),
    pytest.param(
        1960,
        [(R, "Re-read on the page; no second printing of the line.", "")],
        [
            "reading 'Arizona' 'others' part 1: a reading of status eye_check must be named"
        ],
        id="eye-check-unnamed",
    ),
    pytest.param(
        1960,
        [(R, "others\t2\tsingle", "others\t2\tguess")],
        [
            "reading 'Arizona' 'others' part 2: status 'guess' not in ('second_reading', 'eye_check', 'single')"
        ],
        id="status-vocabulary",
    ),
    pytest.param(
        1960,
        [(R, "digit_unclear", "blurred")],
        [
            "reading 'Alabama' 'total' part 1: qualifier 'blurred' not in ('digit_unclear',)"
        ],
        id="qualifier-vocabulary",
    ),
    pytest.param(
        1960,
        [(R, "digit_unclear\tLast digit not fully legible.", "digit_unclear\t")],
        ["reading 'Alabama' 'total' part 1: a qualified reading must name the digit"],
        id="qualifier-unnamed",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Arizona\tothers\t2\tsingle\t\t\t\t",
                "Arizona\tothers\t2\tsingle\trecapitulation\t\t\t",
            )
        ],
        [
            "reading 'Arizona' 'others' part 2: printing, page or lines on a non-second reading"
        ],
        id="printing-on-single",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Arizona\tothers\t2\tsingle\t\t\t\t",
                "Arizona\tothers\t2\tsingle\t\t3\t\t",
            )
        ],
        [
            "reading 'Arizona' 'others' part 2: printing, page or lines on a non-second reading"
        ],
        id="page-on-single",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Arizona\tothers\t2\tsingle\t\t\t\t",
                "Arizona\tothers\t2\tsingle\t\t\tA + B\t",
            )
        ],
        [
            "reading 'Arizona' 'others' part 2: printing, page or lines on a non-second reading"
        ],
        id="lines-on-single",
    ),
    pytest.param(
        1920,
        [(E, "denominator_page\t\n", "denominator_page\t9\n")],
        ["denominator_page or denominator_note set with no wording"],
        id="page-without-wording",
    ),
    pytest.param(
        1960,
        [(C, "others\tOthers\t5", "others\t\t5")],
        ["column 'others': heading empty or not on one spaced line"],
        id="empty-heading",
    ),
    pytest.param(
        1960,
        [(C, "\tev_doe\n", "\tev_zzz\n")],
        ["column 'dem': ev_column_id names no electoral column"],
        id="ev-names-no-column",
    ),
    pytest.param(
        1960,
        [(E, "excluded from all totals.\n", "excluded from all totals. \n")],
        ["denominator_wording has leading or trailing whitespace"],
        id="whitespace-trailing",
    ),
    pytest.param(
        1960,
        [
            (
                R,
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2",
                "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t0",
            )
        ],
        [
            "reading 'Alabama' 'dem' part 1: printing_page 0 is past the edition's 10 pages"
        ],
        id="printing-page-zero",
    ),
]


@pytest.mark.parametrize(("year", "edits", "expected"), MUTATIONS)
def test_each_structural_check_catches_its_mutation(
    tmp_path: Path,
    year: int,
    edits: list[tuple[str, str, str]],
    expected: list[str],
) -> None:
    path = _copy(year, tmp_path)
    for name, old, new in edits:
        _edit(path / name, old, new)
    assert validate_transcription(path, pins=SYNTHETIC_PINS) == expected


def test_a_marker_repeated_on_two_pages_is_accepted(tmp_path: Path) -> None:
    """D145 (6) as clarified: a marker has one text on each page that prints it. Marker
    ``1`` reads "Independent line." on p. 6 and, here, something else on p. 5, as in an
    edition whose markers restart on each page; keyed by marker alone, the two texts
    would conflict."""
    path = _copy(1960, tmp_path)
    with (path / N).open("a", encoding="utf-8") as f:
        f.write("1\tArizona\tcell\tothers\t2\tScattering.\t5\n")
    assert validate_transcription(path, pins=SYNTHETIC_PINS) == []


def test_a_file_that_is_not_utf8_is_reported_not_raised(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    text = (
        (path / N)
        .read_text(encoding="utf-8")
        .replace("Jobless line.", "Jobless \u2019line.")
    )
    (path / N).write_bytes(text.encode("cp1252"))
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert len(problems) == 1 and problems[0].startswith("notes.tsv is not UTF-8"), (
        problems
    )


@pytest.mark.parametrize("name", tr.TRANSCRIPTION_FILES)
def test_a_missing_file_is_refused(tmp_path: Path, name: str) -> None:
    path = _copy(1960, tmp_path)
    (path / name).unlink()
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert problems == [f"{name} is missing from {path}"]


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        (E, "key\tvalue", "name\tvalue"),
        (C, "column_id\theading", "id\theading"),
        (N, "marker\tstate", "mark\tstate"),
        (R, "state\tcolumn_id\tpart", "state\tcolumn\tpart"),
    ],
)
def test_a_wrong_header_is_refused(
    tmp_path: Path, name: str, old: str, new: str
) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / name, old, new)
    expected = {E: ("key", "value"), C: tr.COLUMNS_HEADER, N: tr.NOTES_HEADER}.get(
        name, tr.READINGS_HEADER
    )
    header = (path / name).read_text(encoding="utf-8").splitlines()[0].split("\t")
    assert validate_transcription(path, pins=SYNTHETIC_PINS) == [
        f"{name} header is {header}, expected {list(expected)}"
    ]


def test_an_edition_key_missing_or_unknown_is_refused(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / E, "table_title\t", "table_titel\t")
    assert validate_transcription(path, pins=SYNTHETIC_PINS) == [
        "edition.tsv: missing keys ['table_title'], unknown keys ['table_titel']"
    ]


def test_an_unpinned_year_is_refused() -> None:
    problems = validate_transcription(SYNTHETIC / "1960", pins={})
    assert problems == ["year 1960 has no pinned edition"]


def test_a_directory_named_for_another_year_is_refused(tmp_path: Path) -> None:
    dest = tmp_path / "1964"
    shutil.copytree(SYNTHETIC / "1960", dest)
    assert validate_transcription(dest, pins=SYNTHETIC_PINS) == [
        "directory 1964 holds year 1960"
    ]


def test_an_empty_file_is_refused(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    (path / N).write_text("", encoding="utf-8")
    assert validate_transcription(path, pins=SYNTHETIC_PINS) == ["notes.tsv is empty"]


def test_a_file_the_csv_reader_rejects_is_reported_not_raised(tmp_path: Path) -> None:
    """A field longer than the csv module's limit raises ``csv.Error``, which the
    reader reports as a problem rather than letting it escape ``check``."""
    path = _copy(1960, tmp_path)
    _edit(path / N, "Jobless line.", "x" * 200_000)
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert len(problems) == 1, problems
    assert problems[0].startswith("notes.tsv cannot be read: field larger than"), (
        problems
    )


def test_assert_transcription_valid_lists_every_problem(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / E, "a" * 64, "c" * 64)
    _edit(path / R, "Not found in the state section.", "")
    with pytest.raises(TranscriptionError, match="2 problems") as info:
        assert_transcription_valid(path, pins=SYNTHETIC_PINS)
    assert "differs from the pin" in str(info.value)
    assert "must be named" in str(info.value)


# ------------------------------------------------------------- no measure field


def test_no_file_carries_a_measure_or_reliability_field() -> None:
    """AC2: no per-row measure field, and nothing in ``reliability``. Checked on the
    exact column names of the per-row files, so the edition-level
    ``measure_heading`` key (D140 (1)) is not caught."""
    per_row_headers = (*tr.COLUMNS_HEADER, *tr.NOTES_HEADER, *tr.READINGS_HEADER)
    table_header = (REAL_1932 / T).read_text().splitlines()[0].split("\t")
    for name in (*per_row_headers, *table_header):
        assert "measure" not in name and "reliability" not in name, name
    assert not any("reliability" in key for key in tr.EDITION_KEYS)


# ---------------------------------------------------------- layout and locator


def test_clerk_data_dir_is_the_checkouts_data_clerk() -> None:
    assert clerk_data_dir() == REPO / "data" / "clerk"


def test_a_year_resolves_to_its_data_clerk_directory() -> None:
    assert tr.edition_dir(1932) == REPO / "data" / "clerk" / "1932"
    assert tr.edition_dir(1932, EDITIONS) == REAL_1932


def test_the_data_clerk_readme_points_to_license_and_states_none() -> None:
    """D138 (g): a README there may point to LICENSE but states no license of its own.
    Every mention of a license is the file name ``LICENSE``, and no license is named."""
    text = (REPO / "data" / "clerk" / "README.md").read_text()
    mentions = re.findall(r"licen[cs]e\w*", text, flags=re.IGNORECASE)
    assert mentions and set(mentions) == {"LICENSE"}, mentions
    for name in (r"\bMIT\b", r"public domain", r"\bCC[- ]?(BY|0)", r"SPDX"):
        assert not re.search(name, text, flags=re.IGNORECASE), name


def test_data_is_kept_out_of_the_docker_build_context() -> None:
    lines = (REPO / ".dockerignore").read_text().splitlines()
    assert "data/" in lines


def test_the_transcribed_years_match_the_committed_editions() -> None:
    """D145 (10): the hand-set literal and the ``data/clerk/<year>/`` directories agree
    both ways. With the test below, a year directory cannot be committed without its
    year in the literal, and so without its validation."""
    assert committed_years() == tr.TRANSCRIBED_YEARS


def test_data_clerk_holds_only_year_directories_and_its_readme() -> None:
    """Closes the gap :func:`committed_years` leaves: an edition committed under a name
    that is not a year (``1932-draft``) would otherwise escape both checks."""
    unexpected = [
        p.name
        for p in clerk_data_dir().iterdir()
        if p.name != "README.md" and not (p.is_dir() and re.fullmatch(r"\d{4}", p.name))
    ]
    assert not unexpected, unexpected


def _assert_edition_valid(
    year: int,
    data_dir: Path | None = None,
    *,
    heading_map: Mapping[tuple[int, str], HeadingEntry] = CLERK_HEADING_MAP,
    cases: tuple[RuledCase, ...] = CLERK_RULED_CASES,
    credited: tuple[CreditedLine, ...] = CLERK_CREDITED_LINES,
    drops: tuple[DecidedDrop, ...] = CLERK_MIT_DECIDED_DROPS,
) -> None:
    """Structure, checksums and corrections (#786), through the one entry point, then
    the ruling checks that need no electoral vote (#787), credited lines and decided
    drops included (D149)."""
    t = load_checked_edition(
        tr.edition_dir(year, data_dir), pins=CATALOG_PINS, corrections=CLERK_CORRECTIONS
    )
    problems = offline_ruling_problems(
        t, heading_map=heading_map, cases=cases, credited=credited, drops=drops
    )
    assert problems == []


def test_the_committed_edition_check_runs_on_the_1932_fixture() -> None:
    """The check below runs on the committed editions; this runs its body on the 1932
    fixture too, with the test-local 1932 literals (``tests/clerk_test_rulings.py``)."""
    _assert_edition_valid(
        1932, EDITIONS, heading_map=HEADING_MAP_1932, cases=RULED_CASES_1932
    )


def test_the_committed_edition_check_runs_the_ruling_checks() -> None:
    """Without the 1932 literals the same check fails: the ruling half runs."""
    with pytest.raises(AssertionError, match="has no heading-map entry"):
        _assert_edition_valid(1932, EDITIONS)


def test_every_ruling_literal_year_is_a_transcribed_year() -> None:
    """An entry for an edition not committed under ``data/clerk/`` is stale, and an
    edition not yet transcribed meets no ruling check (#787, D147), as
    ``test_every_constant_key_is_an_ingest_year`` scopes ``party.py``'s constants."""
    assert (
        _untranscribed_ruling_years(
            CLERK_HEADING_MAP,
            CLERK_RULED_CASES,
            CLERK_CREDITED_LINES,
            CLERK_MIT_DECIDED_DROPS,
        )
        == []
    )


def _untranscribed_ruling_years(
    heading_map: Mapping[tuple[int, str], HeadingEntry],
    cases: tuple[RuledCase, ...],
    credited: tuple[CreditedLine, ...],
    drops: tuple[DecidedDrop, ...],
) -> list[int]:
    years = (
        {y for (y, _) in heading_map}
        | {c.year for c in cases}
        | {c.year for c in credited}
        | {d.year for d in drops}
    )
    return sorted(years - tr.TRANSCRIBED_YEARS)


def test_the_ruling_year_scan_reads_every_literal() -> None:
    """Non-vacuity for the test above: an entry in any of the four literals for 1932,
    which is not committed under ``data/clerk/``, is reported."""
    line = CreditedLine(1932, "New York", "Others", "Line", 1, "Someone", "cited", "c")
    drop = DecidedDrop(1932, "New York", "Someone", "Line", 1, "a decision")
    assert _untranscribed_ruling_years(HEADING_MAP_1932, (), (), ()) == [1932]
    assert _untranscribed_ruling_years({}, RULED_CASES_1932, (), ()) == [1932]
    assert _untranscribed_ruling_years({}, (), (line,), ()) == [1932]
    assert _untranscribed_ruling_years({}, (), (), (drop,)) == [1932]


@pytest.mark.parametrize("year", sorted(tr.TRANSCRIBED_YEARS))
def test_every_committed_edition_is_valid(year: int) -> None:
    _assert_edition_valid(year)


def test_committed_years_reads_year_directories_only(tmp_path: Path) -> None:
    (tmp_path / "1932").mkdir()
    (tmp_path / "notes").mkdir()
    (tmp_path / "README.md").write_text("x")
    assert committed_years(tmp_path) == frozenset({1932})


# ------------------------------------------------------------ the check subcommand


def test_check_passes_a_well_formed_edition(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    patch_cli_rulings(monkeypatch)
    assert clerk_main(["check", str(REAL_1932)]) == 0
    assert capsys.readouterr().out == (
        f"{REAL_1932}: well formed, every total adds up, and every heading and noted "
        "figure is ruled (the electoral-vote rulings need the spine and were not "
        "checked: run rulings)\n"
    )


def test_check_passes_the_committed_credited_lines() -> None:
    """D149: 2004 New York's nominee figure notes sit on cells with no note of their own,
    so ``check 2004`` passes only if the command passes ``CLERK_CREDITED_LINES``."""
    assert clerk_main(["check", "2004"]) == 0


def test_check_passes_the_committed_decided_drops(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """D149: a decided drop the 2016 edition does not list fails ``check 2016``, so the
    command passes ``CLERK_MIT_DECIDED_DROPS``."""
    import usvote.clerk.__main__ as clerk_cli

    bad = DecidedDrop(
        2016, "Maryland", "Donald J. Trump", "Write-in (Republican)", 260, "d"
    )
    monkeypatch.setattr(clerk_cli, "CLERK_MIT_DECIDED_DROPS", (bad,))
    assert clerk_main(["check", "2016"]) == 1
    assert (
        "- decided drop (2016, 'Maryland', 'Donald J. Trump', 'Write-in (Republican)'): "
        "no second reading in the 2016 edition's 'Maryland' row lists the line "
        "'Write-in (Republican) 260'"
    ) in capsys.readouterr().err.splitlines()


def test_check_runs_the_ruling_checks(capsys: pytest.CaptureFixture[str]) -> None:
    """With the real literals, which hold no 1932 entry, the 1932 fixture's headings
    and noted cells are unruled (#787)."""
    assert clerk_main(["check", str(REAL_1932)]) == 1
    assert capsys.readouterr().err.splitlines() == [
        f"{REAL_1932}: 16 problems",
        *(
            f"- 1932 heading {h!r} is printed and has no heading-map entry"
            for h in (
                "Communist",
                "Democrat",
                "Farm-Labor",
                "Liberty",
                "Prohibition",
                "Republican",
                "Socialist",
                "Socialist-Labor",
            )
        ),
        *(
            f"- 1932 {state!r}: the {heading!r} cell needs a ruled case (D141 (10))"
            for state, heading in (
                ("Indiana", "Scattering"),
                ("Louisiana", "Scattering"),
                ("Minnesota", "Scattering"),
                ("New York", "Scattering"),
                ("Pennsylvania", "Reynolds (Socialist-Labor)"),
                ("Pennsylvania", "Scattering"),
                ("Texas", "Scattering"),
                ("Wisconsin", "Foster (Communist)"),
            )
        ),
    ]


def test_check_fails_and_lists_the_problems(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``check`` passes the catalog's pins, so a synthetic edition fails on them."""
    patch_cli_rulings(monkeypatch)
    path = _copy(1960, tmp_path)
    assert clerk_main(["check", str(REAL_1932), str(path)]) == 1
    err = capsys.readouterr().err
    assert "differs from the pin" in err
    assert str(REAL_1932) not in err


def test_check_reads_a_year_from_data_clerk(capsys: pytest.CaptureFixture[str]) -> None:
    assert clerk_main(["check", "1932"]) == 1
    expected = REPO / "data" / "clerk" / "1932"
    assert f"no transcription directory at {expected}" in capsys.readouterr().err


def test_check_validates_the_edition_a_year_names(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A year goes through :func:`usvote.transcription.edition_dir`: pointed at the
    fixtures, ``check 1932`` validates the 1932 fixture."""
    import usvote.clerk.__main__ as clerk_cli

    monkeypatch.setattr(
        clerk_cli, "edition_dir", lambda year: tr.edition_dir(year, EDITIONS)
    )
    patch_cli_rulings(monkeypatch)
    assert clerk_main(["check", "1932"]) == 0
    assert f"{REAL_1932}: well formed" in capsys.readouterr().out
