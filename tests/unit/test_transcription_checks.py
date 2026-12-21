"""The Clerk transcription checksums and corrections (#786, D146).

The sums and the correction checks are exercised by mutations of a synthetic edition
(``CASES``, ``SHAPES``) whose problem lists are asserted exactly, as
``test_transcription.py`` does for the structural checks.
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
            "reading 'Alabama' 'others' part 1: its lines add up to 20, not the cell's "
            "21 (D150 (1))",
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
            "reading or named single reading to tie it to"
        ],
        id="differs-on-an-eye-check-reading",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Arizona", "others", 3, 5, "candidate_list", part=2),),
        [],
        id="differs-on-a-named-single-reading",  # D148 amends D146 (5)
    ),
    pytest.param(
        1960,
        [
            (
                tr.READINGS_FILE,
                "Arizona\tothers\t2\tsingle\t\t",
                "Arizona\tothers\t2\tsecond_reading\trecapitulation\t2",
            )
        ],
        (_differs("Arizona", "others", 3, 5, "recapitulation", part=2),),
        [
            "correction 1960 'Arizona' 'others' part 2: the cell's second reading "
            "is the recapitulation the correction says disagrees"
        ],
        id="differs-same-printing-still-refused",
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


ALABAMA_OTHERS_21 = (T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t21\t820")
OTHERS_OFF = [
    "column 'others': the figures sum to 36, the edition prints 35 (+1)",
    "row 'Alabama': the figures sum to 821, the edition prints 820 (+1)",
]
#: The 1960 Others reading lists "Independent 15 + Scattering 5", so a cell left at 21
#: also fails D150 (1)'s lines check.
LINES_OFF_21 = (
    "reading 'Alabama' 'others' part 1: its lines add up to 20, not the cell's 21 "
    "(D150 (1))"
)
ARIZONA_OTHERS_12_4 = (T, ARIZONA, "Arizona\t\t6\t\t4\t150\t250\t12;4\t415")
ALABAMA_NOTE = "1\tAlabama\tcell\tothers\t\tIndependent line.\t6"
ARIZONA_NOTE = "4\tArizona\tcell\tothers\t1\tJobless line.\t6"
TOTAL_NO_OTHERS = (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t840\t760\t\t1635")
NO_OTHERS_TOTAL = [
    "column 'others': the figures sum to 35, and the edition prints no total",
    "national total: the figures sum to 1600, the edition prints 1635 (-35)",
]
R = tr.READINGS_FILE
NOTE_20 = _set("Alabama", "others", 21, 20, "note")


def _add_note(line: str) -> tuple[str, str, str]:
    return (N, ALABAMA_NOTE, f"{ALABAMA_NOTE}\n{line}")


#: Cases added for #786's first review round: the part rule, empty printed cells,
#: bases that disagree, which note a note basis reads, the printed side of a sum,
#: mixed sums, and the differs part and TOTAL-row rules.
CASES += [
    # --------------------------------------------- a part names a two-figure cell
    pytest.param(
        1960,
        [],
        (_mismatch("Alabama", "dem", 500, 1, part=1),),
        [
            "correction 1960 'Alabama' 'dem' part 1: a part names a figure of a "
            "cell printing more than one"
        ],
        id="part-on-a-one-figure-cell",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Alaska", "others", None, 5, part=1),),
        [
            "correction 1960 'Alaska' 'others' part 1: a part names a figure of a "
            "cell printing more than one"
        ],
        id="part-on-an-empty-cell",
    ),
    # ------------------------------------------------------ empty printed cells
    pytest.param(
        1960, [TOTAL_NO_OTHERS], (), NO_OTHERS_TOTAL, id="empty-total-row-cell"
    ),
    pytest.param(
        1920,
        [
            (T, "Alabama\t\t9\t12\t700\t1600\t20", "Alabama\t\t9\t12\t700\t1600\t"),
            (
                T,
                "TOTAL\tTotal\t9\t15\t1070\t1895\t20",
                "TOTAL\tTotal\t9\t15\t1070\t1895\t",
            ),
            (R, "Alabama\tbrown_s\t1\tsingle\t\t\t\t\tToo short to match.\n", ""),
        ],
        (),
        [],
        id="empty-column-and-empty-total-tie",
    ),
    pytest.param(
        1960,
        [],
        (
            _c(
                "Alaska",
                "others",
                "printed_mismatch",
                "national_total",
                None,
                difference=1,
            ),
        ),
        [
            "correction 1960 'Alaska' 'others': a printed_mismatch may not name an "
            "empty cell"
        ],
        id="mismatch-on-an-empty-cell-refused",
    ),
    pytest.param(
        1960,
        [TOTAL_NO_OTHERS],
        (_differs("TOTAL", "others", None, 35, "recapitulation"),),
        [
            "correction 1960 'TOTAL' 'others': a differs names a state row, not the "
            "TOTAL row",
            *NO_OTHERS_TOTAL,
        ],
        id="differs-on-an-empty-total-row-cell",
    ),
    pytest.param(
        1960,
        [],
        (_differs("TOTAL", "dem", 840, 850),),
        [
            "correction 1960 'TOTAL' 'dem': a differs names a state row, not the TOTAL row"
        ],
        id="differs-on-the-total-row",
    ),
    # ------------------------------------------------ bases that give different figures
    pytest.param(
        1960,
        [
            ALABAMA_DEM_501,
            (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t841\t760\t35\t1635"),
        ],
        (
            _set("Alabama", "dem", 501, 500, "row_remainder"),
            _mismatch("TOTAL", "dem", 841, 1),
        ),
        [],
        id="row-remainder-where-the-column-disagrees",
    ),
    pytest.param(
        1960,
        [
            ALABAMA_DEM_501,
            (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t841\t760\t35\t1635"),
        ],
        (
            _set("Alabama", "dem", 501, 500, "column_remainder"),
            _mismatch("TOTAL", "dem", 841, 1),
        ),
        [
            f"{A_LABEL}: its column_remainder gives 501, not 500",
            "column 'dem': the figures sum to 841, the edition prints 841; +1 remains "
            "after the corrections naming it",
            "row 'Alabama': the figures sum to 821, the edition prints 820 (+1)",
        ],
        id="column-remainder-where-the-row-disagrees",
    ),
    pytest.param(
        1960,
        [
            (T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t20\t821"),
            (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t840\t760\t35\t1636"),
        ],
        (
            _set("Alabama", "total", 821, 820, "row_sum"),
            _mismatch("TOTAL", "total", 1636, 1),
        ),
        [],
        id="row-sum-where-the-column-disagrees",
    ),
    pytest.param(
        1960,
        [
            (T, ALABAMA, "Alabama\t\t5\t10\t\t500\t300\t20\t821"),
            (T, TOTAL, "TOTAL\tGrand total\t6\t13\t7\t840\t760\t35\t1636"),
        ],
        (
            _set("Alabama", "total", 821, 820, "column_remainder"),
            _mismatch("TOTAL", "total", 1636, 1),
        ),
        [
            "correction 1960 'Alabama' 'total': its column_remainder gives 821, not 820",
            "column 'total': the figures sum to 1636, the edition prints 1636; +1 "
            "remains after the corrections naming it",
            "row 'Alabama': the figures sum to 820, the edition prints 821 (-1)",
        ],
        id="column-remainder-on-the-total-where-the-row-disagrees",
    ),
    pytest.param(
        1960,
        [ARIZONA_OTHERS_12_4],
        (_set("Arizona", "others", 4, 3, "row_remainder", part=2),),
        [],
        id="set-a-part-by-row-remainder",
    ),
    # ------------------------------------------------- which note a note basis reads
    pytest.param(
        1960,
        [ALABAMA_OTHERS_21, _add_note("5\tAlabama\tcell\tdem\t\tTwenty: 20.\t6")],
        (NOTE_20,),
        [
            "correction 1960 'Alabama' 'others': no note on the cell prints 20",
            *OTHERS_OFF,
            LINES_OFF_21,
        ],
        id="note-on-another-cell",
    ),
    pytest.param(
        1960,
        [ALABAMA_OTHERS_21, _add_note("5\tAlabama\tstate_name\t\t\tCertified 20.\t6")],
        (NOTE_20,),
        [
            "correction 1960 'Alabama' 'others': no note on the cell prints 20",
            *OTHERS_OFF,
            LINES_OFF_21,
        ],
        id="note-on-the-state-name",
    ),
    pytest.param(
        1960,
        [ALABAMA_OTHERS_21, _add_note("5\tArizona\tcell\tothers\t2\tAbout 20.\t6")],
        (NOTE_20,),
        [
            "correction 1960 'Alabama' 'others': no note on the cell prints 20",
            *OTHERS_OFF,
            LINES_OFF_21,
        ],
        id="note-on-another-state",
    ),
    pytest.param(
        1960,
        [ALABAMA_OTHERS_21, _add_note("5\tArizona\tcell\tothers\t\tAbout 20.\t6")],
        (NOTE_20,),
        [
            "correction 1960 'Alabama' 'others': no note on the cell prints 20",
            *OTHERS_OFF,
            LINES_OFF_21,
        ],
        id="note-on-the-same-column-of-another-state",
    ),
    pytest.param(
        1960,
        [
            ALABAMA_OTHERS_21,
            _add_note("5\tAlabama\tstate_name\tothers\t\tCertified 20.\t6"),
        ],
        (NOTE_20,),
        [
            "note '5' on 'Alabama' 'others': a state-name note names a column or part",
            *OTHERS_OFF,
        ],
        id="state-name-note-naming-the-column-is-not-the-cells",
    ),
    pytest.param(
        1960,
        [
            ARIZONA_OTHERS_12_4,
            (N, ARIZONA_NOTE, "4\tArizona\tcell\tothers\t1\t3 votes.\t6"),
        ],
        (_set("Arizona", "others", 4, 3, "note", part=2),),
        [
            "correction 1960 'Arizona' 'others' part 2: no note on the cell prints 3",
            "column 'others': the figures sum to 36, the edition prints 35 (+1)",
            "row 'Arizona': the figures sum to 416, the edition prints 415 (+1)",
        ],
        id="note-on-the-other-part",
    ),
    pytest.param(
        1960,
        [
            ARIZONA_OTHERS_12_4,
            (
                N,
                ARIZONA_NOTE,
                f"{ARIZONA_NOTE}\n8\tArizona\tcell\tothers\t2\t3 votes.\t6",
            ),
        ],
        (_set("Arizona", "others", 4, 3, "note", part=2),),
        [],
        id="note-on-its-own-part",
    ),
    # --------------------------------------------- the printed side of each sum
    pytest.param(
        1960,
        [(T, ALASKA, "Alaska\t\t5\t\t3\t100\t200\t\t301")],
        (_mismatch("Alaska", "total", 301, 1),),
        [],
        id="mismatch-on-a-state-total-cell",
    ),
    pytest.param(
        1960,
        [(T, TOTAL, "TOTAL\tGrand total\t6\t13\t8\t840\t760\t35\t1635")],
        (_mismatch("TOTAL", "ev_roe", 8, 1),),
        [],
        id="mismatch-on-a-total-row-electoral-cell",
    ),
    pytest.param(
        1920,
        [(T, "Arizona\t\t9\t3\t370\t295\t", "Arizona\t\t9\t3\t370\t296\t")],
        (_mismatch("Arizona", "jones_d", 296, 1, year=1920),),
        [],
        id="mismatch-in-a-derived-edition",
    ),
    pytest.param(
        1960,
        [(T, ALABAMA, "Alabama\t\t5\t10\t\t501\t299\t20\t820")],
        (_mismatch("Alabama", "dem", 501, 1), _mismatch("Alabama", "rep", 299, -1)),
        [],
        id="two-mismatches-whose-row-ties",
    ),
    # ----------------------------------------------------------- differs on a part
    pytest.param(
        1960,
        [
            (
                R,
                "Arizona\tothers\t1\teye_check\t\t\t\t\tRe-read on the page; no "
                "second printing of the line.",
                "Arizona\tothers\t1\tsecond_reading\tcandidate_list\t2\t\t\t",
            ),
            (R, "Arizona\tothers\t2\tsingle", "Arizona\tothers\t2\teye_check"),
        ],
        (_differs("Arizona", "others", 3, 5, part=2),),
        [
            "correction 1960 'Arizona' 'others' part 2: the cell has no second "
            "reading or named single reading to tie it to"
        ],
        id="differs-tied-to-its-own-part",
    ),
    pytest.param(
        1960,
        [],
        (_differs("Delaware", "", None, 70, "state_section", part=1),),
        ["correction 1960 'Delaware' '' part 1: a whole-row correction names no part"],
        id="whole-row-differs-with-a-part",
    ),
    pytest.param(
        1920,
        [
            (
                T,
                "TOTAL\tTotal\t9\t15\t1070\t1895\t20",
                "TOTAL\tTotal\t9\t15\t1070\t1895\t",
            )
        ],
        (_mismatch("Alabama", "brown_s", 20, 1, year=1920),),
        ["column 'brown_s': the figures sum to 20, and the edition prints no total"],
        id="mismatch-in-a-column-printing-no-total",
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


def test_load_summed_edition_takes_incomplete_readings_and_names_its_sets(
    tmp_path: Path,
) -> None:
    """The sums-only entry point (#796, D151): the readings may be incomplete, the
    ``set`` figures are applied, and the applied constants are returned."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    (path / tr.READINGS_FILE).write_text(
        "\t".join(tr.READINGS_HEADER) + "\n", encoding="utf-8"
    )
    fix = _set("Alabama", "dem", 501, 500, "column_remainder")
    with pytest.raises(TranscriptionError, match="figures have no reading status"):
        load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=(fix,))
    summed = tc.load_summed_edition(path, corrections=(fix,))
    assert dict(summed.transcription.rows[0].cells)["dem"] == (500,)
    assert summed.applied_sets == (fix,)
    assert summed.transcription.readings == ()


def test_load_summed_edition_refuses_failing_sums_and_a_bad_grid(
    tmp_path: Path,
) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    with pytest.raises(TranscriptionError) as e:
        tc.load_summed_edition(path, corrections=())
    assert str(e.value) == f"{path}: 2 problems:\n- {DEM_OFF[0]}\n- {DEM_OFF[1]}"
    grid = _copy(1920, tmp_path)
    _edit(grid / tr.COLUMNS_FILE, "\t9\tpopular\tSoc.", "\t9\tpopularish\tSoc.")
    with pytest.raises(TranscriptionError, match="vote_kind"):
        tc.load_summed_edition(grid, corrections=())


def test_load_summed_edition_drops_an_invalid_constant_as_validate_edition_does(
    tmp_path: Path,
) -> None:
    """One filter, ``_valid_corrections``. The invalid ``set`` here names the wrong
    printed figure (502; the table prints 501), and applied anyway its 500 would clear
    both sums, so the loader raising shows the filter ran."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    wrong = _set("Alabama", "dem", 502, 500, "column_remainder")
    assert tc._valid_corrections(tr.read_transcription(path), (wrong,)) == []
    with pytest.raises(TranscriptionError, match="column 'dem'"):
        tc.load_summed_edition(path, corrections=(wrong,))
    assert any(
        "column 'dem'" in p
        for p in validate_edition(path, pins=SYNTHETIC_PINS, corrections=(wrong,))
    )


def test_load_summed_edition_applies_only_the_sets_the_filter_keeps(
    tmp_path: Path,
) -> None:
    """``applied_sets`` is what the filter returned: an invalid ``set`` of the same year
    beside the valid one is not among them."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    fix = _set("Alabama", "dem", 501, 500, "column_remainder")
    stray = _set("Alaska", "dem", 101, 100, "column_remainder")
    summed = tc.load_summed_edition(path, corrections=(fix, stray))
    assert summed.applied_sets == (fix,)


def test_load_summed_edition_reuses_the_grid_sum_and_filter_functions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first AC: it reuses ``grid_problems``, ``sum_problems`` and
    ``validate_edition``'s filter, and reimplements none of them."""
    calls: list[str] = []
    for name in ("grid_problems", "sum_problems", "_valid_corrections"):
        real = getattr(tc, name)

        def spy(*args: Any, _name: str = name, _real: Any = real, **kw: Any) -> Any:
            calls.append(_name)
            return _real(*args, **kw)

        monkeypatch.setattr(tc, name, spy)
    tc.load_summed_edition(_copy(1960, tmp_path), corrections=())
    assert calls == ["grid_problems", "_valid_corrections", "sum_problems"]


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
        problems = validate_edition(path, pins=CATALOG_PINS, corrections=others)
        t = tr.read_transcription(path)
        own = {tc._sum_label(k) for k, _ in tc._sums_of(t, correction.address)}
        assert any(p.split(":", 1)[0] in own for p in problems), problems


def test_the_outside_data_mapping_names_no_committed_year() -> None:
    assert not set(REAL_EDITIONS_OUTSIDE_DATA) & tr.TRANSCRIBED_YEARS


_DOC_HEADING = "## House Clerk transcription corrections (#786)"
_DOC_ROW = re.compile(
    r"^\| (?P<year>\d{4}) \| (?P<state>[^|]+?) \| `(?P<column>[^`]*)` \| "
    r"(?P<part>[^|]*?) \| `(?P<kind>[a-z_]+)` \| [^|]+ \| (?P<printed>[^|]+?) \| "
    r"(?P<correction>[^|]+?) \|"
)


def _catalog_lines() -> list[str]:
    """The body rows of the section's table: every line that starts ``| `` other than
    the header and the separator."""
    text = CORRECTIONS_DOC.read_text(encoding="utf-8")
    assert text.count(_DOC_HEADING) == 1
    section = text.split(_DOC_HEADING, 1)[1].split("\n## ", 1)[0]
    return [
        line
        for line in section.splitlines()
        if line.startswith("| ") and not line.startswith(("| Year ", "|-"))
    ]


def _catalog_key(c: ClerkCorrection) -> tuple[object, ...]:
    """A constant as its catalog row states it: address, kind, printed figure and
    correction."""
    printed = "empty" if c.printed is None else str(c.printed)
    if c.kind == "set":
        correction = f"set to {c.corrected}"
    elif c.kind == "differs":
        correction = f"the {c.disagrees_with} gives {c.other_figure}"
    else:
        correction = f"difference {c.difference:+d}"
    return (*c.address, c.kind, printed, correction)


def _row_key(m: re.Match[str]) -> tuple[object, ...]:
    part = m["part"].strip()
    return (
        int(m["year"]),
        m["state"],
        m["column"],
        None if part in ("", "—") else int(part),
        m["kind"],
        m["printed"].strip(),
        m["correction"].strip().replace("\u2212", "-"),
    )


def test_every_catalog_row_is_in_the_documented_form() -> None:
    lines = _catalog_lines()
    assert lines, "the section has no rows"
    assert [line for line in lines if not _DOC_ROW.match(line)] == []


def test_docs_corrections_lists_every_constant_and_no_other() -> None:
    rows = sorted(
        map(str, (_row_key(m) for m in map(_DOC_ROW.match, _catalog_lines()) if m))
    )
    assert rows == sorted(map(str, map(_catalog_key, CLERK_CORRECTIONS)))


def test_the_catalog_row_parser_reads_a_row() -> None:
    """Non-vacuity for the comparison above."""
    m = _DOC_ROW.match(
        "| 1932 | Pennsylvania | `ev` | — | `printed_mismatch` | x | 34 | "
        "difference \u22122 | y | z |"
    )
    assert m is not None
    assert (m["year"], m["state"], m["column"], m["kind"]) == (
        "1932",
        "Pennsylvania",
        "ev",
        "printed_mismatch",
    )
    assert _row_key(m) == (
        1932,
        "Pennsylvania",
        "ev",
        None,
        "printed_mismatch",
        "34",
        "difference -2",
    )


def test_a_catalog_row_in_another_form_is_caught() -> None:
    """Non-vacuity for the form check: a row without the backticked column fails."""
    assert (
        _DOC_ROW.match("| 1932 | Pennsylvania | ev | — | printed_mismatch | x |")
        is None
    )


# ------------------------------------------------------------ other years, inputs


def test_the_sums_ignore_another_years_correction(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    t = tr.read_transcription(path)
    other = _mismatch("Alabama", "dem", 501, 1, year=1964)
    assert tc.sum_problems(t, [other]) == DEM_OFF


def test_the_correction_checks_ignore_another_years_correction() -> None:
    t = tr.read_transcription(SYNTHETIC / "1960")
    other = _mismatch("Ohio", "dem", 1, 1, year=1964)
    assert tc.correction_problems(t, [other]) == []


def test_load_checked_edition_applies_no_correction_for_another_year(
    tmp_path: Path,
) -> None:
    path = _copy(1960, tmp_path)
    other = _set("Alabama", "dem", 500, 499, "column_remainder", year=1964)
    t = load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=(other,))
    assert t.rows[0].cells["dem"] == (500,)


def test_load_checked_edition_takes_any_iterable_of_corrections(
    tmp_path: Path,
) -> None:
    """The corrections are read twice (to validate, then to apply), so a generator
    must not be used up by the first read."""
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    fix = _set("Alabama", "dem", 501, 500, "column_remainder")
    t = load_checked_edition(path, pins=SYNTHETIC_PINS, corrections=(c for c in (fix,)))
    assert t.rows[0].cells["dem"] == (500,)


def test_valid_corrections_are_applied_while_the_edition_is_unfinished(
    tmp_path: Path,
) -> None:
    path = _copy(1960, tmp_path)
    _edit(path / T, *ALABAMA_DEM_501[1:])
    _edit(
        path / tr.READINGS_FILE,
        "Alaska\tdem\t1\tsecond_reading\tcandidate_list\t2\t\t\t\n",
        "",
    )
    fix = _set("Alabama", "dem", 501, 500, "column_remainder")
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=(fix,)) == [
        "1 figures have no reading status: Alaska dem part 1"
    ]


# ------------------------------------------------------- lines of a second reading


def test_a_second_reading_whose_lines_miss_the_cell_fails(tmp_path: Path) -> None:
    """D150 (1): where every line of a second reading carries a figure, the lines add
    up to the cell they read. The 1960 Alabama Others cell is 20, read as
    "Independent 15 + Scattering 5"; a misread line breaks the check, and no row or
    column sum sees it."""
    path = _copy(1960, tmp_path)
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == []
    _edit(
        path / "readings.tsv",
        "Independent 15 + Scattering 5",
        "Independent 15 + Scattering 6",
    )
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == [
        "reading 'Alabama' 'others' part 1: its lines add up to 21, not the cell's 20 "
        "(D150 (1))"
    ]


def test_lines_that_name_lines_without_figures_are_not_summed(tmp_path: Path) -> None:
    path = _copy(1960, tmp_path)
    _edit(
        path / "readings.tsv",
        "Independent 15 + Scattering 5",
        "all presidential-elector lines",
    )
    assert validate_edition(path, pins=SYNTHETIC_PINS, corrections=()) == []
