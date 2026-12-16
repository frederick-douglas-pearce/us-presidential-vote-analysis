"""The Clerk heading map: each printed party heading to its party codes (E17-S8c, #787).

D139 (4) and D141 (9) check the ``party`` stored on a Clerk row against its nominating
party through a map from what the national table prints to the closed party
vocabulary (:data:`usvote.party.PARTY_COMPONENTS`). This module holds that map,
:data:`CLERK_HEADING_MAP`, and checks it both ways against each edition (D147).

**The key** is (year, heading as transcribed): in a party-column edition, the heading of
each popular-vote column ("Others" included); in a candidate-column edition, the party
the candidate's heading prints (``Column.party_printed``). A candidate column that
prints no party (1932's Scattering) takes no key: D139 (4) stores a NULL ``party``
there and does not check it. Electoral-vote columns take no key.

**The value** is a frozenset of single codes, never ``no_nomination`` and never a code
that joins two parties; it is empty for a heading that names no party in the vocabulary
(Others, Conservative, Liberal). A set of more than one code carries a cited ``note``.
Every entry cites edition and page.

**Total and exact, checked both ways** for each edition (:func:`heading_map_problems`):
a printed key with no entry fails, and an entry of that year for a key the edition does
not print fails as stale. The map is created **empty**; each transcription story
(E17-S9 to S13) adds its years' entries in the change that commits the edition, and
``tests/unit/test_transcription.py::test_every_ruling_literal_year_is_a_transcribed_year``
pins every entry's year to :data:`usvote.transcription.TRANSCRIBED_YEARS`.

**Top-level and stdlib-only** (D141 (9), D147): E17-S14's party check is top-level and
may not import :mod:`usvote.clerk`. This module imports only :mod:`usvote.party` and
:mod:`usvote.transcription`
(``tests/unit/test_layering.py::test_each_ruling_module_imports_only_its_allowed_modules``),
so it imports no edition reader: callers pass a
:class:`~usvote.transcription.Transcription` returned by
:func:`usvote.transcription_checks.load_checked_edition`, and ``read_transcription`` is
refused outside ``transcription.py`` and ``transcription_checks.py``
(``test_only_the_transcription_modules_read_an_edition_unchecked``).

The map's shape rules run at import and again in every check, on the map passed in;
once a year has entries, ``test_every_committed_edition_is_valid`` runs them in CI.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from usvote.party import NO_NOMINATION, PARTY_COMPONENTS
from usvote.transcription import Transcription

#: The codes a heading-map entry may hold: the vocabulary's single codes, without
#: ``no_nomination`` (D141 (9)).
SINGLE_PARTY_CODES: frozenset[str] = frozenset(
    code
    for code, components in PARTY_COMPONENTS.items()
    if not components and code != NO_NOMINATION
)


class HeadingMapError(ValueError):
    """Raised at import when :data:`CLERK_HEADING_MAP` breaks its own shape rules."""


@dataclass(frozen=True)
class HeadingEntry:
    """One heading-map entry: the heading's party codes, where the edition prints it
    (``citation``: edition and page), and, for more than one code, why (``note``)."""

    codes: frozenset[str]
    citation: str
    note: str = ""


#: (year, printed heading) → its party codes. Empty until E17-S9 (D147).
CLERK_HEADING_MAP: Mapping[tuple[int, str], HeadingEntry] = {}


def heading_entry_problems(
    heading_map: Mapping[tuple[int, str], HeadingEntry],
) -> list[str]:
    """Every entry that breaks the map's shape rules, whatever its year."""
    problems: list[str] = []
    for (year, heading), entry in sorted(heading_map.items()):
        label = f"heading map ({year}, {heading!r})"
        if not heading.strip() or heading != " ".join(heading.split()):
            problems.append(f"{label}: the heading is empty or not on one spaced line")
        if NO_NOMINATION in entry.codes:
            problems.append(f"{label}: {NO_NOMINATION} is not a heading's party")
        joint = sorted(c for c in entry.codes if PARTY_COMPONENTS.get(c))
        if joint:
            problems.append(
                f"{label}: {joint} join two parties; list their single codes instead"
            )
        unknown = sorted(entry.codes - PARTY_COMPONENTS.keys())
        if unknown:
            problems.append(f"{label}: {unknown} are not vocabulary codes")
        if len(entry.codes) > 1 and not entry.note.strip():
            problems.append(f"{label}: more than one code and no cited note")
        if not entry.citation.strip():
            problems.append(f"{label}: no citation")
    return problems


def printed_heading_keys(t: Transcription) -> frozenset[str]:
    """The headings ``t`` prints that the map must cover (see the module docstring)."""
    popular = [c for c in t.columns if c.vote_kind == "popular"]
    if t.edition.column_type == "party":
        return frozenset(c.heading for c in popular)
    return frozenset(c.party_printed for c in popular if c.party_printed)


def heading_map_problems(
    t: Transcription, heading_map: Mapping[tuple[int, str], HeadingEntry]
) -> list[str]:
    """The map's shape problems, then, for ``t``'s year, every printed heading with no
    entry and every entry for a heading ``t`` does not print. Entries for other years
    are checked for shape only."""
    year = t.edition.year
    printed = printed_heading_keys(t)
    mapped = {heading for (y, heading) in heading_map if y == year}
    return [
        *heading_entry_problems(heading_map),
        *(
            f"{year} heading {h!r} is printed and has no heading-map entry"
            for h in sorted(printed - mapped)
        ),
        *(
            f"heading map ({year}, {h!r}): the {year} edition prints no such heading"
            for h in sorted(mapped - printed)
        ),
    ]


_IMPORT_PROBLEMS = heading_entry_problems(CLERK_HEADING_MAP)
if _IMPORT_PROBLEMS:
    raise HeadingMapError("\n".join(_IMPORT_PROBLEMS))
