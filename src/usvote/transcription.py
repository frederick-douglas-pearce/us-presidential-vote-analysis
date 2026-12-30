"""The House Clerk transcription format: reader, structural checks, locator (E17-S8a).

The House Clerk's *Statistics* (D137, accepted by D143) are read from committed
transcriptions, never from the PDFs (D138 (e)). This module defines what a
transcription is: one directory per edition, ``data/clerk/<year>/``, holding five
tab-separated files (D138 (f), D145):

- ``edition.tsv``: the per-edition metadata, as ``key``/``value`` rows
  (:data:`EDITION_KEYS`): the pin the transcription was read from (``sha256``,
  ``source_url``), the credit D138 (c) asks for (``citation``), the national table's
  title and pages, whether its columns are candidates or parties, the edition's heading
  on what a figure is (D140 (1)), and its own wording on what its totals count with a
  closed kind, ``printed`` or ``derived`` (D140 (2)).
- ``table.tsv``: the national table's grid, one row per state and a ``TOTAL`` row. The
  reserved columns are ``state`` (the state dimension's full name, the key every file
  uses), ``state_printed`` (the label as printed, only where it differs), ``page``, and
  ``total`` where the edition prints row totals. Every other column is a printed column,
  named by its ``column_id``. A cell holds its figure as printed, digits only; a cell
  printing two figures holds them ``;``-separated in print order (1932 Pennsylvania's
  Scattering cell is ``725;34``); an empty cell is one the edition leaves empty.
- ``columns.tsv``: one row per printed column: its heading as printed, its page, its
  ``vote_kind`` (``popular`` or ``electoral``), the party its heading prints (D139 (4)),
  and the candidate it maps to under D141 (1), spelled as the Archives spell the spine
  candidate, or empty for none. In a party-column edition ``ev_column_id`` names the
  electoral-vote column whose heading pairs the party with its nominee (§12.5), or,
  where that heading prints the nominee's name alone, the one whose nominee's
  nominating party for the year (``candidate_party``, D077) is the column's party
  (D148 (1)).
- ``notes.tsv``: one row per printed note marker on a cell (or one part of it), a
  state's name, or a popular-vote column's heading (D148), with the note's text and the
  page it is printed on (D141 (1), (10)).
- ``readings.tsv``: one row per popular-vote figure in a state row, the ``total`` cell
  included: its reading status, ``second_reading`` (with the printing it was read in),
  ``eye_check`` or ``single`` (named), an optional ``digit_unclear`` qualifier, and the
  lines summed where the second reading is a sum of printed lines.

**One cell address**: (year, state, column_id, part), :class:`CellAddress`. #786's
corrections resolve through it. #787's ruled cases name a cell by its column heading,
which ``columns.tsv`` resolves to the address's ``column_id``, with no part (a cell's
figures take one outcome, D145 (3); :mod:`usvote.transcription_rulings`).

**What this module does not do.** It checks structure only. The arithmetic (column,
row and national totals) and the correction constants are
:mod:`usvote.transcription_checks` (E17-S8b, #786, D146), whose
``load_checked_edition`` is the entry point for every reader that uses the figures
except the matcher, which has the sums-only ``load_summed_edition`` (D151 (1));
the heading map, the ruled cases and the note detector are E17-S8c's (#787).

**Electoral-vote cells are a record of the print, never a fact** (D145 (5), as clarified
during #764's review). The spine supplies electoral votes (D006, D141 (1)), and D024 §5
keeps elector counts out of structured warehouse columns. So the reader keeps the
electoral-vote cells apart, in :attr:`Row.electoral_cells`; every popular-vote reader
uses :attr:`Row.cells`, which never holds one. Only modules on the allowlist in
``tests/unit/test_layering.py::test_only_allowlisted_modules_read_electoral_cells``
may name ``electoral_cells``.

**Stdlib-only and top-level by contract** (D145). E17-S8c's checks, E17-S14's load and
E17-S17's publication gate in the snapshot build all read transcriptions, and no
top-level module but the composition roots may import :mod:`usvote.clerk`. So the
edition pins are passed in (:class:`Pin`) rather than imported from
:mod:`usvote.clerk.sources`, and this module imports nothing outside the standard
library (``tests/unit/test_layering.py``).
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Literal, NamedTuple, Protocol, get_args

EDITION_FILE = "edition.tsv"
TABLE_FILE = "table.tsv"
COLUMNS_FILE = "columns.tsv"
NOTES_FILE = "notes.tsv"
READINGS_FILE = "readings.tsv"

#: The five files of one edition's transcription, in reading order.
TRANSCRIPTION_FILES: tuple[str, ...] = (
    EDITION_FILE,
    COLUMNS_FILE,
    TABLE_FILE,
    NOTES_FILE,
    READINGS_FILE,
)

#: Every key ``edition.tsv`` carries, each exactly once. A key whose value does not
#: apply (``denominator_rule`` in a ``printed`` edition) is present and empty.
EDITION_KEYS: tuple[str, ...] = (
    "year",
    "source_url",
    "sha256",
    "citation",
    "table_title",
    "table_title_page",
    "table_pages",
    "column_type",
    "measure_heading",
    "measure_heading_page",
    "denominator_wording",
    "denominator_page",
    "denominator_note",
    "denominator_none",
    "denominator_kind",
    "denominator_rule",
)

COLUMNS_HEADER: tuple[str, ...] = (
    "column_id",
    "heading",
    "page",
    "vote_kind",
    "party_printed",
    "candidate",
    "ev_column_id",
)
NOTES_HEADER: tuple[str, ...] = (
    "marker",
    "state",
    "locus",
    "column_id",
    "part",
    "text",
    "page",
)
READINGS_HEADER: tuple[str, ...] = (
    "state",
    "column_id",
    "part",
    "status",
    "printing",
    "printing_page",
    "lines",
    "qualifier",
    "reading_note",
)

#: The reserved leading columns of ``table.tsv``.
TABLE_LEADING_COLUMNS: tuple[str, ...] = ("state", "state_printed", "page")
#: The reserved trailing column of ``table.tsv``, present where row totals are printed.
TOTAL_COLUMN = "total"
#: Column names ``columns.tsv`` may not use.
RESERVED_COLUMNS: frozenset[str] = frozenset({*TABLE_LEADING_COLUMNS, TOTAL_COLUMN})
#: The ``state`` value of the printed totals row.
TOTAL_ROW = "TOTAL"
#: Separates the figures of a cell that prints more than one.
PART_SEPARATOR = ";"

ColumnType = Literal["candidate", "party"]
DenominatorKind = Literal["printed", "derived"]
VoteKind = Literal["popular", "electoral"]
NoteLocus = Literal["cell", "state_name", "heading"]
ReadingStatus = Literal["second_reading", "eye_check", "single"]
Printing = Literal["candidate_list", "recapitulation"]
Qualifier = Literal["digit_unclear"]

COLUMN_TYPES: tuple[str, ...] = get_args(ColumnType)
DENOMINATOR_KINDS: tuple[str, ...] = get_args(DenominatorKind)
VOTE_KINDS: tuple[str, ...] = get_args(VoteKind)
NOTE_LOCI: tuple[str, ...] = get_args(NoteLocus)
READING_STATUSES: tuple[str, ...] = get_args(ReadingStatus)
PRINTINGS: tuple[str, ...] = get_args(Printing)
QUALIFIERS: tuple[str, ...] = get_args(Qualifier)

#: The years whose transcription is committed under ``data/clerk/``. Hand-set, and
#: checked both ways against the directories there
#: (``tests/unit/test_transcription.py``), so an edition committed without its year,
#: or a year listed with no edition, fails.
#: Each transcription story (E17-S9 to S13) adds its years in the same change.
TRANSCRIBED_YEARS: frozenset[int] = frozenset(
    {1976, 1980, 1984, 1988, 1992, 1996, 2000, 2004, 2008, 2012, 2016, 2020, 2024}
)

_COLUMN_ID = re.compile(r"[a-z][a-z0-9_]*")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_DIGITS = re.compile(r"[0-9]+")
#: Page ranges in ``table_pages``: ``42`` or ``42-43``.
_PAGE_RANGE = re.compile(r"([0-9]+)(?:-([0-9]+))?")
#: The two names D138 (c) asks every citation to credit. It also asks for the edition's
#: URL, which the check requires separately (the citation must contain ``source_url``).
CITATION_CREDITS: tuple[str, ...] = (
    "Office of the Clerk, U.S. House of Representatives",
    "clerk.house.gov",
)


class TranscriptionError(Exception):
    """A transcription cannot be read, or fails the structural checks."""


class CellAddress(NamedTuple):
    """One figure's address (D145 (3)): ``part`` numbers a figure of a cell printing
    more than one, from 1 in print order, and is ``None`` for a cell printing one figure
    or none. An empty ``column_id`` addresses a whole state row (D146 (5))."""

    year: int
    state: str
    column_id: str
    part: int | None = None


class Pin(NamedTuple):
    """What the edition catalog pins for one edition (D138 (d)).

    Passed in by a caller that may import :mod:`usvote.clerk.sources`, since this
    module may not; :func:`pins_from_catalog` builds the mapping from it.
    """

    sha256: str
    source_url: str
    pages: int


class PinnedEdition(Protocol):
    """What :func:`pins_from_catalog` reads from a catalog edition."""

    @property
    def year(self) -> int: ...
    @property
    def sha256(self) -> str: ...
    @property
    def source_url(self) -> str: ...
    @property
    def pages(self) -> int: ...


def pins_from_catalog(editions: Iterable[PinnedEdition]) -> dict[int, Pin]:
    """Build the pin mapping from catalog editions
    (``usvote.clerk.sources.CLERK_EDITIONS``, passed in by the caller)."""
    return {
        e.year: Pin(sha256=e.sha256, source_url=e.source_url, pages=e.pages)
        for e in editions
    }


@dataclass(frozen=True)
class EditionMeta:
    """``edition.tsv``: one edition's metadata (D140 (1), (2); D138 (c), (d))."""

    year: int
    source_url: str
    sha256: str
    citation: str
    table_title: str
    table_title_page: int
    table_pages: tuple[int, int]
    column_type: str
    measure_heading: str
    measure_heading_page: int
    denominator_wording: str
    denominator_page: int | None
    denominator_note: str
    denominator_none: str
    denominator_kind: str
    denominator_rule: str


@dataclass(frozen=True)
class Column:
    """One row of ``columns.tsv``: a printed column of the national table."""

    column_id: str
    heading: str
    page: int
    vote_kind: str
    party_printed: str
    candidate: str
    ev_column_id: str


@dataclass(frozen=True)
class Row:
    """One row of ``table.tsv``. ``cells`` maps each popular-vote column (and ``total``,
    where printed) to the cell's printed figures: empty for an empty cell, two for a
    two-figure cell. ``electoral_cells`` holds the electoral-vote columns apart, as the
    record of the print only (D145 (5)); read it only from an allowlisted module."""

    state: str
    state_printed: str
    page: int
    cells: Mapping[str, tuple[int, ...]]
    electoral_cells: Mapping[str, tuple[int, ...]]


@dataclass(frozen=True)
class Note:
    """One row of ``notes.tsv``: a printed note marker and the note's text."""

    marker: str
    state: str
    locus: str
    column_id: str
    part: int | None
    text: str
    page: int


@dataclass(frozen=True)
class Reading:
    """One row of ``readings.tsv``: how one printed figure was read."""

    state: str
    column_id: str
    part: int
    status: str
    printing: str
    printing_page: int | None
    lines: str
    qualifier: str
    reading_note: str


@dataclass(frozen=True)
class Transcription:
    """One edition's transcription, as read from its directory."""

    path: Path
    edition: EditionMeta
    columns: tuple[Column, ...]
    has_total_column: bool
    rows: tuple[Row, ...]
    total_row: Row
    notes: tuple[Note, ...]
    readings: tuple[Reading, ...]

    @property
    def figure_columns(self) -> tuple[str, ...]:
        """The popular-vote columns, then ``total`` where printed: the keys of
        :attr:`Row.cells`."""
        ids = tuple(c.column_id for c in self.columns if c.vote_kind != "electoral")
        return (*ids, TOTAL_COLUMN) if self.has_total_column else ids


def clerk_data_dir() -> Path:
    """Return the checkout's ``data/clerk/`` directory.

    The transcriptions are committed outside ``src/`` (D138 (f)), so they are not in
    the wheel or the API image; every reader runs from a checkout. The directory is
    found from this module's own path (``src/usvote/transcription.py``), with no
    environment override: readers take a ``data_dir`` argument instead, so tests pass
    fixture directories (D145).
    """
    path = Path(__file__).resolve().parents[2] / "data" / "clerk"
    if not path.is_dir():
        raise TranscriptionError(
            f"No Clerk transcription directory at {path}. The transcriptions are "
            "committed under data/clerk/ in a checkout of the repository and are "
            "not installed with the package."
        )
    return path


def edition_dir(year: int, data_dir: Path | None = None) -> Path:
    """The directory holding ``year``'s transcription."""
    return (data_dir if data_dir is not None else clerk_data_dir()) / str(year)


def committed_years(data_dir: Path | None = None) -> frozenset[int]:
    """The years with a directory under ``data_dir`` (default: ``data/clerk/``)."""
    root = data_dir if data_dir is not None else clerk_data_dir()
    return frozenset(
        int(p.name) for p in root.iterdir() if p.is_dir() and _DIGITS.fullmatch(p.name)
    )


# --------------------------------------------------------------------------- reading


def _read_tsv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        raise TranscriptionError(f"{path.name} is missing from {path.parent}")
    try:
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
            try:
                header = next(reader)
            except StopIteration:
                raise TranscriptionError(f"{path.name} is empty") from None
            rows: list[dict[str, str]] = []
            for lineno, values in enumerate(reader, start=2):
                if len(values) != len(header):
                    raise TranscriptionError(
                        f"{path.name} line {lineno}: {len(values)} fields, "
                        f"the header has {len(header)}"
                    )
                rows.append(dict(zip(header, values, strict=True)))
    except UnicodeDecodeError as e:
        raise TranscriptionError(f"{path.name} is not UTF-8: {e.reason}") from None
    except (OSError, csv.Error) as e:
        raise TranscriptionError(f"{path.name} cannot be read: {e}") from None
    return header, rows


def _require_header(name: str, header: list[str], expected: tuple[str, ...]) -> None:
    if tuple(header) != expected:
        raise TranscriptionError(
            f"{name} header is {header}, expected {list(expected)}"
        )


def _int(value: str, where: str) -> int:
    if not _DIGITS.fullmatch(value):
        raise TranscriptionError(f"{where}: {value!r} is not a whole number")
    return int(value)


def _optional_int(value: str, where: str) -> int | None:
    return None if value == "" else _int(value, where)


def _cell(value: str, where: str) -> tuple[int, ...]:
    if value == "":
        return ()
    return tuple(_int(part, where) for part in value.split(PART_SEPARATOR))


def _read_edition(path: Path) -> EditionMeta:
    header, rows = _read_tsv(path / EDITION_FILE)
    _require_header(EDITION_FILE, header, ("key", "value"))
    values: dict[str, str] = {}
    for row in rows:
        key = row["key"]
        if key in values:
            raise TranscriptionError(f"{EDITION_FILE}: key {key!r} appears twice")
        values[key] = row["value"]
    missing = [k for k in EDITION_KEYS if k not in values]
    extra = sorted(set(values) - set(EDITION_KEYS))
    if missing or extra:
        raise TranscriptionError(
            f"{EDITION_FILE}: missing keys {missing}, unknown keys {extra}"
        )
    pages = _PAGE_RANGE.fullmatch(values["table_pages"])
    if pages is None:
        raise TranscriptionError(
            f"{EDITION_FILE}: table_pages {values['table_pages']!r} is not "
            "a page or a first-last range"
        )
    first = int(pages.group(1))
    last = int(pages.group(2)) if pages.group(2) else first

    def at(key: str) -> str:
        return f"{EDITION_FILE} {key}"

    return EditionMeta(
        year=_int(values["year"], at("year")),
        source_url=values["source_url"],
        sha256=values["sha256"],
        citation=values["citation"],
        table_title=values["table_title"],
        table_title_page=_int(values["table_title_page"], at("table_title_page")),
        table_pages=(first, last),
        column_type=values["column_type"],
        measure_heading=values["measure_heading"],
        measure_heading_page=_int(
            values["measure_heading_page"], at("measure_heading_page")
        ),
        denominator_wording=values["denominator_wording"],
        denominator_page=_optional_int(
            values["denominator_page"], at("denominator_page")
        ),
        denominator_note=values["denominator_note"],
        denominator_none=values["denominator_none"],
        denominator_kind=values["denominator_kind"],
        denominator_rule=values["denominator_rule"],
    )


def _read_columns(path: Path) -> tuple[Column, ...]:
    header, rows = _read_tsv(path / COLUMNS_FILE)
    _require_header(COLUMNS_FILE, header, COLUMNS_HEADER)
    return tuple(
        Column(
            column_id=r["column_id"],
            heading=r["heading"],
            page=_int(r["page"], f"{COLUMNS_FILE} line {i} page"),
            vote_kind=r["vote_kind"],
            party_printed=r["party_printed"],
            candidate=r["candidate"],
            ev_column_id=r["ev_column_id"],
        )
        for i, r in enumerate(rows, start=2)
    )


def _read_table(
    path: Path, columns: tuple[Column, ...]
) -> tuple[bool, tuple[Row, ...], Row]:
    header, rows = _read_tsv(path / TABLE_FILE)
    ids = [c.column_id for c in columns]
    with_total = (*TABLE_LEADING_COLUMNS, *ids, TOTAL_COLUMN)
    without_total = (*TABLE_LEADING_COLUMNS, *ids)
    if tuple(header) == with_total:
        has_total = True
    elif tuple(header) == without_total:
        has_total = False
    else:
        raise TranscriptionError(
            f"{TABLE_FILE} header is {header}; expected state, state_printed, page, "
            f"then {COLUMNS_FILE}'s column ids in its order {ids}, then total where "
            "the edition prints row totals"
        )
    electoral = [c.column_id for c in columns if c.vote_kind == "electoral"]
    popular = [i for i in ids if i not in electoral]
    figure_columns = [*popular, TOTAL_COLUMN] if has_total else popular
    parsed: list[Row] = []
    for lineno, r in enumerate(rows, start=2):
        where = f"{TABLE_FILE} line {lineno}"
        parsed.append(
            Row(
                state=r["state"],
                state_printed=r["state_printed"],
                page=_int(r["page"], f"{where} page"),
                cells={c: _cell(r[c], f"{where} {c}") for c in figure_columns},
                electoral_cells={c: _cell(r[c], f"{where} {c}") for c in electoral},
            )
        )
    totals = [r for r in parsed if r.state == TOTAL_ROW]
    if len(totals) != 1 or parsed[-1].state != TOTAL_ROW:
        raise TranscriptionError(
            f"{TABLE_FILE} must end with exactly one {TOTAL_ROW} row "
            f"(found {len(totals)})"
        )
    return has_total, tuple(parsed[:-1]), parsed[-1]


def _read_notes(path: Path) -> tuple[Note, ...]:
    header, rows = _read_tsv(path / NOTES_FILE)
    _require_header(NOTES_FILE, header, NOTES_HEADER)
    return tuple(
        Note(
            marker=r["marker"],
            state=r["state"],
            locus=r["locus"],
            column_id=r["column_id"],
            part=_optional_int(r["part"], f"{NOTES_FILE} line {i} part"),
            text=r["text"],
            page=_int(r["page"], f"{NOTES_FILE} line {i} page"),
        )
        for i, r in enumerate(rows, start=2)
    )


def _read_readings(path: Path) -> tuple[Reading, ...]:
    header, rows = _read_tsv(path / READINGS_FILE)
    _require_header(READINGS_FILE, header, READINGS_HEADER)
    return tuple(
        Reading(
            state=r["state"],
            column_id=r["column_id"],
            part=_int(r["part"], f"{READINGS_FILE} line {i} part"),
            status=r["status"],
            printing=r["printing"],
            printing_page=_optional_int(
                r["printing_page"], f"{READINGS_FILE} line {i} printing_page"
            ),
            lines=r["lines"],
            qualifier=r["qualifier"],
            reading_note=r["reading_note"],
        )
        for i, r in enumerate(rows, start=2)
    )


def read_transcription(path: Path) -> Transcription:
    """Read one edition's directory. Raises :class:`TranscriptionError` when a file is
    missing, a header is wrong, or a field that must be a number is not; the
    remaining checks are :func:`validate_transcription`'s."""
    path = Path(path)
    if not path.is_dir():
        raise TranscriptionError(f"no transcription directory at {path}")
    edition = _read_edition(path)
    columns = _read_columns(path)
    has_total, rows, total_row = _read_table(path, columns)
    return Transcription(
        path=path,
        edition=edition,
        columns=columns,
        has_total_column=has_total,
        rows=rows,
        total_row=total_row,
        notes=_read_notes(path),
        readings=_read_readings(path),
    )


# --------------------------------------------------------------------------- checks


def _is_one_sentence(text: str) -> bool:
    """A non-empty text ending in a full stop, with no other sentence break."""
    text = text.strip()
    if not text.endswith("."):
        return False
    return re.search(r"[.!?]\s+[A-Z]", text[:-1]) is None


def _check_edition(t: Transcription, pins: Mapping[int, Pin]) -> list[str]:
    e = t.edition
    problems: list[str] = []
    if _DIGITS.fullmatch(t.path.name) and int(t.path.name) != e.year:
        problems.append(f"directory {t.path.name} holds year {e.year}")
    pin = pins.get(e.year)
    if pin is None:
        problems.append(f"year {e.year} has no pinned edition")
    else:
        if e.sha256 != pin.sha256:
            problems.append(f"sha256 {e.sha256} differs from the pin {pin.sha256}")
        if e.source_url != pin.source_url:
            problems.append(
                f"source_url {e.source_url} differs from the pin {pin.source_url}"
            )
        first, last = e.table_pages
        if not 1 <= first <= last <= pin.pages:
            problems.append(
                f"table_pages {first}-{last} fall outside the edition's "
                f"{pin.pages} pages"
            )
        for key, page in (
            ("table_title_page", e.table_title_page),
            ("measure_heading_page", e.measure_heading_page),
            ("denominator_page", e.denominator_page),
        ):
            if page is not None and not 1 <= page <= pin.pages:
                problems.append(f"{key} {page} is past the edition's {pin.pages} pages")
    if not _SHA256.fullmatch(e.sha256):
        problems.append("sha256 is not 64 lower-case hex digits")
    for f in fields(e):
        value = getattr(e, f.name)
        if isinstance(value, str) and value != value.strip():
            problems.append(f"{f.name} has leading or trailing whitespace")
    missing_credit = [c for c in CITATION_CREDITS if c not in e.citation]
    if missing_credit:
        problems.append(f"citation does not credit {missing_credit} (D138 (c))")
    if e.source_url not in e.citation:
        problems.append("citation does not carry the edition's source_url (D138 (c))")
    for key in ("table_title", "measure_heading"):
        if not getattr(e, key).strip():
            problems.append(f"{key} is empty")
    if e.column_type not in COLUMN_TYPES:
        problems.append(f"column_type {e.column_type!r} is not one of {COLUMN_TYPES}")
    if e.denominator_kind not in DENOMINATOR_KINDS:
        problems.append(
            f"denominator_kind {e.denominator_kind!r} is not one of {DENOMINATOR_KINDS}"
        )
    if e.denominator_wording.strip():
        if e.denominator_none.strip():
            problems.append("denominator_none is set although wording is quoted")
        if e.denominator_page is None:
            problems.append("denominator_wording has no denominator_page")
    else:
        if not e.denominator_none.strip():
            problems.append(
                "denominator_wording is empty and denominator_none does not state "
                "that the edition prints none"
            )
        if e.denominator_page is not None or e.denominator_note.strip():
            problems.append("denominator_page or denominator_note set with no wording")
    if e.denominator_kind == "derived":
        if not _is_one_sentence(e.denominator_rule):
            problems.append("a derived edition needs its rule in one sentence")
        if t.has_total_column:
            problems.append("a derived edition has a printed total column")
    elif e.denominator_kind == "printed":
        if e.denominator_rule.strip():
            problems.append("a printed edition carries no denominator_rule")
        if not t.has_total_column:
            problems.append("a printed edition has no total column")
    return problems


def _check_columns(t: Transcription) -> list[str]:
    problems: list[str] = []
    by_id: dict[str, Column] = {}
    first, last = t.edition.table_pages
    for c in t.columns:
        label = f"column {c.column_id!r}"
        if not _COLUMN_ID.fullmatch(c.column_id) or c.column_id in RESERVED_COLUMNS:
            problems.append(f"{label}: not a valid, unreserved column id")
        if c.column_id in by_id:
            problems.append(f"{label} appears twice")
        by_id[c.column_id] = c
        if not c.heading.strip() or c.heading != " ".join(c.heading.split()):
            problems.append(f"{label}: heading empty or not on one spaced line")
        if not first <= c.page <= last:
            problems.append(f"{label}: page {c.page} outside table_pages")
        if c.vote_kind not in VOTE_KINDS:
            problems.append(f"{label}: vote_kind {c.vote_kind!r} not in {VOTE_KINDS}")
        if c.vote_kind != "popular" and (c.candidate or c.party_printed):
            problems.append(f"{label}: candidate or party on a non-popular column")
    for c in t.columns:
        if (
            t.edition.column_type == "party"
            and c.vote_kind == "popular"
            and c.candidate
            and not c.ev_column_id
        ):
            problems.append(
                f"column {c.column_id!r}: a party column maps to its candidate only "
                "through ev_column_id (D141 (1))"
            )
        if not c.ev_column_id:
            continue
        label = f"column {c.column_id!r}"
        target = by_id.get(c.ev_column_id)
        if t.edition.column_type != "party":
            problems.append(f"{label}: ev_column_id in a candidate-column edition")
        if c.vote_kind != "popular":
            problems.append(f"{label}: ev_column_id on a non-popular column")
        if target is None or target.vote_kind != "electoral":
            problems.append(f"{label}: ev_column_id names no electoral column")
        if not c.candidate:
            problems.append(f"{label}: ev_column_id set but no candidate")
    popular_headings = [c.heading for c in t.columns if c.vote_kind == "popular"]
    duplicated = sorted({h for h in popular_headings if popular_headings.count(h) > 1})
    if duplicated:
        problems.append(f"popular-vote headings printed twice: {duplicated}")
    return problems


def _check_table(t: Transcription) -> list[str]:
    problems: list[str] = []
    first, last = t.edition.table_pages
    states = [r.state for r in t.rows]
    duplicated = sorted({s for s in states if states.count(s) > 1})
    if duplicated:
        problems.append(f"states listed twice: {duplicated}")
    kinds = {c.column_id: c.vote_kind for c in t.columns}
    for r in (*t.rows, t.total_row):
        label = f"row {r.state!r}"
        if not r.state.strip():
            problems.append("a row has no state")
        if r.state_printed and r.state_printed == r.state:
            problems.append(f"{label}: state_printed repeats state")
        if not first <= r.page <= last:
            problems.append(f"{label}: page {r.page} outside table_pages")
        for column_id, parts in (*r.electoral_cells.items(), *r.cells.items()):
            if len(parts) > 1 and kinds.get(column_id) != "popular":
                problems.append(f"{label} {column_id}: more than one figure")
    return problems


def _cell_exists(t: Transcription) -> dict[tuple[str, str], tuple[int, ...]]:
    return {
        (r.state, c): parts
        for r in (*t.rows, t.total_row)
        for c, parts in (*r.cells.items(), *r.electoral_cells.items())
    }


def _heading_note_problems(t: Transcription, n: Note, label: str) -> list[str]:
    """A note on a popular-vote column's heading (D148): no state, no part, and a
    column that names no candidate. A heading note is a record of the print, not a
    locus the detector flags, so a heading note on a column that names a candidate,
    a shape no edition so far prints, fails until an owner ruling says what it does
    to that candidate's figures."""
    problems: list[str] = []
    if n.state or n.part is not None:
        problems.append(f"{label}: a heading note names a state or part")
    column = next((c for c in t.columns if c.column_id == n.column_id), None)
    if column is None or column.vote_kind != "popular":
        problems.append(f"{label}: no such popular-vote column")
    elif column.candidate:
        problems.append(
            f"{label}: a heading note on a column that names a candidate needs an "
            "owner ruling"
        )
    return problems


def _check_notes(t: Transcription) -> list[str]:
    problems: list[str] = []
    cells = _cell_exists(t)
    states = {r.state for r in (*t.rows, t.total_row)}
    first, last = t.edition.table_pages
    text_by_marker: dict[tuple[str, int], str] = {}
    for n in t.notes:
        label = f"note {n.marker!r} on {n.state!r} {n.column_id!r}"
        if not n.marker.strip() or not n.text.strip():
            problems.append(f"{label}: marker or text empty")
        if not first <= n.page <= last:
            problems.append(f"{label}: page {n.page} outside table_pages")
        seen = text_by_marker.setdefault((n.marker, n.page), n.text)
        if seen != n.text:
            problems.append(f"note marker {n.marker!r} has two texts on page {n.page}")
        if n.locus not in NOTE_LOCI:
            problems.append(f"{label}: locus {n.locus!r} not in {NOTE_LOCI}")
        elif n.locus == "state_name":
            if n.state not in states:
                problems.append(f"{label}: no such state")
            if n.column_id or n.part is not None:
                problems.append(f"{label}: a state-name note names a column or part")
        elif n.locus == "heading":
            problems.extend(_heading_note_problems(t, n, label))
        else:
            parts = cells.get((n.state, n.column_id))
            if parts is None:
                problems.append(f"{label}: no such cell")
            elif not parts:
                problems.append(f"{label}: the cell is empty")
            elif n.part is not None and len(parts) < 2:
                problems.append(
                    f"{label}: a part names a figure of a cell printing more than one"
                )
            elif n.part is not None and not 1 <= n.part <= len(parts):
                problems.append(f"{label}: the cell has no part {n.part}")
    return problems


def reading_lines(lines: str) -> tuple[list[str], int | None]:
    """A reading's ``lines`` split on `` + ``, and their sum where every term ends in a
    figure (``<label> <figure>``), else ``None`` (a free-text ``lines``, such as "all 7
    presidential-elector lines", names lines without summing them)."""
    terms = [x.strip() for x in lines.split(" + ")] if lines.strip() else []
    total = 0
    for term in terms:
        _, _, figure = term.rpartition(" ")
        if not figure.isdigit():
            return terms, None
        total += int(figure)
    return terms, total


def _check_readings(t: Transcription, pins: Mapping[int, Pin]) -> list[str]:
    problems: list[str] = []
    pin = pins.get(t.edition.year)
    needed: set[tuple[str, str, int]] = set()
    for r in t.rows:
        for column_id, parts in r.cells.items():
            needed.update((r.state, column_id, i) for i in range(1, len(parts) + 1))
    seen: set[tuple[str, str, int]] = set()
    for g in t.readings:
        key = (g.state, g.column_id, g.part)
        label = f"reading {g.state!r} {g.column_id!r} part {g.part}"
        if key in seen:
            problems.append(f"{label} appears twice")
        seen.add(key)
        if key not in needed:
            problems.append(f"{label}: no such popular-vote figure in a state row")
        if g.status not in READING_STATUSES:
            problems.append(f"{label}: status {g.status!r} not in {READING_STATUSES}")
        if g.status == "second_reading":
            if g.printing not in PRINTINGS or g.printing_page is None:
                problems.append(f"{label}: a second reading names no printing and page")
            elif pin is not None and not 1 <= g.printing_page <= pin.pages:
                problems.append(
                    f"{label}: printing_page {g.printing_page} is past the edition's "
                    f"{pin.pages} pages"
                )
        elif g.printing or g.printing_page is not None or g.lines:
            problems.append(f"{label}: printing, page or lines on a non-second reading")
        if g.status in ("single", "eye_check") and not g.reading_note.strip():
            problems.append(f"{label}: a reading of status {g.status} must be named")
        if g.qualifier and g.qualifier not in QUALIFIERS:
            problems.append(f"{label}: qualifier {g.qualifier!r} not in {QUALIFIERS}")
        if g.qualifier and not g.reading_note.strip():
            problems.append(f"{label}: a qualified reading must name the digit")
    missing = sorted(needed - seen)
    if missing:
        shown = ", ".join(f"{s} {c} part {p}" for s, c, p in missing[:10])
        problems.append(f"{len(missing)} figures have no reading status: {shown}")
    return problems


def grid_problems(t: Transcription) -> list[str]:
    """The structural problems in ``columns.tsv`` and ``table.tsv`` alone: when there
    are none, the grid can be added up (:mod:`usvote.transcription_checks`)."""
    return [*_check_columns(t), *_check_table(t)]


def structural_problems(t: Transcription, *, pins: Mapping[int, Pin]) -> list[str]:
    """Every structural problem with a transcription already read."""
    return [
        *_check_edition(t, pins),
        *_check_columns(t),
        *_check_table(t),
        *_check_notes(t),
        *_check_readings(t, pins),
    ]


def validate_transcription(path: Path, *, pins: Mapping[int, Pin]) -> list[str]:
    """Return every structural problem with the transcription at ``path``; empty when
    it is well formed. ``pins`` maps each year to its catalog :class:`Pin`. The
    arithmetic is :func:`usvote.transcription_checks.validate_edition`'s."""
    try:
        t = read_transcription(path)
    except TranscriptionError as e:
        return [str(e)]
    return structural_problems(t, pins=pins)


def assert_transcription_valid(path: Path, *, pins: Mapping[int, Pin]) -> Transcription:
    """Read and validate ``path``; raise :class:`TranscriptionError` listing every
    problem, or return the transcription."""
    problems = validate_transcription(path, pins=pins)
    if problems:
        raise TranscriptionError(
            f"{path}: {len(problems)} problems:\n"
            + "\n".join(f"- {p}" for p in problems)
        )
    return read_transcription(path)
