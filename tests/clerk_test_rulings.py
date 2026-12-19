"""Test-local heading-map and ruled-case literals for editions outside ``data/clerk/``.

**Test input, not rulings.** ``python -m usvote.clerk check`` and the committed-edition
check run the ruling checks that need no electoral vote (#787, D147) with
:data:`usvote.transcription_headings.CLERK_HEADING_MAP` and
:data:`usvote.transcription_rulings.CLERK_RULED_CASES`, which hold no 1932 entry. The
1932 fixture (``tests/fixtures/clerk/editions/1932/``) prints eight party headings and
eight noted cells, so the tests that check it patch these literals in. They follow
D141 (5)'s group D shape (each noted Scattering or minor-party cell in the state's
total, with no served note) and are not the owner's rulings: E17-S13 (#769) writes the
real 1932 entries and deletes the 1932 literals here, so there is never a second record
(D147 (9)). :data:`HEADING_MAP_1980` covers the cross-check tool's synthetic 1980 edition
and stays.
"""

from __future__ import annotations

import pytest

from usvote.transcription_headings import HeadingEntry
from usvote.transcription_rulings import CreditedLine, DecidedDrop, RuledCase

_TEST = "Test input, not a ruling: 1932 fixture, p. 42"

HEADING_MAP_1932: dict[tuple[int, str], HeadingEntry] = {
    (1932, "Democrat"): HeadingEntry(frozenset({"democratic"}), _TEST),
    (1932, "Republican"): HeadingEntry(frozenset({"republican"}), _TEST),
    (1932, "Socialist"): HeadingEntry(frozenset(), _TEST),
    (1932, "Socialist-Labor"): HeadingEntry(frozenset(), _TEST),
    (1932, "Prohibition"): HeadingEntry(frozenset(), _TEST),
    (1932, "Communist"): HeadingEntry(frozenset(), _TEST),
    (1932, "Liberty"): HeadingEntry(frozenset(), _TEST),
    (1932, "Farm-Labor"): HeadingEntry(frozenset(), _TEST),
}

RULED_CASES_1932: tuple[RuledCase, ...] = tuple(
    RuledCase(
        1932,
        state,
        "cell",
        heading,
        "state_total",
        "none",
        f"Test input, not a ruling: 1932 fixture, p. 43, note {marker}",
    )
    for state, heading, marker in (
        ("Indiana", "Scattering", "1"),
        ("Louisiana", "Scattering", "2"),
        ("Minnesota", "Scattering", "3"),
        ("New York", "Scattering", "4"),
        ("Pennsylvania", "Reynolds (Socialist-Labor)", "3"),
        ("Pennsylvania", "Scattering", "5"),
        ("Texas", "Scattering", "6"),
        ("Wisconsin", "Foster (Communist)", "7"),
    )
)

HEADING_MAP_1980: dict[tuple[int, str], HeadingEntry] = {
    (1980, "Democrat"): HeadingEntry(
        frozenset({"democratic"}), "Test input: synthetic 1980"
    ),
    (1980, "Republican"): HeadingEntry(
        frozenset({"republican"}), "Test input: synthetic 1980"
    ),
}

#: Every test-local literal, for the CLI patch.
TEST_HEADING_MAP = {**HEADING_MAP_1932, **HEADING_MAP_1980}
TEST_RULED_CASES = RULED_CASES_1932
#: No test edition credits a line (D149), so the CLI patch runs with none.
TEST_CREDITED_LINES: tuple[CreditedLine, ...] = ()
#: Nor names a decided drop.
TEST_DECIDED_DROPS: tuple[DecidedDrop, ...] = ()


def patch_cli_rulings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point ``python -m usvote.clerk check`` and ``rulings`` (through
    :mod:`usvote.clerk.rulings`) at the test-local literals."""
    import usvote.clerk.__main__ as clerk_cli
    import usvote.clerk.rulings as clerk_rulings

    for module in (clerk_cli, clerk_rulings):
        monkeypatch.setattr(module, "CLERK_HEADING_MAP", TEST_HEADING_MAP)
        monkeypatch.setattr(module, "CLERK_RULED_CASES", TEST_RULED_CASES)
        monkeypatch.setattr(module, "CLERK_CREDITED_LINES", TEST_CREDITED_LINES)
        monkeypatch.setattr(module, "CLERK_MIT_DECIDED_DROPS", TEST_DECIDED_DROPS)
