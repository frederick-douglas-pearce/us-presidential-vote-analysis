"""Unit tests for ``scripts/spec_body_sync.py``, the spec-vs-issue-body diff (#847).

Every input is hand-written and synthetic: a small spec built here and issue bodies
written to ``tmp_path``, read through ``--bodies-dir``. No test reads the real
backlog spec or fetches a live issue body; the one ``gh`` test replaces
``subprocess.run``. The script is loaded by path, as the other ``scripts/`` tools'
tests do.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "spec_body_sync", REPO / "scripts" / "spec_body_sync.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["spec_body_sync"] = module
    spec.loader.exec_module(module)
    return module


sbs = _load()

SPEC = """\
# Synthetic backlog

## Story map

| Order | Story | Title | Depends on |
|---|---|---|---|
| 0.1 | E9-S1 (#101) | One | — |
| 0.2 | #150 | Carried, no section | — |
| 1 | E9-S2 (#102) | Two | — |
| 2 | E9-S3 (#103) | Outlined | — |

## Phase 1

### E9-S1: First story

**Filed:** #101 (2026-01-01)

**Issue title:** First
**Labels:** `x`

**Body:**

### Summary

A paragraph that wraps
over two lines.

### Acceptance Criteria

- [ ] Criterion one.
- [ ] Criterion two,
  continued.

_Story of epic E9._

---

**A spec-only note** between sections.

### E9-S2: Second story

**Filed:** #102

**Body:**

### Summary

Second body.

---

### E9-S3: Outlined story

**Filed:** #103

**Body:** Summary: an outline only.

---
"""

BODY_101 = """\
### Summary

A paragraph that
wraps over two lines.

### Acceptance Criteria

- [ ] Criterion one.
- [ ] Criterion two, continued.

_Story of epic E9._
"""

BODY_102 = "### Summary\n\nSecond body.\n\n"


def _write(
    tmp_path: Path,
    *,
    spec: str = SPEC,
    bodies: dict[int, str] | None = None,
    states: dict[int, str] | None = None,
) -> tuple[Path, Path]:
    spec_path = tmp_path / "spec.md"
    spec_path.write_text(spec, encoding="utf-8")
    bodies_dir = tmp_path / "bodies"
    bodies_dir.mkdir()
    all_bodies = {101: BODY_101, 102: BODY_102, 103: "anything at all\n"}
    all_bodies.update(bodies or {})
    all_states = {101: "OPEN", 102: "OPEN", 103: "OPEN"}
    all_states.update(states or {})
    for n, text in all_bodies.items():
        (bodies_dir / f"{n}.md").write_text(text, encoding="utf-8")
        (bodies_dir / f"{n}.state").write_text(all_states[n] + "\n", encoding="utf-8")
    return spec_path, bodies_dir


def _run(spec_path: Path, bodies_dir: Path, *extra: str) -> int:
    return int(
        sbs.main(["--spec", str(spec_path), "--bodies-dir", str(bodies_dir), *extra])
    )


@pytest.fixture(autouse=True)
def _no_known_differences(monkeypatch: pytest.MonkeyPatch) -> None:
    """The seeded entries name real issues; the synthetic spec has none of them."""
    monkeypatch.setattr(sbs, "KNOWN_DIFFERENCES", ())


# --- units -------------------------------------------------------------------


def test_units_joins_wrapped_lines_and_drops_blanks_and_rules() -> None:
    lines = ["A para", "  that wraps.", "", "---", "- item one", "  continued", "- two"]
    assert sbs.units(lines) == ["A para that wraps.", "- item one continued", "- two"]


def test_units_starts_a_unit_at_a_heading_table_row_and_numbered_item() -> None:
    lines = ["text", "### Head", "| a | b |", "| c | d |", "1. first", "2) second"]
    assert sbs.units(lines) == [
        "text",
        "### Head",
        "| a | b |",
        "| c | d |",
        "1. first",
        "2) second",
    ]


def test_units_keeps_fenced_lines_apart() -> None:
    lines = ["```python", "a = 1", "b = 2", "```", "after"]
    assert sbs.units(lines) == ["```python", "a = 1", "b = 2", "```", "after"]


# --- parsing -----------------------------------------------------------------


def test_parse_spec_maps_stories_and_cuts_bodies_at_the_rule() -> None:
    stories = {s.story_id: s for s in sbs.parse_spec(SPEC)}
    assert set(stories) == {"E9-S1", "E9-S2", "E9-S3"}
    assert stories["E9-S1"].issue == 101
    body = stories["E9-S1"].body
    assert body is not None
    assert "**A spec-only note** between sections." not in body
    assert "_Story of epic E9._" in body
    assert stories["E9-S3"].body is None


def test_map_and_filed_line_disagreeing_is_an_input_error(tmp_path: Path) -> None:
    spec_path, bodies = _write(
        tmp_path, spec=SPEC.replace("**Filed:** #102", "**Filed:** #109")
    )
    assert _run(spec_path, bodies) == 2


def test_filed_section_missing_from_the_map_is_an_input_error(tmp_path: Path) -> None:
    spec = SPEC.replace("| 1 | E9-S2 (#102) | Two | — |\n", "")
    spec_path, bodies = _write(tmp_path, spec=spec)
    assert _run(spec_path, bodies) == 2


def test_mapped_story_without_a_section_is_an_input_error(tmp_path: Path) -> None:
    spec = SPEC.replace(
        "| 2 | E9-S3 (#103)", "| 2 | E9-S3 (#103) |\n| 3 | E9-S4 (#104)"
    )
    spec_path, bodies = _write(tmp_path, spec=spec)
    assert _run(spec_path, bodies) == 2


def test_no_story_map_is_an_input_error(tmp_path: Path) -> None:
    spec_path, bodies = _write(tmp_path, spec=SPEC.replace("## Story map", "## Map"))
    assert _run(spec_path, bodies) == 2


# --- comparing ---------------------------------------------------------------


def test_agreeing_bodies_exit_zero_with_a_summary_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec_path, bodies = _write(tmp_path)
    assert _run(spec_path, bodies) == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [
        "2 open stories compared: 0 unlisted difference(s) in 0, 0 known, "
        "0 stale known; 1 only outlined in the spec, not compared (E9-S3)"
    ]


def test_a_rewrap_is_not_a_difference_but_a_changed_word_is(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # BODY_101 wraps the paragraph and the second criterion differently from SPEC;
    # the clean run above passes only because of the unit cut. One changed word
    # in the same re-wrapped paragraph must still be found.
    changed = BODY_101.replace("wraps over", "wraps under")
    spec_path, bodies = _write(tmp_path, bodies={101: changed})
    assert _run(spec_path, bodies) == 1
    out = capsys.readouterr().out
    assert "#101 E9-S1 (open): 1 difference(s)" in out
    assert "  - A paragraph that wraps over two lines." in out
    assert "  + A paragraph that wraps under two lines." in out


def test_an_added_criterion_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    added = BODY_101.replace(
        "- [ ] Criterion two, continued.",
        "- [ ] Criterion two, continued.\n- [ ] Criterion three, added later.",
    )
    spec_path, bodies = _write(tmp_path, bodies={101: added})
    assert _run(spec_path, bodies) == 1
    out = capsys.readouterr().out
    assert "  + - [ ] Criterion three, added later." in out
    assert "  - " not in out


def test_an_outlined_section_is_never_diffed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec_path, bodies = _write(tmp_path, bodies={103: "wholly different\n"})
    assert _run(spec_path, bodies) == 0
    assert "#103" not in capsys.readouterr().out


def test_closed_stories_are_checked_only_with_all(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec_path, bodies = _write(
        tmp_path, bodies={102: "### Summary\n\nEdited.\n"}, states={102: "CLOSED"}
    )
    assert _run(spec_path, bodies) == 0
    assert capsys.readouterr().out.startswith("1 open stories compared")
    assert _run(spec_path, bodies, "--all") == 1
    out = capsys.readouterr().out
    assert "#102 E9-S2 (closed): 1 difference(s)" in out
    assert "2 open and closed stories compared" in out


def test_named_issues_are_checked_whatever_their_state(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    spec_path, bodies = _write(
        tmp_path, bodies={102: "### Summary\n\nEdited.\n"}, states={102: "CLOSED"}
    )
    assert _run(spec_path, bodies, "102") == 1
    out = capsys.readouterr().out
    assert "#102 E9-S2 (closed)" in out
    assert "1 named stories compared" in out


def test_a_named_issue_that_is_not_mapped_is_an_input_error(tmp_path: Path) -> None:
    spec_path, bodies = _write(tmp_path)
    assert _run(spec_path, bodies, "150") == 2


def test_a_missing_body_file_is_an_input_error(tmp_path: Path) -> None:
    spec_path, bodies = _write(tmp_path)
    (bodies / "102.md").unlink()
    assert _run(spec_path, bodies) == 2


def test_an_unknown_state_is_an_input_error(tmp_path: Path) -> None:
    spec_path, bodies = _write(tmp_path, states={101: "MERGED"})
    assert _run(spec_path, bodies) == 2


# --- known differences -------------------------------------------------------


def _entry(spec: tuple[str, ...], body: tuple[str, ...]) -> Any:
    return sbs.KnownDifference(issue=102, spec=spec, body=body, ruling="#1 (test)")


def test_a_known_difference_is_suppressed_and_a_near_miss_is_not(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = _entry(("Second body.",), ("Second", "body, edited."))
    monkeypatch.setattr(sbs, "KNOWN_DIFFERENCES", (entry,))
    spec_path, bodies = _write(
        tmp_path, bodies={102: "### Summary\n\nSecond body,\nedited.\n"}
    )
    assert _run(spec_path, bodies) == 0
    assert "1 known, 0 stale known" in capsys.readouterr().out

    (bodies / "102.md").write_text("### Summary\n\nSecond body, revised.\n")
    assert _run(spec_path, bodies) == 1
    out = capsys.readouterr().out
    assert "  + Second body, revised." in out
    assert "stale known difference for #102 (#1 (test)):" in out


def test_a_stale_known_difference_fails_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sbs, "KNOWN_DIFFERENCES", (_entry(("Gone.",), ("Went.",)),))
    spec_path, bodies = _write(tmp_path)
    assert _run(spec_path, bodies) == 1
    out = capsys.readouterr().out
    assert "stale known difference for #102 (#1 (test)):" in out
    assert "  - Gone." in out
    assert "1 stale known" in out


def test_a_known_difference_for_an_unchecked_issue_is_not_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sbs, "KNOWN_DIFFERENCES", (_entry(("Gone.",), ("Went.",)),))
    spec_path, bodies = _write(tmp_path, states={102: "CLOSED"})
    assert _run(spec_path, bodies) == 0


def test_seeded_known_differences_each_cite_a_ruling_and_differ() -> None:
    seeded = _load().KNOWN_DIFFERENCES
    assert seeded
    keys = {(e.issue, e.spec, e.body) for e in seeded}
    assert len(keys) == len(seeded)
    for entry in seeded:
        assert re.search(r"#\d+ Q\d+ \(owner, \d{4}-\d{2}-\d{2}\)", entry.ruling)
        assert entry.spec != entry.body
        assert entry.spec or entry.body


# --- fetching ----------------------------------------------------------------


def test_fetch_runs_gh_as_an_argument_list(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, dict[str, Any]]] = []

    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(
            args, 0, stdout='{"body": "text", "state": "CLOSED"}', stderr=""
        )

    monkeypatch.setattr(sbs.subprocess, "run", fake_run)
    got = sbs.fetch_body(101, None)
    assert got == sbs.IssueBody("text", False)
    assert calls == [
        (
            ["gh", "issue", "view", "101", "--json", "body,state"],
            {"capture_output": True, "text": True, "check": False},
        )
    ]


def test_a_failing_gh_call_is_an_input_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="not found\n")

    monkeypatch.setattr(sbs.subprocess, "run", fake_run)
    with pytest.raises(sbs.SyncError, match="not found"):
        sbs.fetch_body(101, None)
