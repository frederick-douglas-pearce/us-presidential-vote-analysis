"""The Clerk transcription format, its structural validator and its locator (#764).

The fixtures are under ``tests/fixtures/clerk/editions/``: two synthetic editions
(``synthetic/1960``, a ``printed`` party-column edition; ``synthetic/1920``, a
``derived`` candidate-column edition) with invented figures, and the 1932 national
table as the Clerk printed it (``1932/``), the real-edition fixture #786 reuses.
Each structural check is proven by a mutation of a synthetic edition that it alone
must catch.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from usvote import transcription as tr
from usvote.clerk.__main__ import main as clerk_main
from usvote.clerk.sources import CLERK_EDITIONS, EDITIONS_BY_YEAR
from usvote.transcription import (
    Pin,
    TranscriptionError,
    assert_transcription_valid,
    clerk_data_dir,
    committed_years,
    pins_from_catalog,
    read_transcription,
    validate_transcription,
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


def test_the_1932_candidates_are_spelled_as_the_archives_spell_them() -> None:
    """D141 (1) / I5: a mapped candidate is the spine name as the Archives spell it.
    Checked against the committed Archives getter witness (test input only, D006)."""
    witness = json.loads((FIXTURES / "ec_getters_by_year.json").read_text())
    getters = set(witness["years"]["1932"])
    t = read_transcription(REAL_1932)
    mapped = {c.candidate for c in t.columns if c.candidate}
    assert mapped == getters


def test_the_1932_states_are_the_state_dimension_names() -> None:
    """I2: ``state`` holds the state dimension's full name in every file."""
    roster = json.loads((FIXTURES / "ec_state_roster_by_year.json").read_text())
    t = read_transcription(REAL_1932)
    assert [r.state for r in t.rows] == roster["years"]["1932"]["states"]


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

#: (year, file, old text, new text, a substring of the problem it must raise).
MUTATIONS = [
    pytest.param(1960, E, "a" * 64, "c" * 64, "differs from the pin", id="sha256"),
    pytest.param(1960, E, "synthetic/1960.pdf", "x.pdf", "source_url", id="source-url"),
    pytest.param(1960, E, "5-6", "5-11", "outside the edition", id="pages-past-pin"),
    pytest.param(
        1960, E, "Office of the Clerk", "Clerk", "does not credit", id="citation"
    ),
    pytest.param(1960, E, "\tparty\n", "\tstate\n", "column_type", id="column-type"),
    pytest.param(
        1960, E, "printed\n", "printing\n", "denominator_kind", id="kind-vocabulary"
    ),
    pytest.param(
        1960,
        E,
        "denominator_rule\t\n",
        "denominator_rule\tA total is a sum.\n",
        "carries no denominator_rule",
        id="printed-with-rule",
    ),
    pytest.param(
        1920,
        E,
        "every popular-vote cell its national-table row prints.",
        "",
        "rule in one sentence",
        id="derived-without-rule",
    ),
    pytest.param(
        1920,
        E,
        "every popular-vote cell its national-table row prints.",
        "every cell. It adds them.",
        "rule in one sentence",
        id="derived-rule-two-sentences",
    ),
    pytest.param(
        1920, E, "\tderived\n", "\tprinted\n", "no total column", id="printed-no-total"
    ),
    pytest.param(
        1960,
        E,
        "denominator_none\t\n",
        "denominator_none\tNone printed.\n",
        "denominator_none is set",
        id="wording-and-none",
    ),
    pytest.param(
        1920,
        E,
        "denominator_none\tThe edition prints no state total and no wording on what "
        "a total counts.",
        "denominator_none\t",
        "denominator_none does not state",
        id="no-wording-no-statement",
    ),
    pytest.param(
        1960,
        C,
        "\tpopular\tDemocratic",
        "\tvotes\tDemocratic",
        "vote_kind",
        id="vote-kind",
    ),
    pytest.param(
        1960,
        C,
        "ev_doe\tJohn Doe (Democrat)\t5\telectoral\t\t\t",
        "ev_doe\tJohn Doe (Democrat)\t5\telectoral\tDemocratic\tJohn Doe\t",
        "non-popular column",
        id="candidate-on-electoral",
    ),
    pytest.param(
        1960, C, "\tev_doe\n", "\tdem\n", "names no electoral column", id="ev-not-ev"
    ),
    pytest.param(
        1920,
        C,
        "John Smith\t\n",
        "John Smith\tev\n",
        "candidate-column edition",
        id="ev-in-candidate-edition",
    ),
    pytest.param(
        1960, C, "Others\t5", "Republican\t5", "printed twice", id="duplicate-heading"
    ),
    pytest.param(
        1960, C, "Others\t5", "Others  (x)\t5", "one spaced line", id="heading-spacing"
    ),
    pytest.param(
        1960, C, "others\tOthers", "total\tOthers", "header", id="reserved-id"
    ),
    pytest.param(
        1960,
        T,
        "\tothers\ttotal",
        "\tother\ttotal",
        "header",
        id="grid-column-not-in-columns",
    ),
    pytest.param(
        1960, T, "Alaska\t\t5", "Alabama\t\t5", "listed twice", id="dup-state"
    ),
    pytest.param(
        1960, T, "Arizona\t\t6", "Arizona\t\t7", "outside table_pages", id="row-page"
    ),
    pytest.param(1960, T, "\t12;3\t", "\t12;x\t", "not a whole number", id="bad-part"),
    pytest.param(
        1960,
        T,
        "Alabama\t\t5\t10",
        "Alabama\t\t5\t4;6",
        "more than one",
        id="two-part-electoral",
    ),
    pytest.param(
        1960,
        T,
        "District of Columbia\tDist. of Col.",
        "District of Columbia\tDistrict of Columbia",
        "repeats state",
        id="state-printed-repeat",
    ),
    pytest.param(
        1960,
        T,
        "TOTAL\tGrand total",
        "Total\tGrand total",
        "TOTAL row",
        id="no-total-row",
    ),
    pytest.param(
        1960,
        N,
        "Alabama\tcell\tothers",
        "Alaska\tcell\tothers",
        "the cell is empty",
        id="note-on-empty-cell",
    ),
    pytest.param(
        1960,
        N,
        "Arizona\tcell\tothers\t1",
        "Arizona\tcell\tothers\t3",
        "no part 3",
        id="note-part-missing",
    ),
    pytest.param(
        1960,
        N,
        "Alabama\tcell\tothers",
        "Alabama\tcell\tgreens",
        "no such cell",
        id="note-no-column",
    ),
    pytest.param(
        1960,
        N,
        "Alaska\tstate_name\t",
        "Alaska\tstate_name\tdem",
        "names a column",
        id="state-note-with-column",
    ),
    pytest.param(
        1960, N, "Alaska\tstate_name", "Alaska\tfootnote", "locus", id="note-locus"
    ),
    pytest.param(
        1960, N, "4\tArizona", "1\tArizona", "two texts or pages", id="marker-two-texts"
    ),
    pytest.param(
        1960,
        R,
        "Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
        "",
        "no reading status",
        id="figure-without-reading",
    ),
    pytest.param(
        1960,
        R,
        "Alaska\trep\t1\t",
        "Alaska\tothers\t1\t",
        "no such popular-vote figure",
        id="reading-without-figure",
    ),
    pytest.param(
        1960,
        R,
        "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2",
        "Alabama\tdem\t1\tsecond_reading\t\t2",
        "names no printing",
        id="second-reading-no-printing",
    ),
    pytest.param(
        1960,
        R,
        "Not found in the state section.",
        "",
        "must be named",
        id="single-unnamed",
    ),
    pytest.param(
        1960,
        R,
        "Re-read on the page; no second printing of the line.",
        "",
        "must be named",
        id="eye-check-unnamed",
    ),
    pytest.param(
        1960,
        R,
        "others\t2\tsingle",
        "others\t2\tguess",
        "status",
        id="status-vocabulary",
    ),
    pytest.param(
        1960, R, "digit_unclear", "blurred", "qualifier", id="qualifier-vocabulary"
    ),
    pytest.param(
        1960,
        R,
        "digit_unclear\tLast digit not fully legible.",
        "digit_unclear\t",
        "name the digit",
        id="qualifier-unnamed",
    ),
    pytest.param(
        1960,
        R,
        "Arizona\tothers\t2\tsingle\t\t\t\t",
        "Arizona\tothers\t2\tsingle\trecapitulation\t\t\t",
        "on a non-second reading",
        id="printing-on-single",
    ),
]


@pytest.mark.parametrize(("year", "name", "old", "new", "expected"), MUTATIONS)
def test_each_structural_check_catches_its_mutation(
    tmp_path: Path, year: int, name: str, old: str, new: str, expected: str
) -> None:
    path = _copy(year, tmp_path)
    _edit(path / name, old, new)
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert any(expected in p for p in problems), problems


def test_a_reading_on_the_total_row_is_refused(tmp_path: Path) -> None:
    """Q8: the printed column totals take no reading rows; #786's checksums confirm
    them against the cells."""
    path = _copy(1960, tmp_path)
    with (path / R).open("a", encoding="utf-8") as f:
        f.write("TOTAL\tdem\t1\tsingle\t\t\t\t\tPrinted total.\n")
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert any("no such popular-vote figure" in p for p in problems), problems


def test_a_reading_on_an_electoral_cell_is_refused(tmp_path: Path) -> None:
    """Q9: electoral-vote cells take no reading rows; the spine is authoritative."""
    path = _copy(1960, tmp_path)
    with (path / R).open("a", encoding="utf-8") as f:
        f.write("Alabama\tev_doe\t1\tsingle\t\t\t\t\tElectoral.\n")
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert any("no such popular-vote figure" in p for p in problems), problems


def test_a_reading_listed_twice_is_refused(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    with (path / R).open("a", encoding="utf-8") as f:
        f.write("Alaska\trep\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n")
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert any("appears twice" in p for p in problems), problems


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
    problems = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert len(problems) == 1 and "header" in problems[0], problems


def test_an_edition_key_missing_or_unknown_is_refused(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / E, "table_title\t", "table_titel\t")
    (problem,) = validate_transcription(path, pins=SYNTHETIC_PINS)
    assert "missing keys ['table_title']" in problem
    assert "unknown keys ['table_titel']" in problem


def test_an_unpinned_year_is_refused() -> None:
    problems = validate_transcription(SYNTHETIC / "1960", pins={})
    assert problems == ["year 1960 has no pinned edition"]


def test_a_directory_named_for_another_year_is_refused(tmp_path: Path) -> None:
    dest = tmp_path / "1964"
    shutil.copytree(SYNTHETIC / "1960", dest)
    problems = validate_transcription(dest, pins=SYNTHETIC_PINS)
    assert "directory 1964 holds year 1960" in problems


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


def test_the_data_clerk_readme_points_to_license_and_states_none() -> None:
    """D138 (g): a README there may point to LICENSE but states no license of its own."""
    text = (REPO / "data" / "clerk" / "README.md").read_text()
    assert "LICENSE" in text
    for phrase in ("licensed under", "SPDX", "is licensed", "CC-BY", "CC0"):
        assert phrase not in text, phrase


def test_data_is_kept_out_of_the_docker_build_context() -> None:
    lines = (REPO / ".dockerignore").read_text().splitlines()
    assert "data/" in lines


def test_the_transcribed_years_match_the_committed_editions() -> None:
    """I7: the hand-set literal and the ``data/clerk/<year>/`` directories agree both
    ways, so an edition committed without its year cannot skip validation."""
    assert committed_years() == tr.TRANSCRIBED_YEARS


@pytest.mark.parametrize("year", sorted(tr.TRANSCRIBED_YEARS))
def test_every_committed_edition_is_valid(year: int) -> None:
    assert_transcription_valid(tr.edition_dir(year), pins=CATALOG_PINS)


def test_committed_years_reads_year_directories_only(tmp_path: Path) -> None:
    (tmp_path / "1932").mkdir()
    (tmp_path / "notes").mkdir()
    (tmp_path / "README.md").write_text("x")
    assert committed_years(tmp_path) == frozenset({1932})


# ------------------------------------------------------------ the check subcommand


def test_check_passes_a_well_formed_edition(capsys: pytest.CaptureFixture[str]) -> None:
    assert clerk_main(["check", str(REAL_1932)]) == 0
    assert "well formed" in capsys.readouterr().out


def test_check_fails_and_lists_the_problems(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``check`` passes the catalog's pins, so a synthetic edition fails on them."""
    path = _copy(1960, tmp_path)
    assert clerk_main(["check", str(REAL_1932), str(path)]) == 1
    err = capsys.readouterr().err
    assert "differs from the pin" in err
    assert str(REAL_1932) not in err


def test_check_reads_a_year_from_data_clerk(capsys: pytest.CaptureFixture[str]) -> None:
    assert clerk_main(["check", "1932"]) == 1
    assert "no transcription directory at" in capsys.readouterr().err
