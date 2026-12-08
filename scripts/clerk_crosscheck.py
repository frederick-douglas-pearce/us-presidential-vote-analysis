"""Cross-check a House Clerk edition's presidential returns against MIT (#733).

The durable version of the scratch scripts #730 and #727 wrote in a scratchpad
(their first versions are on issue #733). It covers what #732 uses: checking a
hand-transcribed national table, comparing it with MIT under #730's frozen
matching rule, pairing a differing state's lines, and rendering the overlap
tables of ``.claude/specs/research-pv-clerk-overlap.md``. The procedure around
these commands, including the judgment steps no script can carry, is in
``.claude/skills/clerk-crosscheck/SKILL.md``.

Subcommands::

    checksum <table.tsv> [--complete] [--accept-mismatch STATE:COLUMN ...]
    compare  <table.tsv> <mit_csv> <year> <out.json>
             --columns total=<label>,rep=<label>,dem=<label>
             [--complete] [--accept-mismatch STATE:COLUMN ...]
    linediff <cmp.json> <mit_csv> <lines.tsv>
    render   <classify.json> <cmp.json> [<cmp.json> ...]

**The national-table TSV.** A header row; a ``state`` column holding the
edition's state labels (MIT's upper-case spelling, e.g. ``DISTRICT OF
COLUMBIA``); one column per transcribed figure, headed with the edition's own
column label; a ``page`` column (the PDF page). Figures are integers as printed,
with no separators. The printed totals row is kept, with ``TOTAL`` in the
``state`` column. A partial grid (only the Democratic, Republican and Total
columns, as #730 and #732 transcribe) is normal. Optional ``notes`` and ``ev``
columns are carried but never summed.

**What the tool cannot enforce.** It refuses to compare a table that fails its
checksum, but it cannot stop anyone opening MIT before the transcription is
finished. That order (freeze the rule, transcribe, checksum, then read MIT) is a
human step; the skill states it.

**Seams for E17.** :func:`checksum` is the one function ``compare`` calls; E17-S8's
in-package validator replaces it. :func:`edition_file` derives an edition's file
name from its year; E17-S7's corpus manifest (D138) replaces it.

No UCSB input is read (D022/D030).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from usvote.mit.read import load_mit_president_csv
from usvote.mit.reconcile import MIT_STATE_RECONCILIATIONS, reconcile_mit
from usvote.mit.transform import transform_mit

#: Columns of the national-table TSV that are never summed.
NON_FIGURE_COLUMNS: frozenset[str] = frozenset({"state", "page", "notes", "ev"})
#: The ``state`` value of the printed totals row.
TOTAL_ROW = "TOTAL"
#: The three primary-tier figures of #730's matching rule.
MEASURES: tuple[str, ...] = ("total", "rep", "dem")

#: MIT's upper-case state labels (the keys of the D020 state map), so the tool
#: holds no state list of its own.
JURISDICTIONS: frozenset[str] = frozenset(MIT_STATE_RECONCILIATIONS)
#: Canonical state name -> MIT's upper-case label.
_LABEL_BY_CANONICAL: dict[str, str] = {
    canonical: label for label, canonical in MIT_STATE_RECONCILIATIONS.items()
}


class CrossCheckError(RuntimeError):
    """A table, an input file or the MIT side failed a check."""


# --- checksum ------------------------------------------------------------------


@dataclass(frozen=True)
class Mismatch:
    """A sum that does not equal its printed figure.

    ``state`` is ``TOTAL`` for a column sum (the column's rows against the
    printed totals row), or the state for a row sum (the row's other figures
    against its ``total_column``).
    """

    state: str
    column: str
    computed: int
    printed: int

    @property
    def key(self) -> str:
        return f"{self.state}:{self.column}"

    def describe(self) -> str:
        diff = self.computed - self.printed
        return (
            f"{self.key}: sum {self.computed:,} vs printed {self.printed:,} ({diff:+,})"
        )


@dataclass
class ChecksumResult:
    """What :func:`checksum` found.

    ``failures`` are mismatches no ``--accept-mismatch`` named; ``accepted`` are
    the named ones, each a Clerk-side finding (the printed table does not add
    up, D137(2)). The table passes only when ``failures`` is empty.
    """

    rows: int
    columns: list[str]
    failures: list[Mismatch] = field(default_factory=list)
    accepted: list[Mismatch] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def read_table(path: str | Path) -> list[dict[str, str]]:
    """Read a national-table TSV, checking its shape.

    Raises :class:`CrossCheckError` when there is no ``state`` column, no
    figure column, not exactly one ``TOTAL`` row, a repeated state, or a figure
    that is not a plain integer.
    """
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        header = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
    if "state" not in header:
        raise CrossCheckError(f"{path}: no 'state' column in the header {header}")
    if not figure_columns(header):
        raise CrossCheckError(f"{path}: no figure column in the header {header}")
    totals = [r for r in rows if r["state"] == TOTAL_ROW]
    if len(totals) != 1:
        raise CrossCheckError(
            f"{path}: expected exactly one {TOTAL_ROW!r} row, found {len(totals)}"
        )
    seen = Counter(r["state"] for r in rows)
    repeated = sorted(s for s, n in seen.items() if n > 1)
    if repeated:
        raise CrossCheckError(f"{path}: state(s) listed more than once: {repeated}")
    for r in rows:
        for c in figure_columns(header):
            v = (r.get(c) or "").strip()
            if v and not v.isdigit():
                raise CrossCheckError(
                    f"{path}: {r['state']}:{c} is {v!r}; figures are integers as "
                    f"printed, with no separators"
                )
    return rows


def figure_columns(header: Iterable[str]) -> list[str]:
    """The columns that hold transcribed figures, in header order."""
    return [c for c in header if c not in NON_FIGURE_COLUMNS]


def _figure(row: Mapping[str, str], column: str) -> int:
    value = (row.get(column) or "").strip()
    return int(value) if value else 0


def checksum(
    rows: Sequence[Mapping[str, str]],
    *,
    complete: bool = False,
    total_column: str = "Total",
    accept: Iterable[str] = (),
) -> ChecksumResult:
    """Check a transcribed national table against its own printed totals.

    Every figure column must sum, over the state rows, to the printed totals
    row. With ``complete`` (every figure column of the table transcribed), each
    state row's other figures must also sum to its ``total_column``; a partial
    grid never satisfies that, so the row check runs only when asked.

    ``accept`` names mismatches (``STATE:COLUMN``; ``TOTAL:COLUMN`` for a column
    sum) that are the printed table's own and are recorded rather than failed.
    Naming a cell that does not mismatch raises :class:`CrossCheckError`, so a
    stale acceptance cannot linger.

    This is the one checksum ``compare`` calls; E17-S8's in-package validator
    replaces it.
    """
    if not rows:
        raise CrossCheckError("the table has no rows")
    header = list(rows[0])
    columns = figure_columns(header)
    states = [r for r in rows if r["state"] != TOTAL_ROW]
    printed = next(r for r in rows if r["state"] == TOTAL_ROW)

    found: list[Mismatch] = []
    for c in columns:
        computed = sum(_figure(r, c) for r in states)
        if computed != _figure(printed, c):
            found.append(Mismatch(TOTAL_ROW, c, computed, _figure(printed, c)))
    if complete:
        if total_column not in columns:
            raise CrossCheckError(
                f"--complete needs a {total_column!r} column; the table has {columns}"
            )
        others = [c for c in columns if c != total_column]
        for r in states:
            computed = sum(_figure(r, c) for c in others)
            if computed != _figure(r, total_column):
                printed_total = _figure(r, total_column)
                found.append(
                    Mismatch(r["state"], total_column, computed, printed_total)
                )

    accepted_keys = set(accept)
    unused = sorted(accepted_keys - {m.key for m in found})
    if unused:
        raise CrossCheckError(
            f"--accept-mismatch names cell(s) that do not mismatch: {unused}"
        )
    return ChecksumResult(
        rows=len(states),
        columns=columns,
        failures=[m for m in found if m.key not in accepted_keys],
        accepted=[m for m in found if m.key in accepted_keys],
    )


# --- the MIT side ----------------------------------------------------------------


def mit_side(
    mit: pd.DataFrame,
    year: int,
    *,
    totals_exceptions: dict[tuple[int, str], int] | None = None,
) -> tuple[dict[str, dict[str, int]], dict[str, str]]:
    """MIT's primary-tier figures for ``year``, by the state's upper-case label.

    Runs the package's own MIT path (``transform_mit`` then ``reconcile_mit``),
    which applies #730's frozen rule: a nominee's votes are summed over every
    MIT row for that candidate, fusion lines and write-in-flagged rows included,
    and the state total is MIT's ``totalvotes``. The nominees are not a literal:
    they are the one Republican and one Democratic candidate the D020 name map
    reconciles for the year. Returns ``(figures, nominees)``, where ``nominees``
    maps ``rep``/``dem`` to the canonical (Electoral College) name.

    Raises :class:`CrossCheckError` unless the year has exactly one canonical
    candidate per party and both are present in every jurisdiction.
    """
    year_rows = mit.loc[mit["year"].astype(int) == year]
    if year_rows.empty:
        raise CrossCheckError(f"MIT has no rows for {year}")
    shaped = reconcile_mit(
        transform_mit(year_rows, totals_exceptions=totals_exceptions)
    )

    nominees: dict[str, str] = {}
    for key, party in (("rep", "REPUBLICAN"), ("dem", "DEMOCRAT")):
        names = sorted(set(shaped.loc[shaped["party"] == party, "candidate"]))
        if len(names) != 1:
            raise CrossCheckError(
                f"{year}: expected one {party} nominee in MIT, found {names}"
            )
        nominees[key] = names[0]

    figures: dict[str, dict[str, int]] = {}
    for canonical, group in shaped.groupby("state"):
        label = _LABEL_BY_CANONICAL[str(canonical)]
        by_candidate = dict(
            zip(group["candidate"], group["candidate_votes"], strict=True)
        )
        missing = [k for k, name in nominees.items() if name not in by_candidate]
        if missing:
            raise CrossCheckError(
                f"{year} {label}: MIT has no row for the "
                f"{', '.join(nominees[k] for k in missing)} (nominee)"
            )
        figures[label] = {
            "total": int(group["state_total_votes"].iloc[0]),
            "rep": int(by_candidate[nominees["rep"]]),
            "dem": int(by_candidate[nominees["dem"]]),
        }
    absent = sorted(JURISDICTIONS - set(figures))
    if absent:
        raise CrossCheckError(f"{year}: MIT has no nominee rows for {absent}")
    return figures, nominees


# --- compare ---------------------------------------------------------------------


def parse_columns(spec: str) -> dict[str, str]:
    """Parse ``total=<label>,rep=<label>,dem=<label>`` into a measure map."""
    out: dict[str, str] = {}
    for part in spec.split(","):
        key, sep, label = part.partition("=")
        if not sep or key.strip() not in MEASURES or not label.strip():
            raise CrossCheckError(
                f"--columns {spec!r}: expected total=<label>,rep=<label>,dem=<label>"
            )
        out[key.strip()] = label.strip()
    if set(out) != set(MEASURES):
        raise CrossCheckError(f"--columns {spec!r}: needs each of {list(MEASURES)}")
    return out


def compare(
    rows: Sequence[Mapping[str, str]],
    mit: pd.DataFrame,
    year: int,
    columns: Mapping[str, str],
    *,
    complete: bool = False,
    accept: Iterable[str] = (),
    totals_exceptions: dict[tuple[int, str], int] | None = None,
) -> dict[str, Any]:
    """Compare a transcribed national table with MIT under #730's rule.

    Runs :func:`checksum` on the same rows first and refuses (raises
    :class:`CrossCheckError`) when it fails. Returns the per-year record
    ``render`` reads: every jurisdiction's Clerk and MIT figures, the
    differences (Clerk minus MIT), the match count, the nominees, and any
    accepted mismatches.
    """
    result = checksum(
        rows, complete=complete, total_column=columns["total"], accept=accept
    )
    if not result.ok:
        raise CrossCheckError(
            "the table fails its checksum, so MIT is not compared: "
            + "; ".join(m.describe() for m in result.failures)
        )
    missing_cols = sorted(set(columns.values()) - set(result.columns))
    if missing_cols:
        raise CrossCheckError(
            f"--columns names column(s) not in the table: {missing_cols}"
        )
    states = {r["state"]: r for r in rows if r["state"] != TOTAL_ROW}
    unknown = sorted(set(states) - JURISDICTIONS)
    absent = sorted(JURISDICTIONS - set(states))
    if unknown or absent:
        raise CrossCheckError(
            f"the table's states do not match the {len(JURISDICTIONS)} "
            f"jurisdictions: unknown {unknown}, missing {absent}"
        )

    figures, nominees = mit_side(mit, year, totals_exceptions=totals_exceptions)
    out_rows: list[dict[str, Any]] = []
    for label in sorted(states):
        r = states[label]
        clerk: dict[str, Any] = {k: _figure(r, columns[k]) for k in MEASURES}
        page = (r.get("page") or "").strip()
        clerk["national_page"] = int(page) if page.isdigit() else None
        m = figures[label]
        diffs = {
            k: [clerk[k], m[k], clerk[k] - m[k]] for k in MEASURES if clerk[k] != m[k]
        }
        out_rows.append({"state": label, "clerk": clerk, "mit": m, "diffs": diffs})
    return {
        "rows": out_rows,
        "match": sum(1 for r in out_rows if not r["diffs"]),
        "compared": len(out_rows),
        "nominees": nominees,
        "accepted_mismatches": [m.describe() for m in result.accepted],
    }


# --- linediff --------------------------------------------------------------------


def read_lines(path: str | Path) -> list[dict[str, str]]:
    """Read a state-page lines TSV (``state, label, votes, page``)."""
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        need = {"state", "label", "votes"}
        if not need <= set(reader.fieldnames or []):
            raise CrossCheckError(f"{path}: the header needs {sorted(need)}")
        return [dict(r) for r in reader]


def linediff(
    differing: Iterable[str],
    clerk_lines: Sequence[Mapping[str, str]],
    mit_rows: pd.DataFrame,
) -> dict[str, dict[str, list[tuple[str, int]]]]:
    """Pair each differing state's Clerk lines with MIT rows by equal vote count.

    ``mit_rows`` are MIT's raw rows for one year (every line, unaggregated).
    Returns, per state, what is left unpaired on each side: the lines that
    locate a difference. #730 located every one of its discrepancies this way.
    """
    out: dict[str, dict[str, list[tuple[str, int]]]] = {}
    for state in differing:
        clerk = [
            (ln["label"], int(ln["votes"]))
            for ln in clerk_lines
            if ln["state"] == state and ln["label"] != "Total"
        ]
        sub = mit_rows.loc[mit_rows["state"] == state]
        mit = [
            (f"{c} ({p})", int(v))
            for c, p, v in zip(
                sub["candidate"].fillna("(no name)"),
                sub["party_detailed"].fillna(""),
                sub["candidatevotes"],
                strict=True,
            )
        ]
        common = Counter(v for _, v in clerk) & Counter(v for _, v in mit)
        out[state] = {
            "clerk_only": _unpaired(clerk, common),
            "mit_only": _unpaired(mit, common),
        }
    return out


def _unpaired(
    items: Sequence[tuple[str, int]], common: Counter[int]
) -> list[tuple[str, int]]:
    budget = Counter(common)
    left: list[tuple[str, int]] = []
    for name, votes in items:
        if budget[votes] > 0:
            budget[votes] -= 1
        else:
            left.append((name, votes))
    return left


# --- render ----------------------------------------------------------------------

#: The edition-file naming switch: the Clerk's own host names files
#: ``statistics<year>.pdf`` from 2016; earlier editions are ``<year>election.pdf``.
_STATISTICS_NAMING_FROM = 2016
#: The ``classify.json`` key holding each year's Electoral College recipients
#: with no popular-vote line.
NO_PV_LINE_KEY = "no_popular_vote_line"


def edition_file(year: int) -> str:
    """The edition's file name as published. E17-S7's manifest replaces this."""
    if year >= _STATISTICS_NAMING_FROM:
        return f"statistics{year}.pdf"
    return f"{year}election.pdf"


def _fmt(v: int | None) -> str:
    return "—" if v is None else f"{v:,}"


def _delta(c: int | None, m: int | None) -> str:
    if c is None or m is None:
        return "—"
    x = c - m
    return "0" if x == 0 else f"{x:+,}"


def _display(label: str) -> str:
    return label.title().replace(" Of ", " of ")


def render(classify: Mapping[str, Any], years: Mapping[int, Mapping[str, Any]]) -> str:
    """Render the overlap tables for each year, in year order.

    ``classify`` maps ``"<year>|<STATE>"`` to ``{"cause", "evidence"}`` (written
    by hand, cause wording checked by ``ba``), plus an optional
    ``no_popular_vote_line`` map of year to the Electoral College recipients
    with no popular-vote line. A discrepancy with no entry prints
    ``UNCLASSIFIED``; a year with no recipient entry prints ``not recorded``.
    """
    no_pv: Mapping[str, Sequence[str]] = classify.get(NO_PV_LINE_KEY, {})
    out: list[str] = []
    for y in sorted(years):
        v = years[y]
        out.append(f"\n## {y}\n")
        out.append(
            f"Edition: *Statistics of the Presidential and Congressional Election* "
            f"of {y} (`{edition_file(y)}`). Agreement on all three primary-tier "
            f"figures: **{v['match']} of {v['compared']}** jurisdictions.\n"
        )
        out.append(
            "| State | Clerk total | MIT total | Δ | Clerk R | MIT R | Δ "
            "| Clerk D | MIT D | Δ | Clerk PDF page(s) |"
        )
        out.append("|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|---|")
        for r in v["rows"]:
            c, m = r["clerk"] or {}, r["mit"] or {}
            pages = ", ".join(str(p) for p in c.get("pages", []))
            if c.get("national_page"):
                pages = (pages + "; " if pages else "") + f"table {c['national_page']}"
            flag = " ⚑" if r["diffs"] else ""
            cells = " | ".join(
                f"{_fmt(c.get(k))} | {_fmt(m.get(k))} | {_delta(c.get(k), m.get(k))}"
                for k in MEASURES
            )
            out.append(f"| {_display(r['state'])}{flag} | {cells} | {pages} |")
        accepted = v.get("accepted_mismatches") or []
        if accepted:
            out.append(
                f"\nThe printed table does not add up at {len(accepted)} "
                f"cell(s), recorded as found: " + "; ".join(accepted) + "."
            )
        recipients = no_pv.get(str(y))
        listed = ", ".join(recipients) if recipients else "none"
        out.append(
            "\nElectoral College recipients with no popular-vote line: "
            + (listed if recipients is not None else "not recorded")
            + "."
        )
        disc = [r for r in v["rows"] if r["diffs"]]
        if disc:
            out.append(f"\n### {y} discrepancies\n")
            for r in disc:
                e = classify.get(f"{y}|{r['state']}")
                name = _display(r["state"])
                if e is None:
                    out.append(f"- **{name}** — UNCLASSIFIED")
                else:
                    out.append(f"- **{name}** — *{e['cause']}.* {e['evidence']}")
    return "\n".join(out) + "\n"


# --- CLI -------------------------------------------------------------------------


def _read_mit(path: str) -> pd.DataFrame:
    return load_mit_president_csv(path)


def _cmd_checksum(a: argparse.Namespace) -> int:
    result = checksum(
        read_table(a.table),
        complete=a.complete,
        total_column=a.total_column,
        accept=a.accept_mismatch,
    )
    print(f"{result.rows} rows; columns {result.columns}")
    for m in result.accepted:
        print(f"ACCEPTED (Clerk-side finding) {m.describe()}")
    for m in result.failures:
        print(f"MISMATCH {m.describe()}")
    print("checksum: OK" if result.ok else "checksum: FAILED")
    return 0 if result.ok else 1


def _cmd_compare(a: argparse.Namespace) -> int:
    rec = compare(
        read_table(a.table),
        _read_mit(a.mit_csv),
        a.year,
        parse_columns(a.columns),
        complete=a.complete,
        accept=a.accept_mismatch,
    )
    Path(a.out).write_text(json.dumps({str(a.year): rec}, indent=1) + "\n")
    print(
        f"{a.year}: {rec['match']}/{rec['compared']} jurisdictions match on all "
        f"three (nominees: R {rec['nominees']['rep']}, D {rec['nominees']['dem']})"
    )
    for r in rec["rows"]:
        if r["diffs"]:
            print(f"  {r['state']} {r['diffs']}")
    return 0


def _cmd_linediff(a: argparse.Namespace) -> int:
    cmp_ = json.loads(Path(a.cmp).read_text())
    mit = _read_mit(a.mit_csv)
    lines = read_lines(a.lines)
    for y, v in cmp_.items():
        differing = [r["state"] for r in v["rows"] if r["diffs"]]
        year_rows = mit.loc[mit["year"].astype(int) == int(y)]
        for state, side in linediff(differing, lines, year_rows).items():
            print(f"{y} {state}:")
            print("   Clerk only:", side["clerk_only"])
            print("   MIT only:  ", side["mit_only"])
    return 0


def _cmd_render(a: argparse.Namespace) -> int:
    classify = json.loads(Path(a.classify).read_text())
    years: dict[int, Mapping[str, Any]] = {}
    for p in a.cmp:
        for y, v in json.loads(Path(p).read_text()).items():
            years[int(y)] = v
    sys.stdout.write(render(classify, years))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="clerk_crosscheck", description=(__doc__ or "").split("\n")[0]
    )
    sub = p.add_subparsers(dest="command", required=True)

    def _table_opts(sp: argparse.ArgumentParser) -> None:
        sp.add_argument(
            "--complete",
            action="store_true",
            help="every figure column is transcribed, so check row sums too",
        )
        sp.add_argument(
            "--accept-mismatch",
            action="append",
            default=[],
            metavar="STATE:COLUMN",
            help=(
                "a printed-table mismatch to record, not fail "
                "(TOTAL:COLUMN for a column sum)"
            ),
        )

    c = sub.add_parser("checksum", help="check a transcribed national table")
    c.add_argument("table")
    c.add_argument("--total-column", default="Total")
    _table_opts(c)
    c.set_defaults(func=_cmd_checksum)

    m = sub.add_parser("compare", help="compare a checked table with MIT")
    m.add_argument("table")
    m.add_argument("mit_csv")
    m.add_argument("year", type=int)
    m.add_argument("out")
    m.add_argument(
        "--columns", required=True, help="total=<label>,rep=<label>,dem=<label>"
    )
    _table_opts(m)
    m.set_defaults(func=_cmd_compare)

    ld = sub.add_parser("linediff", help="pair a differing state's lines with MIT rows")
    ld.add_argument("cmp")
    ld.add_argument("mit_csv")
    ld.add_argument("lines")
    ld.set_defaults(func=_cmd_linediff)

    r = sub.add_parser("render", help="render the overlap tables")
    r.add_argument("classify")
    r.add_argument("cmp", nargs="+")
    r.set_defaults(func=_cmd_render)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except CrossCheckError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
