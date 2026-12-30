"""Match blind readers' state-section readings to a scanned Clerk edition (#796, D151).

D150 (1) sets how a scanned edition gets its second readings: blind reader subagents,
given a state and its page images and never a transcribed figure, transcribe the
state's "For Presidential Electors" block (the candidate list) and its recapitulation's
"Presidential electors" row, with any note on either. :func:`match_edition` matches each
national-table figure against what they read and returns the ``second_reading`` rows
``readings.tsv`` lacks, with a report for human judgment: every figure it could not
match and why, and every printing that disagrees with the table (the candidate
``differs`` constants, D146 (5)). It never picks between two supports, never writes an
``eye_check`` or ``single`` row or a correction constant, and never changes a row that
exists. ``python -m usvote.clerk match`` is its command.

**The reader-file format** (D151; #819's skill writes it): tab-separated, header
:data:`READER_HEADER`. ``printing`` is one of :data:`READER_PRINTINGS`. A figure row
carries a label as printed and a figure, digits only; a non-blank ``unclear`` flags a
doubtful digit. A ``footnote`` row carries the marker in ``label``, a blank figure, and
the note's text in ``unclear``. Reader output is untrusted model output, so every file
is checked before any figure is used (:func:`read_reader_files`).

**The matching rules** (D150 (1), as D151 extends them):

- A label agrees with a column by exact match after :func:`norm_label`: first the whole
  label, then the text in the one parenthetical that ends it ("Independent
  (MacBride)"), never the text before it. A whole label the edition's own labels hold
  (the label map below without the alias file, a listing catch-all's words, and the
  total label) resolves there, and its parenthetical is not read: "Perot
  (Independent)" is 1992's heading for one column even though "Independent" heads
  another (D153). A parenthetical is looked up whole first (the label map, then a
  state alias, then an edition alias); only where that resolves nothing and it ends
  in " candidate", the parenthetical's text before " candidate", with one trailing
  " party" removed, is looked up the same way (D154): "Liberal (Democratic
  candidate)", as 1996's state sections print it, and "Freedom (Reform Party
  candidate)" agree with the Democratic and Reform columns. Otherwise two answers
  that differ leave the
  line unresolved: it is listed in the report and supports no cell. The label map is
  the edition's ``columns.tsv`` (each popular-vote column's heading and printed party),
  the catch-all headings (:data:`CATCH_ALL_HEADINGS`), and a per-edition alias file
  passed by argument and kept outside the repository (:func:`read_aliases`). A line no
  label resolves agrees with the edition's residual catch-all, its one catch-all
  column that is neither a write-in nor a listing catch-all, and is listed in the
  report. A listing catch-all, "Other (<list>)" whose list names catch-all headings
  (:func:`listed_catch_alls`, D152), is never the residual, and the headings its list
  names, and a bare "Other", resolve to it.
- An alias agrees for a match, the ``total`` cell's included, only where the figure is
  printed once in that printing.
- A figure is a ``second_reading`` where, in the first printing of
  :data:`MATCH_PRINTINGS` that offers any support, exactly one support exists: one
  agreeing line printing it, several agreeing lines summing to it (``lines`` lists
  them), or a figure printed in a note of that printing. Fusion lines (``--fusion``,
  candidate-column editions only) sum to a candidate's column when one carries its
  label and the rest resolve to a catch-all.
- One use per line: a support is refused when any of its lines is among another
  popular-vote cell's candidate supports, the ``total`` cell excepted.
- A doubtful digit, an ambiguity, a two-part cell, or a label that disagrees with a
  ruling literal (:mod:`usvote.transcription_rulings`) sends the figure to the review
  list; so does a figure nothing supports, with the reason "unresolved label" where its
  state has a line no label resolves, else "no line".
- An existing ``readings.tsv`` row is never changed: an edition whose ``readings.tsv``
  ``match`` would not write back byte for byte (a repeated key, rows out of table
  order, CRLF line ends, a leading zero) is refused.

**Layering.** It reads an edition only through
:func:`usvote.transcription_checks.load_summed_edition`, which checks the grid and the
sums (the second entry point D151 (1) adds to D146 (8)), and returns no transcription,
so it is no way round that entry point. It imports neither
:mod:`usvote.clerk.scrape` nor :mod:`usvote.clerk.config`: it reads reader files, never
the PDF corpus (D138 (e)).
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import os
import re
import shutil
import tempfile
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from usvote.transcription import (
    READINGS_FILE,
    READINGS_HEADER,
    TOTAL_COLUMN,
    Pin,
    Reading,
    Transcription,
    TranscriptionError,
    reading_lines,
)
from usvote.transcription_checks import ClerkCorrection, load_summed_edition
from usvote.transcription_rulings import CreditedLine, DecidedDrop

#: The reader-file header (D151): the contract between #819's skill and ``match``.
READER_HEADER: tuple[str, ...] = (
    "state",
    "printing",
    "page",
    "label",
    "figure",
    "unclear",
)
#: The printings a figure is matched in, in the order they are tried (D150 (1)).
MATCH_PRINTINGS: tuple[str, ...] = ("candidate_list", "recapitulation")
#: A reader file's printings: the two matched ones, and its note rows.
FOOTNOTE = "footnote"
READER_PRINTINGS: tuple[str, ...] = (*MATCH_PRINTINGS, FOOTNOTE)
#: Headings that make a popular-vote column with no printed party and no candidate a
#: catch-all, normalized (:func:`norm_label`). The write-in ones take only labels that
#: resolve to them; the edition's one other catch-all that is not a listing catch-all
#: (:func:`listed_catch_alls`) is the residual.
CATCH_ALL_HEADINGS: frozenset[str] = frozenset(
    {
        "other",
        "others",
        "other parties",
        "scattering",
        "all others",
        "writein",
        "writeins",
    }
)
WRITE_IN_HEADINGS: frozenset[str] = frozenset({"writein", "writeins"})
#: A listing catch-all heading, normalized: "Other (<list>)", whose comma-separated
#: list names catch-all headings and may end in "etc" (1984 and 1988's "Other
#: (Scattering, Write-ins, etc.)", D152). It is write-in-class: never the residual,
#: and each catch-all heading its list names, and its head word
#: (:data:`LISTING_HEAD_WORD`), map to it ahead of the residual.
LISTING_CATCH_ALL = re.compile(r"other \((?P<list>[^()]+)\)")
#: The heading a listing catch-all prints before its list: a state section's bare
#: "Other" line is its line (1984's 20 of 20, D152). "Others" and "All others" stay
#: with the residual.
LISTING_HEAD_WORD = "other"


def listed_catch_alls(heading: str) -> frozenset[str]:
    """The catch-all headings a normalized listing catch-all heading names, or the
    empty set where ``heading`` is not one: every item of its list must be a
    :data:`CATCH_ALL_HEADINGS` entry, except a last "etc". A list naming either
    write-in heading names both."""
    m = LISTING_CATCH_ALL.fullmatch(heading)
    if not m:
        return frozenset()
    items = [x.strip() for x in m["list"].split(",")]
    if items and items[-1] in ("etc", "etc."):
        items.pop()
    if not items or any(x not in CATCH_ALL_HEADINGS for x in items):
        return frozenset()
    words = frozenset(items)
    return words | WRITE_IN_HEADINGS if words & WRITE_IN_HEADINGS else words

#: The alias file's header (D151).
ALIAS_HEADER: tuple[str, ...] = ("state", "label", "column_id")
#: The normalized label of a printing's total line.
TOTAL_LABEL = "total"
#: More pooled lines than this in one sum search sends the cell to review rather than
#: enumerating every subset.
MAX_SUM_POOL = 18
#: How many of an ambiguous figure's supports its review reason shows.
MAX_AMBIGUOUS_SHOWN = 5

_PRINTING_WORDS = {
    "candidate_list": "candidate list",
    "recapitulation": "recapitulation",
}
_LINE_BREAK_HYPHEN = re.compile(r"(?<=[^\W\d_])- ?(?=[^\W\d_])")
_TRAILING_MARKER = re.compile(r"(?:\s+|(?<=\)))(?:[0-9]+|\*+)$")
_PARENTHETICAL = re.compile(r"(?P<before>[^()]*?)\s*\((?P<inside>[^()]*)\)\s*")
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})
#: A page or figure as a reader file may write it: ASCII digits only, at most nine
#: (``str.isdigit`` also accepts superscripts, which ``int`` refuses).
_ASCII_NUMBER = re.compile(r"[0-9]{1,9}")
#: The longest note text a footnote row may carry (D151): a bound on the note grammar's
#: work over untrusted text.
MAX_NOTE_LENGTH = 2000
#: A note's ``<figure> vote[s] [for] [the] <label>`` (D151): the label ends at the first
#: " party", comma, semicolon, " and ", a full stop before "(", or the end of the text.
_NOTE_VOTES = re.compile(
    r"(?P<figure>[0-9][0-9,]*)\s+votes?\b(?:\s+for)?(?:\s+the)?\s+"
    r"(?P<label>.+?)(?=\s+party\b|,|;|\s+and\s|\.\s*\(|\.?\s*$)",
    re.IGNORECASE,
)
_GROUPED = re.compile(r"[0-9]{1,3}(?:,[0-9]{3}){1,2}|[0-9]{1,9}")
_BROKEN_BEFORE = re.compile(r"[0-9][.,]\s*$")


# ----------------------------------------------------------------------- labels


def display_label(label: str) -> str:
    """A label as printed, for a ``lines`` term: NFKC, whitespace collapsed, a trailing
    note marker removed."""
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", label)).strip()
    return _TRAILING_MARKER.sub("", text)


def norm_label(label: str) -> str:
    """The form labels are compared in (D151): NFKC, curly quotes straightened, every
    hyphen between two letters removed with one following space if present (so
    line-break hyphens and "Right-to-Life" alike), whitespace collapsed, a trailing
    note marker (after a space or a closing parenthesis) and full stop removed, case
    folded."""
    text = unicodedata.normalize("NFKC", label).translate(_QUOTES)
    text = _LINE_BREAK_HYPHEN.sub("", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = _TRAILING_MARKER.sub("", text)
    return text.rstrip(".").strip().casefold()


def unsafe_label(label: str) -> str:
    """Why a label cannot go into a ``lines`` term, or "" when it can: checked in the
    form the term is written in (:func:`display_label`), so a non-breaking space or a
    fullwidth plus that NFKC turns into " + " is caught. It may not hold " + ", which
    separates terms, or any character of Unicode category C (control, format,
    surrogate, private use or unassigned), none of which a printed label holds."""
    shown = display_label(label)
    if " + " in shown:
        return "holds ' + '"
    if any(unicodedata.category(ch).startswith("C") for ch in label + shown):
        return "holds a Unicode category C character"
    return ""


def _parenthetical(normalized: str) -> str | None:
    m = _PARENTHETICAL.fullmatch(normalized)
    return m.group("inside").strip() if m else None


#: The words that end a "<X> candidate" or "<X> Party candidate" parenthetical, as
#: :func:`norm_label` leaves them (D154).
_CANDIDATE_SUFFIX = " candidate"
_PARTY_SUFFIX = " party"


def _candidate_party(inside: str) -> str | None:
    """The parenthetical's text before " candidate", with one trailing " party"
    removed, where a normalized parenthetical ends in " candidate" (D154): "democratic
    candidate" and "reform party candidate" give "democratic" and "reform". None where
    it does not end so. ``norm_label`` and :func:`_parenthetical` strip the text, so
    something always precedes " candidate"; the final ``or None`` is defensive."""
    if not inside.endswith(_CANDIDATE_SUFFIX):
        return None
    rest = inside.removesuffix(_CANDIDATE_SUFFIX).strip()
    if rest.endswith(_PARTY_SUFFIX):
        rest = rest.removesuffix(_PARTY_SUFFIX).strip()
    return rest or None


# ----------------------------------------------------------------------- inputs


class ReaderRow(NamedTuple):
    """One reader-file row, checked."""

    source: str
    state: str
    printing: str
    page: int
    label: str
    figure: int | None
    unclear: str


def _read_rows(path: Path, header: tuple[str, ...]) -> tuple[list[list[str]], str]:
    try:
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    except UnicodeDecodeError as e:
        return [], f"{path.name}: not UTF-8 ({e.reason})"
    except (OSError, csv.Error) as e:
        return [], f"{path.name}: cannot be read ({e})"
    if not rows or tuple(rows[0]) != header:
        found = rows[0] if rows else []
        return [], f"{path.name}: header is {found}, expected {list(header)}"
    return rows[1:], ""


def read_reader_files(
    paths: Sequence[Path], *, states: Iterable[str], pages: int
) -> tuple[list[ReaderRow], list[str]]:
    """Read and check the reader files; return the rows and every problem found.

    Refused: a wrong header; a state not in the table; a printing outside
    :data:`READER_PRINTINGS`; a figure row whose figure is neither blank nor a whole
    number (a blank one is a heading the printing prints with no figure, reported and
    unused), or a footnote row with a figure or a note text over
    :data:`MAX_NOTE_LENGTH` characters; a page outside ``1..pages``; a page or figure
    not written in ASCII digits (at most nine); a blank label (or marker); a label
    :func:`unsafe_label` refuses (it would corrupt ``lines``); a row whose field count
    differs from the header's; a file that is not UTF-8, or that cannot be read (an OS
    error, or a field over the csv module's size limit); an exact duplicate row within
    one file; and a state covered by two files. Any problem in any file refuses the
    whole run.
    """
    known = set(states)
    rows: list[ReaderRow] = []
    problems: list[str] = []
    owner: dict[str, str] = {}
    for path in sorted(paths, key=lambda p: p.name):
        raw, problem = _read_rows(path, READER_HEADER)
        if problem:
            problems.append(problem)
            continue
        seen: set[tuple[str, ...]] = set()
        mine: set[str] = set()
        for lineno, values in enumerate(raw, start=2):
            where = f"{path.name} line {lineno}"
            if len(values) != len(READER_HEADER):
                problems.append(
                    f"{where}: {len(values)} fields, the header has "
                    f"{len(READER_HEADER)}"
                )
                continue
            state, printing, page, label, figure, unclear = values
            key = tuple(values)
            if key in seen:
                problems.append(f"{where}: repeats an earlier row exactly")
                continue
            seen.add(key)
            bad = []
            if state not in known:
                bad.append(f"state {state!r} is not in the table")
            if printing not in READER_PRINTINGS:
                bad.append(f"printing {printing!r} not in {READER_PRINTINGS}")
            if not _ASCII_NUMBER.fullmatch(page) or not 1 <= int(page) <= pages:
                bad.append(f"page {page!r} is not a page of the edition (1-{pages})")
            if not label.strip():
                bad.append("the label (or a note's marker) is blank")
            why = unsafe_label(label)
            if why:
                bad.append(f"label {label!r} {why}")
            if printing == FOOTNOTE:
                if figure:
                    bad.append("a footnote row carries a figure")
                if len(unclear) > MAX_NOTE_LENGTH:
                    bad.append(
                        f"the note text is {len(unclear)} characters, over "
                        f"{MAX_NOTE_LENGTH}"
                    )
            elif figure and not _ASCII_NUMBER.fullmatch(figure):
                bad.append(f"figure {figure!r} is not a whole number")
            if bad:
                problems.extend(f"{where}: {b}" for b in bad)
                continue
            mine.add(state)
            rows.append(
                ReaderRow(
                    source=path.name,
                    state=state,
                    printing=printing,
                    page=int(page),
                    label=label,
                    figure=int(figure) if figure else None,
                    unclear=unclear,
                )
            )
        for state in sorted(mine):
            if state in owner:
                problems.append(
                    f"{path.name}: state {state!r} is also read in {owner[state]}"
                )
            else:
                owner[state] = path.name
    return rows, problems


class Aliases(NamedTuple):
    """An alias file (D151): edition-wide labels and state labels, normalized."""

    edition: Mapping[str, str]
    state: Mapping[tuple[str, str], str]
    sha256: str
    rows: tuple[tuple[str, str, str], ...]


NO_ALIASES = Aliases({}, {}, "", ())


def read_aliases(
    path: Path, *, columns: Iterable[str], states: Iterable[str]
) -> tuple[Aliases, list[str]]:
    """Read an alias file: header :data:`ALIAS_HEADER`, a blank ``state`` for an
    edition-wide label. A ``column_id`` must be a popular-vote column or ``total``; a
    state must be in the table; two rows of the same scope and normalized label are
    refused. A state row overrides an edition-wide row for its state."""
    raw, problem = _read_rows(path, ALIAS_HEADER)
    if problem:
        return NO_ALIASES, [problem]
    known_columns = {*columns, TOTAL_COLUMN}
    known_states = set(states)
    edition: dict[str, str] = {}
    state_map: dict[tuple[str, str], str] = {}
    problems: list[str] = []
    rows: list[tuple[str, str, str]] = []
    for lineno, values in enumerate(raw, start=2):
        where = f"{path.name} line {lineno}"
        if len(values) != len(ALIAS_HEADER):
            problems.append(f"{where}: {len(values)} fields, expected 3")
            continue
        state, label, column_id = values
        key = norm_label(label)
        if not key:
            problems.append(f"{where}: the label is blank")
            continue
        if column_id not in known_columns:
            problems.append(f"{where}: {column_id!r} is not a popular-vote column")
            continue
        if state and state not in known_states:
            problems.append(f"{where}: state {state!r} is not in the table")
            continue
        if (state, key) in state_map or (not state and key in edition):
            problems.append(f"{where}: label {label!r} is aliased twice in its scope")
            continue
        if state:
            state_map[(state, key)] = column_id
        else:
            edition[key] = column_id
        rows.append((state, label, column_id))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return Aliases(edition, state_map, digest, tuple(rows)), problems


# ------------------------------------------------------------------------ lines


@dataclass(frozen=True, order=True)
class Line:
    """One line a reader read: a figure row, or a figure parsed from a note (``note``
    names the note)."""

    state: str
    printing: str
    page: int
    label: str
    figure: int
    unclear: str
    note: str = ""


class NoteFigure(NamedTuple):
    figure: int
    label: str


def parse_note(text: str) -> tuple[list[NoteFigure], bool]:
    """The ``<figure> vote[s] [for] [the] <label>`` figures of a note's text (D151),
    and whether the note parsed. A figure with a broken thousands group ("35, 490",
    "1.619", "12,34"), one over nine digits, or a label :func:`unsafe_label` refuses
    makes the whole note unparseable, and none of its figures is used."""
    found: list[NoteFigure] = []
    for m in _NOTE_VOTES.finditer(text):
        figure = m.group("figure").rstrip(",")
        if not _GROUPED.fullmatch(figure) or _BROKEN_BEFORE.search(text[: m.start()]):
            return [], False
        label = display_label(m.group("label")).rstrip(".").strip()
        if unsafe_label(label):
            return [], False
        found.append(NoteFigure(int(figure.replace(",", "")), label))
    return found, True


# ---------------------------------------------------------------------- results


class ReviewItem(NamedTuple):
    state: str
    column_id: str
    part: int
    figure: int
    reason: str
    nearby: str


class Differs(NamedTuple):
    state: str
    column_id: str
    figure: int | None
    printing: str
    page: int
    label: str
    other_figure: int


@dataclass
class MatchResult:
    """What :func:`match_edition` found. ``refusal`` holds the problems that stopped it
    (nothing is written); ``usage`` marks a refusal of the arguments rather than the
    inputs. It holds no transcription (D146 (8))."""

    year: int = 0
    refusal: list[str] = field(default_factory=list)
    usage: bool = False
    rows: list[Reading] = field(default_factory=list)
    new_rows: int = 0
    output: str = ""
    matched: Counter[str] = field(default_factory=Counter)
    review: list[ReviewItem] = field(default_factory=list)
    differs: list[Differs] = field(default_factory=list)
    differs_empty: list[Differs] = field(default_factory=list)
    existing_differ: list[str] = field(default_factory=list)
    corrected: list[str] = field(default_factory=list)
    residual_labels: dict[str, list[str]] = field(default_factory=dict)
    unresolved: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    alias_sha256: str = ""
    alias_rows_used: list[tuple[str, str, str]] = field(default_factory=list)
    literals_uncarried: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------- matching


class _Resolved(NamedTuple):
    column: str | None
    alias: tuple[str, str, str] | None
    residual: bool
    conflict: bool


class _Support(NamedTuple):
    lines: frozenset[int]
    kind: str  # "single", "sum", "fusion", "note", "total_line", "total_sum"


class _Edition:
    """The label map and catch-alls of one edition."""

    def __init__(self, t: Transcription, aliases: Aliases) -> None:
        self.t = t
        self.aliases = aliases
        popular = [c for c in t.columns if c.vote_kind != "electoral"]
        self.headings = {c.column_id: c.heading for c in popular}
        self.keys: dict[str, str] = {}
        self.problems: list[str] = []
        plain = [c for c in popular if not c.party_printed and not c.candidate]
        listing = {
            c.column_id: words
            for c in plain
            if (words := listed_catch_alls(norm_label(c.heading)))
        }
        self.catch_alls = [
            c.column_id
            for c in plain
            if norm_label(c.heading) in CATCH_ALL_HEADINGS or c.column_id in listing
        ]
        write_ins = [
            c
            for c in self.catch_alls
            if norm_label(self.headings[c]) in WRITE_IN_HEADINGS
        ]
        residuals = [
            c for c in self.catch_alls if c not in write_ins and c not in listing
        ]
        self.residual = residuals[0] if len(residuals) == 1 else None
        for c in popular:
            for text in (c.heading, c.party_printed):
                if text:
                    self._key(norm_label(text), c.column_id)
        for column_id, words in listing.items():
            for word in sorted(words | {LISTING_HEAD_WORD}):
                self._key(word, column_id)
        for heading in sorted(CATCH_ALL_HEADINGS):
            target = (
                (write_ins[0] if len(write_ins) == 1 else None)
                if heading in WRITE_IN_HEADINGS
                else self.residual
            )
            if target and heading not in self.keys:
                self.keys[heading] = target
        for key, column in [
            *aliases.edition.items(),
            *((k[1], v) for k, v in aliases.state.items()),
        ]:
            if key in self.keys and self.keys[key] != column:
                self.problems.append(
                    f"alias {key!r} -> {column!r} collides with columns.tsv's "
                    f"{self.keys[key]!r}"
                )

    def _key(self, key: str, column_id: str) -> None:
        if key in self.keys and self.keys[key] != column_id:
            self.problems.append(
                f"columns {self.keys[key]!r} and {column_id!r} share the label {key!r}"
            )
        self.keys.setdefault(key, column_id)

    def _lookup(
        self, key: str, state: str
    ) -> tuple[str | None, tuple[str, str, str] | None]:
        if key == TOTAL_LABEL:
            return TOTAL_COLUMN, None
        if key in self.keys:
            return self.keys[key], None
        if (state, key) in self.aliases.state:
            column = self.aliases.state[(state, key)]
            return column, (state, key, column)
        if key in self.aliases.edition:
            column = self.aliases.edition[key]
            return column, ("", key, column)
        return None, None

    def resolve(self, label: str, state: str) -> _Resolved:
        key = norm_label(label)
        whole, whole_alias = self._lookup(key, state)
        if whole and whole_alias is None:
            # The edition's own label (D153): its parenthetical is not consulted.
            return _Resolved(whole, None, False, False)
        inside = _parenthetical(key)
        part, part_alias = self._lookup(inside, state) if inside else (None, None)
        if inside and part is None and (named := _candidate_party(inside)):
            # D154: only where the whole parenthetical resolves nothing.
            part, part_alias = self._lookup(named, state)
        if whole and part and whole != part:
            return _Resolved(None, None, False, True)
        if whole:
            return _Resolved(whole, whole_alias, False, False)
        if part:
            return _Resolved(part, part_alias, False, False)
        if self.residual:
            return _Resolved(self.residual, None, True, False)
        return _Resolved(None, None, False, False)


def _printed_once(lines: Sequence[Line], i: int) -> bool:
    me = lines[i]
    return (
        sum(1 for x in lines if x.printing == me.printing and x.figure == me.figure)
        == 1
    )


def _agrees(
    lines: Sequence[Line], resolved: Sequence[_Resolved], i: int, column: str
) -> bool:
    """Whether line ``i`` agrees with ``column`` for a match: an alias agrees only
    where its figure is printed once in its printing."""
    r = resolved[i]
    return r.column == column and not (r.alias and not _printed_once(lines, i))


def _direct(resolved: Sequence[_Resolved], i: int, column: str) -> bool:
    """Whether line ``i``'s label names ``column`` (not by the residual): the test for
    a candidate ``differs``, which takes an alias whether or not printed once."""
    return resolved[i].column == column and not resolved[i].residual


def _term(line: Line) -> str:
    return f"{display_label(line.label)} {line.figure}"


def _order(lines: Sequence[Line], ids: Iterable[int]) -> list[int]:
    return sorted(
        ids, key=lambda i: (lines[i].page, -lines[i].figure, lines[i].label, i)
    )


@dataclass
class _Cell:
    column: str
    figure: int
    printing: str = ""
    candidates: list[_Support] = field(default_factory=list)
    chosen: _Support | None = None
    reason: str = ""


def _state_lines(
    rows: Sequence[ReaderRow], state: str, notes_out: list[str]
) -> list[Line]:
    figures = [
        r
        for r in rows
        if r.state == state and r.printing != FOOTNOTE and r.figure is not None
    ]
    notes_out.extend(
        f"{state}: {r.printing} p. {r.page} {r.label!r} is printed with no figure"
        for r in rows
        if r.state == state and r.printing != FOOTNOTE and r.figure is None
    )
    lines = [
        Line(state, r.printing, r.page, r.label, r.figure or 0, r.unclear.strip())
        for r in figures
    ]
    for r in sorted(
        (r for r in rows if r.state == state and r.printing == FOOTNOTE),
        key=lambda r: (r.page, r.label, r.unclear),
    ):
        parsed, ok = parse_note(r.unclear)
        where = f"{state} note {r.label} (p. {r.page})"
        if not ok:
            notes_out.append(f"{where}: unparseable, no figure used: {r.unclear!r}")
            continue
        if not parsed:
            continue
        on_page = sorted({x.printing for x in lines if x.page == r.page})
        if len(on_page) != 1:
            would = "; ".join(f"{f.figure} votes for {f.label}" for f in parsed)
            notes_out.append(
                f"{where}: printing ambiguous ({'both' if on_page else 'neither'} "
                f"printing has lines on its page), figures unused: {would}"
            )
            continue
        for f in parsed:
            notes_out.append(f"{where}: {f.figure} votes for {f.label} ({on_page[0]})")
            lines.append(
                Line(
                    state, on_page[0], r.page, f.label, f.figure, "", f"note {r.label}"
                )
            )
    return sorted(lines)


def match_edition(
    edition_dir: Path,
    readers: Sequence[Path],
    *,
    pins: Mapping[int, Pin],
    corrections: Iterable[ClerkCorrection],
    credited: Iterable[CreditedLine],
    drops: Iterable[DecidedDrop],
    aliases: Path | None = None,
    fusion: bool = False,
) -> MatchResult:
    """Match the reader files to the edition at ``edition_dir`` and compute the
    ``readings.tsv`` it would write (:attr:`MatchResult.output`); write nothing.
    :func:`write_readings` writes it."""
    result = MatchResult()
    try:
        summed = load_summed_edition(edition_dir, corrections=corrections)
    except TranscriptionError as e:
        result.refusal = str(e).splitlines()
        return result
    t = summed.transcription
    result.year = year = t.edition.year
    result.corrected = sorted(
        f"{c.address.state} {c.address.column_id} part {c.address.part or 1}: "
        f"{c.printed} -> {c.corrected}"
        for c in summed.applied_sets
    )
    if fusion and t.edition.column_type != "candidate":
        result.refusal = [
            f"--fusion applies to a candidate-column edition only; {year} prints "
            f"{t.edition.column_type} columns (D139 (4))"
        ]
        result.usage = True
        return result
    pin = pins.get(year)
    if pin is None:
        result.refusal = [f"no catalog pin for {year}"]
        return result
    states = [r.state for r in t.rows]
    popular = [c.column_id for c in t.columns if c.vote_kind != "electoral"]
    rows, problems = read_reader_files(readers, states=states, pages=pin.pages)
    alias_map = NO_ALIASES
    if aliases is not None:
        alias_map, alias_problems = read_aliases(
            aliases, columns=popular, states=states
        )
        problems.extend(alias_problems)
    ed = _Edition(t, alias_map)
    problems.extend(ed.problems)
    if problems:
        result.refusal = problems
        return result
    existing_keys = Counter((g.state, g.column_id, g.part) for g in t.readings)
    repeated = sorted(k for k, n in existing_keys.items() if n > 1)
    if repeated:
        result.refusal = [
            f"readings.tsv repeats {s} {c} part {p}" for s, c, p in repeated
        ]
        return result
    existing = {(g.state, g.column_id, g.part): g for g in t.readings}
    current = (Path(edition_dir) / READINGS_FILE).read_bytes()
    if format_readings(_ordered_rows(t, existing, {})).encode("utf-8") != current:
        result.refusal = [
            "readings.tsv is not in the form match writes it (rows in table order, "
            "LF line ends, numbers with no leading zero), so rewriting it would change "
            "existing rows; put it in that form first"
        ]
        return result
    result.alias_sha256 = alias_map.sha256

    credited_here = [c for c in credited if c.year == year]
    drops_here = [d for d in drops if d.year == year]
    heading_column = {h: c for c, h in ed.headings.items()}
    carried: set[tuple[str, str, int]] = set()
    new_rows: dict[tuple[str, str, int], Reading] = {}
    read_states = {r.state for r in rows}
    used_alias: set[tuple[str, str, str]] = set()

    for row in t.rows:
        state = row.state
        cells = {c: parts for c, parts in row.cells.items() if parts}
        if state not in read_states:
            for c, parts in cells.items():
                for i, figure in enumerate(parts, start=1):
                    result.review.append(
                        ReviewItem(state, c, i, figure, "no reader file", "")
                    )
            continue
        lines = _state_lines(rows, state, result.notes)
        resolved = [ed.resolve(x.label, state) for x in lines]
        for i, r in enumerate(resolved):
            if r.conflict:
                result.unresolved.append(
                    f"{state}: {lines[i].printing} p. {lines[i].page} "
                    f"{lines[i].label!r} (whole label and parenthetical disagree)"
                )
            elif r.column is None:
                result.unresolved.append(
                    f"{state}: {lines[i].printing} p. {lines[i].page} "
                    f"{lines[i].label!r} (no column, and no residual catch-all)"
                )
            elif r.residual:
                result.residual_labels.setdefault(lines[i].label, []).append(state)
        unresolved_labels = sorted(
            {
                display_label(lines[i].label)
                for i, r in enumerate(resolved)
                if r.conflict or r.column is None
            }
        )

        work: dict[str, _Cell] = {}
        for c, parts in cells.items():
            if len(parts) > 1:
                for i, figure in enumerate(parts, start=1):
                    result.review.append(
                        ReviewItem(state, c, i, figure, "two-part cell", "")
                    )
                continue
            work[c] = _Cell(c, parts[0])

        candidate_heading = {
            col.column_id
            for col in t.columns
            if col.vote_kind != "electoral" and col.column_id not in ed.catch_alls
        }
        for cell in work.values():
            for printing in MATCH_PRINTINGS:
                ids = [i for i, x in enumerate(lines) if x.printing == printing]
                cands: set[_Support] = set()
                if cell.column == TOTAL_COLUMN:
                    for i in ids:
                        if (
                            _agrees(lines, resolved, i, TOTAL_COLUMN)
                            and lines[i].figure == cell.figure
                        ):
                            cands.add(_Support(frozenset({i}), "total_line"))
                else:
                    agreeing = [
                        i for i in ids if _agrees(lines, resolved, i, cell.column)
                    ]
                    for i in agreeing:
                        if lines[i].figure == cell.figure:
                            kind = "note" if lines[i].note else "single"
                            cands.add(_Support(frozenset({i}), kind))
                    pool = [
                        i for i in agreeing if not lines[i].note and lines[i].figure > 0
                    ]
                    fusion_pool: list[int] = []
                    if (
                        fusion
                        and cell.column in candidate_heading
                        and any(not lines[i].note for i in agreeing)
                    ):
                        fusion_pool = [
                            i
                            for i in ids
                            if not lines[i].note
                            and lines[i].figure > 0
                            and resolved[i].column in ed.catch_alls
                        ]
                    full = sorted(set(pool) | set(fusion_pool))
                    if len(full) > MAX_SUM_POOL:
                        cell.reason = f"too many lines to search ({len(full)})"
                        break
                    for n in range(2, len(full) + 1):
                        for combo in itertools.combinations(full, n):
                            if sum(lines[i].figure for i in combo) != cell.figure:
                                continue
                            plain = all(i in pool for i in combo)
                            if plain:
                                cands.add(_Support(frozenset(combo), "sum"))
                            elif any(i in pool for i in combo):
                                cands.add(_Support(frozenset(combo), "fusion"))
                if cands:
                    cell.printing = printing
                    cell.candidates = sorted(cands, key=lambda s: sorted(s.lines))
                    break
            if cell.reason:
                continue
            if (
                not cell.candidates
                and cell.column == TOTAL_COLUMN
                and not any(x.printing == "recapitulation" for x in lines)
            ):
                ids = [
                    i
                    for i, x in enumerate(lines)
                    if x.printing == "candidate_list"
                    and not x.note
                    and resolved[i].column != TOTAL_COLUMN
                ]
                if ids and sum(lines[i].figure for i in ids) == cell.figure:
                    cell.printing = "candidate_list"
                    cell.candidates = [_Support(frozenset(ids), "total_sum")]
            if not cell.candidates:
                cell.reason = (
                    f"unresolved label {', '.join(unresolved_labels)}"
                    if unresolved_labels
                    else "no line"
                )
            elif len(cell.candidates) > 1:
                shown = cell.candidates[:MAX_AMBIGUOUS_SHOWN]
                cell.reason = (
                    f"ambiguous: {len(cell.candidates)} supports; "
                    + " | ".join(
                        " + ".join(_term(lines[i]) for i in _order(lines, s.lines))
                        for s in shown
                    )
                )
            else:
                cell.chosen = cell.candidates[0]

        for cell in work.values():
            if cell.chosen is None or cell.column == TOTAL_COLUMN:
                continue
            for other in work.values():
                if other is cell or other.column == TOTAL_COLUMN:
                    continue
                shared = [s for s in other.candidates if s.lines & cell.chosen.lines]
                if shared:
                    cell.reason = f"line shared with {other.column}"
                    break
        for cell in work.values():
            if cell.reason:
                cell.chosen = None

        for cell in sorted(work.values(), key=lambda c: c.column):
            key = (state, cell.column, 1)
            chosen = cell.chosen
            nearby = "; ".join(
                f"{x.printing} p{x.page} {x.label}={x.figure}"
                for x in lines
                if x.figure == cell.figure
            )
            if chosen is not None:
                doubtful = [i for i in _order(lines, chosen.lines) if lines[i].unclear]
                if doubtful:
                    i = doubtful[0]
                    cell.reason = (
                        f"doubtful digit {lines[i].label} {lines[i].figure}: "
                        f"{lines[i].unclear}"
                    )
                    chosen = None
            terms: list[str] = []
            note = ""
            if chosen is not None:
                ordered = _order(lines, chosen.lines)
                literal_terms: dict[int, str] = {}
                cell_literals: list[tuple[str, str, int]] = []
                applicable: list[tuple[str, int, tuple[str, str, int]]] = [
                    (c.line, c.figure, (c.state, c.line, c.figure))
                    for c in credited_here
                    if c.state == state and heading_column.get(c.heading) == cell.column
                ] + [
                    (d.line, d.figure, (d.state, d.line, d.figure))
                    for d in drops_here
                    if d.state == state
                ]
                for i in ordered:
                    for lit_line, lit_figure, lit_key in applicable:
                        if lines[i].figure != lit_figure:
                            continue
                        if norm_label(lines[i].label) != norm_label(lit_line):
                            cell.reason = (
                                f"label {lines[i].label!r} disagrees with ruling "
                                f"literal {lit_line!r}"
                            )
                            chosen = None
                            break
                        literal_terms[i] = f"{lit_line} {lit_figure}"
                        cell_literals.append(lit_key)
                    if chosen is None:
                        break
                if chosen is not None:
                    if len(ordered) > 1 or literal_terms:
                        terms = [literal_terms.get(i, _term(lines[i])) for i in ordered]
                    note = _reading_note(cell, chosen, lines, resolved, ordered, ed)
                    for i in ordered:
                        alias = resolved[i].alias
                        if alias:
                            used_alias.add(alias)
            if chosen is None:
                result.review.append(
                    ReviewItem(state, cell.column, 1, cell.figure, cell.reason, nearby)
                )
            else:
                first = lines[min(chosen.lines, key=lambda i: (lines[i].page, i))]
                reading = Reading(
                    state=state,
                    column_id=cell.column,
                    part=1,
                    status="second_reading",
                    printing=cell.printing,
                    printing_page=first.page,
                    lines=" + ".join(terms),
                    qualifier="",
                    reading_note=note,
                )
                result.matched[cell.printing] += 1
                if key in existing:
                    diff = _differs_from(existing[key], reading)
                    if diff:
                        result.existing_differ.append(
                            f"{state} {cell.column} part 1: {diff}"
                        )
                else:
                    new_rows[key] = reading
                    carried.update(cell_literals)

            own = chosen.lines if chosen is not None else frozenset()
            for i, x in enumerate(lines):
                if (
                    i in own
                    or not _direct(resolved, i, cell.column)
                    or x.figure == cell.figure
                ):
                    continue
                result.differs.append(
                    Differs(
                        state,
                        cell.column,
                        cell.figure,
                        x.printing,
                        x.page,
                        x.label,
                        x.figure,
                    )
                )
        for c in popular:
            if c in cells:
                continue
            for i, x in enumerate(lines):
                if _direct(resolved, i, c):
                    result.differs_empty.append(
                        Differs(state, c, None, x.printing, x.page, x.label, x.figure)
                    )

    for g in t.readings:
        for term in reading_lines(g.lines)[0]:
            label, _, digits = term.rpartition(" ")
            if _ASCII_NUMBER.fullmatch(digits):
                carried.add((g.state, label, int(digits)))
    literals: list[tuple[str, str, int]] = [
        (c.state, c.line, c.figure) for c in credited_here
    ] + [(d.state, d.line, d.figure) for d in drops_here]
    for lit_state, lit_line, lit_figure in literals:
        if (lit_state, lit_line, lit_figure) not in carried:
            result.literals_uncarried.append(
                f"{lit_state}: {lit_line} {lit_figure} is carried by no reading's lines"
            )
    result.alias_rows_used = sorted(
        r for r in alias_map.rows if (r[0], norm_label(r[1]), r[2]) in used_alias
    )
    result.review.sort()
    result.differs.sort(key=_differs_key)
    result.differs_empty.sort(key=_differs_key)
    result.unresolved.sort()
    result.notes.sort()
    result.residual_labels = {
        k: sorted(set(v)) for k, v in sorted(result.residual_labels.items())
    }
    result.literals_uncarried.sort()
    result.existing_differ.sort()
    result.new_rows = len(new_rows)
    result.rows = _ordered_rows(t, existing, new_rows)
    result.output = format_readings(result.rows)
    return result


def _differs_key(d: Differs) -> tuple[object, ...]:
    return (d.state, d.column_id, d.printing, d.page, d.label, d.other_figure)


def _reading_note(
    cell: _Cell,
    chosen: _Support,
    lines: Sequence[Line],
    resolved: Sequence[_Resolved],
    ordered: Sequence[int],
    ed: _Edition,
) -> str:
    words = _PRINTING_WORDS[cell.printing]
    if chosen.kind == "total_sum":
        return (
            f"the state prints no recapitulation; its candidate list's {len(ordered)} "
            "lines sum to the total"
        )
    if chosen.kind == "fusion":
        others = [lines[i].label for i in ordered if resolved[i].column != cell.column]
        return (
            f"the {words} prints {' and '.join(display_label(o) for o in others)} "
            f"apart from the {ed.headings[cell.column]} line; the national table's "
            f"{ed.headings[cell.column]} column includes them "
            "(research-pv-source.md §11.3; D150 (1))"
        )
    if chosen.kind == "note":
        x = lines[ordered[0]]
        return (
            f"printed in the {words}'s {x.note}, as {x.figure:,} votes for "
            f"{display_label(x.label)}"
        )
    if len(ordered) == 1 and resolved[ordered[0]].alias:
        return (
            f"the {words} prints this line as {display_label(lines[ordered[0]].label)}"
        )
    return ""


def _differs_from(old: Reading, new: Reading) -> str:
    """How an existing row differs from what ``match`` would write: status, printing,
    page and the figures in ``lines`` (as a multiset); never the note text."""
    diffs: list[str] = []
    if old.status != new.status:
        diffs.append(f"status {old.status} (match: {new.status})")
    else:
        if old.printing != new.printing:
            diffs.append(f"printing {old.printing} (match: {new.printing})")
        if old.printing_page != new.printing_page:
            diffs.append(f"page {old.printing_page} (match: {new.printing_page})")

        def figures(lines: str) -> list[str]:
            return sorted(term.rpartition(" ")[2] for term in reading_lines(lines)[0])

        if figures(old.lines) != figures(new.lines):
            diffs.append(f"lines {old.lines!r} (match: {new.lines!r})")
    return "; ".join(diffs)


def _ordered_rows(
    t: Transcription,
    existing: Mapping[tuple[str, str, int], Reading],
    new_rows: Mapping[tuple[str, str, int], Reading],
) -> list[Reading]:
    """Every existing row unchanged and every new row, in table order (state rows, then
    the figure columns, then parts); an existing row the table has no figure for keeps
    its place after them, in file order."""
    out: list[Reading] = []
    placed: set[tuple[str, str, int]] = set()
    for row in t.rows:
        for column_id in t.figure_columns:
            for part in range(1, len(row.cells.get(column_id, ())) + 1):
                key = (row.state, column_id, part)
                if key in existing:
                    out.append(existing[key])
                    placed.add(key)
                elif key in new_rows:
                    out.append(new_rows[key])
    out.extend(g for g in t.readings if (g.state, g.column_id, g.part) not in placed)
    return out


def format_readings(rows: Iterable[Reading]) -> str:
    """``readings.tsv``'s text: :data:`~usvote.transcription.READINGS_HEADER`, then one
    tab-separated line per row."""
    lines = ["\t".join(READINGS_HEADER)]
    for g in rows:
        values = {
            "state": g.state,
            "column_id": g.column_id,
            "part": str(g.part),
            "status": g.status,
            "printing": g.printing,
            "printing_page": "" if g.printing_page is None else str(g.printing_page),
            "lines": g.lines,
            "qualifier": g.qualifier,
            "reading_note": g.reading_note,
        }
        lines.append("\t".join(values[h] for h in READINGS_HEADER))
    return "\n".join(lines) + "\n"


def write_readings(edition_dir: Path, text: str) -> None:
    """Replace ``readings.tsv`` atomically: a temporary file in the same directory,
    given the target's permissions (``mkstemp`` creates it 0600), then a rename. A
    failure leaves the target as it was and removes the temporary file."""
    target = Path(edition_dir) / READINGS_FILE
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".readings.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if target.exists():
            shutil.copymode(target, tmp)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def format_report(result: MatchResult) -> list[str]:
    """The report ``match`` prints, every list sorted."""
    out: list[str] = []
    if result.refusal:
        out.append(f"refused: {len(result.refusal)} problems")
        out.extend(f"- {p}" for p in result.refusal)
        return out
    out.append(f"edition {result.year}")
    if result.alias_sha256:
        out.append(f"alias file sha256 {result.alias_sha256}")
        out.extend(
            f"  alias used: {s or '(edition)'}\t{label}\t{column}"
            for s, label, column in result.alias_rows_used
        )
    for c in result.corrected:
        out.append(f"corrected cell (set): {c}")
    out.append(
        "matched: "
        + ", ".join(f"{p} {result.matched[p]}" for p in MATCH_PRINTINGS)
        + f"; new rows {result.new_rows}; readings.tsv rows {len(result.rows)}"
    )
    out.append(f"review ({len(result.review)}):")
    out.extend(
        f"  {r.state}\t{r.column_id}\t{r.part}\t{r.figure}\t{r.reason}"
        + (f"\t[{r.nearby}]" if r.nearby else "")
        for r in result.review
    )
    out.append(f"differs candidates ({len(result.differs)}):")
    out.extend(
        f"  {d.state}\t{d.column_id}\ttable {d.figure}\t{d.printing} p{d.page} "
        f"{d.label} {d.other_figure}"
        for d in result.differs
    )
    out.append(f"lines against an empty cell ({len(result.differs_empty)}):")
    out.extend(
        f"  {d.state}\t{d.column_id}\t{d.printing} p{d.page} {d.label} {d.other_figure}"
        for d in result.differs_empty
    )
    out.append(
        f"labels sent to the residual catch-all ({len(result.residual_labels)}):"
    )
    out.extend(
        f"  {label}: {', '.join(states)}"
        for label, states in result.residual_labels.items()
    )
    out.append(f"unresolved lines ({len(result.unresolved)}):")
    out.extend(f"  {u}" for u in result.unresolved)
    out.append(f"note figures ({len(result.notes)}):")
    out.extend(f"  {n}" for n in result.notes)
    out.append(
        f"ruling literals carried by no reading ({len(result.literals_uncarried)}):"
    )
    out.extend(f"  {x}" for x in result.literals_uncarried)
    out.append(f"existing rows that differ ({len(result.existing_differ)}):")
    out.extend(f"  {x}" for x in result.existing_differ)
    return out
