"""The Clerk's full ruling check, bound to the committed literals (#803, D147 (7)).

:func:`usvote.transcription_rulings.ruling_problems` is the one full check of an
edition's rulings: it needs each state's electoral-vote recipients, which come from the
spine (D006, D024 §5). D147 (7) has each transcription story (E17-S9 to S13) run it
against the local warehouse and record the run in its PR, and E17-S14's load (#770) run
it on every loaded edition. This module is that check with the committed literals bound,
for both callers:

- :func:`clerk_ruling_problems` — the check on a loaded edition, given its recipients.
  The heading map, the ruled cases, the credited lines and the decided drops are this
  module's names, so a test can point them at test-local literals.
- :func:`run_rulings` — ``python -m usvote.clerk rulings``'s per-edition run: load the
  edition, check it on the counted measure's recipients, and compare the cast measure's.
- :func:`load_edition` — the structural, checksum and correction checks, then the load;
  ``clerk check`` uses it too.

**No connection is opened here.** The recipients arrive as mappings (the DI seam); the
command reads them through :func:`usvote.spine.read_ec_state_votes` and
:func:`usvote.spine.ev_recipients`, so this module imports neither the spine nor the
database layer, and its tests run on the synthetic editions with hand-written
recipients. No real per-state recipients are committed (D147 (7)).

**The counted measure.** The recipients are the candidates whose electoral votes
Congress counted (D046, as ``president_electoral_rank`` and ``took_office`` are). A
state whose recipients differ between the cast and the counted measure is a problem:
it needs an owner ruling, documented as the electoral-vote count-status differences are
(D043, D044), before the run can pass (owner ruling on #803). The two measures differ
only where ``usvote.transform.COUNT_STATUS_OVERRIDES`` has an entry, all of them in
1868 and 1872, so no Clerk year differs today.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path

from usvote.transcription import Pin, Transcription
from usvote.transcription_checks import (
    CLERK_CORRECTIONS,
    load_checked_edition,
    validate_edition,
)
from usvote.transcription_headings import CLERK_HEADING_MAP
from usvote.transcription_rulings import (
    CLERK_CREDITED_LINES,
    CLERK_MIT_DECIDED_DROPS,
    CLERK_RULED_CASES,
    ruling_problems,
)

#: The (year, state) pairs an edition prints no figure for, which the full check skips
#: (D140 (4): 1964's District of Columbia). D140 (4) puts that set in a Clerk-scoped
#: constant with its own test and ``docs/corrections.md`` row, which #770 creates; one
#: of #770's acceptance criteria makes that set this constant, filled in place or
#: replaced under one name, never a second set. Until then this is its empty
#: placeholder, correct for every edition committed today (2000–2024).
PRINTS_NO_FIGURE: tuple[tuple[int, str], ...] = ()


@dataclass(frozen=True)
class RulingsRun:
    """One edition's run: what ``python -m usvote.clerk rulings`` prints for it."""

    year: int
    #: States with at least one recipient on the counted measure.
    states: int
    #: Whether the cast measure gives every state the same recipients.
    cast_agrees: bool
    #: States whose electoral votes went to more than one candidate (counted).
    splits: tuple[str, ...]
    problems: tuple[str, ...]


def load_edition(
    path: Path, *, pins: Mapping[int, Pin]
) -> tuple[Transcription | None, list[str]]:
    """The edition at ``path`` with :data:`CLERK_CORRECTIONS` applied, or ``None`` and
    its structural, checksum and correction problems
    (:func:`usvote.transcription_checks.validate_edition`)."""
    problems = validate_edition(path, pins=pins, corrections=CLERK_CORRECTIONS)
    if problems:
        return None, problems
    return load_checked_edition(path, pins=pins, corrections=CLERK_CORRECTIONS), []


def clerk_ruling_problems(
    t: Transcription,
    *,
    ev_recipients: Mapping[str, Collection[str]],
    skip: Collection[tuple[int, str]],
) -> list[str]:
    """:func:`~usvote.transcription_rulings.ruling_problems` with the committed heading
    map, ruled cases, credited lines and decided drops."""
    return ruling_problems(
        t,
        heading_map=CLERK_HEADING_MAP,
        cases=CLERK_RULED_CASES,
        credited=CLERK_CREDITED_LINES,
        drops=CLERK_MIT_DECIDED_DROPS,
        ev_recipients=ev_recipients,
        skip=skip,
    )


def _measure_differences(
    year: int,
    counted: Mapping[str, Collection[str]],
    cast: Mapping[str, Collection[str]],
) -> list[str]:
    return [
        f"{year} {state}: the electoral-vote recipients differ between the counted "
        f"measure {sorted(counted.get(state, ()))} and the cast measure "
        f"{sorted(cast.get(state, ()))}; this needs an owner ruling, documented as the "
        "electoral-vote count-status differences are"
        for state in sorted(set(counted) | set(cast))
        if frozenset(counted.get(state, ())) != frozenset(cast.get(state, ()))
    ]


def run_rulings(
    path: Path,
    *,
    year: int,
    pins: Mapping[int, Pin],
    counted: Mapping[str, Collection[str]],
    cast: Mapping[str, Collection[str]],
    skip: Collection[tuple[int, str]],
) -> RulingsRun:
    """Run the full check on the edition at ``path`` (for ``year``) with the counted
    measure's recipients, and compare the cast measure's.

    An edition with structural, checksum or correction problems reports those and is not
    checked further, as ``clerk check`` does. No recipients at all means the warehouse
    holds no EC state rows for the year, which is said plainly rather than left to show
    up as every state missing.
    """
    differences = _measure_differences(year, counted, cast)
    splits = tuple(sorted(s for s, names in counted.items() if len(names) > 1))

    def run(problems: list[str]) -> RulingsRun:
        return RulingsRun(
            year=year,
            states=len(counted),
            cast_agrees=not differences,
            splits=splits,
            problems=tuple(problems + differences),
        )

    t, problems = load_edition(path, pins=pins)
    if t is None:
        return run(problems)
    if t.edition.year != year:
        return run([f"{path} holds the {t.edition.year} edition, not {year}'s"])
    if not counted:
        return run([f"the warehouse has no EC state rows for {year}"])
    return run(clerk_ruling_problems(t, ev_recipients=counted, skip=skip))
