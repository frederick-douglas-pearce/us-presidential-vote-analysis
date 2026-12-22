"""Checksums and corrections for the Clerk transcriptions (E17-S8b, #786; D146).

A transcription (:mod:`usvote.transcription`, D145) records the House Clerk's national
table as printed. This module adds it up against the edition's own printed totals and
holds the corrections that are the only way past a sum that does not add up
(D137 (2), as D141 (1) and D143 (3) narrow it).

**The sums** (D146 (2)). Each is keyed by the sum, never by a cell:

- ``column``: every column's state rows (each cell's parts, an empty cell 0) against
  the ``TOTAL`` row's cell: each popular-vote column, ``total`` where printed, and each
  electoral-vote column (D146 (7));
- ``row``: in an edition that prints row totals, a state's popular-vote parts against
  its ``total`` cell (an electoral-vote cell is never in a row sum);
- ``national``: the ``TOTAL`` row's popular-vote cells against its ``total`` cell.

**The corrections** (:data:`CLERK_CORRECTIONS`, D146 (3)–(6)) name a cell by its
:class:`~usvote.transcription.CellAddress`, and come in three kinds:

- ``set`` replaces a popular-vote figure for every reader. The validator recomputes the
  corrected figure from its ``basis``, the national table's own cells, totals or note
  (D141 (1)), and refuses a constant whose figure the table does not yield.
- ``printed_mismatch`` changes no figure: a sum does not tie as printed, and the
  constant pins the difference the page shows (the figure as printed minus the figure
  the table's other cells and totals imply), so a second error in the same sum still
  fails.
- ``differs`` changes no figure and touches no sum: another printing (the candidate
  list, the recapitulation or a state section) disagrees with the national table. On a
  cell with figures it is tied to the cell's second reading, which must come from a
  different printing.

**The residual model** (D146 (2)): apply the ``set`` corrections; take each sum's
residual, computed minus printed; subtract each ``printed_mismatch``'s difference from
every sum its cell is in (added where the cell is summed, taken away where it is the
printed side); every residual must then be 0, and every ``printed_mismatch`` must name
a sum that did not tie. A sum whose printed cell is empty while a summed cell prints a
figure is reported as printing no total, and no correction clears it; a sum with both
sides empty ties.

**One entry point** for every reader that uses the figures but ``match``:
:func:`load_checked_edition` validates the structure, the sums and the corrections,
and returns the transcription with its ``set`` corrections applied. ``corrections`` is
a required argument, as ``pins`` is: the synthetic test editions carry real years.
**A second, sums-only entry point**, :func:`load_summed_edition`, is for ``python -m
usvote.clerk match`` alone within the package (#796, D151 (1)): it checks the grid and
the sums but not the readings, which ``match`` is there to complete.
``test_only_the_matcher_calls_the_sums_only_loader`` (``tests/unit/test_layering.py``)
pins its one caller.

**Top-level and stdlib-only** (D146 (1)): E17-S17's gate in the snapshot build re-runs
the sums with the corrections, and no top-level module but the composition roots may
import :mod:`usvote.clerk`. This module imports only the standard library and
:mod:`usvote.transcription` (``tests/unit/test_layering.py``). It reads
``Row.electoral_cells`` to add up the electoral-vote columns and to check the figure a
correction says the cell prints, never to supply an electoral-vote figure (D145 (5), as
D146 (7) clarifies it).
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NamedTuple, get_args

from usvote.transcription import (
    TOTAL_COLUMN,
    TOTAL_ROW,
    CellAddress,
    Pin,
    Row,
    Transcription,
    TranscriptionError,
    grid_problems,
    read_transcription,
    reading_lines,
    structural_problems,
)

CorrectionKind = Literal["set", "printed_mismatch", "differs"]
Disagreement = Literal[
    "candidate_list",
    "recapitulation",
    "state_section",
    "national_cells",
    "national_total",
    "national_note",
]
Basis = Literal["row_sum", "column_remainder", "row_remainder", "note"]

CORRECTION_KINDS: tuple[str, ...] = get_args(CorrectionKind)
DISAGREEMENTS: tuple[str, ...] = get_args(Disagreement)
BASES: tuple[str, ...] = get_args(Basis)

#: What a ``differs`` correction may say disagreed: another printing (D143 (3)).
OTHER_PRINTINGS: tuple[str, ...] = ("candidate_list", "recapitulation", "state_section")
#: What a ``printed_mismatch`` may say the figure disagreed with: the national table's
#: own cells (a total that is not their sum) or a total (a cell its total does not
#: imply).
MISMATCH_DISAGREEMENTS: tuple[str, ...] = ("national_cells", "national_total")
#: A ``set`` correction's basis fixes what it disagreed with.
BASIS_DISAGREEMENT: Mapping[str, str] = {
    "row_sum": "national_cells",
    "column_remainder": "national_total",
    "row_remainder": "national_total",
    "note": "national_note",
}
#: The bases that need a printed row total.
ROW_BASES: frozenset[str] = frozenset({"row_sum", "row_remainder"})

#: A figure printed in a note's text, thousands separators allowed.
_NOTE_FIGURE = re.compile(r"[0-9][0-9,]*")


@dataclass(frozen=True)
class ClerkCorrection:
    """One provenance-carrying correction (D146 (3)).

    ``printed`` is the national table's figure at ``address`` as transcribed, or
    ``None`` for an empty cell or a state the table has no row for. ``corrected`` and
    ``basis`` belong to ``set``; ``difference`` to ``printed_mismatch``;
    ``other_figure`` and ``other_page`` (what the other printing gives: a figure it
    prints, or the sum of its lines that match the lines of the cell's reading; and the
    page they are on) to ``differs``. ``source`` cites the edition and page;
    ``explanation`` says what the page holds; ``ruling`` names the owner ruling or
    decision, where one exists. Every constant has a row in ``docs/corrections.md``.

    A ``differs`` changes no figure and clears no sum, so it is checked for
    self-consistency only (its address, its printed figure, a reading it can stand on);
    ``test_docs_corrections_lists_every_constant_and_no_other`` (in
    ``tests/unit/test_transcription_checks.py``) pins that each one has its catalog row.
    """

    address: CellAddress
    kind: str
    disagrees_with: str
    printed: int | None
    source: str
    explanation: str
    corrected: int | None = None
    basis: str | None = None
    difference: int | None = None
    other_figure: int | None = None
    other_page: int | None = None
    ruling: str = ""


#: Every correction to a Clerk edition's national table. Each has a test (its edition
#: validates with it and, unless it is a ``differs``, fails without it on one of its own
#: sums) and a row in ``docs/corrections.md``.
CLERK_CORRECTIONS: tuple[ClerkCorrection, ...] = (
    ClerkCorrection(
        address=CellAddress(1932, "Pennsylvania", "ev"),
        kind="printed_mismatch",
        disagrees_with="national_total",
        printed=34,
        difference=-2,
        source=(
            "Statistics of the Congressional and Presidential Election of November 8, "
            "1932, national table, pp. 42-43"
        ),
        explanation=(
            "Pennsylvania's electoral-vote cell prints 34, and the column's printed "
            "total, 531, is the sum of its cells with Pennsylvania at 36; the table "
            "alone does not show which cell the difference sits in, and the spine's "
            "36 for Pennsylvania places it there (D141 (1)), as a record of the print "
            "that no module reads as an electoral-vote figure (D145 (5))."
        ),
        ruling="D146 (7)",
    ),
    # 2000 (#765, D148): the Reform column and the Colorado row cannot both tie as
    # printed, and the Republican column's printed total is 9,000 over its cells.
    ClerkCorrection(
        address=CellAddress(2000, "Colorado", "reform"),
        kind="printed_mismatch",
        disagrees_with="national_total",
        printed=10461,
        difference=-4,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 7, 2000, national table, p. 74"
        ),
        explanation=(
            "Colorado's Reform cell prints 10,461, and the state's printed total, "
            "1,741,368, is the sum of its cells with this cell at 10,465, the figure "
            "the state's candidate list (p. 10) and recapitulation (p. 11) print for "
            "the Freedom (Reform Party candidate) line; the Reform column's printed "
            "total ties with 10,461. The figure as printed stands (D141 (1)). The −4 "
            "counts in the Reform column too, where the TOTAL row's Reform constant "
            "cancels it."
        ),
        ruling="D148",
    ),
    ClerkCorrection(
        address=CellAddress(2000, TOTAL_ROW, "reform"),
        kind="printed_mismatch",
        disagrees_with="national_total",
        printed=323930,
        difference=-4,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 7, 2000, national table, p. 75"
        ),
        explanation=(
            "The Reform column's printed total, 323,930, ties with its cells as "
            "printed. The grand total, 105,594,024, is the sum of the state totals, so "
            "it counts Colorado's Reform at 10,465; against it this total is 4 under. "
            "The Colorado constant's −4 in the Reform column cancels this one's, and "
            "this one carries Colorado's 4 into the national sum."
        ),
        ruling="D148",
    ),
    ClerkCorrection(
        address=CellAddress(2000, TOTAL_ROW, "rep"),
        kind="printed_mismatch",
        disagrees_with="national_cells",
        printed=50465169,
        difference=9000,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 7, 2000, national table, p. 75"
        ),
        explanation=(
            "The Republican column's printed total, 50,465,169, is 9,000 more than the "
            "sum of its state cells, 50,456,169; the grand total, 105,594,024, is the "
            "sum of the state totals, which do not carry the 9,000."
        ),
        ruling="D148",
    ),
    # 2008 (#765, D148): other printings of the same edition that disagree with the
    # national table, whose figures stand.
    ClerkCorrection(
        address=CellAddress(2008, "Indiana", "other"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=1201,
        other_figure=11201,
        other_page=23,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 4, 2008, national table, p. 72"
        ),
        explanation=(
            "Indiana's candidate list prints a Write-in line of 11,201; the "
            "recapitulation (p. 24) and the national table print 1,201, and the "
            "national table's row ties with its printed total."
        ),
        ruling="D148",
    ),
    ClerkCorrection(
        address=CellAddress(2008, "New York", "dem"),
        kind="differs",
        disagrees_with="recapitulation",
        printed=4804945,
        other_figure=4804935,
        other_page=50,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 4, 2008, national table, p. 72"
        ),
        explanation=(
            "The national table's Democratic cell, 4,804,945, is the candidate list's "
            "Democratic 4,645,332 and Working Families 159,613 lines (p. 46); the "
            "recapitulation prints the Democratic line as 4,645,322, so its same two "
            "lines sum to 4,804,935."
        ),
        ruling="D148",
    ),
    ClerkCorrection(
        address=CellAddress(2008, "New York", "other"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=85539,
        other_figure=85403,
        other_page=46,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 4, 2008, national table, p. 72"
        ),
        explanation=(
            "The candidate list's Blank/Scattering 84,701 and Write-in 702 lines sum "
            "to 85,403, and the recapitulation (p. 50) prints the same two figures; "
            "the national table prints 85,539, and its row ties with its printed total "
            "7,722,155. No other printing agrees with the national table, so the "
            "cell's reading is a named single (D148, amending D146 (5))."
        ),
        ruling="D148",
    ),
    ClerkCorrection(
        address=CellAddress(2008, "North Carolina", "other"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=None,
        other_figure=12494,
        other_page=51,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 4, 2008, national table, p. 72"
        ),
        explanation=(
            "The national table leaves North Carolina's Other cell empty, and its "
            "printed total, 4,298,357, is the sum of its other cells; the candidate "
            "list and the recapitulation (p. 52) print a Write-in line of 12,494."
        ),
        ruling="D148",
    ),
    # 1976 (#766, D150): Colorado's printed total is one under its cells, and the
    # Anderson and Maddox column totals carry Arkansas's 389 in the other column.
    ClerkCorrection(
        address=CellAddress(1976, "Colorado", "total"),
        kind="printed_mismatch",
        disagrees_with="national_cells",
        printed=1081439,
        difference=-1,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Colorado's printed total, 1,081,439, is one under the sum of its "
            "cells, 1,081,440. The candidate list (p. 7) prints the same eight "
            "lines, and the recapitulation (p. 8) prints the same total, 1,081,439. "
            "The −1 counts in the Total column too, where the TOTAL row's total "
            "constant cancels it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, TOTAL_ROW, "total"),
        kind="printed_mismatch",
        disagrees_with="national_cells",
        printed=81603346,
        difference=-1,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 57"
        ),
        explanation=(
            "The grand total, 81,603,346, is the sum of the state totals as "
            "printed, so it carries Colorado's printed total; the TOTAL row's "
            "popular-vote cells sum to 81,603,347. This constant carries Colorado's "
            "−1 into the national sum and cancels it in the Total column."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, TOTAL_ROW, "anderson"),
        kind="printed_mismatch",
        disagrees_with="national_cells",
        printed=152513,
        difference=389,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 57"
        ),
        explanation=(
            "The Anderson column's printed total, 152,513, is 389 more than the sum "
            "of its cells, 152,124. Arkansas's 389 is printed in the Maddox column "
            "(p. 56), and Arkansas's candidate list (p. 4) and recapitulation (p. "
            "4) print it as American Independent, Maddox's line; the Anderson and "
            "Maddox column totals count it under Anderson. The figure stands where "
            "it is printed."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, TOTAL_ROW, "maddox"),
        kind="printed_mismatch",
        disagrees_with="national_cells",
        printed=168264,
        difference=-389,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 57"
        ),
        explanation=(
            "The Maddox column's printed total, 168,264, is 389 less than the sum "
            "of its cells, 168,653, which include Arkansas's 389 (see the Anderson "
            "column's constant)."
        ),
        ruling="D150",
    ),
    # 1976 (#766, D150): other printings of the same edition that differ from the
    # national table, whose figures stand.
    ClerkCorrection(
        address=CellAddress(1976, "Indiana", "ford"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=1185958,
        other_figure=1183958,
        other_page=15,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Indiana's candidate list prints the Republican line as 1,183,958; the "
            "recapitulation (p. 16) and the national table print 1,185,958, and the "
            "national table's row ties with its printed total."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "carter"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=619931,
        other_figure=619937,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Democratic line as 619,937; the "
            "recapitulation (p. 17) and the national table print 619,931. The "
            "candidate list's lines sum to 1,279,309; the recapitulation and the "
            "national table print a total of 1,279,306, and the national table's "
            "row ties with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "ford"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=632863,
        other_figure=632864,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Republican line as 632,864; the "
            "recapitulation (p. 17) and the national table print 632,863. The "
            "candidate list's lines sum to 1,279,309; the recapitulation and the "
            "national table print a total of 1,279,306, and the national table's "
            "row ties with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "macbride"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=1452,
        other_figure=1454,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Libertarian line as 1,454; the "
            "recapitulation (p. 17) and the national table print 1,452. The "
            "candidate list's lines sum to 1,279,309; the recapitulation and the "
            "national table print a total of 1,279,306, and the national table's "
            "row ties with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "mccarthy"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=20051,
        other_figure=20057,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Independent line as 20,057; the "
            "recapitulation (p. 17) and the national table print 20,051. The "
            "candidate list's lines sum to 1,279,309; the recapitulation and the "
            "national table print a total of 1,279,306, and the national table's "
            "row ties with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "camejo"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=267,
        other_figure=262,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Socialist Workers line as 262; the "
            "recapitulation (p. 17) and the national table print 267. The candidate "
            "list's lines sum to 1,279,309; the recapitulation and the national "
            "table print a total of 1,279,306, and the national table's row ties "
            "with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "hall"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=554,
        other_figure=551,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Communist line as 551; the "
            "recapitulation (p. 17) and the national table print 554. The candidate "
            "list's lines sum to 1,279,309; the recapitulation and the national "
            "table print a total of 1,279,306, and the national table's row ties "
            "with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "anderson"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=3040,
        other_figure=3041,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the American Party of Iowa line as 3,041; "
            "the recapitulation (p. 17) and the national table print 3,040. The "
            "candidate list's lines sum to 1,279,309; the recapitulation and the "
            "national table print a total of 1,279,306, and the national table's "
            "row ties with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "levin"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=167,
        other_figure=160,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Socialist Labor line as 160; the "
            "recapitulation (p. 17) and the national table print 167. The candidate "
            "list's lines sum to 1,279,309; the recapitulation and the national "
            "table print a total of 1,279,306, and the national table's row ties "
            "with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "zeidler"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=234,
        other_figure=233,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Socialist U.S.A. line as 233; the "
            "recapitulation (p. 17) and the national table print 234. The candidate "
            "list's lines sum to 1,279,309; the recapitulation and the national "
            "table print a total of 1,279,306, and the national table's row ties "
            "with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Iowa", "other"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=506,
        other_figure=509,
        other_page=16,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Iowa's candidate list prints the Scattering line as 509; the "
            "recapitulation (p. 17) and the national table print 506. The candidate "
            "list's lines sum to 1,279,309; the recapitulation and the national "
            "table print a total of 1,279,306, and the national table's row ties "
            "with it."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Mississippi", "macbride"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=2609,
        other_figure=2606,
        other_page=26,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Mississippi's candidate list prints the Libertarian line as 2,606; the "
            "recapitulation (p. 26) and the national table print 2,609, and the "
            "national table's row ties with its printed total."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Nebraska", "ford"),
        kind="differs",
        disagrees_with="recapitulation",
        printed=359219,
        other_figure=359217,
        other_page=28,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Nebraska's recapitulation prints the Republican line as 359,217 and "
            "the Libertarian line as 1,146, and its printed total, 606,749, is the "
            "sum of the candidate list's lines (p. 28), which print 359,219 and "
            "1,476, as the national table does."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Nebraska", "macbride"),
        kind="differs",
        disagrees_with="recapitulation",
        printed=1476,
        other_figure=1146,
        other_page=28,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 56"
        ),
        explanation=(
            "Nebraska's recapitulation prints the Libertarian line as 1,146; the "
            "candidate list (p. 28) and the national table print 1,476 (see the "
            "Republican constant)."
        ),
        ruling="D150",
    ),
    ClerkCorrection(
        address=CellAddress(1976, "Washington", "anderson"),
        kind="differs",
        disagrees_with="candidate_list",
        printed=5046,
        other_figure=1046,
        other_page=52,
        source=(
            "Statistics of the Presidential and Congressional Election of "
            "November 2, 1976, national table, p. 57"
        ),
        explanation=(
            "Washington's candidate list prints the American Constitution line as "
            "1,046 and an Others line of 5,482; the recapitulation's note on its "
            "Others cell (p. 52) gives the American Constitution party 5,046, as "
            "the national table does. The list's two lines and the table's "
            "Anderson, Wright and Zeidler cells both sum to 6,528."
        ),
        ruling="D150",
    ),
)


# ------------------------------------------------------------------------ helpers


def _label(c: ClerkCorrection) -> str:
    a = c.address
    part = "" if a.part is None else f" part {a.part}"
    return f"correction {a.year} {a.state!r} {a.column_id!r}{part}"


def _kinds(t: Transcription) -> dict[str, str]:
    """``column_id`` -> ``popular``, ``electoral`` or ``total``."""
    kinds = {c.column_id: c.vote_kind for c in t.columns}
    if t.has_total_column:
        kinds[TOTAL_COLUMN] = "total"
    return kinds


def _all_rows(t: Transcription) -> tuple[Row, ...]:
    return (*t.rows, t.total_row)


def _cell(row: Row, column_id: str) -> tuple[int, ...]:
    if column_id in row.cells:
        return tuple(row.cells[column_id])
    return tuple(row.electoral_cells[column_id])


def _row(t: Transcription, state: str) -> Row | None:
    return next((r for r in _all_rows(t) if r.state == state), None)


def _popular(t: Transcription) -> list[str]:
    return [c.column_id for c in t.columns if c.vote_kind == "popular"]


def _note_figures(text: str) -> set[int]:
    return {int(m.replace(",", "")) for m in _NOTE_FIGURE.findall(text)}


# ------------------------------------------------------------- correction checks


def correction_shape_problems(c: ClerkCorrection) -> list[str]:
    """The problems with one constant that need no edition to see."""
    label = _label(c)
    problems: list[str] = []
    if c.kind not in CORRECTION_KINDS:
        return [f"{label}: kind {c.kind!r} not in {CORRECTION_KINDS}"]
    if c.disagrees_with not in DISAGREEMENTS:
        problems.append(
            f"{label}: disagrees_with {c.disagrees_with!r} not in {DISAGREEMENTS}"
        )
    if not c.source.strip() or not c.explanation.strip():
        problems.append(f"{label}: source or explanation empty")
    if c.address.part is not None and c.address.part < 1:
        problems.append(f"{label}: part {c.address.part} is not 1 or more")
    if not c.address.column_id and c.kind != "differs":
        problems.append(f"{label}: only a differs correction may name a whole row")
    if not c.address.column_id and c.address.part is not None:
        problems.append(f"{label}: a whole-row correction names no part")
    fields = {
        "corrected": c.corrected,
        "basis": c.basis,
        "difference": c.difference,
        "other_figure": c.other_figure,
        "other_page": c.other_page,
    }
    allowed = {
        "set": {"corrected", "basis"},
        "printed_mismatch": {"difference"},
        "differs": {"other_figure", "other_page"},
    }[c.kind]
    missing = sorted(k for k in allowed if fields[k] is None)
    extra = sorted(k for k, v in fields.items() if k not in allowed and v is not None)
    if missing or extra:
        problems.append(f"{label}: a {c.kind} needs {missing} and takes no {extra}")
        return problems
    if c.kind == "set":
        if c.basis not in BASES:
            problems.append(f"{label}: basis {c.basis!r} not in {BASES}")
        elif c.disagrees_with != BASIS_DISAGREEMENT[c.basis]:
            problems.append(
                f"{label}: a {c.basis} correction disagrees with "
                f"{BASIS_DISAGREEMENT[c.basis]}, not {c.disagrees_with}"
            )
        if c.corrected == c.printed:
            problems.append(f"{label}: corrected equals printed")
    elif c.kind == "printed_mismatch":
        if c.disagrees_with not in MISMATCH_DISAGREEMENTS:
            problems.append(
                f"{label}: a printed_mismatch disagrees with one of "
                f"{MISMATCH_DISAGREEMENTS}, not {c.disagrees_with}"
            )
        if c.difference == 0:
            problems.append(f"{label}: a difference of 0 is no mismatch")
    else:
        if c.disagrees_with not in OTHER_PRINTINGS:
            problems.append(
                f"{label}: a differs correction disagrees with one of "
                f"{OTHER_PRINTINGS}, not {c.disagrees_with}"
            )
        if c.other_page is not None and c.other_page < 1:
            problems.append(f"{label}: other_page {c.other_page} is not a page")
    return problems


def _figure(t: Transcription, c: ClerkCorrection) -> tuple[int | None, str | None]:
    """The transcribed figure at ``c.address``, or a problem when it names none."""
    a = c.address
    label = _label(c)
    if not a.column_id:
        if _row(t, a.state) is not None:
            return None, f"{label}: the national table has a row for this state"
        return None, None
    row = _row(t, a.state)
    if row is None:
        return None, f"{label}: no such row"
    if a.column_id not in _kinds(t):
        return None, f"{label}: no such column"
    parts = _cell(row, a.column_id)
    if a.part is None:
        if len(parts) > 1:
            return None, f"{label}: the cell prints {len(parts)} figures; name a part"
        return (parts[0] if parts else None), None
    if len(parts) < 2:
        return None, f"{label}: a part names a figure of a cell printing more than one"
    if not 1 <= a.part <= len(parts):
        return None, f"{label}: the cell has no part {a.part}"
    return parts[a.part - 1], None


def _set_problems(
    t: Transcription, c: ClerkCorrection, figure: int | None
) -> list[str]:
    a = c.address
    label = _label(c)
    kind = _kinds(t)[a.column_id]
    if kind == "electoral":
        return [f"{label}: a set may not name an electoral-vote cell (D145 (5))"]
    if a.state == TOTAL_ROW:
        return [f"{label}: a set may not name the {TOTAL_ROW} row"]
    if figure is None:
        return [f"{label}: a set may not name an empty cell (D141 (1))"]
    assert c.basis is not None and c.corrected is not None
    if c.basis in ROW_BASES and not t.has_total_column:
        return [f"{label}: a {c.basis} correction needs a printed total column"]
    row = _row(t, a.state)
    assert row is not None
    parts = _cell(row, a.column_id)
    index = (a.part or 1) - 1
    others_in_cell = sum(parts) - parts[index]
    expected: int | None
    if c.basis == "row_sum":
        if a.column_id != TOTAL_COLUMN:
            return [f"{label}: a row_sum corrects the total column only"]
        expected = sum(sum(row.cells[p]) for p in _popular(t))
    elif c.basis == "row_remainder":
        if kind != "popular":
            return [f"{label}: a row_remainder corrects a popular-vote cell only"]
        row_others = sum(sum(row.cells[p]) for p in _popular(t) if p != a.column_id)
        expected = sum(row.cells[TOTAL_COLUMN]) - row_others - others_in_cell
    elif c.basis == "column_remainder":
        column_others = sum(
            sum(r.cells[a.column_id]) for r in t.rows if r.state != a.state
        )
        printed_total = sum(t.total_row.cells[a.column_id])
        expected = printed_total - column_others - others_in_cell
    else:
        notes = [
            n
            for n in t.notes
            if n.state == a.state
            and n.locus == "cell"
            and n.column_id == a.column_id
            and n.part in (None, a.part)
        ]
        if not any(c.corrected in _note_figures(n.text) for n in notes):
            return [f"{label}: no note on the cell prints {c.corrected}"]
        return []
    if expected != c.corrected:
        return [f"{label}: its {c.basis} gives {expected}, not {c.corrected}"]
    return []


def _differs_problems(
    t: Transcription, c: ClerkCorrection, figure: int | None
) -> list[str]:
    a = c.address
    label = _label(c)
    if a.state == TOTAL_ROW:
        return [f"{label}: a differs names a state row, not the {TOTAL_ROW} row"]
    if figure is None:
        return []
    problems: list[str] = []
    if c.other_figure == figure:
        problems.append(f"{label}: other_figure equals the national table's figure")
    reading = next(
        (
            g
            for g in t.readings
            if (g.state, g.column_id, g.part) == (a.state, a.column_id, a.part or 1)
        ),
        None,
    )
    # D148 amends D146 (5): where no other printing agrees with the national
    # table, the cell's reading is a named single, and a differs still records the
    # disagreement (naming one printing; its explanation names the other). A single
    # reading names no printing (``transcription._check_readings`` refuses one that
    # does), so the same-printing refusal below can only fire on a second reading.
    if reading is None or reading.status not in ("second_reading", "single"):
        problems.append(
            f"{label}: the cell has no second reading or named single reading to "
            "tie it to"
        )
    elif reading.printing == c.disagrees_with:
        problems.append(
            f"{label}: the cell's second reading is the {reading.printing} "
            "the correction says disagrees"
        )
    return problems


def _correction_problems(t: Transcription, c: ClerkCorrection) -> list[str]:
    """The problems with one constant against its edition."""
    shape = correction_shape_problems(c)
    if shape:
        return shape
    figure, problem = _figure(t, c)
    if problem:
        return [problem]
    if c.printed != figure:
        return [f"{_label(c)}: printed is {c.printed}, the transcription has {figure}"]
    if c.kind == "set":
        return _set_problems(t, c, figure)
    if c.kind == "differs":
        return _differs_problems(t, c, figure)
    if figure is None:
        return [f"{_label(c)}: a printed_mismatch may not name an empty cell"]
    return []


def correction_problems(
    t: Transcription, corrections: Iterable[ClerkCorrection]
) -> list[str]:
    """Every problem with the corrections for ``t``'s year (others are ignored)."""
    mine = [c for c in corrections if c.address.year == t.edition.year]
    problems: list[str] = []
    seen: set[CellAddress] = set()
    for c in mine:
        if c.address in seen:
            problems.append(f"{_label(c)}: named twice")
        seen.add(c.address)
        problems.extend(_correction_problems(t, c))
    return problems


# ------------------------------------------------------------------------- sums


def _apply_sets(t: Transcription, sets: Sequence[ClerkCorrection]) -> Transcription:
    by_row: dict[str, list[ClerkCorrection]] = {}
    for c in sets:
        by_row.setdefault(c.address.state, []).append(c)
    rows: list[Row] = []
    for r in t.rows:
        if r.state not in by_row:
            rows.append(r)
            continue
        cells = {k: tuple(v) for k, v in r.cells.items()}
        for c in by_row[r.state]:
            assert c.corrected is not None
            parts = list(cells[c.address.column_id])
            parts[(c.address.part or 1) - 1] = c.corrected
            cells[c.address.column_id] = tuple(parts)
        rows.append(dataclasses.replace(r, cells=cells))
    return dataclasses.replace(t, rows=tuple(rows))


#: A sum's key: (``column``, column_id), (``row``, state) or (``national``, "").
SumKey = tuple[str, str]


def _sum_label(key: SumKey) -> str:
    kind, name = key
    return "national total" if kind == "national" else f"{kind} {name!r}"


class _Sum(NamedTuple):
    """One sum: the summed figures' total, the printed total (``None`` where the
    printed cell is empty) and whether any summed cell prints a figure."""

    computed: int
    printed: int | None
    summed_any: bool

    @property
    def ties(self) -> bool:
        if self.printed is None:
            return not self.summed_any
        return self.computed == self.printed


def _printed(parts: Sequence[int]) -> int | None:
    return sum(parts) if parts else None


def _sums(t: Transcription) -> dict[SumKey, _Sum]:
    """Every sum, in reporting order."""
    out: dict[SumKey, _Sum] = {}
    ids = [c.column_id for c in t.columns]
    if t.has_total_column:
        ids.append(TOTAL_COLUMN)
    for column_id in ids:
        cells = [_cell(r, column_id) for r in t.rows]
        out[("column", column_id)] = _Sum(
            sum(sum(p) for p in cells),
            _printed(_cell(t.total_row, column_id)),
            any(cells),
        )
    if t.has_total_column:
        popular = _popular(t)
        for r in _all_rows(t):
            cells = [r.cells[p] for p in popular]
            key: SumKey = ("national", "") if r.state == TOTAL_ROW else ("row", r.state)
            out[key] = _Sum(
                sum(sum(p) for p in cells),
                _printed(r.cells[TOTAL_COLUMN]),
                any(cells),
            )
    return out


def _sums_of(t: Transcription, address: CellAddress) -> list[tuple[SumKey, int]]:
    """The sums a cell is in, each with +1 where it is summed and -1 where it is the
    printed side."""
    kind = _kinds(t)[address.column_id]
    if address.state == TOTAL_ROW:
        out: list[tuple[SumKey, int]] = [(("column", address.column_id), -1)]
        if kind == "popular" and t.has_total_column:
            out.append((("national", ""), +1))
        elif kind == "total":
            out.append((("national", ""), -1))
        return out
    out = [(("column", address.column_id), +1)]
    if kind == "popular" and t.has_total_column:
        out.append((("row", address.state), +1))
    elif kind == "total":
        out.append((("row", address.state), -1))
    return out


def sum_problems(t: Transcription, corrections: Iterable[ClerkCorrection]) -> list[str]:
    """Every sum that does not add up once ``corrections`` (assumed valid, for ``t``'s
    year) are applied, and every ``printed_mismatch`` that names no failing sum."""
    mine = [c for c in corrections if c.address.year == t.edition.year]
    corrected = _apply_sets(t, [c for c in mine if c.kind == "set"])
    sums = _sums(corrected)
    accounted: dict[SumKey, int] = {}
    stale: list[str] = []
    for c in mine:
        if c.kind != "printed_mismatch":
            continue
        assert c.difference is not None
        touched = _sums_of(corrected, c.address)
        if all(sums[k].ties for k, _ in touched):
            stale.append(f"{_label(c)}: names no sum that fails to add up")
            continue
        for k, sign in touched:
            accounted[k] = accounted.get(k, 0) + sign * c.difference
    problems: list[str] = []
    for key, (computed, printed, summed_any) in sums.items():
        if printed is None:
            if summed_any:
                problems.append(
                    f"{_sum_label(key)}: the figures sum to {computed}, and the "
                    "edition prints no total"
                )
            continue
        remaining = computed - printed - accounted.get(key, 0)
        if remaining:
            text = (
                f"{_sum_label(key)}: the figures sum to {computed}, the edition "
                f"prints {printed}"
            )
            if key in accounted:
                text += f"; {remaining:+d} remains after the corrections naming it"
            else:
                text += f" ({remaining:+d})"
            problems.append(text)
    return problems + stale


# ---------------------------------------------------------------- entry points


def lines_problems(
    t: Transcription, corrections: Iterable[ClerkCorrection]
) -> list[str]:
    """Every second reading whose ``lines`` all carry a figure and do not add up to
    the cell they read, its ``set`` corrections applied (D150 (1)). A free-text
    ``lines`` ("all 7 presidential-elector lines") names lines without summing them
    and is not checked."""
    mine = [c for c in corrections if c.address.year == t.edition.year]
    corrected = _apply_sets(t, [c for c in mine if c.kind == "set"])
    figures = {
        (r.state, column_id, i): figure
        for r in corrected.rows
        for column_id, parts in r.cells.items()
        for i, figure in enumerate(parts, start=1)
    }
    problems: list[str] = []
    for g in corrected.readings:
        if g.status != "second_reading" or not g.lines.strip():
            continue
        _, total = reading_lines(g.lines)
        figure = figures.get((g.state, g.column_id, g.part))
        if total is not None and figure is not None and total != figure:
            problems.append(
                f"reading {g.state!r} {g.column_id!r} part {g.part}: its lines add up "
                f"to {total}, not the cell's {figure} (D150 (1))"
            )
    return problems


def _valid_corrections(
    t: Transcription, corrections: Iterable[ClerkCorrection]
) -> list[ClerkCorrection]:
    """The corrections for ``t``'s year that are themselves valid against ``t``: the
    ones :func:`validate_edition` applies to the sums."""
    return [
        c
        for c in corrections
        if c.address.year == t.edition.year and not _correction_problems(t, c)
    ]


def validate_edition(
    path: Path,
    *,
    pins: Mapping[int, Pin],
    corrections: Iterable[ClerkCorrection],
) -> list[str]:
    """Every problem with the edition at ``path``: structure, sums, corrections and
    second readings whose lines do not add up to their cell; empty when it is well
    formed and adds up.

    The sums run once ``columns.tsv`` and ``table.tsv`` are structurally clean, so a
    transcriber sees the arithmetic before the rest is finished; then only the
    corrections that are themselves valid are applied. The corrections' own problems
    are reported once the whole edition is structurally clean.
    """
    try:
        t = read_transcription(path)
    except TranscriptionError as e:
        return [str(e)]
    structural = structural_problems(t, pins=pins)
    if grid_problems(t):
        return structural
    mine = [c for c in corrections if c.address.year == t.edition.year]
    valid = _valid_corrections(t, mine)
    if structural:
        return [*structural, *sum_problems(t, valid)]
    return [
        *correction_problems(t, mine),
        *sum_problems(t, valid),
        *lines_problems(t, valid),
    ]


def load_checked_edition(
    path: Path,
    *,
    pins: Mapping[int, Pin],
    corrections: Iterable[ClerkCorrection],
) -> Transcription:
    """Validate the edition at ``path`` (:func:`validate_edition`) and return it with
    its ``set`` corrections applied: the one way a reader of the figures gets them.
    Raises :class:`~usvote.transcription.TranscriptionError` listing every problem."""
    corrections = tuple(corrections)
    problems = validate_edition(path, pins=pins, corrections=corrections)
    if problems:
        raise TranscriptionError(
            f"{path}: {len(problems)} problems:\n"
            + "\n".join(f"- {p}" for p in problems)
        )
    t = read_transcription(path)
    sets = [
        c for c in corrections if c.address.year == t.edition.year and c.kind == "set"
    ]
    return _apply_sets(t, sets)


class SummedEdition(NamedTuple):
    """What :func:`load_summed_edition` returns: the transcription with its ``set``
    corrections applied, and those corrections, so a caller can name each corrected cell
    without filtering the constants again."""

    transcription: Transcription
    applied_sets: tuple[ClerkCorrection, ...]


def load_summed_edition(
    path: Path, *, corrections: Iterable[ClerkCorrection]
) -> SummedEdition:
    """Read the edition at ``path`` and check only its grid and its sums: the sums-only
    entry point for ``python -m usvote.clerk match`` (#796, D151), the one caller
    ``tests/unit/test_layering.py`` allows.

    :func:`load_checked_edition` refuses an edition whose readings are incomplete, which
    is the state ``match`` is run on. This one refuses a structural problem in
    ``columns.tsv`` or ``table.tsv`` (:func:`~usvote.transcription.grid_problems`) and a
    sum that fails once the valid corrections are applied (:func:`sum_problems`, with
    :func:`validate_edition`'s filter), and returns the transcription with its ``set``
    corrections applied and its readings as they stand. Every file must still read:
    :func:`~usvote.transcription.read_transcription` refuses a missing file, a wrong
    header or a non-numeric field, raising on the first. The structural checks of the
    edition's metadata, notes and readings are not run. A grid or sum problem raises
    :class:`~usvote.transcription.TranscriptionError` listing every such problem.
    """
    t = read_transcription(path)
    problems = grid_problems(t)
    if not problems:
        valid = _valid_corrections(t, corrections)
        problems = sum_problems(t, valid)
    if problems:
        raise TranscriptionError(
            f"{path}: {len(problems)} problems:\n"
            + "\n".join(f"- {p}" for p in problems)
        )
    sets = tuple(c for c in valid if c.kind == "set")
    return SummedEdition(_apply_sets(t, sets), sets)
