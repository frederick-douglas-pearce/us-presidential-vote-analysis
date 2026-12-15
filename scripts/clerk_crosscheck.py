"""Cross-check a House Clerk edition's presidential returns against MIT (#733).

The durable version of the scratch scripts #730 and #727 wrote in a scratchpad
(their first versions are on issue #733). It covers what #732 uses: comparing a
transcribed edition with MIT under #730's frozen matching rule, pairing a differing
state's lines, and rendering the overlap tables of
``.claude/specs/research-pv-clerk-overlap.md``. The procedure around these commands,
including the judgment steps no script can carry, is in
``.claude/skills/clerk-crosscheck/SKILL.md``.

Subcommands::

    compare  <edition_dir> <mit_csv> <out.json>
             --columns total=<column_id>,rep=<column_id>,dem=<column_id>
    linediff <cmp.json> <mit_csv> <lines.tsv>
    render   <classify.json> <cmp.json> [<cmp.json> ...]

There is no ``checksum`` subcommand: an edition is checked by
``python -m usvote.clerk check <edition_dir>``, the package's validator (structure,
checksums and corrections, #786), and ``compare`` calls the same validator itself.

Exit status: 0 OK; 2 an input or usage error: an edition the validator refuses, a
file that is missing or not in its documented shape (both JSON files and the lines
TSV are checked where they are read), or a MIT CSV the package rejects.

**What it reads, and what it does not.** It reads an edition transcribed in the
package's format (D145, ``data/clerk/README.md``): the whole national table, every
cell. All three figures come from the national table, the reading #730 used for the
scanned editions (1976, 1992); a cell corrected by a ``set`` constant
(``usvote.transcription_checks.CLERK_CORRECTIONS``) is read as corrected, and all
three kinds of the edition's corrections (``printed_mismatch``, ``set``, ``differs``)
are carried into the record for disclosure. For the text
editions (2000–2024) #730 took the nominees' figures from the candidate lists
instead, which this tool does not read. Nor does it add a fusion line the candidate
list labels as a nominee's where the national table prints party columns (§11.3);
#752 tracks that, and the skill stops for the owner's ruling when an edition shows
one.

**The lines TSV** (for ``linediff``): ``state, label, votes, page``, one row per
line of a state's candidate list, votes as integers with no separators; a line
labeled ``TOTAL`` (the list's total) is never paired.

**What the tool cannot enforce.** It refuses to compare an edition the validator
refuses, but it cannot stop anyone opening MIT before the transcription is finished.
That order (freeze the rule, transcribe, check, then read MIT) is a human step; the
skill states it.

**Seams for E17.** :func:`compare` reads editions through
``usvote.transcription_checks.load_checked_edition``, the entry point E17-S14 and
E17-S17 use too. :func:`edition_file` reads an edition's file name from the Clerk
edition catalog (:mod:`usvote.clerk.sources`, E17-S7, D138).

No UCSB input is read (D022/D030).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from usvote.clerk.sources import CLERK_EDITIONS, EDITIONS_BY_YEAR
from usvote.config import ConfigError
from usvote.mit.read import MITReadError, load_mit_president_csv
from usvote.mit.reconcile import (
    MIT_STATE_RECONCILIATIONS,
    MITReconcileError,
    reconcile_mit,
)
from usvote.mit.transform import MITTransformError, transform_mit
from usvote.transcription import Pin, TranscriptionError, pins_from_catalog
from usvote.transcription_checks import (
    CLERK_CORRECTIONS,
    ClerkCorrection,
    load_checked_edition,
)

#: The ``state`` value of the printed totals row, and the lines TSV's total line.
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
    """Parse ``total=<column_id>,rep=<column_id>,dem=<column_id>`` into a measure
    map: each names a popular-vote column of the edition, or ``total``."""
    out: dict[str, str] = {}
    for part in spec.split(","):
        key, sep, label = part.partition("=")
        if not sep or key.strip() not in MEASURES or not label.strip():
            raise CrossCheckError(
                f"--columns {spec!r}: expected total=<column_id>,rep=<column_id>,"
                "dem=<column_id>"
            )
        out[key.strip()] = label.strip()
    if set(out) != set(MEASURES):
        raise CrossCheckError(f"--columns {spec!r}: needs each of {list(MEASURES)}")
    return out


def _mit_label(state: str) -> str:
    if state == TOTAL_ROW:
        return TOTAL_ROW
    try:
        return _LABEL_BY_CANONICAL[state]
    except KeyError:
        raise CrossCheckError(f"{state!r} is not one of the jurisdictions") from None


def _figure_text(value: int | None) -> str:
    return "empty" if value is None else f"{value:,}"


def _describe(c: ClerkCorrection) -> str:
    """One correction, for the record ``render`` discloses. A row-level ``differs``
    (no ``column_id``) names the state alone."""
    a = c.address
    part = "" if a.part is None else f" part {a.part}"
    where = _mit_label(a.state) + (f":{a.column_id}{part}" if a.column_id else "")
    printed = _figure_text(c.printed)
    if c.kind == "set":
        return f"{where} printed {printed}, corrected to {c.corrected:,} ({c.basis})"
    if c.kind == "differs":
        return (
            f"{where} national table {printed}, the {c.disagrees_with} "
            f"(p. {c.other_page}) {_figure_text(c.other_figure)}"
        )
    return f"{where} printed {printed} (difference {c.difference:+,})"


def compare(
    edition: str | Path,
    load_mit: Callable[[], pd.DataFrame],
    columns: Mapping[str, str],
    *,
    pins: Mapping[int, Pin],
    corrections: Sequence[ClerkCorrection],
    totals_exceptions: dict[tuple[int, str], int] | None = None,
) -> dict[str, Any]:
    """Compare a transcribed edition (D145) with MIT under #730's rule.

    Reads the edition through :func:`usvote.transcription_checks.load_checked_edition`,
    the package's validator (structure, checksums and corrections, #786), which raises
    :class:`~usvote.transcription.TranscriptionError` for an edition with any problem;
    ``load_mit`` is called only after the edition has passed, so a refused edition
    never reads MIT. The year is the edition's own. Clerk figures are the corrected
    cells, each cell's parts summed. Returns the per-year record ``render`` reads:
    every jurisdiction's Clerk and MIT figures, the differences (Clerk minus MIT), the
    match count, the nominees, and the edition's corrections of all three kinds.
    """
    t = load_checked_edition(Path(edition), pins=pins, corrections=corrections)
    year = t.edition.year
    unknown_cols = sorted(set(columns.values()) - set(t.figure_columns))
    if unknown_cols:
        raise CrossCheckError(
            f"--columns names column(s) the edition has no popular-vote column or "
            f"total for: {unknown_cols}"
        )
    states = {_mit_label(r.state): r for r in t.rows}
    absent = sorted(JURISDICTIONS - set(states))
    if absent:
        raise CrossCheckError(
            f"the edition's states do not match the {len(JURISDICTIONS)} "
            f"jurisdictions: missing {absent}"
        )

    figures, nominees = mit_side(load_mit(), year, totals_exceptions=totals_exceptions)
    measure_columns = set(columns.values())
    out_rows: list[dict[str, Any]] = []
    for label in sorted(states):
        r = states[label]
        clerk: dict[str, Any] = {k: sum(r.cells[columns[k]]) for k in MEASURES}
        clerk["national_page"] = r.page
        clerk["list_page"] = sorted(
            {
                g.printing_page
                for g in t.readings
                if g.state == r.state
                and g.column_id in measure_columns
                and g.printing == "candidate_list"
                and g.printing_page is not None
            }
        )
        m = figures[label]
        diffs = {
            k: [clerk[k], m[k], clerk[k] - m[k]] for k in MEASURES if clerk[k] != m[k]
        }
        out_rows.append({"state": label, "clerk": clerk, "mit": m, "diffs": diffs})
    mine = [c for c in corrections if c.address.year == year]
    return {
        "year": year,
        "rows": out_rows,
        "match": sum(1 for r in out_rows if not r["diffs"]),
        "compared": len(out_rows),
        "nominees": nominees,
        "accepted_mismatches": [
            _describe(c) for c in mine if c.kind == "printed_mismatch"
        ],
        "corrected_figures": [_describe(c) for c in mine if c.kind == "set"],
        "differing_printings": [_describe(c) for c in mine if c.kind == "differs"],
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

#: The ``classify.json`` key holding each year's Electoral College recipients
#: with no popular-vote line.
NO_PV_LINE_KEY = "no_popular_vote_line"
#: The page column's text for a row whose measure figures have no second reading in
#: the candidate list, so the overlap file has no candidate-list page to cite.
NO_LIST_PAGE_MARKER = "no candidate-list reading"


def edition_file(year: int) -> str:
    """The edition's file name as published, from the Clerk edition catalog."""
    return EDITIONS_BY_YEAR[year].filename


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
    ``table`` and the national table's page; a row with no candidate-list reading
    prints :data:`NO_LIST_PAGE_MARKER` in its place. The output is printed for a person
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
            cited = [
                ", ".join(str(p) for p in listed) if listed else NO_LIST_PAGE_MARKER
            ]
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
        corrected = v.get("corrected_figures") or []
        if corrected:
            out.append(
                f"\n{len(corrected)} figure(s) are corrected from the national "
                "table's own cells, totals or notes (docs/corrections.md): "
                + "; ".join(corrected)
                + "."
            )
        differing = v.get("differing_printings") or []
        if differing:
            out.append(
                f"\nAnother printing of the edition shows a different figure at "
                f"{len(differing)} place(s); the comparison follows the national "
                "table (docs/corrections.md): " + "; ".join(differing) + "."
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


def _cmd_compare(a: argparse.Namespace) -> int:
    rec = compare(
        a.edition,
        lambda: load_mit_president_csv(a.mit_csv),
        parse_columns(a.columns),
        pins=pins_from_catalog(CLERK_EDITIONS),
        corrections=CLERK_CORRECTIONS,
    )
    year = _edition_year(rec)
    Path(a.out).write_text(json.dumps({str(year): rec}, indent=1) + "\n")
    print(
        f"{year}: {rec['match']}/{rec['compared']} jurisdictions match on all "
        f"three (nominees: R {rec['nominees']['rep']}, D {rec['nominees']['dem']})"
    )
    for r in rec["rows"]:
        if r["diffs"]:
            print(f"  {r['state']} {r['diffs']}")
    return 0


def _edition_year(rec: Mapping[str, Any]) -> int:
    return int(rec["year"])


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

    m = sub.add_parser("compare", help="compare a checked edition with MIT")
    m.add_argument("edition", help="an edition directory in the D145 format")
    m.add_argument("mit_csv")
    m.add_argument("out")
    m.add_argument(
        "--columns",
        required=True,
        help="total=<column_id>,rep=<column_id>,dem=<column_id>",
    )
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
        TranscriptionError,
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
