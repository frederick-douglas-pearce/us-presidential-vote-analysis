"""Unit tests for ``scripts/clerk_crosscheck.py``, the Clerk-vs-MIT cross-check tool (#733).

Every input is synthetic: the small tables under ``tests/fixtures/clerk/`` and the
51-jurisdiction tables built here hold invented figures, never a Clerk, MIT or UCSB
value. The script is loaded by path, as the other ``scripts/`` tools' tests do.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pandas as pd
import pytest

from usvote.mit.read import EXPECTED_COLUMNS
from usvote.mit.reconcile import MIT_STATE_RECONCILIATIONS

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures" / "clerk"
YEAR = 1980
REP, DEM = "REAGAN, RONALD", "CARTER, JIMMY"
COLUMNS = {"total": "Total", "rep": "Republican", "dem": "Democratic"}


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "clerk_crosscheck", REPO / "scripts" / "clerk_crosscheck.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["clerk_crosscheck"] = module
    spec.loader.exec_module(module)
    return module


tool = _load()
STATES = sorted(MIT_STATE_RECONCILIATIONS)


# --- synthetic builders ----------------------------------------------------------


def _figures(i: int) -> tuple[int, int, int]:
    """Invented (dem, rep, other) for the i-th jurisdiction."""
    return 1000 + i, 2000 + 3 * i, 50 + i


def _mit_frame(
    *,
    year: int = YEAR,
    rep: str = REP,
    dem: str = DEM,
    extra: list[dict[str, object]] | None = None,
    drop_state: str | None = None,
) -> pd.DataFrame:
    """A MIT-shaped frame: per state a D row, an R row split into a party line plus
    a fusion line coded OTHER, a write-in-flagged D row and a minor candidate."""
    rows: list[dict[str, object]] = []
    for i, st in enumerate(STATES):
        if st == drop_state:
            continue
        d, r, o = _figures(i)
        total = d + r + o
        base = {"year": year, "state": st, "totalvotes": total, "notes": ""}
        rows += [
            {
                **base,
                "candidate": dem,
                "party_simplified": "DEMOCRAT",
                "candidatevotes": d - 5,
                "writein": False,
            },
            {
                **base,
                "candidate": dem,
                "party_simplified": "DEMOCRAT",
                "candidatevotes": 5,
                "writein": True,
            },
            {
                **base,
                "candidate": rep,
                "party_simplified": "REPUBLICAN",
                "candidatevotes": r - 20,
                "writein": False,
            },
            {
                **base,
                "candidate": rep,
                "party_simplified": "OTHER",
                "candidatevotes": 20,
                "writein": False,
            },
            {
                **base,
                "candidate": "MINOR, A",
                "party_simplified": "OTHER",
                "candidatevotes": o,
                "writein": False,
            },
        ]
    rows += extra or []
    df = pd.DataFrame(rows)
    for col in EXPECTED_COLUMNS:
        if col not in df:
            df[col] = ""
    df["party_detailed"] = df["party_simplified"]
    return df


def _table_rows(
    overrides: dict[str, tuple[int, int, int]] | None = None,
) -> list[dict[str, str]]:
    """A national-table grid matching :func:`_mit_frame`, with optional per-state
    (dem, rep, total) overrides; the TOTAL row is the sum, so it always checks."""
    out: list[dict[str, str]] = []
    sums = [0, 0, 0]
    for i, st in enumerate(STATES):
        d, r, o = _figures(i)
        dem, rep, tot = (overrides or {}).get(st, (d, r, d + r + o))
        sums = [sums[0] + dem, sums[1] + rep, sums[2] + tot]
        out.append(
            {
                "state": st,
                "Democratic": str(dem),
                "Republican": str(rep),
                "Total": str(tot),
                "page": "9",
            }
        )
    out.append(
        {
            "state": "TOTAL",
            "Democratic": str(sums[0]),
            "Republican": str(sums[1]),
            "Total": str(sums[2]),
            "page": "",
        }
    )
    return out


def _write_tsv(path: Path, rows: list[dict[str, str]]) -> Path:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter="\t")
        w.writeheader()
        w.writerows(rows)
    return path


# --- checksum --------------------------------------------------------------------


class TestChecksum:
    def test_partial_grid_passes_column_sums(self) -> None:
        result = tool.checksum(tool.read_table(FIXTURES / "partial_ok.tsv"))
        assert result.ok
        assert result.rows == 3
        assert result.columns == ["Democratic", "Republican", "Total"]

    def test_partial_grid_fails_row_sums_under_complete(self) -> None:
        # D + R never equals Total on a partial grid: the reason the row check is opt-in.
        result = tool.checksum(
            tool.read_table(FIXTURES / "partial_ok.tsv"), complete=True
        )
        assert {m.key for m in result.failures} == {
            "ALPHA:Total",
            "BETA:Total",
            "GAMMA:Total",
        }

    def test_complete_grid_passes_row_sums(self) -> None:
        assert tool.checksum(
            tool.read_table(FIXTURES / "complete_ok.tsv"), complete=True
        ).ok

    def test_column_mismatch_fails_and_names_the_cell(self) -> None:
        rows = tool.read_table(FIXTURES / "partial_ok.tsv")
        rows[0]["Republican"] = "201"
        result = tool.checksum(rows)
        assert not result.ok
        assert [(m.key, m.computed, m.printed) for m in result.failures] == [
            ("TOTAL:Republican", 264, 263)
        ]

    def test_row_mismatch_reported_only_under_complete(self) -> None:
        rows = tool.read_table(FIXTURES / "printing_error.tsv")
        assert {m.key for m in tool.checksum(rows).failures} == {"TOTAL:Total"}
        assert {m.key for m in tool.checksum(rows, complete=True).failures} == {
            "TOTAL:Total",
            "BETA:Total",
        }

    def test_accept_mismatch_admits_only_the_named_cells(self) -> None:
        rows = tool.read_table(FIXTURES / "printing_error.tsv")
        one = tool.checksum(rows, complete=True, accept=["BETA:Total"])
        assert not one.ok
        assert [m.key for m in one.accepted] == ["BETA:Total"]
        assert [m.key for m in one.failures] == ["TOTAL:Total"]
        both = tool.checksum(rows, complete=True, accept=["BETA:Total", "TOTAL:Total"])
        assert both.ok
        assert {m.key for m in both.accepted} == {"BETA:Total", "TOTAL:Total"}

    def test_accepting_a_cell_that_matches_is_an_error(self) -> None:
        with pytest.raises(tool.CrossCheckError, match="do not mismatch"):
            tool.checksum(
                tool.read_table(FIXTURES / "partial_ok.tsv"), accept=["ALPHA:Total"]
            )

    def test_cli_exit_status(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert tool.main(["checksum", str(FIXTURES / "partial_ok.tsv")]) == 0
        assert tool.main(["checksum", str(FIXTURES / "printing_error.tsv")]) == 1
        assert "MISMATCH TOTAL:Total" in capsys.readouterr().out
        assert (
            tool.main(
                [
                    "checksum",
                    str(FIXTURES / "printing_error.tsv"),
                    "--accept-mismatch",
                    "TOTAL:Total",
                ]
            )
            == 0
        )

    @pytest.mark.parametrize(
        ("content", "message"),
        [
            ("state\tTotal\nA\t1\n", "exactly one 'TOTAL' row"),
            ("state\tTotal\nA\t1\nA\t1\nTOTAL\t2\n", "more than once"),
            ("state\tTotal\nA\t1,000\nTOTAL\t1000\n", "no separators"),
            ("name\tTotal\nTOTAL\t1\n", "no 'state' column"),
        ],
    )
    def test_read_table_rejects_malformed(
        self, tmp_path: Path, content: str, message: str
    ) -> None:
        p = tmp_path / "t.tsv"
        p.write_text(content)
        with pytest.raises(tool.CrossCheckError, match=message):
            tool.read_table(p)


# --- the MIT side ----------------------------------------------------------------


class TestMitSide:
    def test_nominees_derived_through_the_name_map(self) -> None:
        _, nominees = tool.mit_side(_mit_frame(), YEAR)
        # canonical (Electoral College) names from MIT_CANDIDATE_RECONCILIATIONS
        assert nominees == {"rep": "Ronald Reagan", "dem": "Jimmy Carter"}

    def test_fusion_and_write_in_rows_count_for_the_nominee(self) -> None:
        figures, _ = tool.mit_side(_mit_frame(), YEAR)
        i = STATES.index("ALASKA")
        d, r, o = _figures(i)
        assert figures["ALASKA"] == {"total": d + r + o, "rep": r, "dem": d}

    def test_two_republican_nominees_is_an_error(self) -> None:
        extra = [
            {
                "year": YEAR,
                "state": "ALASKA",
                "candidate": "FORD, GERALD",
                "party_simplified": "REPUBLICAN",
                "candidatevotes": 1,
                "writein": False,
                "totalvotes": 0,
                "notes": "",
            }
        ]
        df = _mit_frame(extra=extra)
        # keep the state's totals reconciling with the extra row
        df.loc[df["state"] == "ALASKA", "totalvotes"] = (
            df.loc[df["state"] == "ALASKA", "totalvotes"].max() + 1
        )
        with pytest.raises(tool.CrossCheckError, match="one REPUBLICAN nominee"):
            tool.mit_side(df, YEAR)

    def test_missing_jurisdiction_is_an_error(self) -> None:
        with pytest.raises(tool.CrossCheckError, match="no nominee rows"):
            tool.mit_side(_mit_frame(drop_state="WYOMING"), YEAR)

    def test_year_absent_is_an_error(self) -> None:
        with pytest.raises(tool.CrossCheckError, match="no rows for 1984"):
            tool.mit_side(_mit_frame(), 1984)


# --- compare ---------------------------------------------------------------------


class TestCompare:
    def test_all_match(self) -> None:
        rec = tool.compare(_table_rows(), _mit_frame(), YEAR, COLUMNS)
        assert (rec["match"], rec["compared"]) == (51, 51)
        assert rec["accepted_mismatches"] == []
        assert rec["rows"][0]["clerk"]["national_page"] == 9

    def test_differences_are_clerk_minus_mit(self) -> None:
        i = STATES.index("IOWA")
        d, r, o = _figures(i)
        rec = tool.compare(
            _table_rows({"IOWA": (d, r - 1, d + r + o + 3)}),
            _mit_frame(),
            YEAR,
            COLUMNS,
        )
        iowa = next(x for x in rec["rows"] if x["state"] == "IOWA")
        assert iowa["diffs"] == {
            "total": [d + r + o + 3, d + r + o, 3],
            "rep": [r - 1, r, -1],
        }
        assert rec["match"] == 50

    def test_refuses_a_table_that_fails_its_checksum(self) -> None:
        rows = _table_rows()
        rows[-1]["Total"] = str(int(rows[-1]["Total"]) + 1)
        with pytest.raises(
            tool.CrossCheckError, match="fails its checksum, so MIT is not compared"
        ):
            tool.compare(rows, _mit_frame(), YEAR, COLUMNS)

    def test_accepted_mismatch_is_carried_into_the_record(self) -> None:
        rows = _table_rows()
        rows[-1]["Total"] = str(int(rows[-1]["Total"]) + 1)
        rec = tool.compare(rows, _mit_frame(), YEAR, COLUMNS, accept=["TOTAL:Total"])
        assert len(rec["accepted_mismatches"]) == 1
        assert rec["accepted_mismatches"][0].startswith("TOTAL:Total")

    def test_missing_jurisdiction_in_the_table_is_an_error(self) -> None:
        rows = [r for r in _table_rows() if r["state"] != "OHIO"]
        rows[-1] = dict(rows[-1])
        i = STATES.index("OHIO")
        d, r, o = _figures(i)
        rows[-1].update(
            Democratic=str(int(rows[-1]["Democratic"]) - d),
            Republican=str(int(rows[-1]["Republican"]) - r),
            Total=str(int(rows[-1]["Total"]) - (d + r + o)),
        )
        with pytest.raises(tool.CrossCheckError, match=r"missing \['OHIO'\]"):
            tool.compare(rows, _mit_frame(), YEAR, COLUMNS)

    @pytest.mark.parametrize(
        "spec", ["total=Total,rep=Republican", "total=Total,rep=R,dem=D,x=Y", "total"]
    )
    def test_parse_columns_rejects_malformed(self, spec: str) -> None:
        with pytest.raises(tool.CrossCheckError):
            tool.parse_columns(spec)

    def test_cli_writes_the_year_record(self, tmp_path: Path) -> None:
        table = _write_tsv(tmp_path / "t.tsv", _table_rows())
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        out = tmp_path / "cmp.json"
        code = tool.main(
            [
                "compare",
                str(table),
                str(mit),
                str(YEAR),
                str(out),
                "--columns",
                "total=Total,rep=Republican,dem=Democratic",
            ]
        )
        assert code == 0
        assert json.loads(out.read_text())[str(YEAR)]["match"] == 51

    def test_cli_refusal_exits_2(self, tmp_path: Path) -> None:
        rows = _table_rows()
        rows[-1]["Total"] = "1"
        table = _write_tsv(tmp_path / "t.tsv", rows)
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        code = tool.main(
            [
                "compare",
                str(table),
                str(mit),
                str(YEAR),
                str(tmp_path / "o.json"),
                "--columns",
                "total=Total,rep=Republican,dem=Democratic",
            ]
        )
        assert code == 2
        assert not (tmp_path / "o.json").exists()


# --- linediff --------------------------------------------------------------------


class TestLinediff:
    def test_pairs_equal_counts_and_leaves_the_rest(self) -> None:
        lines = tool.read_lines(FIXTURES / "lines.tsv")
        mit = pd.DataFrame(
            {
                "state": ["ALASKA"] * 4,
                "candidate": [
                    "CARTER, JIMMY",
                    "REAGAN, RONALD",
                    "REAGAN, RONALD",
                    None,
                ],
                "party_detailed": ["DEMOCRAT", "REPUBLICAN", "INDEPENDENT", ""],
                "candidatevotes": [1000, 1500, 25, 9],
            }
        )
        out = tool.linediff(["ALASKA"], lines, mit)
        # the Total line is never paired; Write-in 7 vs MIT's unnamed 9 are left over
        assert out["ALASKA"]["clerk_only"] == [("Write-in", 7)]
        assert out["ALASKA"]["mit_only"] == [("(no name) ()", 9)]

    def test_repeated_counts_pair_once_each(self) -> None:
        lines = [
            {"state": "X", "label": "A", "votes": "5"},
            {"state": "X", "label": "B", "votes": "5"},
        ]
        mit = pd.DataFrame(
            {
                "state": ["X"],
                "candidate": ["C"],
                "party_detailed": ["P"],
                "candidatevotes": [5],
            }
        )
        assert tool.linediff(["X"], lines, mit)["X"] == {
            "clerk_only": [("B", 5)],
            "mit_only": [],
        }


# --- render ----------------------------------------------------------------------


def _year_record(diff_state: str | None = None) -> dict[str, object]:
    rows = []
    for st in ("ALASKA", "DISTRICT OF COLUMBIA"):
        clerk = {"total": 10, "rep": 6, "dem": 4, "national_page": 9}
        mit = {"total": 10, "rep": 6, "dem": 4}
        diffs = {}
        if st == diff_state:
            clerk = {**clerk, "rep": 7, "total": 11}
            diffs = {"total": [11, 10, 1], "rep": [7, 6, 1]}
        rows.append({"state": st, "clerk": clerk, "mit": mit, "diffs": diffs})
    return {
        "rows": rows,
        "match": 2 - (diff_state is not None),
        "compared": 2,
        "accepted_mismatches": [],
    }


class TestRender:
    def test_classified_discrepancy_and_table(self) -> None:
        classify = json.loads((FIXTURES / "classify.json").read_text())
        out = tool.render(classify, {1980: _year_record("ALASKA")})
        assert "(`1980election.pdf`)" in out
        assert "**1 of 2** jurisdictions" in out
        assert "| Alaska ⚑ | 11 | 10 | +1 | 7 | 6 | +1 | 4 | 4 | 0 | table 9 |" in out
        assert "| District of Columbia | 10 | 10 | 0 |" in out
        assert "- **Alaska** — *candidate grouped differently.* Synthetic:" in out
        assert "Electoral College recipients with no popular-vote line: none." in out

    def test_unclassified_and_unrecorded_are_flagged(self) -> None:
        out = tool.render({}, {1984: _year_record("ALASKA")})
        assert "- **Alaska** — UNCLASSIFIED" in out
        assert "no popular-vote line: not recorded." in out

    def test_recipients_listed(self) -> None:
        classify = {
            "no_popular_vote_line": {
                "1988": ["Lloyd Bentsen (1 elector, West Virginia)"]
            }
        }
        out = tool.render(classify, {1988: _year_record()})
        assert "no popular-vote line: Lloyd Bentsen (1 elector, West Virginia)." in out
        assert "discrepancies" not in out

    def test_accepted_mismatches_disclosed(self) -> None:
        rec = _year_record()
        rec["accepted_mismatches"] = ["TOTAL:Total: sum 11 vs printed 10 (+1)"]
        out = tool.render({}, {1980: rec})
        assert (
            "does not add up at 1 cell(s), recorded as found: TOTAL:Total: sum 11 vs printed 10 (+1)."
            in out
        )

    @pytest.mark.parametrize(
        ("year", "name"),
        [
            (1996, "1996election.pdf"),
            (2012, "2012election.pdf"),
            (2016, "statistics2016.pdf"),
        ],
    )
    def test_edition_file(self, year: int, name: str) -> None:
        assert tool.edition_file(year) == name

    def test_cli_renders_years_in_order(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        a, b = tmp_path / "a.json", tmp_path / "b.json"
        a.write_text(json.dumps({"1988": _year_record()}))
        b.write_text(json.dumps({"1980": _year_record()}))
        assert (
            tool.main(["render", str(FIXTURES / "classify.json"), str(a), str(b)]) == 0
        )
        out = capsys.readouterr().out
        assert out.index("## 1980") < out.index("## 1988")


def test_script_reads_no_ucsb_input() -> None:
    """The firewall (D022/D030): the tool imports nothing UCSB and reads no UCSB path."""
    text = (REPO / "scripts" / "clerk_crosscheck.py").read_text()
    assert "usvote.ucsb" not in text
    assert "USVOTE_UCSB" not in text
