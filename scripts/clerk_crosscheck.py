"""Cross-check a House Clerk edition's presidential returns against MIT (#733).

The durable version of the scratch scripts #730 and #727 wrote in a scratchpad
(their first versions are on issue #733). It covers what #732 uses: checking a
hand-transcribed national table, comparing it with MIT under #730's frozen
matching rule, pairing a differing state's lines, and rendering the overlap
tables of ``.claude/specs/research-pv-clerk-overlap.md``. The procedure around
these commands, including the judgment steps no script can carry, is in
``.claude/skills/clerk-crosscheck/SKILL.md``.

Subcommands::

    checksum <table.tsv> [--complete] [--accept-mismatch STATE:COLUMN=±N ...]
    compare  <table.tsv> <mit_csv> <year> <out.json>
             --columns total=<label>,rep=<label>,dem=<label>
             [--complete] [--accept-mismatch STATE:COLUMN=±N ...]
    linediff <cmp.json> <mit_csv> <lines.tsv>
    render   <classify.json> <cmp.json> [<cmp.json> ...]

Exit status: 0 OK; 1 the table fails its checksum (``checksum`` only); 2 an
input or usage error: a file that is missing or not in its documented shape
(both TSVs and both JSON files are checked where they are read), a MIT CSV the
package rejects, or a refused ``compare``.

**What it reads, and what it does not.** It implements the national-table
reading #730 used for the scanned editions (1976, 1992): all three figures come
from the edition's national table. For the text editions (2000–2024) #730 took
the nominees' figures from the candidate lists instead, which this tool does
not read. Nor does it add a fusion line the candidate list labels as a
nominee's where the national table prints party columns (§11.3); #752 tracks
that, and the skill stops for the owner's ruling when an edition shows one.

**The national-table TSV.** A header row; a ``state`` column holding the
edition's state labels (MIT's upper-case spelling, e.g. ``DISTRICT OF
COLUMBIA``); one column per transcribed figure, headed with the edition's own
column label; a ``page`` column (the national table's PDF page) and an optional
``list_page`` column (the PDF page or pages of the state's candidate list, in
the overlap file's form ``14`` or ``14, 15``, which the overlap file cites
first). Figures are integers as printed, with no separators.
The printed totals row is kept, with ``TOTAL`` in the ``state`` column. A
partial grid (only the Democratic, Republican and Total columns, as #730 and
#732 transcribe) is normal. Optional ``notes`` and ``ev`` columns are carried
but never summed. Every row must have exactly the header's fields.

**The lines TSV** (for ``linediff``): ``state, label, votes, page``, one row per
line of a state's candidate list, votes as integers with no separators; a line
labeled ``TOTAL`` (the list's total) is never paired.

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
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from usvote.config import ConfigError
from usvote.mit.read import MITReadError, load_mit_president_csv
from usvote.mit.reconcile import (
    MIT_STATE_RECONCILIATIONS,
    MITReconcileError,
    reconcile_mit,
)
from usvote.mit.transform import MITTransformError, transform_mit

#: Columns of the national-table TSV that are never summed.
NON_FIGURE_COLUMNS: frozenset[str] = frozenset(
    {"state", "page", "list_page", "notes", "ev"}
)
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


def _read_tsv(
    path: str | Path, required: Iterable[str]
) -> tuple[list[str], list[dict[str, str]]]:
    """Read a TSV, requiring the ``required`` columns and a full row everywhere.

    A row with more fields than the header (a stray tab) or fewer is an error
    naming its line, never a row with a ``None`` key or value. Returns the
    header as read and the rows.
    """
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        header = list(reader.fieldnames or [])
        missing = [c for c in required if c not in header]
        if missing:
            raise CrossCheckError(f"{path}: the header {header} lacks {missing}")
        rows: list[dict[str, str]] = []
        for r in reader:
            if None in r or any(v is None for v in r.values()):
                raise CrossCheckError(
                    f"{path}: line {reader.line_num} does not have the header's "
                    f"{len(header)} fields (a stray or missing tab)"
                )
            rows.append(dict(r))
    return header, rows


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
    figure column, a row whose fields do not match the header, not exactly one
    ``TOTAL`` row, a repeated state, a figure that is not a plain integer, a
    ``page`` that is not one, or a ``list_page`` not in the overlap file's form
    (``14`` or ``14, 15``). Every figure and page value is checked here, where it
    is read; ``compare`` checks the state labels against the jurisdictions.
    """
    header, rows = _read_tsv(path, ["state"])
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
        page = r.get("page", "").strip()
        if page and not page.isdigit():
            raise CrossCheckError(
                f"{path}: {r['state']} page {page!r} is not a PDF page number"
            )
        list_page = r.get("list_page", "").strip()
        if list_page and not _LIST_PAGE.match(list_page):
            raise CrossCheckError(
                f"{path}: {r['state']} list_page {list_page!r} is not a page or "
                f"pages in the overlap file's form ('14' or '14, 15')"
            )
    return rows


#: A candidate list's PDF page(s), as the overlap file cites them: ``14, 15``.
_LIST_PAGE = re.compile(r"^\d+(, \d+)*$")


def list_pages(value: str) -> list[int]:
    """``"14, 15"`` -> ``[14, 15]``; an empty cell -> ``[]``."""
    return [int(p) for p in value.split(",")] if value.strip() else []


def figure_columns(header: Iterable[str]) -> list[str]:
    """The columns that hold transcribed figures, in header order."""
    return [c for c in header if c not in NON_FIGURE_COLUMNS]


def _figure(row: Mapping[str, str], column: str) -> int:
    value = (row.get(column) or "").strip()
    return int(value) if value else 0


_ACCEPT = re.compile(r"^(?P<key>[^:=]+:[^:=]+)=(?P<diff>[+-]?\d+)$")


def parse_acceptances(specs: Iterable[str]) -> dict[str, int]:
    """Parse ``STATE:COLUMN=±N`` acceptances into ``{"STATE:COLUMN": N}``.

    ``N`` is the printed table's own error, computed sum minus printed figure,
    and is required: an acceptance pins the one difference the page shows, so a
    further transcription error in the same cell or column still fails.
    """
    out: dict[str, int] = {}
    for spec in specs:
        m = _ACCEPT.match(spec.strip())
        if not m:
            raise CrossCheckError(
                f"--accept-mismatch {spec!r}: expected STATE:COLUMN=±N, the "
                f"difference (sum minus printed) the page shows"
            )
        if m["key"] in out:
            raise CrossCheckError(f"--accept-mismatch names {m['key']} twice")
        out[m["key"]] = int(m["diff"])
    return out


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

    ``accept`` names mismatches (``STATE:COLUMN=±N``; ``TOTAL:COLUMN=±N`` for a
    column sum) that are the printed table's own, each at the difference the
    page shows; they are recorded rather than failed. A named cell whose
    difference is not ``N`` still fails. Naming a cell that does not mismatch
    raises :class:`CrossCheckError`, so a stale acceptance cannot linger.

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

    accepted = parse_acceptances(accept)
    unused = sorted(set(accepted) - {m.key for m in found})
    if unused:
        raise CrossCheckError(
            f"--accept-mismatch names cell(s) that do not mismatch: {unused}"
        )

    def _is_accepted(m: Mismatch) -> bool:
        return accepted.get(m.key) == m.computed - m.printed

    return ChecksumResult(
        rows=len(states),
        columns=columns,
        failures=[m for m in found if not _is_accepted(m)],
        accepted=[m for m in found if _is_accepted(m)],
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
    load_mit: Callable[[], pd.DataFrame],
    year: int,
    columns: Mapping[str, str],
    *,
    complete: bool = False,
    accept: Iterable[str] = (),
    totals_exceptions: dict[tuple[int, str], int] | None = None,
) -> dict[str, Any]:
    """Compare a transcribed national table with MIT under #730's rule.

    Runs :func:`checksum` on the same rows first and refuses (raises
    :class:`CrossCheckError`) when it fails; ``load_mit`` is called only after
    the table has passed, so a refused table never reads MIT. Returns the
    per-year record ``render`` reads: every jurisdiction's Clerk and MIT
    figures, the differences (Clerk minus MIT), the match count, the nominees,
    and any accepted mismatches.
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

    figures, nominees = mit_side(load_mit(), year, totals_exceptions=totals_exceptions)
    out_rows: list[dict[str, Any]] = []
    for label in sorted(states):
        r = states[label]
        clerk: dict[str, Any] = {k: _figure(r, columns[k]) for k in MEASURES}
        page = (r.get("page") or "").strip()
        clerk["national_page"] = int(page) if page else None
        clerk["list_page"] = list_pages(r.get("list_page") or "")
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
    """Read a state-page lines TSV (``state, label, votes, page``).

    Every row must match the header, and ``votes`` must be an integer with no
    separators.
    """
    _, rows = _read_tsv(path, ["state", "label", "votes"])
    for r in rows:
        if not r["votes"].strip().isdigit():
            raise CrossCheckError(
                f"{path}: {r['state']} {r['label']!r} votes {r['votes']!r} is not "
                f"an integer with no separators"
            )
    return rows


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
            if ln["state"] == state and ln["label"] != TOTAL_ROW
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
    return MIT_STATE_RECONCILIATIONS.get(label, label)


def render(classify: Mapping[str, Any], years: Mapping[int, Mapping[str, Any]]) -> str:
    """Render the overlap tables for each year, in year order.

    ``classify`` maps ``"<year>|<STATE>"`` to ``{"cause", "evidence"}`` (written
    by hand, cause wording checked by ``ba``), plus an optional
    ``no_popular_vote_line`` map of year to the Electoral College recipients
    with no popular-vote line. A discrepancy with no entry prints
    ``UNCLASSIFIED``; a year with no recipient entry prints ``not recorded``.
    The page column follows the overlap file: the candidate list's page, then
    ``table`` and the national table's page. The output is printed for a person
    to paste into the overlap file; nothing here writes that file.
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
            listed = c.get("list_page") or []
            cited = [", ".join(str(p) for p in listed)] if listed else []
            if c.get("national_page"):
                cited.append(f"table {c['national_page']}")
            pages = "; ".join(cited)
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


# --- the two JSON inputs --------------------------------------------------------


def _read_json(path: str | Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CrossCheckError(f"{path}: not valid JSON: {exc}") from exc


def load_classify(path: str | Path) -> dict[str, Any]:
    """Read ``classify.json``, checking its shape (it is written by hand).

    A mapping of ``"<year>|<STATE>"`` to ``{"cause": str, "evidence": str}``,
    plus an optional ``no_popular_vote_line`` mapping year strings to lists of
    names. Anything else raises :class:`CrossCheckError`.
    """
    data = _read_json(path)
    if not isinstance(data, dict):
        raise CrossCheckError(f"{path}: expected a JSON object")
    for key, entry in data.items():
        if key == NO_PV_LINE_KEY:
            if not isinstance(entry, dict) or not all(
                isinstance(y, str)
                and y.isdigit()
                and isinstance(names, list)
                and all(isinstance(n, str) for n in names)
                for y, names in entry.items()
            ):
                raise CrossCheckError(
                    f"{path}: {NO_PV_LINE_KEY} must map year strings to lists of names"
                )
            continue
        year, sep, state = key.partition("|")
        if not (sep and year.isdigit() and state):
            raise CrossCheckError(f"{path}: key {key!r} is not '<year>|<STATE>'")
        if not (
            isinstance(entry, dict)
            and isinstance(entry.get("cause"), str)
            and isinstance(entry.get("evidence"), str)
        ):
            raise CrossCheckError(
                f"{path}: {key} needs a string 'cause' and a string 'evidence'"
            )
    return data


def load_cmp(path: str | Path) -> dict[int, dict[str, Any]]:
    """Read a ``compare`` output, checking its shape.

    A mapping of year to a record with integer ``match`` and ``compared`` and a
    list of ``rows``, each with a ``state``, ``clerk`` and ``mit`` objects and a
    ``diffs`` object. Anything else raises :class:`CrossCheckError`.
    """
    data = _read_json(path)
    if not isinstance(data, dict):
        raise CrossCheckError(f"{path}: expected a JSON object")
    out: dict[int, dict[str, Any]] = {}
    for y, rec in data.items():
        if not (isinstance(y, str) and y.isdigit()):
            raise CrossCheckError(f"{path}: key {y!r} is not a year")
        if not (
            isinstance(rec, dict)
            and isinstance(rec.get("match"), int)
            and isinstance(rec.get("compared"), int)
            and isinstance(rec.get("rows"), list)
        ):
            raise CrossCheckError(
                f"{path}: {y} needs integer 'match' and 'compared' and a list 'rows'"
            )
        for row in rec["rows"]:
            if not (
                isinstance(row, dict)
                and isinstance(row.get("state"), str)
                and isinstance(row.get("clerk"), dict)
                and isinstance(row.get("mit"), dict)
                and isinstance(row.get("diffs"), dict)
            ):
                raise CrossCheckError(
                    f"{path}: {y} has a row without a 'state' and 'clerk', 'mit' "
                    f"and 'diffs' objects: {row!r}"
                )
        out[int(y)] = rec
    return out


# --- CLI -------------------------------------------------------------------------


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
        lambda: load_mit_president_csv(a.mit_csv),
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
    cmp_ = load_cmp(a.cmp)
    lines = read_lines(a.lines)
    mit = load_mit_president_csv(a.mit_csv)
    for y, v in cmp_.items():
        differing = [r["state"] for r in v["rows"] if r["diffs"]]
        year_rows = mit.loc[mit["year"].astype(int) == y]
        for state, side in linediff(differing, lines, year_rows).items():
            print(f"{y} {state}:")
            print("   Clerk only:", side["clerk_only"])
            print("   MIT only:  ", side["mit_only"])
    return 0


def _cmd_render(a: argparse.Namespace) -> int:
    classify = load_classify(a.classify)
    years: dict[int, Mapping[str, Any]] = {}
    for p in a.cmp:
        years.update(load_cmp(p))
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
            metavar="STATE:COLUMN=±N",
            help=(
                "a printed-table mismatch to record, not fail, at the difference "
                "(sum minus printed) the page shows; TOTAL:COLUMN=±N for a column sum"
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
    except (
        CrossCheckError,
        MITReadError,
        MITTransformError,
        MITReconcileError,
        ConfigError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
