"""Diff a backlog spec's filed story sections against their live issue bodies (#847).

``.claude/specs/backlog-pv-clerk.md`` says its story bodies "are filed from this file
as written", but an issue body gains criteria after filing (rulings, reviews,
follow-ups) and the spec falls behind. This tool finds that drift for every filed
story in one run, so a plan step can run it before a spec-sync story. What to do
with a difference stays with the owner.

Usage::

    python scripts/spec_body_sync.py [--spec PATH] [--all] [--bodies-dir DIR]
                                     [ISSUE ...]

``--spec`` defaults to ``.claude/specs/backlog-pv-clerk.md``. A bare run checks
every mapped story whose issue is open; ``--all`` adds closed ones; naming issues
checks only those, whatever their state. ``--bodies-dir`` reads ``DIR/<N>.md``
(the body) and ``DIR/<N>.state`` (``OPEN`` or ``CLOSED``) in place of
``gh issue view <N> --json body,state``, for offline runs and tests.

Exit status: 0 no unlisted difference and no stale allow-list entry; 1 any
unlisted difference or stale entry; 2 an input or usage error (a spec not in the
shape below, a story map that disagrees with a section's ``**Filed:**`` line, a
body that cannot be read, a failed ``gh`` call).

**What it reads.** The spec's ``## Story map`` table maps each story id to its
issue through the ``E17-Sn (#N)`` cells of its Story column (a row without a story
id, such as a carried issue, has no section and is skipped). Each mapped story has a
``### E17-Sn: ...`` section, whose ``**Filed:** #N`` line must name the same issue.
The section's body runs from the line after ``**Body:**`` to the section's first
``---`` line, so a spec-only note between sections never counts. A section whose
body sits on the ``**Body:**`` line itself (``**Body:** Summary: ...``) only
outlines the story: it is counted as not compared, never as a difference.

**How it compares.** Both sides are cut into units before diffing: a heading, a
list item, a table row, a fence line or a paragraph is one unit, its wrapped lines
joined with single spaces; blank lines and ``---`` rules are dropped. So a
paragraph wrapped differently on the two sides is not a difference. The units are
diffed with :class:`difflib.SequenceMatcher`, and each differing run is one
difference: the spec's units against the issue's.

**Known differences.** :data:`KNOWN_DIFFERENCES` lists the differences the owner
has ruled deliberate, each with its ruling. A difference whose spec units and issue
units both equal an entry's (after the same unit cut) is not reported. An entry
whose issue was checked but that matched no difference is stale and is reported,
so the list cannot outlive the drift it records.

The script reads the spec and GitHub issue bodies only; it writes nothing.
"""

from __future__ import annotations

import argparse
import dataclasses
import difflib
import json
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

DEFAULT_SPEC = Path(".claude/specs/backlog-pv-clerk.md")

_STORY_MAP_HEADING = "## Story map"
_STORY_CELL = re.compile(r"\b(E\d+-S[0-9a-z]+) \(#(\d+)\)")
_STORY_HEADING = re.compile(r"^### (E\d+-S[0-9a-z]+):")
_FILED = re.compile(r"^\*\*Filed:\*\*\s+#(\d+)\b")
_BODY_FULL = "**Body:**"
_LIST_ITEM = re.compile(r"^([-*+]|\d+[.)])\s")


class SyncError(Exception):
    """An input the tool cannot read as documented (exit status 2)."""


@dataclasses.dataclass(frozen=True)
class KnownDifference:
    """A spec-vs-body difference the owner ruled deliberate.

    ``spec`` and ``body`` are the differing units of each side, in order; each is
    cut the same way the compared text is, so an entry may be written wrapped.
    """

    issue: int
    spec: tuple[str, ...]
    body: tuple[str, ...]
    ruling: str


# The owner put E17-S10a–S10d into the spec's S14/S15/S16 Dependencies lines (#835
# Q3, 2026-12-30) and left the filed bodies' E17-S10 (#806 Q3, 2026-12-18); the
# spec's convention sentence reads a reference to E17-S10 as S10a–S10d together.
_S10_TOKEN = (
    "#835 Q3 (owner, 2026-12-30) and #806 Q3 (owner, 2026-12-18): the spec names "
    "E17-S10a–S10d, the filed body keeps E17-S10"
)

KNOWN_DIFFERENCES: tuple[KnownDifference, ...] = (
    KnownDifference(
        issue=771,
        spec=(
            "- D142 (E17-S4), D139, D143; E17-S14. Its 1976–2024 gates need S9 and "
            "S10a–S10d; the coverage guard's 1920 floor needs S11–S13 (wire it last, "
            "or default it off until E17-S16, at the architect's choice). It merges "
            "before E17-S19, which sets the Clerk's `redistributable` flag only once "
            "the gates read raw rows (D139 (8)).",
        ),
        body=(
            "- D142 (E17-S4), D139, D143; E17-S14. Its 1976–2024 gates need S9 and "
            "S10; the coverage guard's 1920 floor needs S11–S13 (wire it last, or "
            "default it off until E17-S16, at the architect's choice). It merges "
            "before E17-S19, which sets the Clerk's `redistributable` flag only once "
            "the gates read raw rows (D139 (8)).",
        ),
        ruling=_S10_TOKEN,
    ),
    KnownDifference(
        issue=772,
        spec=(
            "- D139 (E17-S2), D143; E17-S14, E17-S15 (the Clerk floor constant), "
            "E17-S9, E17-S10a–S10d and E17-S11 to S13 (every edition transcribed).",
        ),
        body=(
            "- D139 (E17-S2), D143; E17-S14, E17-S15 (the Clerk floor constant), "
            "E17-S9 to S13 (every edition transcribed).",
        ),
        ruling=_S10_TOKEN,
    ),
)


@dataclasses.dataclass(frozen=True)
class Story:
    """One mapped story section of the spec."""

    story_id: str
    issue: int
    body: tuple[str, ...] | None  # ``None``: the section only outlines the story


@dataclasses.dataclass(frozen=True)
class Difference:
    """One differing run of units: the spec's against the issue body's."""

    spec: tuple[str, ...]
    body: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class IssueBody:
    """A fetched issue body and whether the issue is open."""

    text: str
    is_open: bool


def _collapse(text: str) -> str:
    return " ".join(text.split())


def units(lines: Sequence[str]) -> list[str]:
    """Cut markdown lines into comparison units (see the module docstring)."""
    out: list[str] = []
    current: str | None = None
    in_fence = False

    def flush() -> None:
        nonlocal current
        if current is not None:
            out.append(current)
            current = None

    for raw in lines:
        stripped = raw.strip()
        if stripped.startswith("```"):
            flush()
            out.append(stripped)
            in_fence = not in_fence
            continue
        if in_fence:
            if stripped:
                out.append(raw.rstrip())
            continue
        if not stripped or stripped == "---":
            flush()
            continue
        starts_unit = (
            stripped.startswith("#")
            or stripped.startswith("|")
            or _LIST_ITEM.match(stripped) is not None
        )
        if starts_unit or current is None:
            flush()
            current = _collapse(stripped)
        else:
            current = f"{current} {_collapse(stripped)}"
    flush()
    return out


def _section(lines: list[str], start: int) -> list[str]:
    end = start + 1
    while end < len(lines):
        line = lines[end]
        if line.startswith("## ") or _STORY_HEADING.match(line):
            break
        end += 1
    return lines[start:end]


def parse_story_map(lines: list[str]) -> dict[str, int]:
    """Read ``{story id: issue}`` from the ``## Story map`` table."""
    try:
        start = next(i for i, line in enumerate(lines) if line == _STORY_MAP_HEADING)
    except StopIteration:
        raise SyncError(f"no {_STORY_MAP_HEADING!r} heading") from None
    mapping: dict[str, int] = {}
    for line in lines[start + 1 :]:
        if line.startswith("## "):
            break
        if not line.startswith("|"):
            continue
        for story_id, issue in _STORY_CELL.findall(line):
            if story_id in mapping:
                raise SyncError(f"story map names {story_id} twice")
            mapping[story_id] = int(issue)
    if not mapping:
        raise SyncError("story map names no E17-Sn (#N) story")
    return mapping


def parse_spec(text: str) -> list[Story]:
    """Read every mapped story's section, checking it against the story map."""
    lines = text.split("\n")
    mapping = parse_story_map(lines)
    sections: dict[str, list[str]] = {}
    for i, line in enumerate(lines):
        m = _STORY_HEADING.match(line)
        if m is None:
            continue
        if m.group(1) in sections:
            raise SyncError(f"two sections for {m.group(1)}")
        sections[m.group(1)] = _section(lines, i)

    stories: list[Story] = []
    for story_id, section in sections.items():
        filed = [f for f in (_FILED.match(s) for s in section) if f is not None]
        if not filed:
            continue
        issue = int(filed[0].group(1))
        if story_id not in mapping:
            raise SyncError(f"{story_id} is filed as #{issue} but not in the story map")
        if mapping[story_id] != issue:
            raise SyncError(
                f"{story_id}: story map says #{mapping[story_id]}, "
                f"its **Filed:** line says #{issue}"
            )
    for story_id, issue in mapping.items():
        if story_id not in sections:
            raise SyncError(
                f"story map names {story_id} (#{issue}) but it has no section"
            )
        section = sections[story_id]
        body_at = next(
            (i for i, s in enumerate(section) if s.startswith(_BODY_FULL)), None
        )
        if body_at is None:
            raise SyncError(f"{story_id} (#{issue}) has no {_BODY_FULL} line")
        if section[body_at].strip() != _BODY_FULL:
            stories.append(Story(story_id, issue, None))
            continue
        body: list[str] = []
        for line in section[body_at + 1 :]:
            if line.strip() == "---":
                break
            body.append(line)
        stories.append(Story(story_id, issue, tuple(body)))
    return stories


def diff_units(spec: Sequence[str], body: Sequence[str]) -> list[Difference]:
    """Every differing run of units between the two sides."""
    matcher = difflib.SequenceMatcher(None, list(spec), list(body), autojunk=False)
    return [
        Difference(tuple(spec[i1:i2]), tuple(body[j1:j2]))
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    ]


def _entry_units(entry: KnownDifference) -> Difference:
    return Difference(tuple(units(list(entry.spec))), tuple(units(list(entry.body))))


def fetch_body(issue: int, bodies_dir: Path | None) -> IssueBody:
    """Read one issue's body and state, from ``gh`` or from ``bodies_dir``."""
    if bodies_dir is not None:
        body_path = bodies_dir / f"{issue}.md"
        state_path = bodies_dir / f"{issue}.state"
        try:
            text = body_path.read_text(encoding="utf-8")
            state = state_path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise SyncError(f"#{issue}: {exc}") from exc
    else:
        result = subprocess.run(
            ["gh", "issue", "view", str(issue), "--json", "body,state"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            first = (result.stderr.strip().splitlines() or ["no-stderr"])[0]
            raise SyncError(f"#{issue}: gh issue view failed: {first}")
        try:
            data = json.loads(result.stdout)
            text, state = data["body"], data["state"]
        except (ValueError, KeyError, TypeError) as exc:
            raise SyncError(f"#{issue}: unreadable gh output: {exc}") from exc
    if state not in ("OPEN", "CLOSED"):
        raise SyncError(f"#{issue}: state {state!r} is neither OPEN nor CLOSED")
    return IssueBody(text, state == "OPEN")


def _print_difference(diff: Difference) -> None:
    for unit in diff.spec:
        print(f"  - {unit}")
    for unit in diff.body:
        print(f"  + {unit}")


def run(
    spec_path: Path,
    *,
    include_closed: bool,
    issues: Sequence[int],
    bodies_dir: Path | None,
) -> int:
    """Check the stories in scope; print the report; return the exit status."""
    try:
        text = spec_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SyncError(str(exc)) from exc
    stories = parse_spec(text)
    known = {s.issue for s in stories}
    for issue in issues:
        if issue not in known:
            raise SyncError(f"#{issue} is not a mapped story in {spec_path}")

    compared: list[Story] = []
    outlined: list[Story] = []
    unlisted = 0
    allowed = 0
    stale: list[KnownDifference] = []
    dirty = 0
    for story in stories:
        if issues and story.issue not in issues:
            continue
        issue_body = fetch_body(story.issue, bodies_dir)
        if not issues and not include_closed and not issue_body.is_open:
            continue
        if story.body is None:
            outlined.append(story)
            continue
        compared.append(story)
        entries = [e for e in KNOWN_DIFFERENCES if e.issue == story.issue]
        matched: set[int] = set()
        found: list[Difference] = []
        for diff in diff_units(units(story.body), units(issue_body.text.split("\n"))):
            hit = next(
                (k for k, e in enumerate(entries) if _entry_units(e) == diff), None
            )
            if hit is None:
                found.append(diff)
            else:
                matched.add(hit)
                allowed += 1
        stale.extend(e for k, e in enumerate(entries) if k not in matched)
        if found:
            dirty += 1
            unlisted += len(found)
            state = "open" if issue_body.is_open else "closed"
            print(
                f"#{story.issue} {story.story_id} ({state}): {len(found)} difference(s)"
            )
            for n, diff in enumerate(found, 1):
                print(f" difference {n}:")
                _print_difference(diff)
    for entry in stale:
        print(f"stale known difference for #{entry.issue} ({entry.ruling}):")
        _print_difference(_entry_units(entry))

    scope = "named" if issues else ("open and closed" if include_closed else "open")
    summary = (
        f"{len(compared)} {scope} stories compared: {unlisted} unlisted "
        f"difference(s) in {dirty}, {allowed} known, {len(stale)} stale known; "
        f"{len(outlined)} only outlined in the spec, not compared"
    )
    if outlined:
        summary += " (" + ", ".join(s.story_id for s in outlined) + ")"
    print(summary)
    return 1 if unlisted or stale else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spec_body_sync.py",
        description="Diff a backlog spec's filed story sections against their "
        "live issue bodies.",
    )
    p.add_argument("issues", nargs="*", type=int, metavar="ISSUE")
    p.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    p.add_argument(
        "--all", action="store_true", help="also check stories whose issue is closed"
    )
    p.add_argument(
        "--bodies-dir",
        type=Path,
        help="read <N>.md and <N>.state from this directory instead of gh",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    try:
        return run(
            a.spec,
            include_closed=a.all,
            issues=a.issues,
            bodies_dir=a.bodies_dir,
        )
    except SyncError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
