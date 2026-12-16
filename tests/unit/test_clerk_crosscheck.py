"""Unit tests for ``scripts/clerk_crosscheck.py``, the Clerk-vs-MIT cross-check tool (#733).

Every input is synthetic: the lines and classification files under
``tests/fixtures/clerk/`` and the 51-jurisdiction editions built here (in the
package's transcription format, D145) hold invented figures, never a Clerk, MIT or
UCSB value. The script is loaded by path, as the other ``scripts/`` tools' tests do.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pandas as pd
import pytest

from tests.clerk_test_rulings import patch_cli_rulings
from usvote.clerk.__main__ import main as clerk_main
from usvote.clerk.sources import CLERK_EDITIONS
from usvote.mit.read import EXPECTED_COLUMNS
from usvote.mit.reconcile import MIT_STATE_RECONCILIATIONS
from usvote.transcription import CellAddress, TranscriptionError, pins_from_catalog
from usvote.transcription_checks import ClerkCorrection

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures" / "clerk"
YEAR = 1980
REP, DEM = "REAGAN, RONALD", "CARTER, JIMMY"
COLUMNS = {"total": "total", "rep": "reagan_r", "dem": "carter_d"}
CATALOG_PINS = pins_from_catalog(CLERK_EDITIONS)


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


def _canonical(label: str) -> str:
    return MIT_STATE_RECONCILIATIONS[label]


def _write_edition(
    root: Path,
    *,
    year: int = YEAR,
    overrides: dict[str, tuple[int, int, int]] | None = None,
    typo: dict[str, int] | None = None,
    total_delta: int = 0,
    drop: str | None = None,
    reading_pages: dict[str, dict[str, int]] | None = None,
) -> Path:
    """Write a 51-jurisdiction edition in the package's format (D145) matching
    :func:`_mit_frame`. ``overrides`` sets a state's (dem, rep, total), its other
    column absorbing the rest so the row still adds up; ``typo`` then moves a state's
    Democratic cell by the given amount after the totals are summed (a cell that does
    not add up); ``total_delta`` moves the grand total. Every popular-vote figure has
    a second reading in the candidate list on page 14 unless ``reading_pages`` says
    otherwise. The pin is the catalog's, so ``check`` and the CLI accept it."""
    pin = CATALOG_PINS[year]
    d = root / str(year)
    d.mkdir()
    edition = {
        "year": str(year),
        "source_url": pin.source_url,
        "sha256": pin.sha256,
        "citation": "Synthetic edition. Office of the Clerk, U.S. House of "
        f"Representatives; clerk.house.gov, {pin.source_url}",
        "table_title": "Synthetic national table",
        "table_title_page": "5",
        "table_pages": "5-6",
        "column_type": "candidate",
        "measure_heading": "Synthetic heading",
        "measure_heading_page": "1",
        "denominator_wording": "",
        "denominator_page": "",
        "denominator_note": "",
        "denominator_none": "The synthetic edition prints no wording on its totals.",
        "denominator_kind": "printed",
        "denominator_rule": "",
    }
    (d / "edition.tsv").write_text(
        "key\tvalue\n" + "".join(f"{k}\t{v}\n" for k, v in edition.items())
    )
    (d / "columns.tsv").write_text(
        "column_id\theading\tpage\tvote_kind\tparty_printed\tcandidate\tev_column_id\n"
        "carter_d\tCarter (Democrat)\t5\tpopular\tDemocrat\tJimmy Carter\t\n"
        "reagan_r\tReagan (Republican)\t5\tpopular\tRepublican\tRonald Reagan\t\n"
        "other\tOther\t5\tpopular\t\t\t\n"
    )
    lines = ["state\tstate_printed\tpage\tcarter_d\treagan_r\tother\ttotal"]
    readings = [
        "state\tcolumn_id\tpart\tstatus\tprinting\tprinting_page\tlines\tqualifier"
        "\treading_note"
    ]
    sums = [0, 0, 0, 0]
    for i, label in enumerate(STATES):
        if label == drop:
            continue
        dem, rep, o = _figures(i)
        dem, rep, tot = (overrides or {}).get(label, (dem, rep, dem + rep + o))
        row = [dem, rep, tot - dem - rep, tot]
        sums = [a + b for a, b in zip(sums, row, strict=True)]
        row[0] += (typo or {}).get(label, 0)
        state = _canonical(label)
        lines.append("\t".join([state, "", "5", *map(str, row)]))
        pages = (reading_pages or {}).get(label, {})
        for column in ("carter_d", "reagan_r", "other", "total"):
            page = pages.get(column, 14)
            readings.append(
                f"{state}\t{column}\t1\tsecond_reading\tcandidate_list\t{page}\t\t\t"
            )
    sums[3] += total_delta
    lines.append("\t".join(["TOTAL", "Grand total", "6", *map(str, sums)]))
    (d / "table.tsv").write_text("\n".join(lines) + "\n")
    (d / "notes.tsv").write_text("marker\tstate\tlocus\tcolumn_id\tpart\ttext\tpage\n")
    (d / "readings.tsv").write_text("\n".join(readings) + "\n")
    return d


def _compare(edition: Path, load_mit: object = None, **kw: object) -> dict[str, object]:
    return tool.compare(  # type: ignore[no-any-return]
        edition,
        load_mit or _mit_frame,
        kw.pop("columns", COLUMNS),
        pins=CATALOG_PINS,
        corrections=kw.pop("corrections", ()),
    )


def _correction(state: str, column_id: str, **kw: object) -> ClerkCorrection:
    return ClerkCorrection(
        address=CellAddress(YEAR, state, column_id),
        source="Synthetic edition, p. 5",
        explanation="A synthetic correction for the test.",
        **kw,  # type: ignore[arg-type]
    )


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

    def test_state_missing_one_nominee_is_an_error(self) -> None:
        df = _mit_frame()
        ak = df["state"] == "ALASKA"
        rep_rows = ak & (df["candidate"] == REP)
        # keep Alaska's totals reconciling once its Reagan rows are gone
        df.loc[ak, "totalvotes"] -= int(df.loc[rep_rows, "candidatevotes"].sum())
        df = df.loc[~rep_rows]
        with pytest.raises(
            tool.CrossCheckError, match="ALASKA: MIT has no row for the Ronald Reagan"
        ):
            tool.mit_side(df, YEAR)

    def test_no_democratic_nominee_is_an_error(self) -> None:
        df = _mit_frame()
        df.loc[df["party_simplified"] == "DEMOCRAT", "party_simplified"] = "OTHER"
        with pytest.raises(
            tool.CrossCheckError, match=r"one DEMOCRAT nominee in MIT, found \[\]"
        ):
            tool.mit_side(df, YEAR)

    def test_missing_jurisdiction_is_an_error(self) -> None:
        with pytest.raises(tool.CrossCheckError, match="no nominee rows"):
            tool.mit_side(_mit_frame(drop_state="WYOMING"), YEAR)

    def test_year_absent_is_an_error(self) -> None:
        with pytest.raises(tool.CrossCheckError, match="no rows for 1984"):
            tool.mit_side(_mit_frame(), 1984)


# --- compare ---------------------------------------------------------------------


class TestCompare:
    def test_all_match(self, tmp_path: Path) -> None:
        rec = _compare(_write_edition(tmp_path))
        assert (rec["year"], rec["match"], rec["compared"]) == (YEAR, 51, 51)
        assert rec["accepted_mismatches"] == rec["corrected_figures"] == []
        rows = rec["rows"]
        assert isinstance(rows, list)
        assert rows[0]["clerk"]["national_page"] == 5

    def test_differences_are_clerk_minus_mit(self, tmp_path: Path) -> None:
        i = STATES.index("IOWA")
        d, r, o = _figures(i)
        edition = _write_edition(
            tmp_path, overrides={"IOWA": (d, r - 1, d + r + o + 3)}
        )
        rec = _compare(edition)
        rows = rec["rows"]
        assert isinstance(rows, list)
        iowa = next(x for x in rows if x["state"] == "IOWA")
        assert iowa["diffs"] == {
            "total": [d + r + o + 3, d + r + o, 3],
            "rep": [r - 1, r, -1],
        }
        assert rec["match"] == 50

    def test_the_year_is_the_editions(self, tmp_path: Path) -> None:
        """A 1984 edition is compared with MIT's 1984 rows, which the 1980 frame
        lacks."""
        with pytest.raises(tool.CrossCheckError, match="MIT has no rows for 1984"):
            _compare(_write_edition(tmp_path, year=1984))

    def test_refuses_an_edition_that_does_not_add_up_before_reading_mit(
        self, tmp_path: Path
    ) -> None:
        def _never() -> pd.DataFrame:
            raise AssertionError("MIT was read for an edition that does not add up")

        with pytest.raises(TranscriptionError, match="national total: the figures"):
            _compare(_write_edition(tmp_path, total_delta=1), _never)

    def test_a_printed_mismatch_is_carried_into_the_record(
        self, tmp_path: Path
    ) -> None:
        edition = _write_edition(tmp_path, total_delta=1)
        printed = int((edition / "table.tsv").read_text().split("\t")[-1])
        fix = _correction(
            "TOTAL",
            "total",
            kind="printed_mismatch",
            disagrees_with="national_cells",
            printed=printed,
            difference=1,
        )
        rec = _compare(edition, corrections=(fix,))
        assert rec["accepted_mismatches"] == [
            f"TOTAL:total printed {printed:,} (difference +1)"
        ]
        assert rec["match"] == 51

    def test_a_set_figure_is_compared_as_corrected(self, tmp_path: Path) -> None:
        i = STATES.index("IOWA")
        d = _figures(i)[0]
        edition = _write_edition(tmp_path, typo={"IOWA": 1})
        fix = _correction(
            "Iowa",
            "carter_d",
            kind="set",
            disagrees_with="national_total",
            printed=d + 1,
            corrected=d,
            basis="column_remainder",
        )
        rec = _compare(edition, corrections=(fix,))
        assert rec["match"] == 51
        assert rec["corrected_figures"] == [
            f"IOWA:carter_d printed {d + 1:,}, corrected to {d:,} (column_remainder)"
        ]

    def test_a_differs_correction_is_disclosed(self, tmp_path: Path) -> None:
        d = _figures(STATES.index("IOWA"))[0]
        fix = _correction(
            "Iowa",
            "carter_d",
            kind="differs",
            disagrees_with="recapitulation",
            printed=d,
            other_figure=d + 10,
            other_page=20,
        )
        rec = _compare(_write_edition(tmp_path), corrections=(fix,))
        assert rec["differing_printings"] == [
            f"IOWA:carter_d national table {d:,}, the recapitulation (p. 20) {d + 10:,}"
        ]

    def test_an_empty_cell_or_a_whole_row_is_described(self) -> None:
        """A ``differs`` may name an empty cell or a state the table has no row for;
        its description must not fail on the empty figure."""
        empty = _correction(
            "Iowa",
            "other",
            kind="differs",
            disagrees_with="state_section",
            printed=None,
            other_figure=7,
            other_page=3,
        )
        row = dataclasses.replace(empty, address=CellAddress(YEAR, "Iowa", ""))
        assert tool._describe(empty) == (
            "IOWA:other national table empty, the state_section (p. 3) 7"
        )
        assert tool._describe(row) == (
            "IOWA national table empty, the state_section (p. 3) 7"
        )

    def test_list_page_comes_from_the_candidate_list_readings(
        self, tmp_path: Path
    ) -> None:
        edition = _write_edition(
            tmp_path,
            reading_pages={
                "ALABAMA": {"carter_d": 15, "other": 30},
                "ALASKA": {"total": 3},
            },
        )
        rows = _compare(edition)["rows"]
        assert isinstance(rows, list)
        assert [r["clerk"]["list_page"] for r in rows[:3]] == [[14, 15], [3, 14], [14]]

    def test_missing_jurisdiction_in_the_edition_is_an_error(
        self, tmp_path: Path
    ) -> None:
        with pytest.raises(tool.CrossCheckError, match=r"missing \['OHIO'\]"):
            _compare(_write_edition(tmp_path, drop="OHIO"))

    def test_columns_must_name_the_editions_columns(self, tmp_path: Path) -> None:
        with pytest.raises(tool.CrossCheckError, match=r"\['lib'\]"):
            _compare(_write_edition(tmp_path), columns={**COLUMNS, "dem": "lib"})

    @pytest.mark.parametrize(
        "spec", ["total=total,rep=reagan_r", "total=total,rep=R,dem=D,x=Y", "total"]
    )
    def test_parse_columns_rejects_malformed(self, spec: str) -> None:
        with pytest.raises(tool.CrossCheckError):
            tool.parse_columns(spec)

    def _argv(self, edition: Path, mit: Path, out: Path) -> list[str]:
        return [
            "compare",
            str(edition),
            str(mit),
            str(out),
            "--columns",
            "total=total,rep=reagan_r,dem=carter_d",
        ]

    def test_cli_writes_the_year_record(self, tmp_path: Path) -> None:
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        out = tmp_path / "cmp.json"
        assert tool.main(self._argv(_write_edition(tmp_path), mit, out)) == 0
        rec = json.loads(out.read_text())[str(YEAR)]
        assert rec["match"] == 51
        # CLERK_CORRECTIONS holds 1932's constant, which a 1980 record never carries.
        assert rec["accepted_mismatches"] == []
        assert rec["corrected_figures"] == rec["differing_printings"] == []
        assert tool.load_cmp(out)[YEAR]["compared"] == 51

    def test_cli_passes_the_packages_corrections(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An edition that needs a correction passes only if ``compare`` is handed
        ``CLERK_CORRECTIONS``."""
        d = _figures(STATES.index("IOWA"))[0]
        fix = _correction(
            "Iowa",
            "carter_d",
            kind="set",
            disagrees_with="national_total",
            printed=d + 1,
            corrected=d,
            basis="column_remainder",
        )
        monkeypatch.setattr(tool, "CLERK_CORRECTIONS", (fix,))
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        out = tmp_path / "cmp.json"
        edition = _write_edition(tmp_path, typo={"IOWA": 1})
        assert tool.main(self._argv(edition, mit, out)) == 0
        assert json.loads(out.read_text())[str(YEAR)]["match"] == 51

    def test_cli_mit_errors_exit_2(self, tmp_path: Path) -> None:
        mit = tmp_path / "mit.csv"
        mit.write_text("year,state\n1980,ALASKA\n")  # lacks MIT's columns
        out = tmp_path / "o.json"
        assert tool.main(self._argv(_write_edition(tmp_path), mit, out)) == 2

    def test_cli_refusal_exits_2(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        out = tmp_path / "o.json"
        edition = _write_edition(tmp_path, total_delta=1)
        assert tool.main(self._argv(edition, mit, out)) == 2
        assert not out.exists()
        assert "national total: the figures sum to" in capsys.readouterr().err

    def test_there_is_no_checksum_subcommand(self) -> None:
        """An edition is checked by ``python -m usvote.clerk check`` (#786)."""
        with pytest.raises(SystemExit):
            tool.main(["checksum", "table.tsv"])

    def test_the_built_edition_passes_the_package_check(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The builder writes a valid edition, so the failures above are the ones
        each test plants. Its two party headings take the test-local 1980 entries
        (``tests/clerk_test_rulings.py``)."""
        patch_cli_rulings(monkeypatch)
        edition = _write_edition(tmp_path)
        assert clerk_main(["check", str(edition)]) == 0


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
        # the TOTAL line is never paired; Write-in 7 vs MIT's unnamed 9 are left over
        assert out["ALASKA"]["clerk_only"] == [("Write-in", 7)]
        assert out["ALASKA"]["mit_only"] == [("(no name) ()", 9)]

    def test_read_lines_rejects_separators(self, tmp_path: Path) -> None:
        p = tmp_path / "l.tsv"
        p.write_text("state\tlabel\tvotes\tpage\nX\tA\t1,000\t3\n")
        with pytest.raises(tool.CrossCheckError, match="not an integer"):
            tool.read_lines(p)

    def test_cli_prints_only_differing_states_of_that_year(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cmp_ = tmp_path / "cmp.json"
        cmp_.write_text(
            json.dumps(
                {
                    "1980": {
                        "match": 1,
                        "compared": 2,
                        "rows": [
                            {
                                "state": "ALASKA",
                                "clerk": {},
                                "mit": {},
                                "diffs": {"total": [1, 2, -1]},
                            },
                            {"state": "ALABAMA", "clerk": {}, "mit": {}, "diffs": {}},
                        ],
                    }
                }
            )
        )
        lines = tmp_path / "l.tsv"
        lines.write_text(
            "state\tlabel\tvotes\tpage\n"
            "ALASKA\tDemocratic\t1000\t3\nALASKA\tWrite-in\t7\t3\n"
            "ALABAMA\tDemocratic\t5\t2\n"
        )
        mit = _mit_frame(extra=None)
        mit = mit.loc[mit["state"] == "ALASKA"].copy()
        mit.loc[mit["party_simplified"] == "DEMOCRAT", "candidatevotes"] = 500
        other_year = mit.assign(year=1984)
        other_year.loc[:, "candidatevotes"] = 7  # would pair Write-in 7 if read
        csv_path = tmp_path / "mit.csv"
        pd.concat([mit, other_year]).to_csv(csv_path, index=False)
        assert tool.main(["linediff", str(cmp_), str(csv_path), str(lines)]) == 0
        out = capsys.readouterr().out
        assert "1980 ALASKA:" in out
        assert "ALABAMA" not in out
        assert "Clerk only: [('Democratic', 1000), ('Write-in', 7)]" in out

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
        assert (
            "| Alaska ⚑ | 11 | 10 | +1 | 7 | 6 | +1 | 4 | 4 | 0 | "
            "no candidate-list reading; table 9 |" in out
        )
        assert "| District of Columbia | 10 | 10 | 0 |" in out
        assert "- **Alaska** — *candidate grouped differently.* Synthetic:" in out
        assert "Electoral College recipients with no popular-vote line: none." in out

    def test_list_page_cited_first(self) -> None:
        rec = _year_record()
        rec["rows"][0]["clerk"]["list_page"] = [14, 15]  # type: ignore[index]
        rec["rows"][1]["clerk"]["list_page"] = [2]  # type: ignore[index]
        out = tool.render({}, {1980: rec})
        assert (
            "| Alaska | 10 | 10 | 0 | 6 | 6 | 0 | 4 | 4 | 0 | 14, 15; table 9 |" in out
        )
        assert "| 4 | 4 | 0 | 2; table 9 |" in out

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

    def test_differing_printings_disclosed(self) -> None:
        rec = _year_record()
        rec["differing_printings"] = [
            "IOWA:carter_d national table 1,000, the candidate_list (p. 14) 1,010"
        ]
        out = tool.render({}, {1980: rec})
        assert (
            "Another printing of the edition shows a different figure at 1 place(s); "
            "the comparison follows the national table (docs/corrections.md): "
            "IOWA:carter_d national table 1,000, the candidate_list (p. 14) 1,010."
            in out
        )

    def test_corrected_figures_disclosed(self) -> None:
        rec = _year_record()
        rec["corrected_figures"] = [
            "IOWA:carter_d printed 1,001, corrected to 1,000 (column_remainder)"
        ]
        out = tool.render({}, {1980: rec})
        assert (
            "1 figure(s) are corrected from the national table's own cells, totals or "
            "notes (docs/corrections.md): IOWA:carter_d printed 1,001, corrected to "
            "1,000 (column_remainder)." in out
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


def test_script_imports_no_ucsb_module() -> None:
    """The firewall (D022/D030), import half: an AST scan of the tool's imports finds
    no ``usvote.ucsb`` module, in either ``import`` or ``from ... import`` form."""
    tree = ast.parse((REPO / "scripts" / "clerk_crosscheck.py").read_text())
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
            imported += [f"{node.module}.{a.name}" for a in node.names]
    assert imported, "the scan found no imports at all"
    assert not [m for m in imported if m.split(".")[:2] == ["usvote", "ucsb"]]


def test_script_names_no_ucsb_env_var() -> None:
    """The firewall, path half: the tool's text never names a ``USVOTE_UCSB*``
    variable (a string check; it does not trace paths built at run time)."""
    assert "USVOTE_UCSB" not in (REPO / "scripts" / "clerk_crosscheck.py").read_text()


# --- the two JSON inputs ---------------------------------------------------------


class TestJsonInputs:
    @pytest.mark.parametrize(
        ("classify", "message"),
        [
            (
                {"1980|ALASKA": {"cause": "x"}},
                "needs a string 'cause' and a string 'evidence'",
            ),
            (
                {"1980-ALASKA": {"cause": "x", "evidence": "y"}},
                "is not '<year>|<STATE>'",
            ),
            ({"no_popular_vote_line": {"1988": "Bentsen"}}, "lists of names"),
            (["not", "an", "object"], "expected a JSON object"),
        ],
    )
    def test_malformed_classify_exits_2(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        classify: object,
        message: str,
    ) -> None:
        c = tmp_path / "classify.json"
        c.write_text(json.dumps(classify))
        cmp_ = tmp_path / "cmp.json"
        cmp_.write_text(json.dumps({"1980": _year_record()}))
        assert tool.main(["render", str(c), str(cmp_)]) == 2
        assert message in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("record", "message"),
        [
            ({"1980": {"rows": []}}, "needs integer 'match' and 'compared'"),
            (
                {"1980": {"match": 1, "compared": 1, "rows": [{"state": "X"}]}},
                "has a row without",
            ),
            ({"year": {"match": 0, "compared": 0, "rows": []}}, "is not a year"),
        ],
    )
    def test_malformed_cmp_exits_2(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        record: object,
        message: str,
    ) -> None:
        cmp_ = tmp_path / "cmp.json"
        cmp_.write_text(json.dumps(record))
        assert tool.main(["render", str(FIXTURES / "classify.json"), str(cmp_)]) == 2
        assert message in capsys.readouterr().err
        mit = tmp_path / "mit.csv"
        _mit_frame().to_csv(mit, index=False)
        argv = ["linediff", str(cmp_), str(mit), str(FIXTURES / "lines.tsv")]
        assert tool.main(argv) == 2

    def test_invalid_json_exits_2(self, tmp_path: Path) -> None:
        c = tmp_path / "classify.json"
        c.write_text("{not json")
        assert tool.main(["render", str(c), str(c)]) == 2

    def test_fixture_classify_is_well_formed(self) -> None:
        assert "1980|ALASKA" in tool.load_classify(FIXTURES / "classify.json")

    @pytest.mark.parametrize(
        "row",
        [
            {"state": 1, "clerk": {}, "mit": {}, "diffs": {}},
            {"state": "X", "mit": {}, "diffs": {}},
            {"state": "X", "clerk": {}, "diffs": {}},
            {"state": "X", "clerk": {}, "mit": {}},
            {"state": "X", "clerk": {}, "mit": {}, "diffs": []},
        ],
        ids=["state-not-str", "no-clerk", "no-mit", "no-diffs", "diffs-not-object"],
    )
    def test_load_cmp_rejects_each_row_defect_alone(
        self, tmp_path: Path, row: dict[str, object]
    ) -> None:
        # Each case differs from a valid row by one field, so every sub-check of
        # the row shape must fire on its own.
        valid = {"state": "X", "clerk": {}, "mit": {}, "diffs": {}}
        ok = tmp_path / "ok.json"
        ok.write_text(
            json.dumps({"1980": {"match": 1, "compared": 1, "rows": [valid]}})
        )
        assert tool.load_cmp(ok)[1980]["rows"] == [valid]
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"1980": {"match": 1, "compared": 1, "rows": [row]}}))
        with pytest.raises(tool.CrossCheckError, match="has a row without"):
            tool.load_cmp(bad)

    @pytest.mark.parametrize(
        "record",
        [
            {"compared": 1, "rows": []},
            {"match": 1, "rows": []},
            {"match": 1, "compared": 1},
            {"match": 1, "compared": 1, "rows": {}},
        ],
        ids=["no-match", "no-compared", "no-rows", "rows-not-list"],
    )
    def test_load_cmp_rejects_each_record_defect_alone(
        self, tmp_path: Path, record: dict[str, object]
    ) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"1980": record}))
        with pytest.raises(tool.CrossCheckError, match="needs integer 'match'"):
            tool.load_cmp(bad)

    @pytest.mark.parametrize(
        "entry",
        [
            {"evidence": "y"},
            {"cause": "x"},
            {"cause": 1, "evidence": "y"},
            {"cause": "x", "evidence": 2},
        ],
        ids=["no-cause", "no-evidence", "cause-not-str", "evidence-not-str"],
    )
    def test_load_classify_rejects_each_entry_defect_alone(
        self, tmp_path: Path, entry: dict[str, object]
    ) -> None:
        bad = tmp_path / "classify.json"
        bad.write_text(json.dumps({"1980|ALASKA": entry}))
        with pytest.raises(tool.CrossCheckError, match="needs a string 'cause'"):
            tool.load_classify(bad)
