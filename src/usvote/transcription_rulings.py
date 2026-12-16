"""The ruled cases of the Clerk's national tables and their detector (E17-S8c, #787).

A Clerk figure goes to the candidate its column maps to (D141 (1)). Where a printed
figure may not be one candidate's (a noted cell, a note on a state's name, a state
whose electoral votes were split, a candidate with electoral votes and no figure), the
owner rules, and the ruling is an entry in one closed, hand-written literal,
:data:`CLERK_RULED_CASES` (D141 (10), D147). A detector flags every such locus, and a
locus with no entry fails the check, which is how a new kind of case stops for the
owner instead of being decided by the column default.

**An entry** (:class:`RuledCase`) is keyed (year, state, locus). The locus is one of
three closed kinds: a ``cell`` (named by its column heading, or ``total`` for the
state's total cell), a ``state_name`` note, or a ``no_figure_candidate`` (a candidate
who received electoral votes in the state and has no figure there). It holds the
outcome (``candidate``, ``state_total`` or ``no_figure``), the citation, and the grain
of the note it serves (``figure_note``, ``state_total_note`` or ``none``; the served
names and wording are E17-S19's, through ``ba``). The literal is created **empty**;
each transcription story (E17-S9 to S13) adds its years' entries.

**What the detector flags** (:func:`flag_loci`):

- (a) every state row's popular-vote or ``total`` cell carrying a note marker (a note on
  one figure of a two-figure cell flags the whole cell: a cell's figures take one
  outcome, D145 (3)). Notes on electoral-vote cells and on the ``TOTAL`` row are not
  flagged (D147 (4)): an electoral-vote cell is a record of the print, never a figure
  (D145 (5)), and the ``TOTAL`` row is only added up against, never read as a figure
  (D145 (7), D146 (2), (3));
- (b) every note on a state's name;
- (c) every candidate who received electoral votes in a state and has no non-empty cell
  mapped to him there, skipping the (year, state) pairs the edition prints no figure for
  (D140 (4));
- (d) in every state whose electoral votes went to more than one candidate, each
  recipient's mapped non-empty cells.

A cell maps to the candidate its column names, unless a ``cell`` entry rules otherwise
(:func:`mapped_cells`): so a recipient credited through a ruled cell is not also flagged
as having no figure.

**Two checks.** :func:`offline_ruling_problems` needs no electoral vote: the heading map
both ways (:mod:`usvote.transcription_headings`), the literals' shape, (a) and (b)
covered, and every cell and state-name entry resolving to a transcribed locus (a
no-figure entry resolves only in the full check). ``python -m usvote.clerk check`` and
the committed-edition test
(``tests/unit/test_transcription.py::test_every_committed_edition_is_valid``) run it.
:func:`ruling_problems` is the full check, the offline one included: it takes each
state's electoral-vote recipients and the D140 (4) pairs as arguments, so this module
commits no electoral vote (D024 §5). Each transcription story runs it against the
warehouse's spine, and E17-S14's pipeline runs it on every loaded edition (D147).

**Top-level and stdlib-only** (D141 (10), D147): it imports only
:mod:`usvote.transcription` and :mod:`usvote.transcription_headings`
(``tests/unit/test_layering.py::test_each_ruling_module_imports_only_its_allowed_modules``),
so it imports no edition reader: callers pass a transcription returned by
:func:`usvote.transcription_checks.load_checked_edition`, and ``read_transcription`` is
refused outside ``transcription.py`` and ``transcription_checks.py``
(``test_only_the_transcription_modules_read_an_edition_unchecked``). It never names
``Row.electoral_cells`` (``test_only_allowlisted_modules_read_electoral_cells``).

The literal's shape rules run at import and again in every check, on the literal passed
in; once a year has entries, ``test_every_committed_edition_is_valid`` runs them in CI.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal, NamedTuple, get_args

from usvote.transcription import TOTAL_COLUMN, Transcription
from usvote.transcription_headings import HeadingEntry, heading_map_problems

LocusKind = Literal["cell", "state_name", "no_figure_candidate"]
Outcome = Literal["candidate", "state_total", "no_figure"]
NoteGrain = Literal["figure_note", "state_total_note", "none"]

LOCUS_KINDS: tuple[str, ...] = get_args(LocusKind)
OUTCOMES: tuple[str, ...] = get_args(Outcome)
NOTE_GRAINS: tuple[str, ...] = get_args(NoteGrain)


class RuledCaseError(ValueError):
    """Raised at import when :data:`CLERK_RULED_CASES` breaks its own shape rules."""


class Locus(NamedTuple):
    """One locus in one state: ``locus`` is a column heading (or ``total``) for a
    ``cell``, empty for a ``state_name``, and the candidate for a
    ``no_figure_candidate``."""

    state: str
    kind: str
    locus: str


@dataclass(frozen=True)
class RuledCase:
    """One ruled case (D141 (10)). ``candidate`` is set for outcome ``candidate`` only,
    spelled as the Archives spell the spine candidate."""

    year: int
    state: str
    locus_kind: str
    locus: str
    outcome: str
    note_grain: str
    citation: str
    candidate: str = ""

    @property
    def key(self) -> tuple[int, str, str, str]:
        return (self.year, self.state, self.locus_kind, self.locus)

    @property
    def at(self) -> Locus:
        return Locus(self.state, self.locus_kind, self.locus)


#: Every ruled case. Empty until E17-S9 (D147).
CLERK_RULED_CASES: tuple[RuledCase, ...] = ()


def _label(c: RuledCase) -> str:
    return f"ruled case ({c.year}, {c.state!r}, {c.locus_kind}, {c.locus!r})"


def ruled_case_shape_problems(cases: Iterable[RuledCase]) -> list[str]:
    """Every entry that breaks the literal's shape rules, whatever its year."""
    cases = tuple(cases)
    problems: list[str] = []
    seen: set[tuple[int, str, str, str]] = set()
    for c in cases:
        label = _label(c)
        if c.key in seen:
            problems.append(f"{label} appears twice")
        seen.add(c.key)
        if c.locus_kind not in LOCUS_KINDS:
            problems.append(f"{label}: locus kind not in {LOCUS_KINDS}")
        if c.outcome not in OUTCOMES:
            problems.append(f"{label}: outcome {c.outcome!r} not in {OUTCOMES}")
        if c.note_grain not in NOTE_GRAINS:
            problems.append(
                f"{label}: note grain {c.note_grain!r} not in {NOTE_GRAINS}"
            )
        if not c.state.strip():
            problems.append(f"{label}: no state")
        if not c.citation.strip():
            problems.append(f"{label}: no citation")
        if c.locus_kind == "state_name":
            if c.locus:
                problems.append(f"{label}: a state-name locus names nothing")
        elif not c.locus.strip():
            problems.append(f"{label}: the locus is empty")
        if c.locus_kind == "no_figure_candidate" and c.outcome != "no_figure":
            problems.append(
                f"{label}: a candidate with no figure takes the outcome no_figure"
            )
        if c.outcome == "no_figure" and c.locus_kind != "no_figure_candidate":
            problems.append(
                f"{label}: only a candidate with no figure takes the outcome no_figure"
            )
        if c.outcome == "no_figure" and c.note_grain != "none":
            problems.append(f"{label}: a no-figure entry carries no note of its own")
        if (c.outcome == "candidate") != bool(c.candidate):
            problems.append(f"{label}: a candidate is named for outcome candidate only")
        if c.outcome == "candidate" and (
            c.locus_kind != "cell" or c.locus == TOTAL_COLUMN
        ):
            problems.append(
                f"{label}: only a popular-vote cell goes to a candidate (D141 (1))"
            )
        if (
            c.locus_kind == "cell"
            and c.locus == TOTAL_COLUMN
            and c.outcome != ("state_total")
        ):
            problems.append(f"{label}: the state's total cell stays the state's total")
        if c.locus_kind == "state_name" and c.outcome != "state_total":
            problems.append(
                f"{label}: a note on the state's name rules the state's total"
            )
        if c.note_grain == "figure_note" and c.outcome != "candidate":
            problems.append(
                f"{label}: a figure note is on a figure a candidate is given"
            )
        if c.note_grain == "state_total_note" and c.outcome != "state_total":
            problems.append(f"{label}: a state-total note is on the state's total")
    noted = {(c.year, c.state) for c in cases if c.note_grain != "none"}
    for c in cases:
        if c.outcome == "no_figure" and (c.year, c.state) not in noted:
            problems.append(
                f"{_label(c)}: no other entry for {c.year} {c.state!r} carries a note "
                "recording the other electoral votes"
            )
    return problems


def _mine(t: Transcription, cases: Iterable[RuledCase]) -> list[RuledCase]:
    return [c for c in cases if c.year == t.edition.year]


def mapped_cells(
    t: Transcription, cases: Iterable[RuledCase]
) -> dict[str, dict[str, str]]:
    """Each state row's non-empty popular-vote cells (``total`` excluded), column id →
    the candidate the cell goes to, or ``""`` for none: the column's candidate, unless
    a ``cell`` entry of ``t``'s year rules otherwise (``candidate`` → its candidate;
    ``state_total`` → none)."""
    popular = [c for c in t.columns if c.vote_kind == "popular"]
    ruled = {
        (c.state, c.locus): (c.candidate if c.outcome == "candidate" else "")
        for c in _mine(t, cases)
        if c.locus_kind == "cell"
    }
    return {
        row.state: {
            col.column_id: ruled.get((row.state, col.heading), col.candidate)
            for col in popular
            if row.cells[col.column_id]
        }
        for row in t.rows
    }


def _figures(cells: Mapping[str, str]) -> dict[str, list[str]]:
    """Candidate → the column ids of the cells mapped to him."""
    by_candidate: dict[str, list[str]] = {}
    for column_id, candidate in cells.items():
        if candidate:
            by_candidate.setdefault(candidate, []).append(column_id)
    return by_candidate


def note_loci(t: Transcription) -> frozenset[Locus]:
    """The loci (a) and (b) flag: noted popular-vote and ``total`` cells, and noted
    state names, in state rows. A note on a column's heading is not a locus (D148)."""
    headings = {c.column_id: c.heading for c in t.columns if c.vote_kind == "popular"}
    headings[TOTAL_COLUMN] = TOTAL_COLUMN
    states = {r.state for r in t.rows}
    loci: set[Locus] = set()
    for n in t.notes:
        if n.state not in states:
            continue
        if n.locus == "state_name":
            loci.add(Locus(n.state, "state_name", ""))
        elif n.locus == "cell" and n.column_id in headings:
            loci.add(Locus(n.state, "cell", headings[n.column_id]))
    return frozenset(loci)


def flag_loci(
    t: Transcription,
    *,
    cases: Iterable[RuledCase],
    ev_recipients: Mapping[str, Collection[str]],
    skip: Collection[tuple[int, str]],
) -> frozenset[Locus]:
    """Every locus in ``t`` that needs a ruled case (the module docstring's (a)–(d)).

    ``ev_recipients`` maps each state to the names of the candidates who received its
    electoral votes; ``skip`` holds the (year, state) pairs the edition prints no
    figure for (D140 (4)), which (c) skips.
    """
    year = t.edition.year
    mapped = mapped_cells(t, cases)
    headings = {c.column_id: c.heading for c in t.columns}
    loci = set(note_loci(t))
    for state, recipients in ev_recipients.items():
        figures = _figures(mapped.get(state, {}))
        if (year, state) not in skip:
            loci.update(
                Locus(state, "no_figure_candidate", name)
                for name in recipients
                if name not in figures
            )
        if len(set(recipients)) > 1:
            loci.update(
                Locus(state, "cell", headings[column_id])
                for name in recipients
                for column_id in figures.get(name, ())
            )
    return frozenset(loci)


def _describe(locus: Locus) -> str:
    if locus.kind == "state_name":
        return "the note on the state's name"
    if locus.kind == "no_figure_candidate":
        return f"{locus.locus!r}, who has electoral votes and no figure,"
    return f"the {locus.locus!r} cell"


def _unruled(year: int, loci: Iterable[Locus], ruled: set[Locus]) -> list[str]:
    return [
        f"{year} {locus.state!r}: {_describe(locus)} needs a ruled case (D141 (10))"
        for locus in sorted(set(loci) - ruled)
    ]


def _resolves_offline(t: Transcription, c: RuledCase) -> bool:
    row = next((r for r in t.rows if r.state == c.state), None)
    if row is None:
        return False
    if c.locus_kind == "state_name":
        return Locus(c.state, "state_name", "") in note_loci(t)
    if c.locus == TOTAL_COLUMN:
        return bool(row.cells.get(TOTAL_COLUMN))
    column = next(
        (x for x in t.columns if x.vote_kind == "popular" and x.heading == c.locus),
        None,
    )
    return column is not None and bool(row.cells[column.column_id])


def offline_ruling_problems(
    t: Transcription,
    *,
    heading_map: Mapping[tuple[int, str], HeadingEntry],
    cases: Iterable[RuledCase],
) -> list[str]:
    """Every ruling problem in ``t`` that needs no electoral vote: the heading map both
    ways, the literal's shape, every noted cell and state name ruled, and every cell
    and state-name entry of ``t``'s year resolving to a transcribed locus."""
    cases = tuple(cases)
    year = t.edition.year
    problems = [
        *heading_map_problems(t, heading_map),
        *ruled_case_shape_problems(cases),
    ]
    if any(c.vote_kind == "popular" and c.heading == TOTAL_COLUMN for c in t.columns):
        problems.append(
            f"a popular-vote heading {TOTAL_COLUMN!r} would collide with the state's "
            "total cell in a ruled case"
        )
    mine = _mine(t, cases)
    problems += _unruled(year, note_loci(t), {c.at for c in mine})
    problems += [
        f"{_label(c)}: the {year} edition has no such locus, or the cell is empty"
        for c in mine
        if c.locus_kind != "no_figure_candidate" and not _resolves_offline(t, c)
    ]
    return problems


def ruling_problems(
    t: Transcription,
    *,
    heading_map: Mapping[tuple[int, str], HeadingEntry],
    cases: Iterable[RuledCase],
    ev_recipients: Mapping[str, Collection[str]],
    skip: Collection[tuple[int, str]],
) -> list[str]:
    """The full check: :func:`offline_ruling_problems`, then every locus (c) and (d)
    flag ruled, every no-figure entry resolving to a recipient with no figure, every
    candidate outcome naming a recipient of the year, and ``ev_recipients`` naming at
    least one recipient for every state row not in ``skip`` (an empty collection counts
    as missing) and no state with neither a row nor a skip."""
    cases = tuple(cases)
    year = t.edition.year
    problems = offline_ruling_problems(t, heading_map=heading_map, cases=cases)
    states = {r.state for r in t.rows}
    skipped = {state for (y, state) in skip if y == year}
    given = {state for state, names in ev_recipients.items() if names}
    missing = sorted(states - skipped - given)
    if missing:
        problems.append(f"no electoral-vote recipients given for {missing}")
    stray = sorted(set(ev_recipients) - states - skipped)
    if stray:
        problems.append(
            f"electoral-vote recipients given for {stray}, which have no row in the "
            f"{year} edition and are not in the prints-no-figure set"
        )
    mine = _mine(t, cases)
    flagged = flag_loci(t, cases=mine, ev_recipients=ev_recipients, skip=skip)
    problems += _unruled(year, flagged - note_loci(t), {c.at for c in mine})
    mapped = mapped_cells(t, mine)
    for c in mine:
        if c.locus_kind != "no_figure_candidate":
            continue
        recipients = ev_recipients.get(c.state, ())
        if c.locus not in recipients or c.locus in _figures(mapped.get(c.state, {})):
            problems.append(
                f"{_label(c)}: {c.locus!r} received no electoral votes in "
                f"{c.state!r}, or has a figure there"
            )
    everyone = {name for names in ev_recipients.values() for name in names}
    problems += [
        f"{_label(c)}: {c.candidate!r} received no electoral votes in {year}"
        for c in mine
        if c.outcome == "candidate" and c.candidate not in everyone
    ]
    return problems


_IMPORT_PROBLEMS = ruled_case_shape_problems(CLERK_RULED_CASES)
if _IMPORT_PROBLEMS:
    raise RuledCaseError("\n".join(_IMPORT_PROBLEMS))
