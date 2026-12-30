"""``usvote.clerk.match``: blind readers' readings matched to a scanned edition (#796).

Offline: every edition here is synthetic, written to ``tmp_path`` by :func:`_edition`,
and every reader file is written by :func:`_readers`. No Clerk scan or reader output is
read; the real-edition replay (#796's PR body) is a local run. The committed editions
are read only by the round-trip test, which re-writes each ``readings.tsv`` unchanged.
"""

from __future__ import annotations

import hashlib
import random
import shutil
import stat
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from usvote.clerk import match as m
from usvote.clerk.sources import CLERK_EDITIONS
from usvote.transcription import (
    PRINTINGS,
    TRANSCRIBED_YEARS,
    CellAddress,
    Pin,
    edition_dir,
    pins_from_catalog,
)
from usvote.transcription_checks import CLERK_CORRECTIONS, ClerkCorrection
from usvote.transcription_rulings import (
    CLERK_CREDITED_LINES,
    CLERK_MIT_DECIDED_DROPS,
    CreditedLine,
    DecidedDrop,
)

REPO = Path(__file__).resolve().parents[2]
SYNTHETIC_1960 = (
    REPO / "tests" / "fixtures" / "clerk" / "editions" / "synthetic" / "1960"
)
YEAR = 1960
PINS = {YEAR: Pin("a" * 64, "https://clerk.house.gov/synthetic/1960.pdf", 10)}

#: (column_id, heading, party_printed, candidate) of a party-column edition.
PARTY = (
    ("dem", "Democrat", "Democrat", ""),
    ("rep", "Republican", "Republican", ""),
    ("lib", "Libertarian", "Libertarian", ""),
    ("other", "Other", "", ""),
    ("writein", "Write-in", "", ""),
)
#: A candidate-column edition: headings print surnames and no party.
CANDIDATE = (
    ("doe", "Doe", "", "John Doe"),
    ("roe", "Roe", "", "Richard Roe"),
    ("other", "Other", "", ""),
)
CL = "candidate_list"
RC = "recapitulation"
FN = "footnote"

Rows = Sequence[tuple[str, Mapping[str, str]]]
ReaderLine = tuple[str, str, int, str, str, str]


def _edition(
    tmp_path: Path,
    rows: Rows,
    *,
    columns: Sequence[tuple[str, str, str, str]] = PARTY,
    column_type: str = "party",
    readings: Iterable[str] = (),
    totals: Mapping[str, int] | None = None,
) -> Path:
    """A synthetic edition: ``rows`` maps each state to its popular-vote cells (a cell
    may hold ``a;b``); the row and column totals are computed unless ``totals``
    overrides a row's printed total."""
    path = tmp_path / "edition"
    path.mkdir()
    edition = (SYNTHETIC_1960 / "edition.tsv").read_text(encoding="utf-8")
    (path / "edition.tsv").write_text(
        edition.replace("column_type\tparty", f"column_type\t{column_type}"),
        encoding="utf-8",
    )
    ids = [c[0] for c in columns]
    (path / "columns.tsv").write_text(
        "column_id\theading\tpage\tvote_kind\tparty_printed\tcandidate\tev_column_id\n"
        + "".join(f"{c}\t{h}\t5\tpopular\t{p}\t{n}\t\n" for c, h, p, n in columns),
        encoding="utf-8",
    )

    def figures(cell: str) -> int:
        return sum(int(x) for x in cell.split(";")) if cell else 0

    lines = ["\t".join(["state", "state_printed", "page", *ids, "total"])]
    sums = dict.fromkeys(ids, 0)
    grand = 0
    for state, cells in rows:
        row_total = sum(figures(cells.get(c, "")) for c in ids)
        printed = (totals or {}).get(state, row_total)
        for c in ids:
            sums[c] += figures(cells.get(c, ""))
        grand += printed
        lines.append(
            "\t".join([state, "", "5", *(cells.get(c, "") for c in ids), str(printed)])
        )
    lines.append(
        "\t".join(["TOTAL", "", "5", *(str(sums[c]) if sums[c] else "" for c in ids)])
        + f"\t{grand}"
    )
    (path / "table.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (path / "notes.tsv").write_text(
        "marker\tstate\tlocus\tcolumn_id\tpart\ttext\tpage\n", encoding="utf-8"
    )
    (path / "readings.tsv").write_text(
        "\t".join(m.READINGS_HEADER) + "\n" + "".join(f"{r}\n" for r in readings),
        encoding="utf-8",
    )
    return path


def _readers(tmp_path: Path, files: Mapping[str, Sequence[ReaderLine]]) -> list[Path]:
    out = tmp_path / "readers"
    out.mkdir(exist_ok=True)
    paths = []
    for name, rows in files.items():
        p = out / name
        p.write_text(
            "\t".join(m.READER_HEADER)
            + "\n"
            + "".join("\t".join(str(v) for v in r) + "\n" for r in rows),
            encoding="utf-8",
        )
        paths.append(p)
    return paths


def _match(
    edition: Path,
    readers: Sequence[Path],
    *,
    corrections: Iterable[ClerkCorrection] = (),
    credited: Iterable[CreditedLine] = (),
    drops: Iterable[DecidedDrop] = (),
    aliases: Path | None = None,
    fusion: bool = False,
) -> m.MatchResult:
    return m.match_edition(
        edition,
        readers,
        pins=PINS,
        corrections=corrections,
        credited=credited,
        drops=drops,
        aliases=aliases,
        fusion=fusion,
    )


def _rows(result: m.MatchResult) -> dict[tuple[str, str], tuple[str, ...]]:
    assert not result.refusal, result.refusal
    return {
        (g.state, g.column_id): (g.status, g.printing, str(g.printing_page), g.lines)
        for g in result.rows
    }


def _review(result: m.MatchResult) -> dict[tuple[str, str], str]:
    return {(r.state, r.column_id): r.reason for r in result.review}


def _aliases(tmp_path: Path, rows: Sequence[tuple[str, str, str]]) -> Path:
    p = tmp_path / "aliases.tsv"
    p.write_text(
        "state\tlabel\tcolumn_id\n" + "".join("\t".join(r) + "\n" for r in rows),
        encoding="utf-8",
    )
    return p


ONE = [("Alabama", {"dem": "500", "rep": "300", "lib": "20"})]


def _line(
    state: str, printing: str, page: int, label: str, figure: Any = ""
) -> ReaderLine:
    return (state, printing, page, label, str(figure), "")


# -------------------------------------------------------------- the constants


def test_the_match_printings_are_a_subset_of_the_format_s_printings() -> None:
    assert m.MATCH_PRINTINGS == ("candidate_list", "recapitulation")
    assert set(m.MATCH_PRINTINGS) <= set(PRINTINGS)


def test_the_reader_format_and_the_catch_all_headings_are_pinned() -> None:
    """D151's contract with #819's skill, and the closed catch-all set."""
    assert m.READER_HEADER == (
        "state",
        "printing",
        "page",
        "label",
        "figure",
        "unclear",
    )
    assert m.READER_PRINTINGS == ("candidate_list", "recapitulation", "footnote")
    assert frozenset(
        {"other", "others", "other parties", "scattering", "all others", "writein",
         "writeins"}
    ) == m.CATCH_ALL_HEADINGS  # fmt: skip
    assert {m.norm_label(h) for h in m.CATCH_ALL_HEADINGS} == m.CATCH_ALL_HEADINGS


# ------------------------------------------------------------------ labels


@pytest.mark.parametrize(
    ("label", "normalized"),
    [
        ("Demo-crat", "democrat"),
        ("Inde-pend-ent", "independent"),
        ("Social- ist Labor", "socialist labor"),
        ("Right-to-Life", "righttolife"),
        ("Independent (Anderson) 1", "independent (anderson)"),
        ("Independent (MacBride)1", "independent (macbride)"),
        ("Socialist U.S.A.", "socialist u.s.a"),
        ("  Peace   and Freedom ", "peace and freedom"),
        ("Women’s Equality", "women's equality"),
        ("Total *", "total"),
    ],
)
def test_labels_normalize_as_d151_states(label: str, normalized: str) -> None:
    assert m.norm_label(label) == normalized


# --------------------------------------------------------------- the rules


def test_a_single_agreeing_line_is_a_second_reading_from_the_candidate_list(
    tmp_path: Path,
) -> None:
    ed = _edition(tmp_path, ONE)
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 3, "Republican", 300),
                _line("Alabama", RC, 4, "Democrat", 500),
                _line("Alabama", RC, 4, "Libertarian", 20),
                _line("Alabama", RC, 4, "Total", 820),
            ]
        },
    )
    rows = _rows(_match(ed, readers))
    assert rows[("Alabama", "dem")] == ("second_reading", CL, "2", "")
    assert rows[("Alabama", "rep")] == ("second_reading", CL, "3", "")
    # Not in the candidate list: the recapitulation is tried next.
    assert rows[("Alabama", "lib")] == ("second_reading", RC, "4", "")
    assert rows[("Alabama", "total")] == ("second_reading", RC, "4", "")


def test_agreeing_lines_that_sum_to_a_figure_are_listed(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "other": "35"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Scattering", 5),
                _line("Alabama", CL, 2, "Independent (Smith)", 30),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Alabama", "other")] == (
        "second_reading",
        CL,
        "2",
        "Independent (Smith) 30 + Scattering 5",
    )
    # "Independent (Smith)" names no column: the residual Other takes it, reported.
    assert result.residual_labels == {"Independent (Smith)": ["Alabama"]}


def test_a_figure_printed_in_a_note_counts_as_a_line_of_its_printing(
    tmp_path: Path,
) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "lib": "20", "other": "40"})])
    note = "Includes 20 votes for Libertarian Party, and 15 votes Scattering."
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", RC, 3, "Democrat", 500),
                _line("Alabama", RC, 3, "Other", 40),
                ("Alabama", FN, 3, "1", "", note),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    assert rows[("Alabama", "lib")] == ("second_reading", RC, "3", "")
    assert rows[("Alabama", "other")] == ("second_reading", RC, "3", "")
    assert "Alabama note 1 (p. 3): 20 votes for Libertarian (recapitulation)" in (
        result.notes
    )


def test_a_note_on_a_page_both_printings_use_goes_unused(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "lib": "20"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 3, "Democrat", 500),
                _line("Alabama", RC, 3, "Democrat", 500),
                ("Alabama", FN, 3, "1", "", "Includes 20 votes for Libertarian."),
            ]
        },
    )
    result = _match(ed, readers)
    assert _review(result)[("Alabama", "lib")] == "no line"
    assert any("printing ambiguous (both" in n for n in result.notes)


def test_a_total_with_no_recapitulation_is_the_candidate_list_s_sum(
    tmp_path: Path,
) -> None:
    """1976 District of Columbia: the total uses lines that support other cells."""
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "rep": "300", "other": "7"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Republican", 300),
                _line("Alabama", CL, 2, "Others", 7),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    assert rows[("Alabama", "total")] == (
        "second_reading",
        CL,
        "2",
        "Democrat 500 + Republican 300 + Others 7",
    )
    assert rows[("Alabama", "dem")][0] == "second_reading"
    by_key = {(g.state, g.column_id): g for g in result.rows}
    assert "prints no recapitulation" in by_key[("Alabama", "total")].reading_note


def test_a_line_in_another_state_s_block_or_with_another_label_does_not_match(
    tmp_path: Path,
) -> None:
    """#764's Delaware and New Mexico failure."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "lib": "20"}), ("Alaska", {"dem": "100"})],
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Republican", 20),
                _line("Alaska", CL, 3, "Democrat", 100),
                _line("Alaska", CL, 3, "Libertarian", 20),
            ]
        },
    )
    assert _review(_match(ed, readers))[("Alabama", "lib")] == "no line"


def test_a_parenthetical_resolves_and_a_conflict_is_unresolved(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "lib": "20", "rep": "9"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Conservative (Democrat)", 500),
                _line("Alabama", CL, 2, "Republican (Libertarian)", 9),
                _line("Alabama", CL, 2, "Libertarian", 20),
            ]
        },
    )
    # The whole label is aliased to rep, its parenthetical names lib: unresolved.
    aliases = _aliases(tmp_path, [("", "Republican (Libertarian)", "rep")])
    result = _match(ed, readers, aliases=aliases)
    assert _rows(result)[("Alabama", "dem")][0] == "second_reading"
    assert _review(result)[("Alabama", "rep")] == (
        "unresolved label Republican (Libertarian)"
    )
    assert any("whole label and parenthetical disagree" in u for u in result.unresolved)


#: 1992's shape (D153): a heading naming a person beside a plain "Independent".
PEROT = (
    *PARTY[:2],
    ("perot", "Perot (Independent)", "", ""),
    ("ind", "Independent", "Independent", ""),
    PARTY[3],
)


def test_an_edition_s_own_whole_label_wins_over_its_parenthetical(
    tmp_path: Path,
) -> None:
    """D153: "Perot (Independent)" is a column's own heading, so its parenthetical,
    which names another column, is not read."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "perot": "183", "ind": "4"})],
        columns=PEROT,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Perot (Independent)", 183),
                _line("Alabama", CL, 2, "Independent", 4),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    assert rows[("Alabama", "perot")] == ("second_reading", CL, "2", "")
    assert rows[("Alabama", "ind")] == ("second_reading", CL, "2", "")
    assert result.unresolved == []
    assert result.residual_labels == {}


def test_an_edition_s_own_printed_party_wins_over_its_parenthetical(
    tmp_path: Path,
) -> None:
    """D153: the rule holds for a column's printed party as for its heading."""
    columns = (
        *PARTY[:2],
        ("perot", "Perot", "Perot (Independent)", ""),
        ("ind", "Independent", "Independent", ""),
        PARTY[3],
    )
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "perot": "183", "ind": "4"})],
        columns=columns,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Perot (Independent)", 183),
                _line("Alabama", CL, 2, "Independent", 4),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Alabama", "perot")] == ("second_reading", CL, "2", "")
    assert result.unresolved == []


def test_an_edition_s_own_whole_label_does_not_read_an_aliased_parenthetical(
    tmp_path: Path,
) -> None:
    """D153: an own label's parenthetical is not read at all, so an alias that would
    resolve it is never used."""
    columns = (
        *PARTY[:2],
        ("perot", "Perot (Ind)", "", ""),
        ("ind", "Independent", "Independent", ""),
        PARTY[3],
    )
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "perot": "183", "ind": "4"})],
        columns=columns,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Perot (Ind)", 183),
                _line("Alabama", CL, 2, "Independent", 4),
            ]
        },
    )
    aliases = _aliases(tmp_path, [("Alabama", "Ind", "ind")])
    result = _match(ed, readers, aliases=aliases)
    assert _rows(result)[("Alabama", "perot")] == ("second_reading", CL, "2", "")
    assert result.unresolved == []
    assert result.alias_rows_used == []


def test_an_edition_s_own_catch_all_label_wins_over_its_parenthetical(
    tmp_path: Path,
) -> None:
    """D153: a listing catch-all's heading is the edition's own label too, so an alias
    that would resolve its parenthetical elsewhere is never used."""
    columns = (*PARTY[:3], ("other", "Other (Scattering, Write-ins)", "", ""))
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "lib": "20", "other": "7"})],
        columns=columns,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Libertarian", 20),
                _line("Alabama", CL, 2, "Other (Scattering, Write-ins)", 7),
            ]
        },
    )
    aliases = _aliases(tmp_path, [("", "Scattering, Write-ins", "lib")])
    result = _match(ed, readers, aliases=aliases)
    assert _rows(result)[("Alabama", "other")] == ("second_reading", CL, "2", "")
    assert result.unresolved == []
    assert result.alias_rows_used == []


def test_two_columns_printing_the_same_party_are_refused(tmp_path: Path) -> None:
    """Why 1992's Perot column prints no party (D153): with "Independent" on both
    columns, the label is shared and the run is refused."""
    columns = (*PEROT[:2], ("perot", "Perot (Independent)", "Independent", ""), *PEROT[3:])
    ed = _edition(tmp_path, [("Alabama", {"dem": "500"})], columns=columns)
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)]})
    result = _match(ed, readers)
    assert any("share the label 'independent'" in p for p in result.refusal), (
        result.refusal
    )


def test_a_state_aliased_whole_label_still_conflicts_with_its_parenthetical(
    tmp_path: Path,
) -> None:
    """The whole-label rule (D153) is for the edition's own labels only: a whole
    label resolved through a state alias still meets its parenthetical."""
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "lib": "20", "rep": "9"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Republican (Libertarian)", 9),
                _line("Alabama", CL, 2, "Libertarian", 20),
            ]
        },
    )
    aliases = _aliases(tmp_path, [("Alabama", "Republican (Libertarian)", "rep")])
    result = _match(ed, readers, aliases=aliases)
    assert _review(result)[("Alabama", "rep")] == (
        "unresolved label Republican (Libertarian)"
    )
    assert any("whole label and parenthetical disagree" in u for u in result.unresolved)


def test_with_no_residual_catch_all_an_unknown_label_is_unresolved(
    tmp_path: Path,
) -> None:
    columns = (*PARTY[:3], ("scat", "Scattering", "", ""), ("others", "Others", "", ""))
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "scat": "4"})], columns=columns)
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Prohibition", 4),
            ]
        },
    )
    result = _match(ed, readers)
    assert _review(result)[("Alabama", "scat")] == "unresolved label Prohibition"
    assert result.unresolved == [
        "Alabama: candidate_list p. 2 'Prohibition' (no column, and no residual "
        "catch-all)"
    ]


#: 1984 and 1988's two catch-alls (D152): a residual and a listing catch-all.
TWO_CATCH_ALLS = (
    *PARTY[:2],
    ("other_parties", "Other Parties", "", ""),
    ("other", "Other (Scattering, Write-ins, etc.)", "", ""),
)


def test_a_listing_catch_all_names_only_catch_all_headings() -> None:
    assert m.listed_catch_alls("other (scattering, writeins, etc.)") == {
        "scattering",
        "writein",
        "writeins",
    }
    assert m.listed_catch_alls("other (scattering)") == {"scattering"}
    assert m.listed_catch_alls("other (scattering, writein)") == {
        "scattering",
        "writein",
        "writeins",
    }
    assert m.listed_catch_alls("other (all others, etc)") == {"all others"}
    for heading in (
        "other parties",
        "other",
        "other (independent)",
        "other (scattering, independent)",
        "other (etc.)",
        "others (scattering)",
        "other (scattering) (writeins)",
    ):
        assert m.listed_catch_alls(heading) == frozenset(), heading


def test_a_listing_catch_all_takes_its_listed_labels_and_leaves_the_residual(
    tmp_path: Path,
) -> None:
    """With "Other Parties" and "Other (Scattering, Write-ins, etc.)" both printed, a
    scattering or write-in line supports the second, an unnamed party's line the
    first (the residual), and neither is a ``differs`` against the other."""
    ed = _edition(
        tmp_path,
        [
            ("Alabama", {"dem": "500", "other_parties": "30", "other": "7"}),
            ("Alaska", {"dem": "200", "other_parties": "40", "other": "9"}),
        ],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Prohibition", 30),
                _line("Alabama", CL, 2, "Scattering", 7),
                _line("Alaska", CL, 3, "Democrat", 200),
                _line("Alaska", CL, 3, "Big Deal", 40),
                _line("Alaska", CL, 3, "Write-in", 9),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    for state in ("Alabama", "Alaska"):
        for column in ("other_parties", "other"):
            assert rows[(state, column)][:2] == ("second_reading", CL), (state, column)
    assert result.residual_labels == {"Prohibition": ["Alabama"], "Big Deal": ["Alaska"]}
    assert result.differs == []
    assert result.differs_empty == []


def test_a_listing_catch_all_scattering_line_that_differs_is_its_own_differs(
    tmp_path: Path,
) -> None:
    """A scattering line naming the listing catch-all is listed against that column,
    never against the residual."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"dem": "500", "other_parties": "30", "other": "7"})],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Prohibition", 30),
                _line("Alabama", CL, 2, "Scattering", 8),
                _line("Alabama", RC, 4, "Scattering", 7),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Alabama", "other")][:2] == ("second_reading", RC)
    assert [(d.column_id, d.other_figure) for d in result.differs] == [("other", 8)]


def test_a_bare_other_line_names_the_listing_catch_all(tmp_path: Path) -> None:
    """1984's shape (D152): every state prints its scattering line as a bare "Other".
    It supports the listing catch-all in both printings, beside an Other Parties cell
    whose named-party lines go to the residual, and is never a ``differs`` there."""
    ed = _edition(
        tmp_path,
        [
            ("Iowa", {"dem": "500", "other_parties": "892", "other": "1051"}),
            ("Ohio", {"dem": "200", "other": "9"}),
        ],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Democrat", 500),
                _line("Iowa", CL, 2, "Big Deal", 892),
                _line("Iowa", CL, 2, "Other", 1051),
                _line("Iowa", RC, 4, "Other", 1051),
                _line("Ohio", RC, 5, "Democrat", 200),
                _line("Ohio", RC, 5, "Other", 9),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    assert rows[("Iowa", "other")][:2] == ("second_reading", CL)
    assert rows[("Iowa", "other_parties")][:2] == ("second_reading", CL)
    assert rows[("Ohio", "other")][:2] == ("second_reading", RC)
    assert result.residual_labels == {"Big Deal": ["Iowa"]}
    assert result.differs == []
    assert result.differs_empty == []
    assert {r.column_id for r in result.review} == {"total"}


def test_a_differing_bare_other_line_is_listed_against_the_listing_catch_all(
    tmp_path: Path,
) -> None:
    ed = _edition(
        tmp_path,
        [
            ("Iowa", {"dem": "500", "other_parties": "30", "other": "7"}),
            ("Ohio", {"dem": "200"}),
        ],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Democrat", 500),
                _line("Iowa", CL, 2, "Prohibition", 30),
                _line("Iowa", CL, 2, "Other", 8),
                _line("Iowa", RC, 4, "Other", 7),
                _line("Ohio", CL, 3, "Democrat", 200),
                _line("Ohio", CL, 3, "Other", 4),
            ]
        },
    )
    result = _match(ed, readers)
    assert [(d.state, d.column_id, d.other_figure) for d in result.differs] == [
        ("Iowa", "other", 8)
    ]
    assert [(d.state, d.column_id, d.other_figure) for d in result.differs_empty] == [
        ("Ohio", "other", 4)
    ]


def test_others_in_a_listing_edition_still_goes_to_the_residual(
    tmp_path: Path,
) -> None:
    ed = _edition(
        tmp_path,
        [("Iowa", {"dem": "500", "other_parties": "30"})],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Democrat", 500),
                _line("Iowa", CL, 2, "Others", 30),
            ]
        },
    )
    assert _rows(_match(ed, readers))[("Iowa", "other_parties")][:2] == (
        "second_reading",
        CL,
    )


def test_all_others_in_a_listing_edition_still_goes_to_the_residual(
    tmp_path: Path,
) -> None:
    ed = _edition(
        tmp_path,
        [("Iowa", {"dem": "500", "other_parties": "30", "other": "7"})],
        columns=TWO_CATCH_ALLS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Democrat", 500),
                _line("Iowa", CL, 2, "All Others", 30),
                _line("Iowa", CL, 2, "Scattering", 7),
            ]
        },
    )
    rows = _rows(_match(ed, readers))
    assert rows[("Iowa", "other_parties")][:2] == ("second_reading", CL)
    assert rows[("Iowa", "other")][:2] == ("second_reading", CL)


def test_a_party_printed_column_with_a_listing_heading_is_no_catch_all(
    tmp_path: Path,
) -> None:
    """A column that prints a party is no listing catch-all, whatever its heading:
    "Scattering" stays with the residual, and the column takes only its own heading
    and party."""
    columns = (
        *PARTY[:2],
        ("other_parties", "Other Parties", "", ""),
        ("scat", "Other (Scattering)", "Scattering Party", ""),
    )
    ed = _edition(
        tmp_path,
        [("Iowa", {"dem": "500", "other_parties": "7", "scat": "9"})],
        columns=columns,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Democrat", 500),
                _line("Iowa", CL, 2, "Scattering", 7),
                _line("Iowa", CL, 2, "Scattering Party", 9),
            ]
        },
    )
    result = _match(ed, readers)
    rows = _rows(result)
    assert rows[("Iowa", "other_parties")][:2] == ("second_reading", CL)
    assert rows[("Iowa", "scat")][:2] == ("second_reading", CL)
    assert result.differs == []


def test_a_candidate_column_with_a_listing_heading_is_no_catch_all(
    tmp_path: Path,
) -> None:
    """A column that names a candidate is no listing catch-all, whatever its heading:
    "Scattering" stays with the residual."""
    columns = (
        CANDIDATE[0],
        ("other_parties", "Other Parties", "", ""),
        ("scat", "Other (Scattering)", "", "Jane Roe"),
    )
    ed = _edition(
        tmp_path,
        [("Iowa", {"doe": "500", "other_parties": "7", "scat": "9"})],
        columns=columns,
        column_type="candidate",
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Doe", 500),
                _line("Iowa", CL, 2, "Scattering", 7),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Iowa", "other_parties")][:2] == ("second_reading", CL)
    assert result.differs == []
    assert result.differs_empty == []


def test_a_listing_catch_all_line_fuses_into_a_candidate_column(
    tmp_path: Path,
) -> None:
    """A listing catch-all is a catch-all for fusion too: in a candidate-column
    edition, a line that resolves to it may sum with a candidate's own line, as a line
    resolving to the residual does (D150 (1), D152)."""
    columns = (
        CANDIDATE[0],
        ("other_parties", "Other Parties", "", ""),
        ("other", "Other (Scattering, Write-ins, etc.)", "", ""),
    )
    ed = _edition(
        tmp_path,
        [("Iowa", {"doe": "510"})],
        columns=columns,
        column_type="candidate",
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Iowa", CL, 2, "Doe", 500),
                _line("Iowa", CL, 2, "Write-in", 10),
            ]
        },
    )
    rows = _rows(_match(ed, readers, fusion=True))
    assert rows[("Iowa", "doe")][0] == "second_reading"
    assert rows[("Iowa", "doe")][3] == "Doe 500 + Write-in 10"


def test_a_listing_catch_all_beside_a_plain_other_column_is_refused(
    tmp_path: Path,
) -> None:
    columns = (*PARTY[:2], ("plain", "Other", "", ""), TWO_CATCH_ALLS[-1])
    ed = _edition(tmp_path, [("Iowa", {"dem": "500"})], columns=columns)
    readers = _readers(tmp_path, {"a.tsv": [_line("Iowa", CL, 2, "Democrat", 500)]})
    result = _match(ed, readers)
    assert any("share the label 'other'" in p for p in result.refusal), result.refusal


def test_a_listing_catch_all_beside_a_write_in_column_is_refused(
    tmp_path: Path,
) -> None:
    columns = (*TWO_CATCH_ALLS, ("writein", "Write-in", "", ""))
    ed = _edition(tmp_path, [("Alabama", {"dem": "500"})], columns=columns)
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)]})
    result = _match(ed, readers)
    assert any("share the label" in p for p in result.refusal), result.refusal


def test_a_write_in_column_takes_only_its_own_label(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"writein": "6", "other": "4"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Write-ins", 6),
                _line("Alabama", CL, 2, "Prohibition", 4),
            ]
        },
    )
    rows = _rows(_match(ed, readers))
    assert rows[("Alabama", "writein")][0] == "second_reading"
    assert rows[("Alabama", "other")][0] == "second_reading"


def test_one_use_per_line_refuses_a_line_two_cells_could_use(tmp_path: Path) -> None:
    """A fusion sum for Doe uses the Liberal line, which alone could be Other."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"doe": "120", "other": "20"})],
        columns=CANDIDATE,
        column_type="candidate",
    )
    aliases = _aliases(tmp_path, [("", "Democratic", "doe")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democratic", 100),
                _line("Alabama", CL, 2, "Liberal", 20),
            ]
        },
    )
    review = _review(_match(ed, readers, aliases=aliases, fusion=True))
    assert review[("Alabama", "doe")] == "line shared with other"
    assert review[("Alabama", "other")] == "line shared with doe"


def test_more_than_one_support_is_ambiguous(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"other": "30"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Prohibition", 10),
                _line("Alabama", CL, 2, "Scattering", 20),
                _line("Alabama", CL, 2, "Others", 30),
            ]
        },
    )
    reason = _review(_match(ed, readers))[("Alabama", "other")]
    assert reason.startswith("ambiguous: ")
    assert "Others 30" in reason and "Scattering 20 + Prohibition 10" in reason


def test_a_doubtful_digit_goes_to_review(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    readers = _readers(
        tmp_path,
        {"a.tsv": [("Alabama", CL, 2, "Democrat", "500", "3rd digit 0 or 8")]},
    )
    assert _review(_match(ed, readers))[("Alabama", "dem")] == (
        "doubtful digit Democrat 500: 3rd digit 0 or 8"
    )


def test_a_two_part_cell_goes_to_review(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "other": "725;34"})])
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Others", 725)]})
    result = _match(ed, readers)
    parts = {(r.column_id, r.part): r.reason for r in result.review}
    assert parts[("other", 1)] == parts[("other", 2)] == "two-part cell"


def test_a_state_with_no_reader_file_goes_to_review(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [*ONE, ("Alaska", {"dem": "100"})])
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)]})
    assert _review(_match(ed, readers))[("Alaska", "dem")] == "no reader file"


# ---------------------------------------------------------------- aliases


def test_an_alias_agrees_where_its_figure_is_printed_once(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"lib": "20"}), ("Alaska", {"lib": "30"})])
    aliases = _aliases(tmp_path, [("", "Free Libertarian", "lib")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Free Libertarian", 20),
                _line("Alaska", CL, 3, "Free Libertarian", 30),
                _line("Alaska", CL, 3, "Prohibition", 30),
            ]
        },
    )
    result = _match(ed, readers, aliases=aliases)
    by_key = {(g.state, g.column_id): g for g in result.rows}
    assert by_key[("Alabama", "lib")].reading_note == (
        "the candidate list prints this line as Free Libertarian"
    )
    assert _review(result)[("Alaska", "lib")] == "no line"
    assert result.alias_rows_used == [("", "Free Libertarian", "lib")]
    assert len(result.alias_sha256) == 64


def test_a_state_alias_overrides_the_edition_wide_one(tmp_path: Path) -> None:
    """1976's "American": Anderson everywhere, Maddox in Idaho."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"lib": "20"}), ("Alaska", {"rep": "30"})],
    )
    aliases = _aliases(
        tmp_path, [("", "American", "lib"), ("Alaska", "American", "rep")]
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "American", 20),
                _line("Alaska", CL, 3, "American", 30),
            ]
        },
    )
    rows = _rows(_match(ed, readers, aliases=aliases))
    assert rows[("Alabama", "lib")][0] == rows[("Alaska", "rep")][0] == "second_reading"


def test_an_alias_may_name_the_total(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    aliases = _aliases(tmp_path, [("Alabama", "Tota", "total")])
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", RC, 4, "Tota", 820)]})
    assert _rows(_match(ed, readers, aliases=aliases))[("Alabama", "total")][0] == (
        "second_reading"
    )


@pytest.mark.parametrize(
    ("rows", "problem"),
    [
        ([("", "Liberal", "lib"), ("", "liberal", "dem")], "aliased twice"),
        ([("", "Liberal", "nope")], "is not a popular-vote column"),
        ([("Nowhere", "Liberal", "lib")], "is not in the table"),
        ([("", "Democrat", "lib")], "collides with columns.tsv"),
    ],
)
def test_a_bad_alias_file_is_refused(
    tmp_path: Path, rows: list[tuple[str, str, str]], problem: str
) -> None:
    ed = _edition(tmp_path, ONE)
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)]})
    result = _match(ed, readers, aliases=_aliases(tmp_path, rows))
    assert any(problem in p for p in result.refusal), result.refusal
    assert result.output == ""


# ----------------------------------------------------------------- fusion


def _fusion_case(tmp_path: Path) -> tuple[Path, list[Path], Path]:
    ed = _edition(
        tmp_path,
        [("New York", {"doe": "120", "roe": "90", "other": "7"})],
        columns=CANDIDATE,
        column_type="candidate",
    )
    aliases = _aliases(tmp_path, [("", "Democratic", "doe"), ("", "Republican", "roe")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("New York", CL, 7, "Democratic", 100),
                _line("New York", CL, 7, "Liberal", 20),
                _line("New York", CL, 7, "Republican", 90),
                _line("New York", CL, 7, "Others", 7),
            ]
        },
    )
    return ed, readers, aliases


def test_fusion_lines_sum_to_a_candidate_column_only_when_declared(
    tmp_path: Path,
) -> None:
    ed, readers, aliases = _fusion_case(tmp_path)
    assert _review(_match(ed, readers, aliases=aliases))[("New York", "doe")] == (
        "no line"
    )
    result = _match(ed, readers, aliases=aliases, fusion=True)
    by_key = {(g.state, g.column_id): g for g in result.rows}
    assert by_key[("New York", "doe")].lines == "Democratic 100 + Liberal 20"
    assert "§11.3" in by_key[("New York", "doe")].reading_note


def test_fusion_is_refused_on_a_party_column_edition(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    result = _match(ed, [], fusion=True)
    assert result.usage
    assert "candidate-column edition only" in result.refusal[0]


# ---------------------------------------------------------- ruling literals


def test_a_ruling_literal_spells_its_line_or_sends_the_cell_to_review(
    tmp_path: Path,
) -> None:
    ed = _edition(
        tmp_path,
        [("New York", {"other": "300"}), ("Ohio", {"other": "50"})],
    )
    drops = [
        DecidedDrop(YEAR, "New York", "Richard Roe", "Conservative", 250, "test"),
        DecidedDrop(YEAR, "Ohio", "Richard Roe", "Conservative", 50, "test"),
        DecidedDrop(YEAR, "Vermont", "Richard Roe", "Liberty", 9, "test"),
    ]
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("New York", CL, 8, "Liberal", 50),
                _line("New York", CL, 8, "Conservative Party", 250),
                _line("Ohio", CL, 9, "Conservative", 50),
            ]
        },
    )
    result = _match(ed, readers, drops=drops)
    assert _review(result)[("New York", "other")] == (
        "label 'Conservative Party' disagrees with ruling literal 'Conservative'"
    )
    # A single line a literal names is written as a one-term ``lines``.
    assert _rows(result)[("Ohio", "other")][3] == "Conservative 50"
    assert result.literals_uncarried == [
        "New York: Conservative 250 is carried by no reading's lines",
        "Vermont: Liberty 9 is carried by no reading's lines",
    ]


def test_a_credited_line_is_scoped_to_its_heading_s_column(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("New York", {"other": "300"})])
    credited = [
        CreditedLine(YEAR, "New York", "Other", "Working Families", 100, "John Doe",
                     CL, "test")
    ]  # fmt: skip
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("New York", CL, 8, "Working Families (Democrat)", 100),
                _line("New York", CL, 8, "Others", 200),
            ]
        },
    )
    # "Working Families (Democrat)" resolves to dem by its parenthetical, so it does
    # not agree with Other; the literal stays uncarried and is reported.
    result = _match(ed, readers, credited=credited)
    assert result.literals_uncarried == [
        "New York: Working Families 100 is carried by no reading's lines"
    ]


# ------------------------------------------------------------- the writes


def test_existing_rows_are_kept_and_a_differing_one_is_reported(
    tmp_path: Path,
) -> None:
    existing = [
        "Alabama\tdem\t1\tsecond_reading\trecapitulation\t9\t\t\tread by hand",
        "Alabama\trep\t1\teye_check\t\t\t\t\tre-read on the table",
    ]
    ed = _edition(tmp_path, ONE, readings=existing)
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Republican", 300),
                _line("Alabama", CL, 2, "Libertarian", 20),
            ]
        },
    )
    result = _match(ed, readers)
    text = result.output.splitlines()
    assert text[1:3] == existing
    assert text[3] == "Alabama\tlib\t1\tsecond_reading\tcandidate_list\t2\t\t\t"
    assert result.existing_differ == [
        "Alabama dem part 1: printing recapitulation (match: candidate_list); "
        "page 9 (match: 2)",
        "Alabama rep part 1: status eye_check (match: second_reading)",
    ]
    assert {g.status for g in result.rows} - {"eye_check"} == {"second_reading"}


def test_set_corrected_figures_are_matched_and_named(tmp_path: Path) -> None:
    """The table prints 501; the column total implies 500, as a ``set`` records."""
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "rep": "300"})])
    table = ed / "table.tsv"
    text = table.read_text(encoding="utf-8")
    row = "Alabama\t\t5\t500\t300\t\t\t\t800"
    assert text.count(row) == 1
    table.write_text(text.replace(row, row.replace("\t500\t", "\t501\t")), "utf-8")
    fix = ClerkCorrection(
        address=CellAddress(YEAR, "Alabama", "dem"),
        kind="set",
        disagrees_with="national_total",
        printed=501,
        source="Synthetic edition, p. 5",
        explanation="A synthetic correction for the test.",
        corrected=500,
        basis="column_remainder",
    )
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)]})
    result = _match(ed, readers, corrections=[fix])
    assert result.corrected == ["Alabama dem part 1: 501 -> 500"]
    assert _rows(result)[("Alabama", "dem")][0] == "second_reading"


def test_differs_candidates_leave_out_the_cell_s_own_lines(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "other": "30"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Others", 10),
                _line("Alabama", CL, 2, "Scattering", 20),
                _line("Alabama", CL, 2, "Libertarian", 4),
                _line("Alabama", RC, 3, "Democrat", 501),
            ]
        },
    )
    result = _match(ed, readers)
    assert [(d.column_id, d.label, d.other_figure) for d in result.differs] == [
        ("dem", "Democrat", 501)
    ]
    assert [(d.column_id, d.label) for d in result.differs_empty] == [
        ("lib", "Libertarian")
    ]


def test_re_running_on_shuffled_inputs_gives_the_same_bytes(tmp_path: Path) -> None:
    """Every path where line order could reach the output is exercised: an ambiguous
    cell (its alternatives are listed), a doubtful digit inside a sum, two headings
    printed with no figure, a note, the residual; and the file names sort against their
    contents in one arm and with them in the other."""
    rows = [
        ("Alabama", {"dem": "500", "rep": "300", "other": "30"}),
        ("Alaska", {"dem": "100", "lib": "9", "other": "35"}),
        ("Arizona", {"dem": "70", "rep": "20"}),
    ]
    lines: list[ReaderLine] = [
        _line("Alabama", CL, 2, "Democrat", 500),
        _line("Alabama", CL, 2, "Republican", 300),
        _line("Alabama", CL, 2, "Prohibition", 10),
        _line("Alabama", CL, 2, "Scattering", 20),
        _line("Alabama", CL, 2, "Others", 30),
        _line("Alabama", RC, 3, "Democrat", 499),
        _line("Alabama", RC, 3, "Write-in"),
        _line("Alabama", RC, 3, "American"),
        _line("Alaska", CL, 3, "Democrat", 100),
        ("Alaska", CL, 3, "Prohibition", "15", "2nd digit 5 or 6"),
        _line("Alaska", CL, 3, "Scattering", 20),
        _line("Alaska", RC, 4, "Other", 9),
        ("Alaska", FN, 4, "1", "", "Includes 9 votes for Libertarian Party."),
        _line("Arizona", CL, 4, "Democrat", 70),
        _line("Arizona", CL, 4, "Republican", 20),
    ]
    outputs = set()
    for seed in range(6):
        base = tmp_path / str(seed)
        base.mkdir()
        ed = _edition(base, rows)
        shuffled = list(lines)
        random.Random(seed).shuffle(shuffled)
        by_state = {st: [r for r in shuffled if r[0] == st] for st in ("Alabama", "Alaska", "Arizona")}
        names = ("z.tsv", "m.tsv", "a.tsv") if seed % 2 else ("a.tsv", "m.tsv", "z.tsv")
        files = dict(zip(names, by_state.values(), strict=True))
        result = _match(ed, _readers(base, files))
        assert any(r.reason.startswith("ambiguous") for r in result.review)
        assert any(r.reason.startswith("doubtful digit") for r in result.review)
        outputs.add((result.output, "\n".join(m.format_report(result))))
    assert len(outputs) == 1


@pytest.mark.parametrize("year", sorted(TRANSCRIBED_YEARS))
def test_a_committed_readings_file_round_trips_byte_for_byte(
    year: int, tmp_path: Path
) -> None:
    """With no reader file, ``match`` writes every existing row back unchanged."""
    copy = tmp_path / str(year)
    shutil.copytree(edition_dir(year), copy)
    result = m.match_edition(
        copy,
        [],
        pins=pins_from_catalog(CLERK_EDITIONS),
        corrections=CLERK_CORRECTIONS,
        credited=CLERK_CREDITED_LINES,
        drops=CLERK_MIT_DECIDED_DROPS,
    )
    assert not result.refusal
    assert result.output == (edition_dir(year) / "readings.tsv").read_text(
        encoding="utf-8"
    )
    m.write_readings(copy, result.output)
    assert (copy / "readings.tsv").read_bytes() == (
        edition_dir(year) / "readings.tsv"
    ).read_bytes()


# ------------------------------------------------------------- refusals


@pytest.mark.parametrize(
    ("files", "problem"),
    [
        ({"a.tsv": "state\tprinting\n"}, "header is"),
        ({"a.tsv": [_line("Nowhere", CL, 2, "Democrat", 5)]}, "is not in the table"),
        ({"a.tsv": [_line("Alabama", "state_section", 2, "Democrat", 5)]}, "printing"),
        ({"a.tsv": [_line("Alabama", CL, 2, "Democrat", "1,200")]}, "whole number"),
        ({"a.tsv": [_line("Alabama", CL, 0, "Democrat", 5)]}, "not a page"),
        ({"a.tsv": [_line("Alabama", CL, 11, "Democrat", 5)]}, "not a page"),
        ({"a.tsv": [_line("Alabama", CL, 2, " ", 5)]}, "blank"),
        ({"a.tsv": [_line("Alabama", CL, 2, "A + B", 5)]}, "' + '"),
        ({"a.tsv": [_line("Alabama", CL, 2, "A\x07", 5)]}, "category C character"),
        ({"a.tsv": [("Alabama", FN, 2, "1", "5", "note")]}, "carries a figure"),
        (
            {"a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)] * 2},
            "repeats an earlier row",
        ),
        (
            {
                "a.tsv": [_line("Alabama", CL, 2, "Democrat", 500)],
                "b.tsv": [_line("Alabama", RC, 3, "Democrat", 500)],
            },
            "is also read in a.tsv",
        ),
    ],
)
def test_bad_reader_files_are_refused_and_nothing_is_written(
    tmp_path: Path, files: Mapping[str, Any], problem: str
) -> None:
    ed = _edition(tmp_path, ONE)
    readers_dir = tmp_path / "readers"
    readers_dir.mkdir()
    paths = []
    for name, rows in files.items():
        p = readers_dir / name
        if isinstance(rows, str):
            p.write_text(rows, encoding="utf-8")
        else:
            p.write_text(
                "\t".join(m.READER_HEADER)
                + "\n"
                + "".join("\t".join(str(v) for v in r) + "\n" for r in rows),
                encoding="utf-8",
            )
        paths.append(p)
    result = _match(ed, paths)
    assert any(problem in p for p in result.refusal), result.refusal
    assert result.output == ""


def test_a_blank_figure_is_a_heading_printed_with_no_figure(tmp_path: Path) -> None:
    """1980 Virginia's recapitulation prints Write-in with no figure (#766's readers)."""
    ed = _edition(tmp_path, ONE)
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", RC, 3, "Write-in"),
            ]
        },
    )
    result = _match(ed, readers)
    assert not result.refusal
    assert "Alabama: recapitulation p. 3 'Write-in' is printed with no figure" in (
        result.notes
    )


def test_an_edition_whose_sums_fail_is_refused(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE, totals={"Alabama": 821})
    result = _match(ed, [])
    # ``match_edition`` never writes; the command's "writes nothing" is
    # test_clerk_main.py::test_match_on_an_edition_whose_sums_fail_exits_1_and_writes_nothing.
    assert result.output == ""
    assert any("row 'Alabama'" in p for p in result.refusal), result.refusal


# ------------------------------------------------------------ note grammar


@pytest.mark.parametrize(
    ("text", "figures", "parsed"),
    [
        (
            "Includes 241 votes for U.S. Labor Party, 234 votes for Socialist U.S.A. "
            "Party, and 506 votes Scattering. (attached to Others 981)",
            [(241, "U.S. Labor"), (234, "Socialist U.S.A"), (506, "Scattering")],
            True,
        ),
        (
            "Includes 14,470 votes for Libertarian party candidate, Clark; 967 votes "
            "for the Communist party.",
            [(14470, "Libertarian"), (967, "Communist")],
            True,
        ),
        ("Includes 35, 490 votes for McCarthy '76 Principle.", [], False),
        ("Includes 1.619 votes for Libertarian.", [], False),
        ("Includes 12,34 votes for Libertarian.", [], False),
        (
            "Includes 5,046 votes for American Constitution Party. (Printed 5,046 "
            "differs from the list's 1,046.)",
            [(5046, "American Constitution")],
            True,
        ),
    ],
)
def test_note_figures_are_read_by_the_stated_grammar(
    text: str, figures: list[tuple[int, str]], parsed: bool
) -> None:
    found, ok = m.parse_note(text)
    assert ok is parsed
    assert [(f.figure, f.label) for f in found] == figures



# --------------------------------------------------- round-1 review: the rules


def test_a_printing_whose_agreeing_line_differs_falls_through_to_the_next(
    tmp_path: Path,
) -> None:
    """1976 Iowa's shape: the candidate list's agreeing line prints another figure, so
    the recapitulation, the first printing that supports the figure, is used."""
    ed = _edition(tmp_path, [("Alabama", {"lib": "20"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Libertarian", 19),
                _line("Alabama", RC, 3, "Libertarian", 20),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Alabama", "lib")] == ("second_reading", RC, "3", "")
    assert [(d.column_id, d.other_figure) for d in result.differs] == [("lib", 19)]


def test_a_total_by_sum_needs_a_state_with_no_recapitulation(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "rep": "300"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", CL, 2, "Republican", 300),
                _line("Alabama", RC, 3, "Democrat", 500),
            ]
        },
    )
    assert _review(_match(ed, readers))[("Alabama", "total")] == "no line"


def test_a_total_line_that_differs_is_a_candidate_differs(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                _line("Alabama", RC, 3, "Total", 821),
            ]
        },
    )
    result = _match(ed, readers)
    assert ("total", "Total", 821) in [
        (d.column_id, d.label, d.other_figure) for d in result.differs
    ]


def test_the_text_before_a_parenthetical_never_resolves_a_label(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "other": "7"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat (Smith)", 500),
                _line("Alabama", CL, 2, "Scattering", 7),
            ]
        },
    )
    result = _match(ed, readers)
    # "Democrat (Smith)" names no column by its whole text or "Smith": the residual
    # takes it, so Democrat's 500 has no line.
    assert _review(result)[("Alabama", "dem")] == "no line"
    assert result.residual_labels == {"Democrat (Smith)": ["Alabama"]}


#: 1996's shape (D154): party columns beside Independent and the two catch-alls; the
#: state sections print a line as "<state label> (<party> candidate)".
CANDIDATE_LABELS = (
    ("dem", "Democratic", "Democratic", ""),
    ("rep", "Republican", "Republican", ""),
    ("ind", "Independent", "Independent", ""),
    ("reform", "Reform", "Reform", ""),
    ("tax", "U.S. Taxpayers/Taxpayers", "U.S. Taxpayers/Taxpayers", ""),
    ("cpf", "Constitution Party of Florida", "Constitution Party of Florida", ""),
    ("other_parties", "Other Parties", "", ""),
    ("other", "Other (Scattering, Write-ins, etc.)", "", ""),
)


def _one_line(
    tmp_path: Path,
    label: str,
    cells: Mapping[str, str],
    figure: int,
    *,
    aliases: Sequence[tuple[str, str, str]] = (),
) -> m.MatchResult:
    ed = _edition(tmp_path, [("Alabama", cells)], columns=CANDIDATE_LABELS)
    readers = _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, label, figure)]})
    return _match(
        ed, readers, aliases=_aliases(tmp_path, aliases) if aliases else None
    )


@pytest.mark.parametrize(
    ("label", "column"),
    [
        # (a) and (b): the parenthetical's text before " candidate", one trailing
        # " party" removed (D154).
        ("Liberal (Democratic candidate)", "dem"),
        ("Freedom (Reform Party candidate)", "reform"),
        ("Pacific (reform  CANDIDATE)", "reform"),
        # (c2) the text before the parenthetical is still never read.
        ("Democratic (Republican candidate)", "rep"),
        # Only the one " party" before " candidate" is removed, never one inside the
        # name (a wrong variant would strip it anywhere and miss the column).
        ("Florida (Constitution Party of Florida candidate)", "cpf"),
        # (e3) a text that is a catch-all key resolves there, as the bare label would.
        ("Scattering (Other candidate)", "other"),
        ("Write-in (Other Parties candidate)", "other_parties"),
    ],
)
def test_a_parenthetical_s_text_before_candidate_names_its_column(
    tmp_path: Path, label: str, column: str
) -> None:
    result = _one_line(tmp_path, label, {column: "70"}, 70)
    assert _rows(result)[("Alabama", column)] == ("second_reading", CL, "2", "")
    assert result.unresolved == []
    assert result.residual_labels == {}


@pytest.mark.parametrize(
    "label",
    [
        # (e) the text names no column ("Grass Roots", "party"), or the parenthetical
        # does not end in " candidate" with its leading space ("candidate", "only
        # candidate on ballot", "democratic candidates"): the residual takes it.
        "Grass Roots (Grass Roots candidate)",
        "Robert A. Underwood, Democrat (only candidate on ballot)",
        "Write-in (candidate)",
        "Write-in (party candidate)",
        "Liberal (Democratic candidates)",
        # A whole label ending in " candidate" is not read: only a parenthetical is.
        "Democratic candidate",
        # Only a parenthetical ending in " candidate" is read: "reform party" alone
        # names no column, and "reformcandidate" lacks the space before "candidate".
        "Liberal (Reform Party)",
        "Freedom (Reformcandidate)",
        # One trailing " party" is removed, not every one: "reform party" names no
        # column.
        "Freedom (Reform Party Party candidate)",
    ],
)
def test_a_parenthetical_that_names_no_column_goes_to_the_residual(
    tmp_path: Path, label: str
) -> None:
    result = _one_line(tmp_path, label, {"other_parties": "70"}, 70)
    assert _rows(result)[("Alabama", "other_parties")][0] == "second_reading"
    assert result.residual_labels == {label: ["Alabama"]}


def test_an_own_heading_ending_in_candidate_keeps_its_lines(tmp_path: Path) -> None:
    """(c1) D153 still comes first: a column whose own heading is "Perot (Independent
    candidate)" takes that line, not Independent."""
    columns = (
        *CANDIDATE_LABELS[:3],
        ("perot", "Perot (Independent candidate)", "", ""),
        CANDIDATE_LABELS[6],
    )
    ed = _edition(
        tmp_path, [("Alabama", {"ind": "4", "perot": "183"})], columns=columns
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Perot (Independent candidate)", 183),
                _line("Alabama", CL, 2, "Independent", 4),
            ]
        },
    )
    rows = _rows(_match(ed, readers))
    assert rows[("Alabama", "perot")] == ("second_reading", CL, "2", "")
    assert rows[("Alabama", "ind")] == ("second_reading", CL, "2", "")


def test_new_york_s_lines_inside_a_nominee_s_cell_sum_to_it(tmp_path: Path) -> None:
    """(f) 1996 New York's shape: the Democratic cell includes the Liberal line (note
    17), printed apart in the state section."""
    ed = _edition(
        tmp_path, [("New York", {"dem": "3756177"})], columns=CANDIDATE_LABELS
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("New York", CL, 4, "Democratic", 3649630),
                _line("New York", CL, 4, "Liberal (Democratic candidate)", 106547),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("New York", "dem")] == (
        "second_reading",
        CL,
        "4",
        "Democratic 3649630 + Liberal (Democratic candidate) 106547",
    )
    assert result.residual_labels == {}


def test_a_state_alias_on_the_whole_label_conflicts_with_a_candidate_parenthetical(
    tmp_path: Path,
) -> None:
    """(d) An alias on the whole label meets its parenthetical, which now resolves:
    the line is unresolved. Hence the remedy in (g)."""
    result = _one_line(
        tmp_path,
        "Independent (Reform candidate)",
        {"ind": "70"},
        70,
        aliases=[("Alabama", "Independent (Reform candidate)", "ind")],
    )
    assert _review(result)[("Alabama", "ind")] == (
        "unresolved label Independent (Reform candidate)"
    )
    assert any("whole label and parenthetical disagree" in u for u in result.unresolved)


def test_an_alias_on_the_whole_parenthetical_is_read_before_its_text(
    tmp_path: Path,
) -> None:
    """(g) The table prints a "(Reform candidate)" line under Independent in Alabama:
    a state alias on the parenthetical's whole text sends it there, while the same
    line in a state with no alias goes to Reform. A rule that read the text before
    " candidate" first, instead of falling back to it, would send both to Reform."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"ind": "70"}), ("Alaska", {"reform": "80"})],
        columns=CANDIDATE_LABELS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Independent (Reform candidate)", 70),
                _line("Alaska", CL, 3, "Independent (Reform candidate)", 80),
            ]
        },
    )
    aliases = _aliases(tmp_path, [("Alabama", "Reform candidate", "ind")])
    result = _match(ed, readers, aliases=aliases)
    rows = _rows(result)
    assert rows[("Alabama", "ind")][0] == "second_reading"
    assert rows[("Alaska", "reform")][0] == "second_reading"
    assert result.unresolved == []
    assert result.alias_rows_used == [("Alabama", "Reform candidate", "ind")]


def test_the_text_before_candidate_is_looked_up_through_a_state_alias(
    tmp_path: Path,
) -> None:
    """The text before " candidate" is looked up the same way as the whole
    parenthetical, a state alias included: "ind" names the Independent column in
    Alabama only, so the same line goes to the residual in Alaska."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"ind": "70"}), ("Alaska", {"other_parties": "80"})],
        columns=CANDIDATE_LABELS,
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Unaffiliated (Ind candidate)", 70),
                _line("Alaska", CL, 3, "Unaffiliated (Ind candidate)", 80),
            ]
        },
    )
    aliases = _aliases(tmp_path, [("Alabama", "Ind", "ind")])
    result = _match(ed, readers, aliases=aliases)
    rows = _rows(result)
    assert rows[("Alabama", "ind")][0] == "second_reading"
    assert rows[("Alaska", "other_parties")][0] == "second_reading"
    assert result.residual_labels == {"Unaffiliated (Ind candidate)": ["Alaska"]}
    assert result.alias_rows_used == [("Alabama", "Ind", "ind")]


def test_a_candidate_parenthetical_resolved_by_alias_agrees_where_printed_once(
    tmp_path: Path,
) -> None:
    """(e2) The text before " candidate" is looked up through the aliases too, and an
    alias agrees only where its figure is printed once in that printing. A rule that
    looked up the label map alone would leave both lines to the residual."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"tax": "20"}), ("Alaska", {"tax": "30"})],
        columns=CANDIDATE_LABELS,
    )
    aliases = _aliases(tmp_path, [("", "U.S. Taxpayers", "tax")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Right To Life (U.S. Taxpayers candidate)", 20),
                _line("Alaska", CL, 3, "Right To Life (U.S. Taxpayers candidate)", 30),
                _line("Alaska", CL, 3, "Prohibition", 30),
            ]
        },
    )
    result = _match(ed, readers, aliases=aliases)
    assert _rows(result)[("Alabama", "tax")][0] == "second_reading"
    assert _review(result)[("Alaska", "tax")] == "no line"
    assert result.alias_rows_used == [("", "U.S. Taxpayers", "tax")]


def test_a_sum_across_pages_takes_the_lowest_page(tmp_path: Path) -> None:
    """1976 Washington's candidate list runs over pp. 51-52."""
    ed = _edition(tmp_path, [("Alabama", {"other": "30"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 4, "Scattering", 20),
                _line("Alabama", CL, 3, "Prohibition", 10),
            ]
        },
    )
    assert _rows(_match(ed, readers))[("Alabama", "other")] == (
        "second_reading",
        CL,
        "3",
        "Prohibition 10 + Scattering 20",
    )


def test_a_note_on_a_page_neither_printing_uses_goes_unused(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"dem": "500", "lib": "20"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democrat", 500),
                ("Alabama", FN, 5, "1", "", "Includes 20 votes for Libertarian."),
            ]
        },
    )
    result = _match(ed, readers)
    assert _review(result)[("Alabama", "lib")] == "no line"
    assert any("printing ambiguous (neither" in n for n in result.notes)


def test_a_doubtful_digit_inside_a_sum_goes_to_review(tmp_path: Path) -> None:
    ed = _edition(tmp_path, [("Alabama", {"other": "30"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                ("Alabama", CL, 2, "Scattering", "20", "1st digit 2 or 7"),
                _line("Alabama", CL, 2, "Prohibition", 10),
            ]
        },
    )
    assert _review(_match(ed, readers))[("Alabama", "other")] == (
        "doubtful digit Scattering 20: 1st digit 2 or 7"
    )


def test_one_use_per_line_counts_an_ambiguous_cell_s_candidates(
    tmp_path: Path,
) -> None:
    """Other is ambiguous (Others 30, or Liberal 20 + Prohibition 10), so it chooses
    nothing; its candidates still hold Liberal, which Doe's one fusion sum uses."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"doe": "120", "other": "30"})],
        columns=CANDIDATE,
        column_type="candidate",
    )
    aliases = _aliases(tmp_path, [("", "Democratic", "doe")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Democratic", 100),
                _line("Alabama", CL, 2, "Liberal", 20),
                _line("Alabama", CL, 2, "Prohibition", 10),
                _line("Alabama", CL, 2, "Others", 30),
            ]
        },
    )
    review = _review(_match(ed, readers, aliases=aliases, fusion=True))
    assert review[("Alabama", "other")].startswith("ambiguous")
    assert review[("Alabama", "doe")] == "line shared with other"


def test_fusion_names_the_other_lines_and_takes_no_named_column(
    tmp_path: Path,
) -> None:
    ed, readers, aliases = _fusion_case(tmp_path)
    result = _match(ed, readers, aliases=aliases, fusion=True)
    note = {(g.state, g.column_id): g for g in result.rows}[("New York", "doe")]
    assert "Liberal" in note.reading_note
    # Democratic 100 + Republican 90 would sum to 190: a named column never fuses.
    (tmp_path / "b").mkdir()
    ed2 = _edition(
        tmp_path / "b",
        [("New York", {"doe": "190", "roe": "90"})],
        columns=CANDIDATE,
        column_type="candidate",
    )
    readers2 = _readers(
        tmp_path / "b",
        {
            "a.tsv": [
                _line("New York", CL, 7, "Democratic", 100),
                _line("New York", CL, 7, "Republican", 90),
            ]
        },
    )
    assert _review(_match(ed2, readers2, aliases=aliases, fusion=True))[
        ("New York", "doe")
    ] == "no line"


def test_a_single_line_that_disagrees_with_a_ruling_literal_goes_to_review(
    tmp_path: Path,
) -> None:
    ed = _edition(tmp_path, [("Ohio", {"other": "50"})])
    drops = [DecidedDrop(YEAR, "Ohio", "Richard Roe", "Conservative", 50, "test")]
    readers = _readers(
        tmp_path, {"a.tsv": [_line("Ohio", CL, 9, "Conservative Party", 50)]}
    )
    assert _review(_match(ed, readers, drops=drops))[("Ohio", "other")] == (
        "label 'Conservative Party' disagrees with ruling literal 'Conservative'"
    )


def test_a_credited_line_spells_only_its_heading_s_column(tmp_path: Path) -> None:
    """The literal's figure also supports Libertarian under another label: that cell
    is not spelled with, or refused by, a literal scoped to Other."""
    ed = _edition(tmp_path, [("New York", {"lib": "100", "other": "100"})])
    credited = [
        CreditedLine(YEAR, "New York", "Other", "Working Families", 100, "John Doe",
                     CL, "test")
    ]  # fmt: skip
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("New York", CL, 8, "Libertarian", 100),
                _line("New York", RC, 9, "Working Families", 100),
            ]
        },
    )
    rows = _rows(_match(ed, readers, credited=credited))
    assert rows[("New York", "lib")] == ("second_reading", CL, "8", "")
    assert rows[("New York", "other")] == (
        "second_reading",
        RC,
        "9",
        "Working Families 100",
    )


def test_a_literal_counts_as_carried_only_when_its_row_is_written(
    tmp_path: Path,
) -> None:
    """A first term matches a drop literal; a second term fails another literal's
    label, so nothing is written and both literals are reported uncarried."""
    ed = _edition(tmp_path, [("Ohio", {"other": "80"})])
    drops = [
        DecidedDrop(YEAR, "Ohio", "Richard Roe", "Conservative", 50, "test"),
        DecidedDrop(YEAR, "Ohio", "Richard Roe", "Liberty", 30, "test"),
    ]
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Ohio", CL, 9, "Conservative", 50),
                _line("Ohio", CL, 9, "Freedom", 30),
            ]
        },
    )
    result = _match(ed, readers, drops=drops)
    assert ("Ohio", "other") in _review(result)
    assert result.literals_uncarried == [
        "Ohio: Conservative 50 is carried by no reading's lines",
        "Ohio: Liberty 30 is carried by no reading's lines",
    ]


def test_a_literal_carried_by_an_existing_row_is_not_reported(tmp_path: Path) -> None:
    existing = [
        "Ohio\tother\t1\tsecond_reading\tcandidate_list\t9\tConservative 50\t\t"
    ]
    ed = _edition(tmp_path, [("Ohio", {"other": "50"})], readings=existing)
    drops = [DecidedDrop(YEAR, "Ohio", "Richard Roe", "Conservative", 50, "test")]
    result = _match(ed, _readers(tmp_path, {"a.tsv": []}), drops=drops)
    assert result.literals_uncarried == []


def test_an_alias_to_the_total_agrees_only_where_printed_once(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    aliases = _aliases(tmp_path, [("Alabama", "Tota", "total")])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", RC, 4, "Tota", 820),
                _line("Alabama", RC, 4, "Prohibition", 820),
            ]
        },
    )
    result = _match(ed, readers, aliases=aliases)
    assert _review(result)[("Alabama", "total")] == "no line"
    assert result.alias_sha256 == hashlib.sha256(aliases.read_bytes()).hexdigest()


def test_an_ambiguous_reason_shows_the_count_and_the_first_five(
    tmp_path: Path,
) -> None:
    ed = _edition(tmp_path, [("Alabama", {"other": "2"})])
    readers = _readers(
        tmp_path,
        {"a.tsv": [_line("Alabama", CL, 2, f"Line {k}", 1) for k in range(8)]},
    )
    reason = _review(_match(ed, readers))[("Alabama", "other")]
    assert reason.startswith("ambiguous: 28 supports; ")
    assert reason.count(" | ") == m.MAX_AMBIGUOUS_SHOWN - 1


def test_the_doubtful_line_named_is_the_first_in_canonical_order(
    tmp_path: Path,
) -> None:
    ed = _edition(tmp_path, [("Alabama", {"other": "30"})])
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                ("Alabama", CL, 2, "Prohibition", "10", "first"),
                ("Alabama", CL, 2, "Scattering", "20", "second"),
            ]
        },
    )
    # One page, so only _order's figure (largest first) decides: file order, label
    # order and Line's own ordering would all name Prohibition.
    assert _review(_match(ed, readers))[("Alabama", "other")] == (
        "doubtful digit Scattering 20: second"
    )


# ------------------------------------------- round-1 review: input and writes


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        (("Alabama", CL, 2, "Democrat", "500\u00b9", ""), "whole number"),
        (("Alabama", CL, 2, "Democrat", "\uff15\uff10\uff10", ""), "whole number"),
        (("Alabama", CL, "\u00b2", "Democrat", "500", ""), "not a page"),
        (("Alabama", CL, 2, "Democrat", "1" * 10, ""), "whole number"),
        (("Alabama", CL, 2, "Peace\u00a0+\u00a0Freedom", "5", ""), "' + '"),
        (("Alabama", CL, 2, "Peace \uff0b Freedom", "5", ""), "' + '"),
        (("Alabama", CL, 2, "Peace\u200eFreedom", "5", ""), "category C character"),
        (("Alabama", CL, 2, "Peace\x85Freedom", "5", ""), "category C character"),
        (("Alabama", CL, 2, "Peace\ue000Freedom", "5", ""), "category C character"),
        (("Alabama", FN, 2, "1", "", "x" * (m.MAX_NOTE_LENGTH + 1)), "note text"),
    ],
)
def test_reader_text_is_checked_in_the_form_it_is_used(
    tmp_path: Path, row: tuple[Any, ...], problem: str
) -> None:
    ed = _edition(tmp_path, ONE)
    result = _match(ed, _readers(tmp_path, {"a.tsv": [row]}))
    assert any(problem in p for p in result.refusal), result.refusal


@pytest.mark.parametrize(
    "text",
    [
        "Includes 500 votes for Peace + Freedom, and 3 votes Scattering.",
        "Includes 500 votes for Peace\x01Freedom.",
        "Includes 1234567890 votes for Libertarian.",
        "Includes 1,234,567,890 votes for Libertarian.",
    ],
)
def test_a_note_with_an_unsafe_label_or_figure_is_unparseable(text: str) -> None:
    assert m.parse_note(text) == ([], False)


def test_a_repeated_existing_key_is_refused(tmp_path: Path) -> None:
    row = "Alabama\tdem\t1\teye_check\t\t\t\t\tre-read"
    ed = _edition(tmp_path, ONE, readings=[row, row.replace("re-read", "again")])
    result = _match(ed, _readers(tmp_path, {"a.tsv": []}))
    assert result.refusal == ["readings.tsv repeats Alabama dem part 1"]
    assert result.output == ""


@pytest.mark.parametrize(
    "mangle",
    [
        lambda t: t.replace("\n", "\r\n"),
        lambda t: t.replace("\t1\teye_check", "\t01\teye_check"),
    ],
    ids=["crlf", "leading-zero"],
)
def test_a_readings_file_match_would_not_write_back_is_refused(
    tmp_path: Path, mangle: Any
) -> None:
    ed = _edition(tmp_path, ONE, readings=["Alabama\tdem\t1\teye_check\t\t\t\t\tx"])
    path = ed / "readings.tsv"
    path.write_bytes(mangle(path.read_text()).encode())
    result = _match(ed, _readers(tmp_path, {"a.tsv": []}))
    assert result.refusal and "not in the form match writes" in result.refusal[0]


def test_rows_out_of_table_order_are_refused(tmp_path: Path) -> None:
    ed = _edition(
        tmp_path,
        ONE,
        readings=[
            "Alabama\trep\t1\teye_check\t\t\t\t\tx",
            "Alabama\tdem\t1\teye_check\t\t\t\t\tx",
        ],
    )
    result = _match(ed, _readers(tmp_path, {"a.tsv": []}))
    assert result.refusal and "not in the form match writes" in result.refusal[0]


def test_a_run_that_adds_no_row_reports_none(tmp_path: Path) -> None:
    ed = _edition(tmp_path, ONE)
    result = _match(ed, _readers(tmp_path, {"a.tsv": [_line("Alabama", CL, 2, "X", 1)]}))
    assert result.new_rows == 0


def test_write_readings_renames_a_temporary_file_and_keeps_the_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ed = _edition(tmp_path, ONE)
    target = ed / "readings.tsv"
    target.chmod(0o640)
    before = target.read_bytes()

    def broken_replace(src: Any, dst: Any) -> None:
        raise OSError("rename failed")

    monkeypatch.setattr(m.os, "replace", broken_replace)
    with pytest.raises(OSError, match="rename failed"):
        m.write_readings(ed, "new text\n")
    assert target.read_bytes() == before
    assert not list(ed.glob(".readings.*.tmp"))
    monkeypatch.undo()
    m.write_readings(ed, "new text\n")
    assert target.read_text() == "new text\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o640



# ------------------------------------------- acceptance gate: Class B survivors


def test_a_write_in_label_with_no_write_in_column_is_a_residual_label(
    tmp_path: Path,
) -> None:
    """With no Write-in column, a "Write-ins" line reaches Other only by the residual
    fallback, so it is listed among the labels sent there; the write-in headings never
    become a direct key for the residual."""
    ed = _edition(
        tmp_path,
        [("Alabama", {"doe": "100", "other": "6"})],
        columns=CANDIDATE,
        column_type="candidate",
    )
    readers = _readers(
        tmp_path,
        {
            "a.tsv": [
                _line("Alabama", CL, 2, "Doe", 100),
                _line("Alabama", CL, 2, "Write-ins", 6),
            ]
        },
    )
    result = _match(ed, readers)
    assert _rows(result)[("Alabama", "other")][0] == "second_reading"
    assert result.residual_labels == {"Write-ins": ["Alabama"]}


def test_a_literal_matched_into_a_cell_with_an_existing_row_stays_uncarried(
    tmp_path: Path,
) -> None:
    """``match`` writes nothing over an existing row, so a literal its support would
    have carried is still uncarried when that row's ``lines`` does not carry it. Both
    cells have rows, so no total-by-sum row can carry it either."""
    existing = [
        "Ohio\tother\t1\teye_check\t\t\t\t\tre-read on the table",
        "Ohio\ttotal\t1\teye_check\t\t\t\t\tre-read on the table",
    ]
    ed = _edition(tmp_path, [("Ohio", {"other": "50"})], readings=existing)
    drops = [DecidedDrop(YEAR, "Ohio", "Richard Roe", "Conservative", 50, "test")]
    readers = _readers(tmp_path, {"a.tsv": [_line("Ohio", CL, 9, "Conservative", 50)]})
    result = _match(ed, readers, drops=drops)
    assert result.new_rows == 0
    assert result.literals_uncarried == [
        "Ohio: Conservative 50 is carried by no reading's lines"
    ]
