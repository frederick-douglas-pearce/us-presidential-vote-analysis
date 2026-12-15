"""The Clerk transcription checksums and corrections (#786, D146).

Each sum and each correction check has a mutation of a synthetic edition whose problem
list is asserted exactly, as ``test_transcription.py`` does for the structural checks.
The synthetic editions are under ``tests/fixtures/clerk/editions/synthetic/``
(``1960``: a ``printed`` party-column edition with a two-figure cell; ``1920``: a
``derived`` edition with no total column). The real edition is the 1932 national table
(``tests/fixtures/clerk/editions/1932/``, #764's fixture), whose electoral-vote column
does not add up as printed.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from usvote import transcription as tr
from usvote import transcription_checks as tc
from usvote.clerk.__main__ import main as clerk_main
from usvote.clerk.sources import CLERK_EDITIONS
from usvote.transcription import CellAddress, Pin, TranscriptionError, pins_from_catalog
from usvote.transcription_checks import (
    CLERK_CORRECTIONS,
    ClerkCorrection,
    correction_shape_problems,
    load_checked_edition,
    validate_edition,
)

REPO = Path(__file__).resolve().parents[2]
EDITIONS = REPO / "tests" / "fixtures" / "clerk" / "editions"
SYNTHETIC = EDITIONS / "synthetic"
REAL_1932 = EDITIONS / "1932"
CORRECTIONS_DOC = REPO / "docs" / "corrections.md"

SYNTHETIC_PINS = {
    1960: Pin("a" * 64, "https://clerk.house.gov/synthetic/1960.pdf", 10),
    1920: Pin("b" * 64, "https://clerk.house.gov/synthetic/1920.pdf", 10),
}
CATALOG_PINS = pins_from_catalog(CLERK_EDITIONS)

#: Real editions a correction may name before they are committed under
#: ``data/clerk/``. E17-S13 (#769) moves the 1932 fixture there with ``git mv``; the
#: path then no longer exists, and the constants test fails until this entry goes.
REAL_EDITIONS_OUTSIDE_DATA = {1932: REAL_1932}

T = tr.TABLE_FILE
N = tr.NOTES_FILE
ALABAMA = "Alabama\t\t5\t10\t\t500\t300\t20\t820"
ALASKA = "Alaska\t\t5\t\t3\t100\t200\t\t300"
ARIZONA = "Arizona\t\t6\t\t4\t150\t250\t12;3\t415"
DC = "District of Columbia\tDist. of Col.\t6\t3\t\t90\t10\t\t100"
TOTAL = "TOTAL\tGrand total\t6\t13\t7\t840\t760\t35\t1635"
ALABAMA_DEM_501 = (T, ALABAMA, "Alabama\t\t5\t10\t\t501\t300\t20\t820")
DEM_OFF = [
    "column 'dem': the figures sum to 841, the edition prints 840 (+1)",
    "row 'Alabama': the figures sum to 821, the edition prints 820 (+1)",
]


def _copy(year: int, tmp_path: Path) -> Path:
    dest = tmp_path / str(year)
    shutil.copytree(SYNTHETIC / str(year), dest)
    return dest


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} must occur once in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _c(
    state: str,
    column_id: str,
    kind: str,
    disagrees_with: str,
    printed: int | None,
    *,
    year: int = 1960,
    part: int | None = None,
    **kw: Any,
) -> ClerkCorrection:
    return ClerkCorrection(
        address=CellAddress(year, state, column_id, part),
        kind=kind,
        disagrees_with=disagrees_with,
        printed=printed,
        source="Synthetic edition, p. 5",
        explanation="A synthetic correction for the test.",
        **kw,
    )


def _mismatch(
    state: str, column_id: str, printed: int, difference: int, **kw: Any
) -> ClerkCorrection:
    return _c(
        state,
        column_id,
        "printed_mismatch",
        "national_total",
        printed,
        difference=difference,
        **kw,
    )


def _differs(
    state: str,
    column_id: str,
    printed: int | None,
    other_figure: int,
    disagrees_with: str = "recapitulation",
    **kw: Any,
) -> ClerkCorrection:
    return _c(
        state,
        column_id,
        "differs",
        disagrees_with,
        printed,
        other_figure=other_figure,
        other_page=3,
        **kw,
    )


def _set(
    state: str,
    column_id: str,
    printed: int,
    corrected: int,
    basis: str,
    **kw: Any,
) -> ClerkCorrection:
    return _c(
        state,
        column_id,
        "set",
        tc.BASIS_DISAGREEMENT[basis],
        printed,
        corrected=corrected,
        basis=basis,
        **kw,
    )


A_LABEL = "correction 1960 'Alabama' 'dem'"

#: (year, edits as (file, old, new), corrections, the exact problem list).
CASES = [
    # ----------------------------------------------------------------- the sums
    pytest.param(1960, [ALABAMA_DEM_501], (), DEM_OFF, id="first-row-cell"),
    pytest.param(
        1960,
        [(T, DC, "District of Columbia\tDist. of Col.\t6\t3\t\t90\t11\t\t100")],
        (),
        [
            "column 'rep': the figures sum to 761, the edition prints 760 (+1)",
            "row 'District of Columbia': the figures sum to 101, the edition prints "
            "100 (+1)",
        ],
        id="last-row-cell",
    ),
    pytest.param(
        1960,
        [(T, ALASKA, "Alaska\t\t5\t\t3\t100\t200\t\t301")],
        (),
        [
            "column 'total': the figures sum to 1636, the edition prints 1635 (+1)",
            "row 'Alaska': the figures sum to 300, the edition prints 301 (-1)",
        ],
        id="total-column-cell",
    ),
    pytest.param(
        1960,
        [(T, ARIZONA, "Arizona\t\t6\t\t4\t150\t250\t12;4\t415")],
        (),
        [
            "column 'others': the figures sum to 36, the edition prints 35 (+1)",
            "row 'Arizona': the figures sum to 416, the edition prints 415 (+1)",
        ],
        id="second-part",
    ),
    pytest.param(
        1960,
        [(T, ALASKA, "Alaska\t\t5\t\t4\t100\t200\t\t300")],
        (),
        ["column 'ev_roe': the figures sum to 8, the edition prints 7 (+1)"],
        id="electoral-column-not-in-a-row",
    ),
    pytest.param(
        1960,
        [(T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t840\t760\t35\t1636")],
        (),
        [
            "column 'total': the figures sum to 1635, the edition prints 1636 (-1)",
            "national total: the figures sum to 1635, the edition prints 1636 (-1)",
        ],
        id="national-total",
    ),
    pytest.param(
        1960,
        [(T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t841\t760\t35\t1635")],
        (),
        [
            "column 'dem': the figures sum to 840, the edition prints 841 (-1)",
            "national total: the figures sum to 1636, the edition prints 1635 (+1)",
        ],
        id="total-row-cell",
    ),
    pytest.param(
        1920,
        [(T, "Arizona\t\t9\t3\t370\t295\t", "Arizona\t\t9\t3\t370\t296\t")],
        (),
        ["column 'jones_d': the figures sum to 1896, the edition prints 1895 (+1)"],
        id="derived-edition-columns-only",
    ),
    # ------------------------------------------------------- printed_mismatch
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 501, +1),),
        [],
        id="mismatch-accounts-for-both-sums",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 501, +2),),
        [
            "column 'dem': the figures sum to 841, the edition prints 840; -1 remains "
            "after the corrections naming it",
            "row 'Alabama': the figures sum to 821, the edition prints 820; -1 remains "
            "after the corrections naming it",
        ],
        id="mismatch-wrong-difference",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 501, -1),),
        [
            "column 'dem': the figures sum to 841, the edition prints 840; +2 remains "
            "after the corrections naming it",
            "row 'Alabama': the figures sum to 821, the edition prints 820; +2 remains "
            "after the corrections naming it",
        ],
        id="mismatch-sign-flipped",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 501, +1, year=1964),),
        DEM_OFF,
        id="mismatch-for-another-year-ignored",
    ),
    pytest.param(
        1960,
        [(T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t841\t760\t35\t1635")],
        (_mismatch("TOTAL", "dem", 841, +1),),
        [],
        id="mismatch-on-the-total-row",
    ),
    pytest.param(
        1960,
        [
            ALABAMA_DEM_501,
            (T, DC, "District of Columbia\tDist. of Col.\t6\t3\t\t91\t10\t\t100"),
        ],
        (
            _mismatch("Alabama", "dem", 501, +1),
            _mismatch("District of Columbia", "dem", 91, +1),
        ),
        [],
        id="two-mismatches-in-one-column",
    ),
    pytest.param(
        1960,
        [],
        (_mismatch("Alabama", "dem", 500, +1),),
        [f"{A_LABEL}: names no sum that fails to add up"],
        id="mismatch-stale",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 500, +1),),
        [f"{A_LABEL}: printed is 500, the transcription has 501", *DEM_OFF],
        id="mismatch-printed-differs",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_mismatch("Alabama", "dem", 501, +1), _mismatch("Alabama", "dem", 501, +1)),
        [
            f"{A_LABEL}: named twice",
            "column 'dem': the figures sum to 841, the edition prints 840; -1 remains "
            "after the corrections naming it",
            "row 'Alabama': the figures sum to 821, the edition prints 820; -1 remains "
            "after the corrections naming it",
        ],
        id="named-twice",
    ),
    # -------------------------------------------------------------------- set
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_set("Alabama", "dem", 501, 500, "column_remainder"),),
        [],
        id="set-column-remainder",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_set("Alabama", "dem", 501, 500, "row_remainder"),),
        [],
        id="set-row-remainder",
    ),
    pytest.param(
        1960,
        [(T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t20\t821")],
        (_set("Alabama", "total", 821, 820, "row_sum"),),
        [],
        id="set-row-sum",
    ),
    pytest.param(
        1960,
        [
            (T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t21\t820"),
            (N, "Independent line.", "Independent line; 20 votes."),
        ],
        (_set("Alabama", "others", 21, 20, "note"),),
        [],
        id="set-note",
    ),
    pytest.param(
        1960,
        [(T, ARIZONA, "Arizona\t\t6\t\t4\t150\t250\t12;4\t415")],
        (_set("Arizona", "others", 4, 3, "column_remainder", part=2),),
        [],
        id="set-a-part-by-remainder",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_set("Alabama", "dem", 501, 499, "column_remainder"),),
        [f"{A_LABEL}: its column_remainder gives 500, not 499", *DEM_OFF],
        id="set-column-remainder-wrong",
    ),
    pytest.param(
        1960,
        [ALABAMA_DEM_501],
        (_set("Alabama", "dem", 501, 499, "row_remainder"),),
        [f"{A_LABEL}: its row_remainder gives 500, not 499", *DEM_OFF],
        id="set-row-remainder-wrong",
    ),
    pytest.param(
        1960,
        [(T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t20\t821")],
        (_set("Alabama", "total", 821, 819, "row_sum"),),
        [
            "correction 1960 'Alabama' 'total': its row_sum gives 820, not 819",
            "column 'total': the figures sum to 1636, the edition prints 1635 (+1)",
            "row 'Alabama': the figures sum to 820, the edition prints 821 (-1)",
        ],
        id="set-row-sum-wrong",
    ),
    pytest.param(
        1960,
        [(T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t21\t820")],
        (_set("Alabama", "others", 21, 20, "note"),),
        [
            "correction 1960 'Alabama' 'others': no note on the cell prints 20",
            "column 'others': the figures sum to 36, the edition prints 35 (+1)",
            "row 'Alabama': the figures sum to 821, the edition prints 820 (+1)",
        ],
        id="set-note-without-the-figure",
    ),
    pytest.param(
        1960,
        [],
        (_set("Alaska", "ev_roe", 3, 4, "column_remainder"),),
        [
            "correction 1960 'Alaska' 'ev_roe': a set may not name an electoral-vote "
            "cell (D145 (5))"
        ],
        id="set-electoral-refused",
    ),
    pytest.param(
        1960,
        [],
        (
            _c(
                "Alaska",
                "others",
                "set",
                "national_total",
                None,
                corrected=5,
                basis="column_remainder",
            ),
        ),
        [
            "correction 1960 'Alaska' 'others': a set may not name an empty cell "
            "(D141 (1))"
        ],
        id="set-empty-cell-refused",
    ),
    pytest.param(
        1960,
        [],
        (_set("TOTAL", "dem", 840, 841, "column_remainder"),),
        ["correction 1960 'TOTAL' 'dem': a set may not name the TOTAL row"],
        id="set-total-row-refused",
    ),
    pytest.param(
        1920,
        [],
        (_set("Alabama", "smith_r", 700, 701, "row_remainder", year=1920),),
        [
            "correction 1920 'Alabama' 'smith_r': a row_remainder correction needs a "
            "printed total column"
        ],
        id="set-row-basis-in-a-derived-edition",
    ),
    pytest.param(
        1960,
        [],
        (_set("Alabama", "dem", 500, 501, "row_sum"),),
        ["correction 1960 'Alabama' 'dem': a row_sum corrects the total column only"],
        id="set-row-sum-off-the-total",
    ),
    pytest.param(
        1960,
        [],
        (_set("Alabama", "total", 820, 821, "row_remainder"),),
        [
            "correction 1960 'Alabama' 'total': a row_remainder corrects a "
            "popular-vote cell only"
        ],
        id="set-row-remainder-on-the-total",
    ),
    pytest.param(
        1960,
        [],
        (_set("Arizona", "others", 12, 11, "column_remainder"),),
        ["correction 1960 'Arizona' 'others': the cell prints 2 figures; name a part"],
        id="two-figure-cell-needs-a-part",
    ),
    pytest.param(
        1960,
        [],
        (_set("Arizona", "others", 12, 11, "column_remainder", part=3),),
        ["correction 1960 'Arizona' 'others' part 3: the cell has no part 3"],
        id="missing-part",
    ),
    pytest.param(
        1960,
        [],
        (_mismatch("Ohio", "dem", 1, 1),),
        ["correction 1960 'Ohio' 'dem': no such row"],
        id="no-such-row",
    ),
    pytest.param(
        1960,
        [],
        (_mismatch("Alabama", "lib", 1, 1),),
        ["correction 1960 'Alabama' 'lib': no such column"],
        id="no-such-column",
    ),
    # ---------------------------------------------------------------- differs
    pytest.param(
        1960, [], (_differs("Alabama", "dem", 500, 510),), [], id="differs-tied"
    ),
    pytest.param(
        1960,
        [],
        (_differs("Alabama", "dem", 500, 510, "candidate_list"),),
        [
            f"{A_LABEL}: the cell's second reading is the candidate_list the "
            "correction says disagrees"
        ],
        id="differs-same-printing",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Alabama", "dem", 500, 500),),
        [f"{A_LABEL}: other_figure equals the national table's figure"],
        id="differs-equal-figure",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Arizona", "others", 12, 14, part=1),),
        [
            "correction 1960 'Arizona' 'others' part 1: the cell has no second "
            "reading to tie it to"
        ],
        id="differs-no-second-reading",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Alabama", "dem", 499, 510),),
        [f"{A_LABEL}: printed is 499, the transcription has 500"],
        id="differs-printed-differs",
    ),
    pytest.param(
        1960,
        [
            (T, ALABAMA, "Alabama\t\t5\t10\t\t501\t300\t20\t821"),
            (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t841\t760\t35\t1636"),
        ],
        (_differs("Alabama", "dem", 500, 510),),
        [f"{A_LABEL}: printed is 500, the transcription has 501"],
        id="differs-cell-changed-under-it",
    ),
    pytest.param(
        1920,
        [],
        (_differs("Arizona", "brown_s", None, 7, "state_section", year=1920),),
        [],
        id="differs-on-an-empty-cell",
    ),
    pytest.param(
        1920,
        [],
        (_differs("Arizona", "brown_s", 0, 7, "state_section", year=1920),),
        [
            "correction 1920 'Arizona' 'brown_s': printed is 0, the transcription has None"
        ],
        id="differs-empty-cell-printed-set",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Delaware", "", None, 70, "state_section"),),
        [],
        id="differs-row-level-for-a-state-with-no-row",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Alabama", "", None, 70, "state_section"),),
        ["correction 1960 'Alabama' '': the national table has a row for this state"],
        id="differs-row-level-for-a-listed-state",
    ),
]


@pytest.mark.parametrize(("year", "edits", "corrections", "expected"), CASES)
def test_each_sum_and_correction_check(
    tmp_path: Path,
    year: int,
    edits: list[tuple[str, str, str]],
    corrections: tuple[ClerkCorrection, ...],
    expected: list[str],
) -> None:
    path = _copy(year, tmp_path)
    for name, old, new in edits:
        _edit(path / name, old, new)
    assert (
        validate_edition(path, pins=SYNTHETIC_PINS, corrections=corrections) == expected
    )


@pytest.mark.parametrize("year", [1960, 1920])
def test_each_synthetic_edition_adds_up(year: int) -> None:
    path = SYNTHETIC / str(year)
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == []


# ------------------------------------------------------------- what runs when


def test_the_sums_run_while_the_readings_are_unfinished(tmp_path: Path) -> None:
    """A transcriber sees the arithmetic before ``readings.tsv`` is complete."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    _edit(
        path / tr.READINGS_FILE,
        "Alaska\tdem\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
        "",
    )
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == [
        "1 figures have no reading status: Alaska dem part 1",
        *DEM_OFF,
    ]


def test_no_sum_runs_on_a_broken_grid(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    _edit(path / tr.COLUMNS_FILE, "Others\t5\tpopular", "Others\t9\tpopular")
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == [
        "column 'others': page 9 outside table_pages"
    ]


def test_an_unreadable_edition_is_reported(tmp_path: Path) -> None:
    assert validate_edition(tmp_path / "1960", pins=SYNTHETIC_PINS, corrections=()) == [
        f"no transcription directory at {tmp_path / '1960'}"
    ]


def test_an_invalid_correction_is_not_applied_while_the_edition_is_unfinished(
    tmp_path: Path,
) -> None:
    """With the readings unfinished, a correction whose figure the table does not
    yield is not applied to the sums."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    _edit(
        path / tr.READINGS_FILE,
        "Alaska\tdem\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
        "",
    )
    wrong = _set("Alabama", "dem", 501, 499, "column_remainder")
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=(wrong,)) == [
        "1 figures have no reading status: Alaska dem part 1",
        *DEM_OFF,
    ]


# ---------------------------------------------------------- the constant shape


SHAPES = [
    pytest.param(
        _c("Alabama", "dem", "fix", "national_total", 500),
        [f"{A_LABEL}: kind 'fix' not in {tc.CORRECTION_KINDS}"],
        id="kind",
    ),
    pytest.param(
        _mismatch("Alabama", "dem", 501, 1, part=0),
        [f"{A_LABEL} part 0: part 0 is not 1 or more"],
        id="part-zero",
    ),
    pytest.param(
        ClerkCorrection(
            CellAddress(1960, "Alabama", "dem"),
            "printed_mismatch",
            "national_total",
            501,
            " ",
            "x",
            difference=1,
        ),
        [f"{A_LABEL}: source or explanation empty"],
        id="source-empty",
    ),
    pytest.param(
        _mismatch("Alabama", "", 501, 1),
        [
            "correction 1960 'Alabama' '': only a differs correction may name a whole row"
        ],
        id="whole-row-not-differs",
    ),
    pytest.param(
        _c("Alabama", "dem", "set", "national_total", 501, basis="column_remainder"),
        [f"{A_LABEL}: a set needs ['corrected'] and takes no []"],
        id="set-missing-corrected",
    ),
    pytest.param(
        _mismatch("Alabama", "dem", 501, 1, other_page=3),
        [f"{A_LABEL}: a printed_mismatch needs [] and takes no ['other_page']"],
        id="mismatch-extra-field",
    ),
    pytest.param(
        _c("Alabama", "dem", "differs", "recapitulation", 500, other_figure=510),
        [f"{A_LABEL}: a differs needs ['other_page'] and takes no []"],
        id="differs-missing-page",
    ),
    pytest.param(
        _c(
            "Alabama",
            "dem",
            "set",
            "national_total",
            501,
            corrected=500,
            basis="median",
        ),
        [f"{A_LABEL}: basis 'median' not in {tc.BASES}"],
        id="basis",
    ),
    pytest.param(
        _c(
            "Alabama",
            "dem",
            "set",
            "national_note",
            501,
            corrected=500,
            basis="column_remainder",
        ),
        [
            f"{A_LABEL}: a column_remainder correction disagrees with "
            "national_total, not national_note"
        ],
        id="set-disagreement-fixed-by-basis",
    ),
    pytest.param(
        _set("Alabama", "dem", 500, 500, "column_remainder"),
        [f"{A_LABEL}: corrected equals printed"],
        id="set-no-change",
    ),
    pytest.param(
        _c("Alabama", "dem", "printed_mismatch", "national_note", 501, difference=1),
        [
            f"{A_LABEL}: a printed_mismatch disagrees with one of "
            f"{tc.MISMATCH_DISAGREEMENTS}, not national_note"
        ],
        id="mismatch-disagreement",
    ),
    pytest.param(
        _mismatch("Alabama", "dem", 501, 0),
        [f"{A_LABEL}: a difference of 0 is no mismatch"],
        id="mismatch-zero",
    ),
    pytest.param(
        _differs("Alabama", "dem", 500, 510, "national_cells"),
        [
            f"{A_LABEL}: a differs correction disagrees with one of "
            f"{tc.OTHER_PRINTINGS}, not national_cells"
        ],
        id="differs-disagreement",
    ),
    pytest.param(
        _c(
            "Alabama",
            "dem",
            "differs",
            "recapitulation",
            500,
            other_figure=510,
            other_page=0,
        ),
        [f"{A_LABEL}: other_page 0 is not a page"],
        id="differs-page-zero",
    ),
    pytest.param(
        _c("Alabama", "dem", "printed_mismatch", "nowhere", 501, difference=1),
        [
            f"{A_LABEL}: disagrees_with 'nowhere' not in {tc.DISAGREEMENTS}",
            f"{A_LABEL}: a printed_mismatch disagrees with one of "
            f"{tc.MISMATCH_DISAGREEMENTS}, not nowhere",
        ],
        id="disagreement-vocabulary",
    ),
]


@pytest.mark.parametrize(("correction", "expected"), SHAPES)
def test_each_shape_check(correction: ClerkCorrection, expected: list[str]) -> None:
    assert correction_shape_problems(correction) == expected


def test_a_shape_problem_stops_the_constant_being_applied(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    bad = _mismatch("Alabama", "dem", 501, 1, other_page=3)
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=(bad,)) == [
        f"{A_LABEL}: a printed_mismatch needs [] and takes no ['other_page']",
        *DEM_OFF,
    ]


def test_a_note_figure_may_carry_thousands_separators() -> None:
    assert tc._note_figures("Independent line; 1,020 votes, 5 void.") == {1020, 5}


# ------------------------------------------------------------- the entry point


def test_load_checked_edition_returns_the_set_figures(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    fix = _set("Alabama", "dem", 501, 500, "column_remainder")
    t = load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=(fix,))
    assert dict(t.rows[0].cells)["dem"] == (500,)
    assert tr.read_transcription(path).rows[0].cells["dem"] == (501,)


def test_load_checked_edition_sets_one_part_of_a_two_figure_cell(
    tmp_path: Path,
) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, ARIZONA, "Arizona\t\t6\t\t4\t150\t250\t12;4\t415")
    fix = _set("Arizona", "others", 4, 3, "column_remainder", part=2)
    t = load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=(fix,))
    assert t.rows[2].cells["others"] == (12, 3)


def test_load_checked_edition_refuses_an_edition_that_does_not_add_up(
    tmp_path: Path,
) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    with pytest.raises(TranscriptionError) as e:
        load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=())
    assert str(e.value) == f"{path}: 2 problems:\n- {DEM_OFF[0]}\n- {DEM_OFF[1]}"


def test_load_checked_edition_leaves_a_mismatch_figure_as_printed() -> None:
    t = load_checked_edition(
        REAL_1932, pins=CATALOG_PINS, corrections=CLERK_CORRECTIONS
    )
    assert t == tr.read_transcription(REAL_1932)


# --------------------------------------------------------------- the 1932 edition


def test_the_1932_edition_does_not_add_up_as_printed() -> None:
    """Every popular-vote column, the total column and the 48 row totals tie; the
    electoral-vote column does not (D145 (11))."""
    assert validate_edition(REAL_1932, pins=CATALOG_PINS, corrections=()) == [
        "column 'ev': the figures sum to 529, the edition prints 531 (-2)"
    ]


def test_the_1932_edition_adds_up_with_its_correction() -> None:
    assert (
        validate_edition(REAL_1932, pins=CATALOG_PINS, corrections=CLERK_CORRECTIONS)
        == []
    )


def test_check_fails_on_an_edition_that_does_not_add_up(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``check`` passes the corrections: changing the cell 1932's constant names
    fails both the constant and the sum."""
    path = tmp_path / "1932"
    shutil.copytree(REAL_1932, path)
    _edit(path / T, "Pennsylvania\t\t43\t34\t", "Pennsylvania\t\t43\t35\t")
    assert clerk_main(["check", str(path)]) == 1
    err = capsys.readouterr().err
    assert err.splitlines()[1:] == [
        "- correction 1932 'Pennsylvania' 'ev': printed is 34, the transcription "
        "has 35",
        "- column 'ev': the figures sum to 530, the edition prints 531 (-1)",
    ]


# ----------------------------------------------------------------- the constants


def _edition_for(year: int) -> Path:
    if year in tr.TRANSCRIBED_YEARS:
        return tr.edition_dir(year)
    path = REAL_EDITIONS_OUTSIDE_DATA[year]
    assert path.is_dir(), f"{path} has moved: point the correction at data/clerk/"
    return path


@pytest.mark.parametrize(
    "correction", CLERK_CORRECTIONS, ids=lambda c: f"{c.address.year}-{c.address.state}"
)
def test_every_correction_holds_against_its_edition(
    correction: ClerkCorrection,
) -> None:
    """Each constant is checked against the edition it names, and is load-bearing:
    a figure-changing or sum-accounting constant left out fails its edition."""
    year = correction.address.year
    assert year in tr.TRANSCRIBED_YEARS or year in REAL_EDITIONS_OUTSIDE_DATA
    path = _edition_for(year)
    assert correction_shape_problems(correction) == []
    assert (
        validate_edition(path, pins=CATALOG_PINS, corrections=CLERK_CORRECTIONS) == []
    )
    if correction.kind != "differs":
        others = tuple(c for c in CLERK_CORRECTIONS if c is not correction)
        assert validate_edition(path, pins=CATALOG_PINS, corrections=others) != []


def test_the_outside_data_mapping_names_no_committed_year() -> None:
    assert not set(REAL_EDITIONS_OUTSIDE_DATA) & tr.TRANSCRIBED_YEARS


_DOC_HEADING = "## House Clerk transcription corrections (#786)"
_DOC_ROW = re.compile(
    r"^\| (?P<year>\d{4}) \| (?P<state>[^|]+?) \| `(?P<column>[^`]*)` \| "
    r"(?P<part>[^|]*?) \| `(?P<kind>[a-z_]+)` \|"
)


def _catalog_rows() -> set[tuple[int, str, str, int | None, str]]:
    text = CORRECTIONS_DOC.read_text(encoding="utf-8")
    assert text.count(_DOC_HEADING) == 1
    section = text.split(_DOC_HEADING, 1)[1].split("\n## ", 1)[0]
    rows = set()
    for line in section.splitlines():
        m = _DOC_ROW.match(line)
        if m:
            part = m["part"].strip()
            rows.add(
                (
                    int(m["year"]),
                    m["state"],
                    m["column"],
                    None if part in ("", "—") else int(part),
                    m["kind"],
                )
            )
    return rows


def test_docs_corrections_lists_every_constant_and_no_other() -> None:
    constants = {(*c.address, c.kind) for c in CLERK_CORRECTIONS}
    assert _catalog_rows() == constants


def test_the_catalog_row_parser_reads_a_row() -> None:
    """Non-vacuity for the comparison above."""
    m = _DOC_ROW.match("| 1932 | Pennsylvania | `ev` | — | `printed_mismatch` | x |")
    assert m is not None
    assert (m["year"], m["state"], m["column"], m["kind"]) == (
        "1932",
        "Pennsylvania",
        "ev",
        "printed_mismatch",
    )
