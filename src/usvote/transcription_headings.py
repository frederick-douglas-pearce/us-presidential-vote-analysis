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
not print fails as stale. The map was created **empty** (#787); each transcription
story (E17-S9 to S13) adds its years' entries in the change that commits the edition,
and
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


#: (year, printed heading) → its party codes (D147). E17-S9 (#765) adds 2000–2024:
#: the Democratic, Republican and Libertarian headings to their codes, and every other
#: heading to the empty set, since no other code in the vocabulary names a party these
#: editions print (D148). E17-S10a (#766) adds 1980, E17-S10b (#807) 1984 and
#: 1988, E17-S10c (#808) 1992 and E17-S10d (#833) 1996 by the same rule; 1976
#: prints candidate columns with no party and takes no key (D150 (4)).
# fmt: off
CLERK_HEADING_MAP: Mapping[tuple[int, str], HeadingEntry] = {
    # 1980 (#766, D150): as 2000–2024; American and American Independent take no code
    # (the vocabulary's are the 1856 and 1968 parties).
    (1980, "Democrat"): HeadingEntry(frozenset({"democratic"}), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Republican"): HeadingEntry(frozenset({"republican"}), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Independent"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Citizens"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Socialist Workers"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Communist"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "American Independent"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "American"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Workers World"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Statesman"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Socialist"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Other"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    (1980, "Write-in"): HeadingEntry(frozenset(), "1980 edition, p. 73"),  # noqa: E501
    # 1984 (#807, D152): as 1980; Populist and American take no code (the vocabulary's
    # are the 1890s and 1856 parties), and the two catch-alls print no party.
    (1984, "Democratic"): HeadingEntry(frozenset({"democratic"}), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Republican"): HeadingEntry(frozenset({"republican"}), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Independent"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Citizens"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Populist"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Alliance"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Communist"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Socialist Workers"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Workers World"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Workers League"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "American"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Prohibition"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Other Parties"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    (1984, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "1984 edition, p. 69"),  # noqa: E501
    # 1988 (#807, D152): as 1984.
    (1988, "Democratic"): HeadingEntry(frozenset({"democratic"}), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Republican"): HeadingEntry(frozenset({"republican"}), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Independent"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "New Alliance"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Populist"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Workers League"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Socialist Workers"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Other Parties"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    (1988, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "1988 edition, p. 57"),  # noqa: E501
    # 1992 (#808, D153): as 1988; "Perot (Independent)" names a person, not a party in
    # the vocabulary, and takes no code, as "Independent" takes none.
    (1992, "Democratic"): HeadingEntry(frozenset({"democratic"}), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Republican"): HeadingEntry(frozenset({"republican"}), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Perot (Independent)"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Independent"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "1992 edition, p. 83"),  # noqa: E501
    (1992, "New Alliance"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Populist"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Natural Law"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Socialist Workers"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "America First"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Taxpayers"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Grass Roots"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "American"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Independents for Economic Recovery"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Workers World"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Other Parties"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    (1992, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "1992 edition, p. 83"),  # noqa: E501
    # 1996 (#833, D154): as 1992; "U.S. Taxpayers/Taxpayers" normalizes the printed
    # "U.S. Tax-payers/ Taxpayers"; Reform, Green and American take no code.
    (1996, "Democratic"): HeadingEntry(frozenset({"democratic"}), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Republican"): HeadingEntry(frozenset({"republican"}), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Independent"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Reform"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Green"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "1996 edition, p. 79"),  # noqa: E501
    (1996, "U.S. Taxpayers/Taxpayers"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Natural Law"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Workers World"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Socialist Workers"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Grass Roots"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Socialist"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Socialist Equality"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "American"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Other Parties"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (1996, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "1996 edition, p. 79"),  # noqa: E501
    (2000, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2000 edition, p. 74"),  # noqa: E501
    (2000, "Republican"): HeadingEntry(frozenset({"republican"}), "2000 edition, p. 74"),  # noqa: E501
    (2000, "Independent"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Green"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Reform"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2000 edition, p. 74"),  # noqa: E501
    (2000, "Constitution/al"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Natural Law"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Socialist"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Socialist Workers"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Workers World"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Other Parties"): HeadingEntry(frozenset(), "2000 edition, p. 74"),
    (2000, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "2000 edition, p. 74"),  # noqa: E501
    (2004, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2004 edition, p. 63"),  # noqa: E501
    (2004, "Republican"): HeadingEntry(frozenset({"republican"}), "2004 edition, p. 63"),  # noqa: E501
    (2004, "Independent"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2004 edition, p. 63"),  # noqa: E501
    (2004, "Constitution"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Green"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Reform"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Populist"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "The Better Life (Independent)"): HeadingEntry(frozenset(), "2004 edition, p. 63"),  # noqa: E501
    (2004, "Independence"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Socialist Workers"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Write-in (Independent)"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Socialist"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Prohibition"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Workers World"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Socialist Equality"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Other Parties"): HeadingEntry(frozenset(), "2004 edition, p. 63"),
    (2004, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "2004 edition, p. 63"),  # noqa: E501
    (2008, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2008 edition, p. 72"),  # noqa: E501
    (2008, "Republican"): HeadingEntry(frozenset({"republican"}), "2008 edition, p. 72"),  # noqa: E501
    (2008, "Independent"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2008 edition, p. 72"),  # noqa: E501
    (2008, "Green"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Constitution"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Write-in (Independent)"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Socialist Workers"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Socialism and Liberation"): HeadingEntry(frozenset(), "2008 edition, p. 72"),  # noqa: E501
    (2008, "Socialist"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Reform"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Prohibition"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Other Parties"): HeadingEntry(frozenset(), "2008 edition, p. 72"),
    (2008, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "2008 edition, p. 72"),  # noqa: E501
    (2012, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2012 edition, p. 71"),  # noqa: E501
    (2012, "Republican"): HeadingEntry(frozenset({"republican"}), "2012 edition, p. 71"),  # noqa: E501
    (2012, "Independent"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2012 edition, p. 71"),  # noqa: E501
    (2012, "Green"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Constitution"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Socialism and Liberation"): HeadingEntry(frozenset(), "2012 edition, p. 71"),  # noqa: E501
    (2012, "Reform"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Socialist"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Socialist Workers"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Other Parties"): HeadingEntry(frozenset(), "2012 edition, p. 71"),
    (2012, "Other (Scattering, Write-ins, etc.)"): HeadingEntry(frozenset(), "2012 edition, p. 71"),  # noqa: E501
    (2016, "Republican"): HeadingEntry(frozenset({"republican"}), "2016 edition, p. 83"),  # noqa: E501
    (2016, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2016 edition, p. 83"),  # noqa: E501
    (2016, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2016 edition, p. 83"),  # noqa: E501
    (2016, "Green"): HeadingEntry(frozenset(), "2016 edition, p. 83"),
    (2016, "Independent"): HeadingEntry(frozenset(), "2016 edition, p. 83"),
    (2016, "Constitution"): HeadingEntry(frozenset(), "2016 edition, p. 83"),
    (2016, "Other Parties"): HeadingEntry(frozenset(), "2016 edition, p. 83"),
    (2016, "Write-in"): HeadingEntry(frozenset(), "2016 edition, p. 83"),
    (2020, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2020 edition, p. 77"),  # noqa: E501
    (2020, "Republican"): HeadingEntry(frozenset({"republican"}), "2020 edition, p. 77"),  # noqa: E501
    (2020, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2020 edition, p. 77"),  # noqa: E501
    (2020, "Green"): HeadingEntry(frozenset(), "2020 edition, p. 77"),
    (2020, "Independent"): HeadingEntry(frozenset(), "2020 edition, p. 77"),
    (2020, "Constitution"): HeadingEntry(frozenset(), "2020 edition, p. 77"),
    (2020, "Other Parties"): HeadingEntry(frozenset(), "2020 edition, p. 77"),
    (2020, "Write-in"): HeadingEntry(frozenset(), "2020 edition, p. 77"),
    (2024, "Republican"): HeadingEntry(frozenset({"republican"}), "2024 edition, p. 83"),  # noqa: E501
    (2024, "Democratic"): HeadingEntry(frozenset({"democratic"}), "2024 edition, p. 83"),  # noqa: E501
    (2024, "Green"): HeadingEntry(frozenset(), "2024 edition, p. 83"),
    (2024, "Libertarian"): HeadingEntry(frozenset({"libertarian"}), "2024 edition, p. 83"),  # noqa: E501
    (2024, "Independent"): HeadingEntry(frozenset(), "2024 edition, p. 83"),
    (2024, "Constitution"): HeadingEntry(frozenset(), "2024 edition, p. 83"),
    (2024, "Other Parties"): HeadingEntry(frozenset(), "2024 edition, p. 83"),
    (2024, "Write-in"): HeadingEntry(frozenset(), "2024 edition, p. 83"),
}
# fmt: on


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
