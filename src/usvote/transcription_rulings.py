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
names and wording are E17-S19's, through ``ba``). The literal was created **empty**
(#787); each transcription story (E17-S9 to S13) adds its years' entries.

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

**Credited lines** (:data:`CLERK_CREDITED_LINES`, D149). A line printed inside another
cell (New York's Conservative line inside Other Parties) is credited to a candidate
whole, with the figure the edition prints for it, where the edition's candidate list
labels it as that party's candidate or an owner exception cites an official record
(D141 (5), D143 (5)). The cell's printed figure and the state's total stay as printed:
the cell's figure still includes its credited lines, so a sum that counts the cell never
also counts them. :func:`credited_line_problems` checks each line against the cell's
reading and notes, and pairs it with the candidate's ``figure_note`` entry both ways.
:data:`CLERK_MIT_DECIDED_DROPS` names each line MIT credits to a candidate that the
Clerk's figures leave out, with its decision; :func:`decided_drop_problems` checks each
against the edition's readings, and E17-S14's (#770) Clerk-vs-MIT guard will check each
against MIT (D149 (8)).

**Two checks.** :func:`offline_ruling_problems` needs no electoral vote: the heading map
both ways (:mod:`usvote.transcription_headings`), the literals' shape, (a) and (b)
covered, every cell and state-name entry resolving to a transcribed locus (a no-figure
entry resolves only in the full check), every resolving entry's outcome agreeing with
its column (R1–R3 below), and every credited line and decided drop borne out.
``python -m usvote.clerk check`` and the committed-edition test
(``tests/unit/test_transcription.py::test_every_committed_edition_is_valid``) run it.
:func:`ruling_problems` is the full check, the offline one included: it takes each
state's electoral-vote recipients and the D140 (4) pairs as arguments, so this module
commits no electoral vote (D024 §5). Each transcription story runs it against the
warehouse's spine, and E17-S14's pipeline runs it on every loaded edition (D147).

**An outcome against its column** (:func:`outcome_problems`, D155). A cell's column
either names a candidate or names none:

- R1: a ``candidate`` outcome on a column that names a candidate names that candidate;
- R2: a ``candidate`` outcome on a column that names none carries ``figure_note``;
- R3 (b): a ``state_total`` outcome on a column that names a candidate carries
  ``state_total_note``, noted or not, so no figure leaves a candidate's column unseen;
- R3 (a): a ``state_total`` outcome with grain ``none`` on a column that names no
  candidate, the ``total`` cell or a state name is on a noted locus, so such an entry
  stands only where a note is printed.

D148 (8)'s lines printed apart (``state_total_note``, some on un-noted cells) stay
allowed.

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

import re
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal, NamedTuple, get_args

from usvote.transcription import TOTAL_COLUMN, Transcription, reading_lines
from usvote.transcription_headings import HeadingEntry, heading_map_problems

LocusKind = Literal["cell", "state_name", "no_figure_candidate"]
Outcome = Literal["candidate", "state_total", "no_figure"]
NoteGrain = Literal["figure_note", "state_total_note", "none"]

LOCUS_KINDS: tuple[str, ...] = get_args(LocusKind)
OUTCOMES: tuple[str, ...] = get_args(Outcome)
NOTE_GRAINS: tuple[str, ...] = get_args(NoteGrain)


class RuledCaseError(ValueError):
    """Raised at import when :data:`CLERK_RULED_CASES`, :data:`CLERK_CREDITED_LINES`
    or :data:`CLERK_MIT_DECIDED_DROPS` breaks its own shape rules."""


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


#: Every ruled case (D147). E17-S9 (#765) adds 2000–2024 (D148): each noted cell on
#: a nominee's column is his figure with its note; each other noted cell or state name
#: stays in the state's total with no served note (D141 (5)), except a line printed
#: apart from a nominee, which carries one; electors voting otherwise take D141 (7)'s
#: pair; a district split takes an entry on each recipient's own cell, with no note. A
#: cell no note marks, on a column that names no candidate, takes no ``state_total``
#: entry with grain ``none`` (D155, R3 (a)), so New York's 2016–2024 Other Parties
#: cells, whose lines are credited from the candidate list (D149), have none; a line
#: printed apart still takes its state-total note (D148 (8), Maryland 2016).
# fmt: off
CLERK_RULED_CASES: tuple[RuledCase, ...] = (
    # 1976 (#766, D150): the Other cells' notes (Scattering, Write-in, Other, and
    # Tennessee's Miller and other) stay in the state's total; Washington's Reagan
    # elector has no popular figure (D141 (7)).
    RuledCase(1976, "Alabama", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Alaska", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Arizona", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Connecticut", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 1 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Florida", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Illinois", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Iowa", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 1 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Minnesota", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Missouri", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 1 (p. 57)"),  # noqa: E501
    RuledCase(1976, "New Hampshire", "cell", "Other", "state_total", "none", "1976 edition, p. 56, note 1 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Oregon", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "South Carolina", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Tennessee", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 3 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Texas", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Vermont", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 4 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Wyoming", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "District of Columbia", "cell", "Other", "state_total", "none", "1976 edition, p. 57, note 2 (p. 57)"),  # noqa: E501
    RuledCase(1976, "Washington", "cell", "Ford", "candidate", "figure_note", "1976 edition, p. 57; electoral vote for Reagan (D141 (7))", "Gerald R. Ford"),  # noqa: E501
    RuledCase(1976, "Washington", "no_figure_candidate", "Ronald Reagan", "no_figure", "none", "1976 edition, p. 57; electoral vote for Reagan (D141 (7))"),  # noqa: E501
    # 1980 (#766, D150): the five Other cells' notes name minor parties; New York's
    # lines stay in the state's total, with a served note (D149 (4), (5)).
    RuledCase(1980, "California", "cell", "Other", "state_total", "none", "1980 edition, p. 73, note 1 (p. 74)"),  # noqa: E501
    RuledCase(1980, "Kentucky", "cell", "Other", "state_total", "none", "1980 edition, p. 73, note 2 (p. 74)"),  # noqa: E501
    RuledCase(1980, "New Jersey", "cell", "Other", "state_total", "none", "1980 edition, p. 73, note 3 (p. 74)"),  # noqa: E501
    RuledCase(1980, "New York", "cell", "Other", "state_total", "state_total_note", "1980 edition, p. 73, note 4 (p. 74); a line printed apart (D149 (4))"),  # noqa: E501
    RuledCase(1980, "North Dakota", "cell", "Other", "state_total", "none", "1980 edition, p. 73, note 5 (p. 74)"),  # noqa: E501
    # 1984 (#807, D152): the four Other Parties notes name minor parties; New York's
    # Conservative and Liberal lines are credited by citation (D149 (4)).
    RuledCase(1984, "Arkansas", "cell", "Other Parties", "state_total", "none", "1984 edition, p. 69, note 1 (p. 70)"),  # noqa: E501
    RuledCase(1984, "Iowa", "cell", "Other Parties", "state_total", "none", "1984 edition, p. 69, note 2 (p. 70)"),  # noqa: E501
    RuledCase(1984, "Kentucky", "cell", "Other Parties", "state_total", "none", "1984 edition, p. 69, note 3 (p. 70)"),  # noqa: E501
    RuledCase(1984, "New York", "cell", "Democratic", "candidate", "figure_note", "1984 edition, p. 69, note 4 (p. 70); candidate list p. 38; credited lines (D149 (4))", "Walter F. Mondale"),  # noqa: E501
    RuledCase(1984, "New York", "cell", "Other Parties", "state_total", "none", "1984 edition, p. 69, note 4 (p. 70); candidate list p. 38; its nominees' lines credited (D149 (4))"),  # noqa: E501
    RuledCase(1984, "New York", "cell", "Republican", "candidate", "figure_note", "1984 edition, p. 69, note 4 (p. 70); candidate list p. 38; credited lines (D149 (4))", "Ronald Reagan"),  # noqa: E501
    # 1988 (#807, D152): the Other Parties notes name minor parties; New York's
    # Conservative and Liberal lines are credited by citation (D149 (4)); West
    # Virginia's elector for Bentsen is a no-figure entry (D141 (7)).
    RuledCase(1988, "Alaska", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 2 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Arkansas", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 3 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Colorado", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 3 (p. 58)"),  # noqa: E501
    RuledCase(1988, "District of Columbia", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 58, note 17 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Hawaii", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 4 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Illinois", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 5 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Iowa", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 6 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Louisiana", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 2 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Minnesota", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 7 (p. 58)"),  # noqa: E501
    RuledCase(1988, "New Jersey", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 8 (p. 58)"),  # noqa: E501
    RuledCase(1988, "New Mexico", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 9 (p. 58)"),  # noqa: E501
    RuledCase(1988, "North Dakota", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 2 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Pennsylvania", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 11 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Rhode Island", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 12 (p. 58)"),  # noqa: E501
    RuledCase(1988, "South Carolina", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 13 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Utah", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 58, note 14 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Vermont", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 58, note 15 (p. 58)"),  # noqa: E501
    RuledCase(1988, "Washington", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 58, note 16 (p. 58)"),  # noqa: E501
    RuledCase(1988, "New York", "cell", "Democratic", "candidate", "figure_note", "1988 edition, p. 57, note 10 (p. 58); candidate list p. 34; credited lines (D149 (4))", "Michael S. Dukakis"),  # noqa: E501
    RuledCase(1988, "New York", "cell", "Other Parties", "state_total", "none", "1988 edition, p. 57, note 10 (p. 58); candidate list p. 34; its nominees' lines credited (D149 (4))"),  # noqa: E501
    RuledCase(1988, "New York", "cell", "Republican", "candidate", "figure_note", "1988 edition, p. 57, note 10 (p. 58); candidate list p. 34; credited lines (D149 (4))", "George Bush"),  # noqa: E501
    RuledCase(1988, "West Virginia", "cell", "Democratic", "candidate", "figure_note", "1988 edition, p. 58, note 1; electoral vote for Bentsen (D141 (7))", "Michael S. Dukakis"),  # noqa: E501
    RuledCase(1988, "West Virginia", "no_figure_candidate", "Lloyd Bentsen", "no_figure", "none", "1988 edition, p. 58, note 1; electoral vote for Bentsen (D141 (7))"),  # noqa: E501
    # 1992 (#808, D153): the Other Parties notes name minor parties; New York's
    # Conservative, Right-To-Life and Liberal lines are credited by citation (D149 (4)),
    # which leaves none of its Other Parties cell uncredited.
    RuledCase(1992, "California", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 1 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Colorado", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 2 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Iowa", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 3 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Louisiana", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 4 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Massachusetts", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 5 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Michigan", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 6 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Minnesota", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 7 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Nevada", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 8 (p. 84)"),  # noqa: E501
    RuledCase(1992, "New Jersey", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 9 (p. 84)"),  # noqa: E501
    RuledCase(1992, "New Mexico", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 10 (p. 84)"),  # noqa: E501
    RuledCase(1992, "New York", "cell", "Democratic", "candidate", "figure_note", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; credited lines (D149 (4))", "William J. Clinton"),  # noqa: E501
    RuledCase(1992, "New York", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; its nominees' lines credited (D149 (4))"),  # noqa: E501
    RuledCase(1992, "New York", "cell", "Republican", "candidate", "figure_note", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; credited lines (D149 (4))", "George Bush"),  # noqa: E501
    RuledCase(1992, "Rhode Island", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 12 (p. 84)"),  # noqa: E501
    RuledCase(1992, "South Carolina", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 13 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Utah", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 14 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Vermont", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 15 (p. 84)"),  # noqa: E501
    RuledCase(1992, "Wisconsin", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 16 (p. 84)"),  # noqa: E501
    RuledCase(1992, "District of Columbia", "cell", "Other Parties", "state_total", "none", "1992 edition, p. 84, note 17 (p. 84)"),  # noqa: E501
    # 1996 (#833, D154): every noted cell off a nominee's column stays in the state's
    # total; Minnesota's relabeled Democratic cell and New York's Democratic and
    # Republican cells, which print their Liberal, Conservative and Freedom lines
    # inside (notes 17, 18), are the nominee's figure with its note. Nothing is
    # credited out of another cell, so 1996 takes no credited line (D149 (8)).
    RuledCase(1996, "Alabama", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 1 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Arkansas", "cell", "Other Parties", "state_total", "none", "1996 edition, p. 79, note 2 (p. 80)"),  # noqa: E501
    RuledCase(1996, "California", "cell", "Other Parties", "state_total", "none", "1996 edition, p. 79, note 4 (p. 80)"),  # noqa: E501
    RuledCase(1996, "California", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 3 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Colorado", "cell", "Other Parties", "state_total", "none", "1996 edition, p. 79, note 7 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Colorado", "cell", "Socialist Workers", "state_total", "none", "1996 edition, p. 79, note 6 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Colorado", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 5 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Connecticut", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 8 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Delaware", "cell", "Reform", "state_total", "none", "1996 edition, p. 79, note 9 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Kansas", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 10 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Louisiana", "cell", "Green", "state_total", "none", "1996 edition, p. 79, note 11 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Minnesota", "cell", "Democratic", "candidate", "figure_note", "1996 edition, p. 79, note 12 (p. 80)", "William J. Clinton"),  # noqa: E501
    RuledCase(1996, "Minnesota", "cell", "Other Parties", "state_total", "none", "1996 edition, p. 79, note 13 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Mississippi", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 14 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Nevada", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 15 (p. 80)"),  # noqa: E501
    RuledCase(1996, "New Jersey", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 16 (p. 80)"),  # noqa: E501
    RuledCase(1996, "New York", "cell", "Democratic", "candidate", "figure_note", "1996 edition, p. 79, note 17 (p. 80)", "William J. Clinton"),  # noqa: E501
    RuledCase(1996, "New York", "cell", "Reform", "state_total", "none", "1996 edition, p. 79, note 19 (p. 80)"),  # noqa: E501
    RuledCase(1996, "New York", "cell", "Republican", "candidate", "figure_note", "1996 edition, p. 79, note 18 (p. 80)", "Robert Dole"),  # noqa: E501
    RuledCase(1996, "New York", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 20 (p. 80)"),  # noqa: E501
    RuledCase(1996, "North Dakota", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 21 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Oregon", "cell", "Green", "state_total", "none", "1996 edition, p. 79, note 22 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Pennsylvania", "cell", "U.S. Taxpayers/Taxpayers", "state_total", "none", "1996 edition, p. 79, note 23 (p. 80)"),  # noqa: E501
    RuledCase(1996, "South Carolina", "cell", "Reform", "state_total", "none", "1996 edition, p. 79, note 24 (p. 80)"),  # noqa: E501
    RuledCase(1996, "South Dakota", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 25 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Tennessee", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 26 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Texas", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 27 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Utah", "cell", "American", "state_total", "none", "1996 edition, p. 79, note 28 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Utah", "cell", "Other Parties", "state_total", "none", "1996 edition, p. 79, note 29 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Vermont", "cell", "Green", "state_total", "none", "1996 edition, p. 79, note 30 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Vermont", "cell", "Socialist", "state_total", "none", "1996 edition, p. 79, note 31 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Washington", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 32 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Wisconsin", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 33 (p. 80)"),  # noqa: E501
    RuledCase(1996, "Wyoming", "cell", "Independent", "state_total", "none", "1996 edition, p. 79, note 34 (p. 80)"),  # noqa: E501
    RuledCase(2000, "Alabama", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 1"),  # noqa: E501
    RuledCase(2000, "Arizona", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 2"),  # noqa: E501
    RuledCase(2000, "California", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 75, note 3"),  # noqa: E501
    RuledCase(2000, "Colorado", "cell", "Other Parties", "state_total", "none", "2000 edition, p. 75, note 5"),  # noqa: E501
    RuledCase(2000, "Colorado", "cell", "Reform", "state_total", "none", "2000 edition, p. 75, note 4"),  # noqa: E501
    RuledCase(2000, "Connecticut", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 75, note 6"),  # noqa: E501
    RuledCase(2000, "Connecticut", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 7"),  # noqa: E501
    RuledCase(2000, "Georgia", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 8"),  # noqa: E501
    RuledCase(2000, "Idaho", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 9"),  # noqa: E501
    RuledCase(2000, "Illinois", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 10"),  # noqa: E501
    RuledCase(2000, "Illinois", "cell", "Natural Law", "state_total", "none", "2000 edition, p. 75, note 11"),  # noqa: E501
    RuledCase(2000, "Illinois", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 12"),  # noqa: E501
    RuledCase(2000, "Indiana", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 13"),  # noqa: E501
    RuledCase(2000, "Indiana", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 14"),  # noqa: E501
    RuledCase(2000, "Iowa", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 15"),  # noqa: E501
    RuledCase(2000, "Kansas", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 16"),  # noqa: E501
    RuledCase(2000, "Massachusetts", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 17"),  # noqa: E501
    RuledCase(2000, "Michigan", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 75, note 18"),  # noqa: E501
    RuledCase(2000, "Michigan", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 19"),  # noqa: E501
    RuledCase(2000, "Minnesota", "cell", "Democratic", "candidate", "figure_note", "2000 edition, p. 75, note 20", "Albert Gore Jr."),  # noqa: E501
    RuledCase(2000, "Minnesota", "cell", "Natural Law", "state_total", "none", "2000 edition, p. 75, note 22"),  # noqa: E501
    RuledCase(2000, "Minnesota", "cell", "Reform", "state_total", "none", "2000 edition, p. 75, note 21"),  # noqa: E501
    RuledCase(2000, "Mississippi", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 23"),  # noqa: E501
    RuledCase(2000, "Nebraska", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 24"),  # noqa: E501
    RuledCase(2000, "Nevada", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 75, note 26"),  # noqa: E501
    RuledCase(2000, "Nevada", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 27"),  # noqa: E501
    RuledCase(2000, "Nevada", "cell", "Reform", "state_total", "none", "2000 edition, p. 75, note 25"),  # noqa: E501
    RuledCase(2000, "New Hampshire", "cell", "Reform", "state_total", "none", "2000 edition, p. 75, note 28"),  # noqa: E501
    RuledCase(2000, "New Jersey", "cell", "Independent", "state_total", "none", "2000 edition, p. 75, note 29"),  # noqa: E501
    RuledCase(2000, "New York", "cell", "Democratic", "candidate", "figure_note", "2000 edition, p. 75, note 30", "Albert Gore Jr."),  # noqa: E501
    RuledCase(2000, "New York", "cell", "Natural Law", "state_total", "none", "2000 edition, p. 75, note 33"),  # noqa: E501
    RuledCase(2000, "New York", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 34"),  # noqa: E501
    RuledCase(2000, "New York", "cell", "Reform", "state_total", "none", "2000 edition, p. 75, note 32"),  # noqa: E501
    RuledCase(2000, "New York", "cell", "Republican", "candidate", "figure_note", "2000 edition, p. 75, note 31", "George W. Bush"),  # noqa: E501
    RuledCase(2000, "North Carolina", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 75, note 35"),  # noqa: E501
    RuledCase(2000, "North Dakota", "cell", "Democratic", "candidate", "figure_note", "2000 edition, p. 75, note 36", "Albert Gore Jr."),  # noqa: E501
    RuledCase(2000, "North Dakota", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 37"),  # noqa: E501
    RuledCase(2000, "Ohio", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 76, note 38"),  # noqa: E501
    RuledCase(2000, "Oregon", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 39"),  # noqa: E501
    RuledCase(2000, "Oregon", "cell", "Natural Law", "state_total", "none", "2000 edition, p. 76, note 40"),  # noqa: E501
    RuledCase(2000, "South Carolina", "cell", "Green", "state_total", "none", "2000 edition, p. 76, note 41"),  # noqa: E501
    RuledCase(2000, "South Dakota", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 42"),  # noqa: E501
    RuledCase(2000, "Tennessee", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 43"),  # noqa: E501
    RuledCase(2000, "Texas", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 44"),  # noqa: E501
    RuledCase(2000, "Texas", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 76, note 45"),  # noqa: E501
    RuledCase(2000, "Utah", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 76, note 46"),  # noqa: E501
    RuledCase(2000, "Vermont", "cell", "Green", "state_total", "none", "2000 edition, p. 76, note 47"),  # noqa: E501
    RuledCase(2000, "Vermont", "cell", "Other Parties", "state_total", "none", "2000 edition, p. 76, note 49"),  # noqa: E501
    RuledCase(2000, "Vermont", "cell", "Socialist", "state_total", "none", "2000 edition, p. 76, note 48"),  # noqa: E501
    RuledCase(2000, "Virginia", "cell", "Constitution/al", "state_total", "none", "2000 edition, p. 76, note 50"),  # noqa: E501
    RuledCase(2000, "Washington", "cell", "Reform", "state_total", "none", "2000 edition, p. 76, note 51"),  # noqa: E501
    RuledCase(2000, "West Virginia", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2000 edition, p. 76, note 52"),  # noqa: E501
    RuledCase(2000, "Wisconsin", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 53"),  # noqa: E501
    RuledCase(2000, "Wyoming", "cell", "Independent", "state_total", "none", "2000 edition, p. 76, note 54"),  # noqa: E501
    RuledCase(2004, "Alabama", "cell", "Independent", "state_total", "none", "2004 edition, p. 64, note 1"),  # noqa: E501
    RuledCase(2004, "Arizona", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 2"),  # noqa: E501
    RuledCase(2004, "Arkansas", "cell", "Democratic", "candidate", "figure_note", "2004 edition, p. 64, note 3", "John F. Kerry"),  # noqa: E501
    RuledCase(2004, "California", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 5"),  # noqa: E501
    RuledCase(2004, "California", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 4"),  # noqa: E501
    RuledCase(2004, "Colorado", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 6"),  # noqa: E501
    RuledCase(2004, "Connecticut", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 7"),  # noqa: E501
    RuledCase(2004, "Delaware", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 8"),  # noqa: E501
    RuledCase(2004, "Georgia", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 9"),  # noqa: E501
    RuledCase(2004, "Illinois", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 10"),  # noqa: E501
    RuledCase(2004, "Indiana", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 11"),  # noqa: E501
    RuledCase(2004, "Iowa", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 12"),  # noqa: E501
    RuledCase(2004, "Kentucky", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 13"),  # noqa: E501
    RuledCase(2004, "Louisiana", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 14"),  # noqa: E501
    RuledCase(2004, "Maryland", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 15"),  # noqa: E501
    RuledCase(2004, "Michigan", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 16"),  # noqa: E501
    RuledCase(2004, "Minnesota", "cell", "Democratic", "candidate", "figure_note", "2004 edition, p. 64, note 17", "John F. Kerry"),  # noqa: E501
    RuledCase(2004, "Minnesota", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 19"),  # noqa: E501
    RuledCase(2004, "Minnesota", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 18"),  # noqa: E501
    RuledCase(2004, "Minnesota", "no_figure_candidate", "John Edwards", "no_figure", "none", "2004 edition, p. 64, note 17"),  # noqa: E501
    RuledCase(2004, "Nebraska", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 21"),  # noqa: E501
    RuledCase(2004, "Nebraska", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 20"),  # noqa: E501
    RuledCase(2004, "Nevada", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 22"),  # noqa: E501
    RuledCase(2004, "New Jersey", "cell", "Independent", "state_total", "none", "2004 edition, p. 64, note 23"),  # noqa: E501
    RuledCase(2004, "New York", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 25"),  # noqa: E501
    RuledCase(2004, "New York", "cell", "Democratic", "candidate", "figure_note", "2004 edition, p. 64, note 24; candidate list p. 38; credited lines (D149)", "John F. Kerry"),  # noqa: E501
    RuledCase(2004, "New York", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 24; candidate list p. 38; its nominees' lines credited (D149)"),  # noqa: E501
    RuledCase(2004, "New York", "cell", "Republican", "candidate", "figure_note", "2004 edition, p. 64, note 24; candidate list p. 38; credited lines (D149)", "George W. Bush"),  # noqa: E501
    RuledCase(2004, "North Carolina", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 26"),  # noqa: E501
    RuledCase(2004, "Ohio", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 27"),  # noqa: E501
    RuledCase(2004, "Pennsylvania", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 28"),  # noqa: E501
    RuledCase(2004, "Rhode Island", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 29"),  # noqa: E501
    RuledCase(2004, "South Carolina", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 30"),  # noqa: E501
    RuledCase(2004, "Tennessee", "cell", "Independent", "state_total", "none", "2004 edition, p. 64, note 31"),  # noqa: E501
    RuledCase(2004, "Tennessee", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 32"),  # noqa: E501
    RuledCase(2004, "Texas", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 33"),  # noqa: E501
    RuledCase(2004, "Utah", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 35"),  # noqa: E501
    RuledCase(2004, "Utah", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 34"),  # noqa: E501
    RuledCase(2004, "Vermont", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 36"),  # noqa: E501
    RuledCase(2004, "Virginia", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2004 edition, p. 64, note 37"),  # noqa: E501
    RuledCase(2004, "West Virginia", "cell", "Other Parties", "state_total", "none", "2004 edition, p. 64, note 38"),  # noqa: E501
    RuledCase(2004, "Wisconsin", "cell", "Independent", "state_total", "none", "2004 edition, p. 64, note 39"),  # noqa: E501
    RuledCase(2004, "Wyoming", "cell", "Independent", "state_total", "none", "2004 edition, p. 64, note 40"),  # noqa: E501
    RuledCase(2008, "Arizona", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 1"),  # noqa: E501
    RuledCase(2008, "California", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 2"),  # noqa: E501
    RuledCase(2008, "California", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2008 edition, p. 73, note 3"),  # noqa: E501
    RuledCase(2008, "Colorado", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 4"),  # noqa: E501
    RuledCase(2008, "Colorado", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2008 edition, p. 73, note 6"),  # noqa: E501
    RuledCase(2008, "Colorado", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 5"),  # noqa: E501
    RuledCase(2008, "Florida", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 7"),  # noqa: E501
    RuledCase(2008, "Florida", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2008 edition, p. 73, note 9"),  # noqa: E501
    RuledCase(2008, "Florida", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 8"),  # noqa: E501
    RuledCase(2008, "Georgia", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 10"),  # noqa: E501
    RuledCase(2008, "Illinois", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 11"),  # noqa: E501
    RuledCase(2008, "Indiana", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 12"),  # noqa: E501
    RuledCase(2008, "Indiana", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2008 edition, p. 73, note 13"),  # noqa: E501
    RuledCase(2008, "Iowa", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 14"),  # noqa: E501
    RuledCase(2008, "Louisiana", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 15"),  # noqa: E501
    RuledCase(2008, "Michigan", "cell", "Constitution", "state_total", "none", "2008 edition, p. 73, note 17"),  # noqa: E501
    RuledCase(2008, "Michigan", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 16"),  # noqa: E501
    RuledCase(2008, "Nebraska", "cell", "Constitution", "state_total", "none", "2008 edition, p. 73, note 20"),  # noqa: E501
    RuledCase(2008, "Nebraska", "cell", "Democratic", "candidate", "none", "2008 edition, p. 72; district allocation (D148)", "Barack Obama"),  # noqa: E501
    RuledCase(2008, "Nebraska", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 19"),  # noqa: E501
    RuledCase(2008, "Nebraska", "cell", "Republican", "candidate", "none", "2008 edition, p. 72; district allocation (D148)", "John McCain"),  # noqa: E501
    RuledCase(2008, "Nebraska", "state_name", "", "state_total", "none", "2008 edition, p. 73, note 18"),  # noqa: E501
    RuledCase(2008, "Nevada", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 21"),  # noqa: E501
    RuledCase(2008, "New York", "cell", "Democratic", "candidate", "figure_note", "2008 edition, p. 73, note 22", "Barack Obama"),  # noqa: E501
    RuledCase(2008, "New York", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 24"),  # noqa: E501
    RuledCase(2008, "New York", "cell", "Republican", "candidate", "figure_note", "2008 edition, p. 73, note 23", "John McCain"),  # noqa: E501
    RuledCase(2008, "North Carolina", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 25"),  # noqa: E501
    RuledCase(2008, "Ohio", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 26"),  # noqa: E501
    RuledCase(2008, "Oklahoma", "state_name", "", "state_total", "none", "2008 edition, p. 73, note 27"),  # noqa: E501
    RuledCase(2008, "Oregon", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 28"),  # noqa: E501
    RuledCase(2008, "South Carolina", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 29"),  # noqa: E501
    RuledCase(2008, "South Dakota", "cell", "Libertarian", "state_total", "none", "2008 edition, p. 73, note 30"),  # noqa: E501
    RuledCase(2008, "Tennessee", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 31"),  # noqa: E501
    RuledCase(2008, "Texas", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 32"),  # noqa: E501
    RuledCase(2008, "Utah", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 33"),  # noqa: E501
    RuledCase(2008, "Vermont", "cell", "Other Parties", "state_total", "none", "2008 edition, p. 73, note 34"),  # noqa: E501
    RuledCase(2008, "Virginia", "cell", "Constitution", "state_total", "none", "2008 edition, p. 73, note 35"),  # noqa: E501
    RuledCase(2008, "West Virginia", "cell", "Independent", "state_total", "none", "2008 edition, p. 73, note 36"),  # noqa: E501
    RuledCase(2008, "Wyoming", "cell", "Constitution", "state_total", "none", "2008 edition, p. 73, note 37"),  # noqa: E501
    RuledCase(2012, "Alabama", "cell", "Independent", "state_total", "none", "2012 edition, p. 72, note 1"),  # noqa: E501
    RuledCase(2012, "Arizona", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 2"),  # noqa: E501
    RuledCase(2012, "California", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 4"),  # noqa: E501
    RuledCase(2012, "California", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 3"),  # noqa: E501
    RuledCase(2012, "Colorado", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 5"),  # noqa: E501
    RuledCase(2012, "Connecticut", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 6"),  # noqa: E501
    RuledCase(2012, "Florida", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 7"),  # noqa: E501
    RuledCase(2012, "Idaho", "cell", "Independent", "state_total", "none", "2012 edition, p. 72, note 8"),  # noqa: E501
    RuledCase(2012, "Illinois", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 9"),  # noqa: E501
    RuledCase(2012, "Indiana", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 10"),  # noqa: E501
    RuledCase(2012, "Iowa", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 11"),  # noqa: E501
    RuledCase(2012, "Kansas", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 12"),  # noqa: E501
    RuledCase(2012, "Kentucky", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 13"),  # noqa: E501
    RuledCase(2012, "Louisiana", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 14"),  # noqa: E501
    RuledCase(2012, "Maine", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 16"),  # noqa: E501
    RuledCase(2012, "Maine", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 15"),  # noqa: E501
    RuledCase(2012, "Maryland", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 17"),  # noqa: E501
    RuledCase(2012, "Massachusetts", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 18"),  # noqa: E501
    RuledCase(2012, "Michigan", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 20"),  # noqa: E501
    RuledCase(2012, "Michigan", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 19"),  # noqa: E501
    RuledCase(2012, "Minnesota", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 21"),  # noqa: E501
    RuledCase(2012, "Montana", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 22"),  # noqa: E501
    RuledCase(2012, "Nebraska", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 23"),  # noqa: E501
    RuledCase(2012, "Nevada", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 24"),  # noqa: E501
    RuledCase(2012, "New Hampshire", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 25"),  # noqa: E501
    RuledCase(2012, "New Jersey", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 26"),  # noqa: E501
    RuledCase(2012, "New Mexico", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 27"),  # noqa: E501
    RuledCase(2012, "New York", "cell", "Democratic", "candidate", "figure_note", "2012 edition, p. 72, note 28; candidate list p. 43; credited lines (D149)", "Barack Obama"),  # noqa: E501
    RuledCase(2012, "New York", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 28; candidate list p. 43; its nominees' lines credited (D149)"),  # noqa: E501
    RuledCase(2012, "New York", "cell", "Republican", "candidate", "figure_note", "2012 edition, p. 72, note 28; candidate list p. 43; credited lines (D149)", "Mitt Romney"),  # noqa: E501
    RuledCase(2012, "North Carolina", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 29"),  # noqa: E501
    RuledCase(2012, "Oregon", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 30"),  # noqa: E501
    RuledCase(2012, "Rhode Island", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 31"),  # noqa: E501
    RuledCase(2012, "Tennessee", "cell", "Independent", "state_total", "none", "2012 edition, p. 72, note 32"),  # noqa: E501
    RuledCase(2012, "Texas", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 33"),  # noqa: E501
    RuledCase(2012, "Utah", "cell", "Other (Scattering, Write-ins, etc.)", "state_total", "none", "2012 edition, p. 72, note 35"),  # noqa: E501
    RuledCase(2012, "Utah", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 34"),  # noqa: E501
    RuledCase(2012, "Vermont", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 36"),  # noqa: E501
    RuledCase(2012, "Washington", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 37"),  # noqa: E501
    RuledCase(2012, "West Virginia", "cell", "Other Parties", "state_total", "none", "2012 edition, p. 72, note 38"),  # noqa: E501
    RuledCase(2012, "Wisconsin", "cell", "Independent", "state_total", "none", "2012 edition, p. 72, note 39"),  # noqa: E501
    RuledCase(2016, "Hawaii", "cell", "Democratic", "candidate", "figure_note", "2016 edition, p. 84, note 2", "Hillary Clinton"),  # noqa: E501
    RuledCase(2016, "Hawaii", "no_figure_candidate", "Bernie Sanders", "no_figure", "none", "2016 edition, p. 84, note 2"),  # noqa: E501
    RuledCase(2016, "Maine", "cell", "Democratic", "candidate", "none", "2016 edition, p. 83; district allocation (D148)", "Hillary Clinton"),  # noqa: E501
    RuledCase(2016, "Maine", "cell", "Republican", "candidate", "none", "2016 edition, p. 83; district allocation (D148)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2016, "Maryland", "cell", "Write-in", "state_total", "state_total_note", "2016 edition, p. 83; a line printed apart (D148)"),  # noqa: E501
    RuledCase(2016, "New York", "cell", "Democratic", "candidate", "figure_note", "2016 edition, p. 83; candidate list p. 52; credited lines (D149)", "Hillary Clinton"),  # noqa: E501
    RuledCase(2016, "New York", "cell", "Republican", "candidate", "figure_note", "2016 edition, p. 83; candidate list p. 52; credited lines (D149)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2016, "Texas", "cell", "Republican", "candidate", "figure_note", "2016 edition, p. 84, note 3", "Donald J. Trump"),  # noqa: E501
    RuledCase(2016, "Texas", "no_figure_candidate", "John Kasich", "no_figure", "none", "2016 edition, p. 84, note 3"),  # noqa: E501
    RuledCase(2016, "Texas", "no_figure_candidate", "Ron Paul", "no_figure", "none", "2016 edition, p. 84, note 3"),  # noqa: E501
    RuledCase(2016, "Washington", "cell", "Democratic", "candidate", "figure_note", "2016 edition, p. 84, note 4", "Hillary Clinton"),  # noqa: E501
    RuledCase(2016, "Washington", "no_figure_candidate", "Colin Powell", "no_figure", "none", "2016 edition, p. 84, note 4"),  # noqa: E501
    RuledCase(2016, "Washington", "no_figure_candidate", "Faith Spotted Eagle", "no_figure", "none", "2016 edition, p. 84, note 4"),  # noqa: E501
    RuledCase(2020, "Maine", "cell", "Democratic", "candidate", "none", "2020 edition, p. 77; district allocation (D148)", "Joseph R. Biden Jr."),  # noqa: E501
    RuledCase(2020, "Maine", "cell", "Republican", "candidate", "none", "2020 edition, p. 77; district allocation (D148)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2020, "Nebraska", "cell", "Democratic", "candidate", "none", "2020 edition, p. 77; district allocation (D148)", "Joseph R. Biden Jr."),  # noqa: E501
    RuledCase(2020, "Nebraska", "cell", "Republican", "candidate", "none", "2020 edition, p. 77; district allocation (D148)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2020, "New York", "cell", "Democratic", "candidate", "figure_note", "2020 edition, p. 77; candidate list p. 49; credited lines (D149)", "Joseph R. Biden Jr."),  # noqa: E501
    RuledCase(2020, "New York", "cell", "Republican", "candidate", "figure_note", "2020 edition, p. 77; candidate list p. 49; credited lines (D149)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2024, "Maine", "cell", "Democratic", "candidate", "none", "2024 edition, p. 83; district allocation (D148)", "Kamala D. Harris"),  # noqa: E501
    RuledCase(2024, "Maine", "cell", "Republican", "candidate", "none", "2024 edition, p. 83; district allocation (D148)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2024, "Nebraska", "cell", "Democratic", "candidate", "none", "2024 edition, p. 83; district allocation (D148)", "Kamala D. Harris"),  # noqa: E501
    RuledCase(2024, "Nebraska", "cell", "Republican", "candidate", "none", "2024 edition, p. 83; district allocation (D148)", "Donald J. Trump"),  # noqa: E501
    RuledCase(2024, "New York", "cell", "Democratic", "candidate", "figure_note", "2024 edition, p. 83; candidate list p. 48; credited lines (D149)", "Kamala D. Harris"),  # noqa: E501
    RuledCase(2024, "New York", "cell", "Republican", "candidate", "figure_note", "2024 edition, p. 83; candidate list p. 48; credited lines (D149)", "Donald J. Trump"),  # noqa: E501
)
# fmt: on


Tie = Literal["candidate_list", "cited"]

#: How a credited line is tied to its candidate (D149 (1), (2)): ``candidate_list``,
#: the edition's own candidate list labels the line as the nominee's party candidate;
#: ``cited``, an owner exception under D141 (5) / D143 (5), its official record cited.
TIES: tuple[str, ...] = get_args(Tie)

_PARTY_CANDIDATE = re.compile(r"\((\w+) Party Candidate\)$")


@dataclass(frozen=True)
class CreditedLine:
    """One line printed inside another popular-vote cell and credited to a candidate
    (D149 (2)). ``heading`` names the cell that holds it; ``line`` is the line's label
    as the cell's reading lists it, and ``figure`` the figure printed for it. The cell
    stays as printed: the line is not a part of it (D145 (3)), and the state's total is
    unchanged. The cell's printed figure still includes its credited lines, so a sum
    that counts the cell never also counts its credited lines (D149 (2))."""

    year: int
    state: str
    heading: str
    line: str
    figure: int
    candidate: str
    tie: str
    citation: str

    @property
    def key(self) -> tuple[int, str, str, str]:
        return (self.year, self.state, self.heading, self.line)


#: Every credited line (D149). Each New York 2004–2024 line the edition's candidate
#: list labels as a nominee's party candidate, credited whole to that nominee with
#: the figure the edition prints for it, as an owner exception approved line by line
#: (D141 (5), D143 (5)). 1984 and 1988 New York's lines (#807) and 1992's (#808) are
#: owner exceptions tied by citation to FEC's *Federal Elections* (D149 (4), D152,
#: D153).
# fmt: off
CLERK_CREDITED_LINES: tuple[CreditedLine, ...] = (
    CreditedLine(1984, "New York", "Other Parties", "Conservative", 288244, "Ronald Reagan", "cited", "1984 edition, p. 69, note 4 (p. 70); candidate list p. 38; FEC, Federal Elections 84, p. 15 (D149 (4))"),  # noqa: E501
    CreditedLine(1984, "New York", "Other Parties", "Liberal", 118324, "Walter F. Mondale", "cited", "1984 edition, p. 69, note 4 (p. 70); candidate list p. 38; FEC, Federal Elections 84, p. 15 (D149 (4))"),  # noqa: E501
    CreditedLine(1988, "New York", "Other Parties", "Conservative", 243457, "George Bush", "cited", "1988 edition, p. 57, note 10 (p. 58); candidate list p. 34; FEC, Federal Elections 88, p. 17 (D149 (4))"),  # noqa: E501
    CreditedLine(1988, "New York", "Other Parties", "Liberal", 92395, "Michael S. Dukakis", "cited", "1988 edition, p. 57, note 10 (p. 58); candidate list p. 34; FEC, Federal Elections 88, p. 17 (D149 (4))"),  # noqa: E501
    CreditedLine(1992, "New York", "Other Parties", "Conservative", 177000, "George Bush", "cited", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; FEC, Federal Elections 92, p. 29 (D149 (4))"),  # noqa: E501
    CreditedLine(1992, "New York", "Other Parties", "Right-To-Life", 127959, "George Bush", "cited", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; FEC, Federal Elections 92, p. 29 (D149 (4))"),  # noqa: E501
    CreditedLine(1992, "New York", "Other Parties", "Liberal", 97556, "William J. Clinton", "cited", "1992 edition, p. 83, note 11 (p. 84); candidate list p. 52; FEC, Federal Elections 92, p. 29 (D149 (4))"),  # noqa: E501
    CreditedLine(2004, "New York", "Other Parties", "Conservative (Republican Party Candidate)", 155574, "George W. Bush", "candidate_list", "2004 edition, p. 64, note 24; candidate list p. 38 (D149)"),  # noqa: E501
    CreditedLine(2004, "New York", "Other Parties", "Working Families (Democratic Party Candidate)", 133525, "John F. Kerry", "candidate_list", "2004 edition, p. 64, note 24; candidate list p. 38 (D149)"),  # noqa: E501
    CreditedLine(2012, "New York", "Other Parties", "Conservative (Republican Party Candidate)", 262035, "Mitt Romney", "candidate_list", "2012 edition, p. 72, note 28; candidate list p. 43 (D149)"),  # noqa: E501
    CreditedLine(2012, "New York", "Other Parties", "Working Families (Democratic Party Candidate)", 147643, "Barack Obama", "candidate_list", "2012 edition, p. 72, note 28; candidate list p. 43 (D149)"),  # noqa: E501
    CreditedLine(2016, "New York", "Other Parties", "Conservative (Republican Party Candidate)", 292392, "Donald J. Trump", "candidate_list", "2016 edition, candidate list p. 52 (D149)"),  # noqa: E501
    CreditedLine(2016, "New York", "Other Parties", "Working Families (Democratic Party Candidate)", 140041, "Hillary Clinton", "candidate_list", "2016 edition, candidate list p. 52 (D149)"),  # noqa: E501
    CreditedLine(2016, "New York", "Other Parties", "Women’s Equality (Democratic Party Candidate)", 36294, "Hillary Clinton", "candidate_list", "2016 edition, candidate list p. 52 (D149)"),  # noqa: E501
    CreditedLine(2020, "New York", "Other Parties", "Conservative (Republican Party Candidate)", 295657, "Donald J. Trump", "candidate_list", "2020 edition, candidate list p. 49 (D149)"),  # noqa: E501
    CreditedLine(2020, "New York", "Other Parties", "Working Families (Democratic Party Candidate)", 386010, "Joseph R. Biden Jr.", "candidate_list", "2020 edition, candidate list p. 49 (D149)"),  # noqa: E501
    CreditedLine(2024, "New York", "Other Parties", "Conservative (Republican Party Candidate)", 321733, "Donald J. Trump", "candidate_list", "2024 edition, candidate list p. 48 (D149)"),  # noqa: E501
    CreditedLine(2024, "New York", "Other Parties", "Working Families (Democratic Party Candidate)", 277820, "Kamala D. Harris", "candidate_list", "2024 edition, candidate list p. 48 (D149)"),  # noqa: E501
)
# fmt: on


@dataclass(frozen=True)
class DecidedDrop:
    """One line MIT credits to a candidate that the Clerk's figures do not, with the
    decision that leaves it out (D149 (4), (5), (8)). ``line`` is the line's label and
    ``figure`` its figure as a second reading in the state's row lists them
    (:func:`decided_drop_problems` checks both); a key's drops add up to the amount by
    which MIT's figure for the candidate exceeds the Clerk's. E17-S14 (#770) will check
    that difference against this literal (D149 (8))."""

    year: int
    state: str
    candidate: str
    line: str
    figure: int
    decision: str

    @property
    def key(self) -> tuple[int, str, str, str]:
        return (self.year, self.state, self.candidate, self.line)


#: Every decided drop (D149 (4), (5), (8)).
# fmt: off
CLERK_MIT_DECIDED_DROPS: tuple[DecidedDrop, ...] = (
    DecidedDrop(1980, "New York", "Ronald Reagan", "Conservative", 256131, "D149 (4): no official record found names a candidate on the line"),  # noqa: E501
    DecidedDrop(2016, "Maryland", "Donald J. Trump", "Write-in (Republican)", 259, "D149 (5): the Maryland State Board of Elections names other filed write-in candidates"),  # noqa: E501
    DecidedDrop(2016, "Maryland", "Hillary Clinton", "Write-in (Democratic)", 78, "D149 (5): the Maryland State Board of Elections names other filed write-in candidates"),  # noqa: E501
)
# fmt: on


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


def _line_label(c: CreditedLine) -> str:
    return f"credited line ({c.year}, {c.state!r}, {c.heading!r}, {c.line!r})"


def credited_line_shape_problems(lines: Iterable[CreditedLine]) -> list[str]:
    """Every credited line that breaks the literal's shape rules, whatever its year."""
    problems: list[str] = []
    seen: set[tuple[int, str, str, str]] = set()
    for c in lines:
        label = _line_label(c)
        if c.key in seen:
            problems.append(f"{label} appears twice")
        seen.add(c.key)
        if c.tie not in TIES:
            problems.append(f"{label}: tie {c.tie!r} not in {TIES}")
        for name, value in (
            ("state", c.state),
            ("heading", c.heading),
            ("line", c.line),
            ("candidate", c.candidate),
            ("citation", c.citation),
        ):
            if not value.strip():
                problems.append(f"{label}: no {name}")
        if c.heading == TOTAL_COLUMN:
            problems.append(f"{label}: a line is credited out of a popular-vote cell")
        if c.figure <= 0:
            problems.append(f"{label}: the figure must be positive")
        if c.tie == "candidate_list" and not _PARTY_CANDIDATE.search(c.line):
            problems.append(
                f"{label}: a candidate-list tie needs a label naming the party's "
                "candidate, '(<Party> Party Candidate)'"
            )
    return problems


def decided_drop_shape_problems(drops: Iterable[DecidedDrop]) -> list[str]:
    """Every decided drop that breaks the literal's shape rules, whatever its year."""
    problems: list[str] = []
    seen: set[tuple[int, str, str, str]] = set()
    for d in drops:
        label = f"decided drop ({d.year}, {d.state!r}, {d.candidate!r}, {d.line!r})"
        if d.key in seen:
            problems.append(f"{label} appears twice")
        seen.add(d.key)
        for name, value in (
            ("state", d.state),
            ("candidate", d.candidate),
            ("line", d.line),
            ("decision", d.decision),
        ):
            if not value.strip():
                problems.append(f"{label}: no {name}")
        if d.figure <= 0:
            problems.append(f"{label}: the figure must be positive")
    return problems


def credited_line_problems(
    t: Transcription,
    *,
    cases: Iterable[RuledCase],
    credited: Iterable[CreditedLine],
) -> list[str]:
    """Every credited line of ``t``'s year that ``t`` does not bear out (D149 (2)):

    - the cell is a transcribed one-figure popular-vote cell that maps to no candidate
      (:func:`mapped_cells`), so its figure is never counted twice;
    - the cell's reading is a second reading whose ``lines`` hold the term
      ``<line> <figure>`` exactly, and, where every term ends in a figure, the terms add
      up to the cell's figure;
    - every note on the cell prints the figure as a whole number (separators stripped)
      and the line's party name, its label before `` (``;
    - the credited figures add up to no more than the cell's figure;
    - the candidate heads a popular-vote column of the edition, and for a
      ``candidate_list`` tie the party whose candidate the label names,
      ``(<Party> Party Candidate)``, is one that the candidate's columns print;
    - each (state, candidate) credited a line has a ``figure_note`` entry on a cell of
      that candidate's, and each ``figure_note`` entry on a cell with no note of its own
      is backed by a credited line, unless it is one of D141 (7)'s pair (the state has a
      no-figure entry, or a cell ruled to another candidate, D147 (5)).
    """
    cases = tuple(cases)
    year = t.edition.year
    mine = [c for c in credited if c.year == year]
    mine_cases = _mine(t, cases)
    mapped = mapped_cells(t, mine_cases)
    popular = {c.heading: c for c in t.columns if c.vote_kind == "popular"}
    rows = {r.state: r for r in t.rows}
    problems: list[str] = []
    totals: dict[tuple[str, str], int] = {}
    for c in mine:
        label = _line_label(c)
        row = rows.get(c.state)
        column = popular.get(c.heading)
        if row is None or column is None or not row.cells[column.column_id]:
            problems.append(
                f"{label}: the {year} edition has no such cell, or it is empty"
            )
            continue
        figures = row.cells[column.column_id]
        if len(figures) != 1:
            problems.append(
                f"{label}: a line is credited out of a one-figure cell only"
            )
            continue
        cell = figures[0]
        totals[(c.state, c.heading)] = totals.get((c.state, c.heading), 0) + c.figure
        goes_to = mapped.get(c.state, {}).get(column.column_id, "")
        if goes_to:
            problems.append(
                f"{label}: the cell goes to {goes_to!r}, so the line would count twice"
            )
        reading = next(
            (
                r
                for r in t.readings
                if r.state == c.state and r.column_id == column.column_id
            ),
            None,
        )
        if reading is None or reading.status != "second_reading":
            problems.append(f"{label}: the cell's reading is not a second reading")
        else:
            terms, total = reading_lines(reading.lines)
            if f"{c.line} {c.figure}" not in terms:
                problems.append(
                    f"{label}: the cell's reading lists no line {c.line!r} of "
                    f"{c.figure}"
                )
            if total is not None and total != cell:
                problems.append(
                    f"{label}: the cell's reading adds up to {total}, not {cell}"
                )
        party = c.line.split(" (", 1)[0]
        for n in t.notes:
            if n.state != c.state or n.locus != "cell":
                continue
            if n.column_id != column.column_id:
                continue
            printed = re.search(
                rf"(?<![0-9]){c.figure}(?![0-9])", n.text.replace(",", "")
            )
            if not printed or party not in n.text:
                problems.append(
                    f"{label}: note {n.marker} on the cell does not print "
                    f"{c.figure} for {party!r}"
                )
        heads = [x for x in popular.values() if x.candidate == c.candidate]
        if not heads:
            problems.append(
                f"{label}: {c.candidate!r} heads no popular-vote column of the "
                f"{year} edition"
            )
        elif c.tie == "candidate_list":
            match = _PARTY_CANDIDATE.search(c.line)
            if match and match.group(1) not in {x.party_printed for x in heads}:
                problems.append(
                    f"{label}: the label names the {match.group(1)} party's candidate, "
                    f"and {c.candidate!r} heads no column printing that party"
                )
    for (state, heading), credited_total in sorted(totals.items()):
        column = popular[heading]
        cell = rows[state].cells[column.column_id][0]
        if credited_total > cell:
            problems.append(
                f"{year} {state!r}: the lines credited out of the {heading!r} cell add "
                f"up to {credited_total}, more than its {cell}"
            )
    noted = {
        (n.state, n.column_id) for n in t.notes if n.locus == "cell" and n.state in rows
    }

    def _bare_figure_note(c: RuledCase) -> bool:
        column = popular.get(c.locus)
        return (
            c.note_grain == "figure_note"
            and column is not None
            and (c.state, column.column_id) not in noted
        )

    # D141 (7)'s pair: the other recipient has no figure (a no-figure entry) or a cell
    # ruled to that recipient (D147 (5)), other than a figure note on a cell with no
    # note of its own.
    others = {
        (c.state, c.candidate or c.locus)
        for c in mine_cases
        if c.outcome == "no_figure"
        or (c.outcome == "candidate" and not _bare_figure_note(c))
    }
    figure_noted = {
        (c.state, c.candidate) for c in mine_cases if c.note_grain == "figure_note"
    }
    backed = {(c.state, c.candidate) for c in mine}
    problems += [
        f"{year} {state!r}: {candidate!r} is credited a line and has no figure_note "
        "entry on a cell of that candidate's (D149)"
        for state, candidate in sorted(backed - figure_noted)
    ]
    for case in mine_cases:
        if not _bare_figure_note(case) or (case.state, case.candidate) in backed:
            continue
        if not any(s == case.state and name != case.candidate for s, name in others):
            problems.append(
                f"{_label(case)}: a figure note on a cell with no note of its own "
                "needs a credited line, or D141 (7)'s pair in the state"
            )
    return problems


def decided_drop_problems(
    t: Transcription, *, drops: Iterable[DecidedDrop]
) -> list[str]:
    """Every decided drop of ``t``'s year that ``t`` does not bear out (D149 (4),
    (8); D150): a second reading in the state's row must list ``<line> <figure>`` as
    one of its `` + ``-separated lines, every one of those lines must carry a figure
    (so :func:`usvote.transcription.reading_lines` sums them against the cell, D150
    (1)), and every note on that cell must print the figure and the line's party, as
    a credited line's must."""
    year = t.edition.year
    problems: list[str] = []
    for d in drops:
        if d.year != year:
            continue
        label = f"decided drop ({d.year}, {d.state!r}, {d.candidate!r}, {d.line!r})"
        term = f"{d.line} {d.figure}"
        listing = [
            r
            for r in t.readings
            if r.state == d.state
            and r.status == "second_reading"
            and term in reading_lines(r.lines)[0]
        ]
        if not listing:
            problems.append(
                f"{label}: no second reading in the {year} edition's {d.state!r} row "
                f"lists the line {term!r}"
            )
            continue
        party = d.line.split(" (", 1)[0]
        for r in listing:
            if reading_lines(r.lines)[1] is None:
                problems.append(
                    f"{label}: the {r.column_id!r} reading's lines do not all carry a "
                    "figure, so they cannot be added up against the cell"
                )
            for n in t.notes:
                if (n.state, n.locus, n.column_id) != (d.state, "cell", r.column_id):
                    continue
                printed = re.search(
                    rf"(?<![0-9]){d.figure}(?![0-9])", n.text.replace(",", "")
                )
                if not printed or party not in n.text:
                    problems.append(
                        f"{label}: note {n.marker} on the cell does not print "
                        f"{d.figure} for {party!r}"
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
    credited: Iterable[CreditedLine],
    drops: Iterable[DecidedDrop],
) -> list[str]:
    """Every ruling problem in ``t`` that needs no electoral vote: the heading map both
    ways, the three literals' shape, every noted cell and state name ruled, every cell
    and state-name entry of ``t``'s year resolving to a transcribed locus, each such
    entry's outcome agreeing with its column (:func:`outcome_problems`, R1–R3), and
    every credited line and decided drop of ``t``'s year borne out
    (:func:`credited_line_problems`, :func:`decided_drop_problems`)."""
    cases = tuple(cases)
    credited = tuple(credited)
    drops = tuple(drops)
    year = t.edition.year
    problems = [
        *heading_map_problems(t, heading_map),
        *ruled_case_shape_problems(cases),
        *credited_line_shape_problems(credited),
        *decided_drop_shape_problems(drops),
        *credited_line_problems(t, cases=cases, credited=credited),
        *decided_drop_problems(t, drops=drops),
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
    problems += outcome_problems(t, mine)
    return problems


def outcome_problems(t: Transcription, cases: Iterable[RuledCase]) -> list[str]:
    """Every cell or state-name entry of ``t``'s year, among those that resolve to a
    transcribed locus, whose outcome disagrees with its column (D155, the module
    docstring's R1–R3). An entry that resolves to nothing has its own problem in
    :func:`offline_ruling_problems`, and a no-figure entry is left to the shape rules
    and the full check (D155 (2))."""
    names = {c.heading: c.candidate for c in t.columns if c.vote_kind == "popular"}
    noted = note_loci(t)
    problems: list[str] = []
    for c in _mine(t, cases):
        if c.locus_kind == "no_figure_candidate" or not _resolves_offline(t, c):
            continue
        label = _label(c)
        named = (
            names.get(c.locus, "")
            if c.locus_kind == "cell" and c.locus != TOTAL_COLUMN
            else ""
        )
        if c.outcome == "candidate":
            if named and c.candidate != named:
                problems.append(
                    f"{label}: the column names {named!r}, so its figure is not "
                    f"{c.candidate!r}'s (R1, D155)"
                )
            elif not named and c.note_grain != "figure_note":
                problems.append(
                    f"{label}: a figure given to a candidate from a column that names "
                    "none carries a figure note (R2, D155)"
                )
        elif c.outcome == "state_total":
            if named and c.note_grain != "state_total_note":
                problems.append(
                    f"{label}: a figure taken out of {named!r}'s column carries a "
                    "state-total note (R3, D155)"
                )
            elif not named and c.note_grain == "none" and c.at not in noted:
                problems.append(
                    f"{label}: an entry with no note of its own stands only on a noted "
                    "locus (R3, D155)"
                )
    return problems


def ruling_problems(
    t: Transcription,
    *,
    heading_map: Mapping[tuple[int, str], HeadingEntry],
    cases: Iterable[RuledCase],
    credited: Iterable[CreditedLine],
    drops: Iterable[DecidedDrop],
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
    problems = offline_ruling_problems(
        t, heading_map=heading_map, cases=cases, credited=credited, drops=drops
    )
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


_IMPORT_PROBLEMS = [
    *ruled_case_shape_problems(CLERK_RULED_CASES),
    *credited_line_shape_problems(CLERK_CREDITED_LINES),
    *decided_drop_shape_problems(CLERK_MIT_DECIDED_DROPS),
]
if _IMPORT_PROBLEMS:
    raise RuledCaseError("\n".join(_IMPORT_PROBLEMS))
