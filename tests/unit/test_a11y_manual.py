"""The manual accessibility checks, ``scripts/a11y_manual.py`` (#678).

Offline: fakes stand in for the browser and for the AT-SPI helper's subprocess. The
tool imports ``scripts/a11y_audit.py`` by name, and pytest does not put ``scripts/`` on
the path, so the audit is registered in ``sys.modules`` first (reusing the copy
``test_a11y_audit.py`` loaded, when it is the same file) and the tool is loaded by path
after it. The audit module is then only ever taken as ``manual.a11y_audit``.

The table tests read §9 of ``docs/a11y-baseline.md``, a dated record: when a later pass
replaces §9, these anchors move with it.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
BASELINE = REPO / "docs" / "a11y-baseline.md"
PROTOCOL = REPO / "docs" / "a11y-manual-checks.md"


def _load(name: str) -> ModuleType:
    path = SCRIPTS / f"{name}.py"
    loaded = sys.modules.get(name)
    if loaded is not None and Path(loaded.__file__ or "") == path:
        return loaded
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_registered = _load("a11y_audit")
manual = _load("a11y_manual")
audit = manual.a11y_audit
# Checked once, here: a later by-path load elsewhere (test_a11y_audit.py's, when it is
# collected after this file) replaces the sys.modules entry, so the audit is only ever
# taken as manual.a11y_audit below.
_AUDIT_WAS_REGISTERED = audit is _registered


def test_the_tool_uses_the_registered_audit_module() -> None:
    assert _AUDIT_WAS_REGISTERED
    assert Path(audit.__file__ or "") == SCRIPTS / "a11y_audit.py"


# --- the test pages ------------------------------------------------------------------


class TestTestPages:
    def test_every_template_has_a_test_page(self) -> None:
        assert list(manual.TEST_PAGES) == list(audit.TEMPLATES)

    @pytest.mark.parametrize(("template", "path"), list(manual.TEST_PAGES.items()))
    def test_each_test_page_is_one_of_its_templates_paths(
        self, template: str, path: str
    ) -> None:
        assert path in audit.TEMPLATES[template].paths

    def test_only_the_404_page_is_a_not_found_path(self) -> None:
        not_found = [
            p for p in manual.TEST_PAGES.values() if p in audit.NOT_FOUND_PATHS
        ]
        assert not_found == [audit.UNKNOWN_PATH]


# --- the opt-out and the pacing (AC4) ----------------------------------------------


def calls(tree: ast.AST, attribute: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == attribute
    ]


def enclosing_functions(tree: ast.AST, target: ast.AST) -> list[str]:
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and any(
            child is target for child in ast.walk(node)
        ):
            names.append(node.name)
    return names


class TestEveryPageIsOptedOutAndPaced:
    """Parsed, not grepped: docstrings and comments never count."""

    tree = ast.parse((SCRIPTS / "a11y_manual.py").read_text())

    @pytest.mark.parametrize(
        "attribute",
        [
            "new_context",
            "launch_persistent_context",
            "goto",
            "reload",
            "go_back",
            "go_forward",
            "set_content",
        ],
    )
    def test_no_context_opens_and_no_page_loads_outside_the_audit(
        self, attribute: str
    ) -> None:
        assert calls(self.tree, attribute) == []

    def test_a_page_opens_only_in_the_session_helper(self) -> None:
        found = calls(self.tree, "new_page")
        assert len(found) == 1
        assert enclosing_functions(self.tree, found[0]) == ["page"]

    def test_the_helper_opens_its_context_through_the_audit(self) -> None:
        opened = [
            c
            for c in calls(self.tree, "open_context")
            if isinstance(c.func, ast.Attribute)
            and isinstance(c.func.value, ast.Name)
            and c.func.value.id == "a11y_audit"
        ]
        assert [enclosing_functions(self.tree, c) for c in opened] == [["page"]]

    def test_every_load_goes_through_the_paced_visit(self) -> None:
        loads = [
            c
            for c in calls(self.tree, "load")
            if isinstance(c.func, ast.Attribute)
            and isinstance(c.func.value, ast.Name)
            and c.func.value.id == "a11y_audit"
        ]
        assert [enclosing_functions(self.tree, c) for c in loads] == [["visit"]]


class Events:
    def __init__(self) -> None:
        self.log: list[str] = []


class FakePacer:
    interval = 2.5

    def __init__(self, events: Events) -> None:
        self.events = events

    def wait(self) -> None:
        self.events.log.append("wait")


class FakeLocator:
    def __init__(self, count: int) -> None:
        self._count = count
        self.first = self

    def wait_for(self, **_: Any) -> None:
        pass

    def count(self) -> int:
        return self._count


class FakePage:
    def __init__(self, events: Events, opted: str | None) -> None:
        self.events = events
        self.opted = opted

    def goto(self, url: str, **_: Any) -> None:
        self.events.log.append(f"goto:{url}")

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(0)

    def wait_for_load_state(self, *_: Any, **__: Any) -> None:
        pass

    def get_attribute(self, selector: str, name: str) -> str | None:
        return "light"

    def wait_for_timeout(self, ms: float) -> None:
        pass

    def evaluate(self, script: str, *args: Any) -> Any:
        if audit.UMAMI_OPT_OUT_KEY in script:
            return self.opted
        if script == manual.OVERFLOW_JS:
            return {"page_scrolls_x": False, "overflow_px": 0}
        return None


class FakeContext:
    def __init__(self, browser: FakeBrowser, options: dict[str, Any]) -> None:
        self.browser = browser
        self.options = options
        self.scripts: list[str] = []
        self.closed = False

    def add_init_script(self, script: str) -> None:
        self.scripts.append(script)

    def new_page(self) -> FakePage:
        return FakePage(self.browser.events, self.browser.opted)

    def close(self) -> None:
        self.closed = True


class FakeBrowserType:
    name = "chromium"


class FakeBrowser:
    version = "156.0"
    browser_type = FakeBrowserType()

    def __init__(self, opted: str | None = "1") -> None:
        self.events = Events()
        self.opted = opted
        self.contexts: list[FakeContext] = []

    def new_context(self, **options: Any) -> FakeContext:
        context = FakeContext(self, options)
        self.contexts.append(context)
        return context

    def close(self) -> None:
        self.closed = True


def run_reflow(browser: FakeBrowser) -> dict[str, Any]:
    result: dict[str, Any] = manual.run(
        "reflow",
        browser,
        "http://h/",
        templates=["/", "/states"],
        pacer=FakePacer(browser.events),
    )
    return result


class TestSession:
    def test_every_context_is_opted_out_and_closed(self) -> None:
        browser = FakeBrowser()
        run_reflow(browser)
        assert len(browser.contexts) == 2 * len(manual.REFLOW_RUNS)
        for context in browser.contexts:
            assert context.scripts[0] == audit.OPT_OUT_INIT_SCRIPT
            assert context.closed

    def test_every_load_waits_for_the_pacer(self) -> None:
        browser = FakeBrowser()
        run_reflow(browser)
        log = browser.events.log
        loads = [i for i, e in enumerate(log) if e.startswith("goto:")]
        assert len(loads) == 2 * len(manual.REFLOW_RUNS)
        assert all(log[i - 1] == "wait" for i in loads)
        assert log.count("wait") == len(loads)
        assert log[1] == "goto:http://h/"

    def test_a_page_without_the_opt_out_is_an_error(self) -> None:
        record = run_reflow(FakeBrowser(opted=None))
        assert len(record["errors"]) == 2 * len(manual.REFLOW_RUNS)
        assert record["errors"][0] == (
            "reflow / 320 100%: the analytics opt-out was not set"
        )
        assert record["pages"]["/"]["320 100%"] == {
            "error": "the analytics opt-out was not set"
        }

    def test_a_clean_run_records_its_metadata(self) -> None:
        record = run_reflow(FakeBrowser())
        assert record["errors"] == []
        assert record["meta"] == {
            "mode": "reflow",
            "browser": "chromium",
            "browser_version": "156.0",
            "base": "http://h",
            "started": record["meta"]["started"],
            "interval": 2.5,
            "trap_presses": None,
        }
        assert record["pages"]["/"]["320 200%"]["visit"]["opted_out"] is True

    def test_the_forced_mode_opens_auto_contexts_with_forced_colors(self) -> None:
        browser = FakeBrowser()
        session = manual.Session(browser, "http://h", FakePacer(browser.events))
        with session.page(audit.AUTO, forced_colors="active", color_scheme="dark"):
            pass
        (context,) = browser.contexts
        assert context.options["forced_colors"] == "active"
        assert context.options["color_scheme"] == "dark"
        assert context.scripts == [audit.OPT_OUT_INIT_SCRIPT]


# --- the AT-SPI part (AC3) ---------------------------------------------------------


class Done:
    def __init__(self, returncode: int, stdout: str = "", stderr: str = "") -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def answer(monkeypatch: pytest.MonkeyPatch, outcome: Any) -> list[list[str]]:
    seen: list[list[str]] = []

    def fake_run(command: list[str], **_: Any) -> Done:
        seen.append(command)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome  # type: ignore[no-any-return]

    monkeypatch.setattr(manual.subprocess, "run", fake_run)
    return seen


DESKTOP = {"DISPLAY": ":1"}


def nothing_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails the test if a subprocess or a browser is started."""
    answer(monkeypatch, AssertionError("a subprocess ran"))

    def no_browser() -> Any:
        raise AssertionError("a browser started")

    monkeypatch.setattr(manual, "sync_playwright", no_browser)


class TestAtspiPreflight:
    def test_no_desktop_session_is_named(self, monkeypatch: pytest.MonkeyPatch) -> None:
        nothing_runs(monkeypatch)
        with pytest.raises(manual.CouldNotStart) as caught:
            manual.preflight("/usr/bin/python3", {})
        assert str(caught.value) == f"{manual.NO_DISPLAY} {manual.NEEDS}"

    def test_the_check_runs_the_helper_under_the_system_python_isolated(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen = answer(monkeypatch, Done(0, '{"ok": true, "applications": 3}'))
        manual.preflight("/opt/python3", {"WAYLAND_DISPLAY": "wayland-0"})
        assert seen == [["/opt/python3", "-I", str(manual.DUMP_SCRIPT), "--check"]]

    @pytest.mark.parametrize(
        ("outcome", "message"),
        [
            (FileNotFoundError(), "No usable system Python at /usr/bin/python3"),
            (PermissionError(13, "Permission denied"), "(Permission denied)"),
            (subprocess.TimeoutExpired("x", 1), "The AT-SPI bus did not answer."),
            (Done(2, '{"error": "gi-missing"}'), "cannot import gi with Atspi 2.0"),
            (Done(3, '{"error": "bus"}'), "The AT-SPI bus did not answer."),
            (Done(1, "", "Traceback ...\nSyntaxError: bad"), "SyntaxError: bad"),
            (Done(5, '{"error": "odd"}'), "The AT-SPI helper failed (odd)"),
        ],
    )
    def test_each_failure_is_one_plain_message(
        self, monkeypatch: pytest.MonkeyPatch, outcome: Any, message: str
    ) -> None:
        answer(monkeypatch, outcome)
        with pytest.raises(manual.CouldNotStart) as caught:
            manual.preflight("/usr/bin/python3", DESKTOP)
        text = str(caught.value)
        assert message in text
        assert "Traceback" not in text
        assert text.endswith(manual.NEEDS)

    def test_firefox_missing_from_the_bus_is_named(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer(monkeypatch, Done(4, '{"error": "no-document", "applications": []}'))
        with pytest.raises(manual.CouldNotStart) as caught:
            manual.run_dump(
                "/usr/bin/python3", "--url", "http://h/", phase="first-page"
            )
        assert str(caught.value) == manual.NO_FIREFOX

    @pytest.mark.parametrize(
        ("outcome", "message"),
        [
            (PermissionError(13, "Permission denied"), "(Permission denied)"),
            (subprocess.TimeoutExpired("x", 1), "gave no answer in 120 s"),
            (Done(2, '{"error": "gi-missing"}'), "failed (gi-missing)"),
            (Done(3, '{"error": "bus"}'), "failed (bus)"),
            (Done(5, '{"error": "walk", "detail": "gone"}'), "failed (walk)"),
            (Done(1, "", "SyntaxError: bad"), "failed: SyntaxError: bad"),
            (Done(4, '{"error": "no-document"}'), manual.PAGE_NO_DOCUMENT),
        ],
    )
    def test_after_the_preflight_only_firefox_missing_at_the_first_page_stops(
        self, monkeypatch: pytest.MonkeyPatch, outcome: Any, message: str
    ) -> None:
        answer(monkeypatch, outcome)
        with pytest.raises(manual.PageError, match=re.escape(message)):
            manual.run_dump("/usr/bin/python3", "--url", "http://h/", phase="page")
        if not (isinstance(outcome, Done) and outcome.returncode == 4):
            with pytest.raises(manual.PageError, match=re.escape(message)):
                manual.run_dump(
                    "/usr/bin/python3", "--url", "http://h/", phase="first-page"
                )

    def test_the_command_line_exits_two_with_the_message(
        self,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        nothing_runs(monkeypatch)
        status = manual.main(["atspi", "--out", str(tmp_path)], environ={})
        assert status == 2
        err = capsys.readouterr().err
        assert err == f"{manual.NO_DISPLAY} {manual.NEEDS}\n"
        assert not (tmp_path / "atspi.json").exists()


class TestAtspiReading:
    tree = {
        "role": "document web",
        "name": "Elections",
        "children": [
            {"role": "landmark", "name": "", "xml-roles": "banner"},
            {
                "role": "navigation",
                "name": "Site",
                "children": [{"role": "heading", "level": "1", "name": "Elections"}],
            },
        ],
    }

    def test_landmarks_and_headings_are_read_from_the_tree(self) -> None:
        assert manual.atspi_landmarks(self.tree) == {
            "landmarks": [
                {"role": "landmark", "name": "", "xml_roles": "banner"},
                {"role": "navigation", "name": "Site", "xml_roles": None},
            ],
            "headings": [{"level": "1", "name": "Elections"}],
        }

    def test_the_focused_name_is_the_innermost_focused_node(self) -> None:
        result = {"focused": [{"name": "frame"}, {"name": "All states"}]}
        assert manual.focused_name(result) == "All states"
        assert manual.focused_name({"focused": []}) is None


class TestDumpScript:
    def test_it_imports_only_the_standard_library_and_gi(self) -> None:
        tree = ast.parse((SCRIPTS / "a11y_atspi_dump.py").read_text())
        roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots.add(node.module.split(".")[0])
        assert roots - set(sys.stdlib_module_names) == {"gi"}

    def test_it_finds_the_document_by_url(self) -> None:
        dump = _load("a11y_atspi_dump")

        class Acc:
            def __init__(self, role: str, url: str | None, kids: list[Acc]) -> None:
                self.role, self.url, self.kids = role, url, kids

            def get_role_name(self) -> str:
                return self.role

            def get_child_count(self) -> int:
                return len(self.kids)

            def get_child_at_index(self, index: int) -> Acc:
                return self.kids[index]

        class Document:
            @staticmethod
            def get_document_attribute_value(acc: Acc, name: str) -> str | None:
                assert name == "DocURL"
                return acc.url

        class Api:
            pass

        Api.Document = Document  # type: ignore[attr-defined]
        other = Acc("document web", "http://elsewhere/", [])
        mine = Acc("document web", "http://h/states", [])
        app = Acc("application", None, [Acc("frame", None, [other, mine])])
        assert dump.find_document(Api, app, "http://h/states", 0) is mine
        assert dump.find_document(Api, app, "http://h/none", 0) is None


# --- the readings --------------------------------------------------------------------

ACCENT = "rgb(11, 92, 173)"


def stop(**overrides: Any) -> dict[str, Any]:
    base = {
        "focus_visible": True,
        "outline_style": "solid",
        "outline_width": "2px",
        "outline_offset": "2px",
        "outline_color": ACCENT,
    }
    return base | overrides


class TestRings:
    @pytest.mark.parametrize(
        ("overrides", "kind"),
        [
            ({}, "site"),
            ({"outline_style": "auto", "outline_width": "1px"}, "browser"),
            ({"outline_width": "1px"}, "other"),
            ({"outline_offset": "0px"}, "other"),
            ({"outline_color": "rgb(0, 0, 0)"}, "other"),
            ({"outline_style": "none"}, "none"),
            ({"outline_width": "0px"}, "none"),
            ({"focus_visible": False}, "none"),
        ],
    )
    def test_each_ring_is_classified(
        self, overrides: dict[str, Any], kind: str
    ) -> None:
        assert manual.ring_kind(stop(**overrides), ACCENT) == kind


class TestContrast:
    def test_baselines_forced_colors_figures(self) -> None:
        # §9: ButtonText on ButtonFace 17.34:1, ButtonBorder on ButtonFace 2.63:1.
        face = "rgb(233, 233, 237)"
        assert manual.contrast("rgb(0, 0, 0)", face) == 17.34
        assert manual.contrast("rgb(143, 143, 157)", face) == 2.63
        assert manual.contrast(face, "rgb(143, 143, 157)") == 2.63

    def test_a_non_color_is_refused(self) -> None:
        with pytest.raises(ValueError):
            manual.parse_rgb("transparent")

    def test_a_selection_measures_the_pressed_button(self) -> None:
        face = "rgb(233, 233, 237)"
        buttons = [
            {
                "id": f"theme-{c}",
                "pressed": "true" if c == "auto" else "false",
                "face": face,
                "border": "solid 2px",
                "border_color": "rgb(143, 143, 157)" if c == "auto" else face,
                "icon": "rgb(0, 0, 0)",
                "focused": False,
                "hovered": False,
            }
            for c in ("dark", "auto", "light")
        ]
        assert manual.selection({"buttons": buttons}) == {
            "selected": ["theme-auto"],
            "border": "solid 2px",
            "border_color": "rgb(143, 143, 157)",
            "border_contrast": 2.63,
            "icon_min": 17.34,
            "focused": False,
            "hovered": False,
        }


def ax(node_id: str, role: str, name: str = "", kids: tuple[str, ...] = ()) -> Any:
    return {
        "nodeId": node_id,
        "role": {"value": role},
        "name": {"value": name},
        "childIds": list(kids),
        "properties": [{"name": "level", "value": {"value": 2}}]
        if role == "heading"
        else [],
    }


class TestChromiumTree:
    def test_the_summary_reads_landmarks_headings_tables_and_charts(self) -> None:
        nodes = [
            ax("1", "RootWebArea", "Elections", ("2", "3", "4", "5", "8")),
            ax("2", "banner"),
            ax("3", "navigation", "Site"),
            ax("4", "heading", "Elections"),
            ax("5", "table", "", ("6",)),
            ax("6", "row", "", ("7", "9")),
            ax("7", "columnheader", "Year"),
            ax("9", "columnheader", "Winner"),
            ax("8", "figure", "Chart title"),
            {**ax("10", "image", "ignored"), "ignored": True},
        ]
        summary = manual.ax_summary(nodes)
        assert summary["landmarks"] == [
            {"role": "banner", "name": ""},
            {"role": "navigation", "name": "Site"},
        ]
        assert summary["headings"] == [{"level": 2, "name": "Elections"}]
        assert summary["tables"] == [2]
        assert summary["figures"] == ["Chart title"]
        assert summary["images"] == []


# --- §9's tables (AC2) ---------------------------------------------------------------


def section(text: str, start: str, heading: str) -> str:
    """The body under ``heading`` (a ``###`` line) after the ``start`` line."""
    after = text[text.index(start) :]
    body = after[after.index(heading + "\n") + len(heading) + 1 :]
    return body.split("\n### ", 1)[0]


def table_lines(body: str) -> list[str]:
    return [line for line in body.splitlines() if line.startswith("|")]


SECTION_9 = "## 9. Manual checks (#517)"


class TestColumns:
    @pytest.mark.parametrize(
        ("heading", "columns"),
        [
            ("### Keyboard (protocol §3)", manual.KEYBOARD_COLUMNS),
            ("### Charts (protocol §6; WCAG 1.1.1, 1.3.1)", manual.CHART_COLUMNS),
        ],
    )
    def test_the_tables_columns_are_section_9s(
        self, heading: str, columns: tuple[str, ...]
    ) -> None:
        body = section(BASELINE.read_text(), SECTION_9, heading)
        assert table_lines(body)[:2] == manual.header(columns)

    def test_the_names_tables_columns_are_the_protocols(self) -> None:
        text = PROTOCOL.read_text()
        assert manual.row(manual.NAMES_COLUMNS) in text.splitlines()


def keyboard_page(stops: int, rings: dict[str, int]) -> dict[str, Any]:
    return {
        "stops": [{}] * stops,
        "reaches_end": True,
        "rings": {"site": 0, "browser": 0, "other": 0, "none": 0} | rings,
    }


CHROMIUM = {"browser": "chromium"}
KEYBOARD_RECORD = {
    "meta": CHROMIUM,
    "errors": [],
    "pages": {
        "/": {
            theme: keyboard_page(14, {"site": 7, "browser": 7})
            for theme in ("light", "dark")
        },
        audit.NOT_FOUND_404_PATH: {
            theme: keyboard_page(9, {"site": 7, "browser": 2})
            for theme in ("light", "dark")
        },
    },
}
TREE_RECORD = {
    "meta": CHROMIUM,
    "errors": [],
    "pages": {
        "/election/<year>": {
            "charts": [
                {
                    "id": "c1",
                    "title": "Each candidate's electoral share and popular-vote share"
                    " in 2024",
                    "figure_named": True,
                    "collapsed": False,
                    "summary": None,
                    "pointer": "#election-nation",
                    "table_headers": 11,
                }
            ],
            "names": [],
        },
        "/elections": {
            "charts": [
                {
                    "id": "c9",
                    "title": "Candidates with electoral votes in each election",
                    "figure_named": True,
                    "collapsed": True,
                    "summary": "About this chart",
                    "pointer": "#elections-table",
                    "table_headers": 8,
                }
            ],
            "names": [
                {
                    "control": "elections-years handle 1",
                    "kind": "slider",
                    "chromium": "Minimum",
                    "label": "Years",
                }
            ],
        },
    },
}


class TestGoldenRows:
    """A record renders §9's own rows, character for character: what the next pass
    pastes is what §9 holds."""

    def test_the_keyboard_rows_are_section_9s(self) -> None:
        body = section(BASELINE.read_text(), SECTION_9, "### Keyboard (protocol §3)")
        rows = manual.keyboard_table(KEYBOARD_RECORD)[2:]
        assert rows == [
            "| `/` | `/` | 14 | yes | 7 | 7 | 0 |",
            "| The 404 page | `/no-such-page` | 9 | yes | 7 | 2 | 0 |",
        ]
        for line in rows:
            assert line in table_lines(body)

    def test_the_chart_rows_are_section_9s(self) -> None:
        heading = "### Charts (protocol §6; WCAG 1.1.1, 1.3.1)"
        body = section(BASELINE.read_text(), SECTION_9, heading)
        rows = manual.chart_table(TREE_RECORD)[2:]
        assert len(rows) == 2
        for line in rows:
            assert line in table_lines(body)

    def test_themes_that_differ_and_missing_rings_are_shown(self) -> None:
        record = {
            "pages": {
                "/": {
                    "light": keyboard_page(14, {"site": 7, "browser": 6, "none": 1}),
                    "dark": keyboard_page(15, {"site": 7, "browser": 8})
                    | {"reaches_end": False},
                }
            }
        }
        assert manual.keyboard_table(record)[2] == (
            "| `/` | `/` | 14 (Dark: 15) | no | 7 | 6 | 0 (+1 with no ring) |"
        )

    def test_a_page_that_errored_says_so(self) -> None:
        record = {"pages": {"/": {"light": {"error": "x"}, "dark": {"error": "x"}}}}
        assert manual.keyboard_table(record)[2] == "| `/` | `/` | error |  |  |  |  |"

    def test_names_take_firefox_from_the_atspi_record(self) -> None:
        atspi = {
            "pages": {
                "/elections": {
                    "names": [{"control": "elections-years handle 1", "firefox": "Min"}]
                }
            }
        }
        rows = manual.names_table(TREE_RECORD, atspi)[2:]
        assert rows == [
            '| `elections-years handle 1` | `/elections` | "Minimum" | "Min" | Years |'
        ]
        without = manual.names_table(TREE_RECORD, None)[2:]
        assert without == [
            '| `elections-years handle 1` | `/elections` | "Minimum" | not run | Years |'
        ]

    @pytest.mark.parametrize(
        ("atspi_pages", "shown"),
        [
            ({}, "not run"),
            ({"/elections": {"error": "x"}}, "error"),
            ({"/elections": {"names": []}}, "not found"),
            (
                {
                    "/elections": {
                        "names": [
                            {
                                "control": "elections-years handle 1",
                                "firefox_error": "could not focus",
                            }
                        ]
                    }
                },
                "could not focus",
            ),
            (
                {"/elections": {"names": [{"control": "elections-years handle 1"}]}},
                "none",
            ),
        ],
    )
    def test_the_firefox_column_says_why_there_is_no_name(
        self, atspi_pages: dict[str, Any], shown: str
    ) -> None:
        rows = manual.names_table(TREE_RECORD, {"pages": atspi_pages})[2:]
        assert rows[0].split(" | ")[3] == shown

    def test_an_errored_tree_page_gets_error_rows(self) -> None:
        record = {"pages": {"/states": {"error": "x"}}}
        expected = "| `/states` | `/states` | error |  |  |  |"
        assert manual.chart_table(record)[2:] == [expected]
        assert manual.names_table(record, None)[2:] == [
            "| `/states` | `/states` | error |  |  |"
        ]

    def test_a_pipe_in_a_name_is_escaped(self) -> None:
        assert manual.row(["a|b"]) == "| a\\|b |"


class TestTablesCommand:
    def test_tables_print_from_the_records(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (tmp_path / "keyboard.json").write_text(json.dumps(KEYBOARD_RECORD))
        (tmp_path / "tree.json").write_text(json.dumps(TREE_RECORD))
        assert manual.main(["tables", "--out", str(tmp_path)]) == 0
        out = capsys.readouterr().out
        assert "| `/` | `/` | 14 | yes | 7 | 7 | 0 |" in out
        assert (tmp_path / "tables.md").read_text() == out

    def test_a_missing_record_is_named_and_exits_one(self, tmp_path: Path) -> None:
        text, problems = manual.tables(tmp_path)
        assert problems == [
            f"No keyboard.json in {tmp_path}.",
            f"No tree.json in {tmp_path}.",
        ]
        assert f"No keyboard.json in {tmp_path}." in text
        assert manual.main(["tables", "--out", str(tmp_path)]) == 1

    def test_a_firefox_or_errored_record_is_not_pasteable(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        firefox = KEYBOARD_RECORD | {"meta": {"browser": "firefox"}}
        errored = TREE_RECORD | {"errors": ["tree /states: boom"]}
        (tmp_path / "keyboard.json").write_text(json.dumps(firefox))
        (tmp_path / "tree.json").write_text(json.dumps(errored))
        assert manual.main(["tables", "--out", str(tmp_path)]) == 1
        err = capsys.readouterr().err
        assert "not pasteable: keyboard.json is firefox's, not Chromium's" in err
        assert "not pasteable: tree.json: tree /states: boom" in err

    def test_a_firefox_keyboard_pass_gets_its_own_file(self) -> None:
        assert manual.record_name("keyboard", "chromium") == "keyboard.json"
        assert manual.record_name("keyboard", "firefox") == "keyboard-firefox.json"
        assert manual.record_name("forced", "firefox") == "forced.json"


# --- the command line ----------------------------------------------------------------


class TestCli:
    def test_defaults(self) -> None:
        args = manual.parse_args(["keyboard"])
        assert args.base == audit.DEFAULT_BASE
        assert args.templates == list(manual.TEST_PAGES)
        assert args.interval == 1.0
        assert args.trap_presses == manual.TRAP_PRESSES
        assert args.system_python == "/usr/bin/python3"

    @pytest.mark.parametrize(
        "argv",
        [
            ["keyboard", "--interval", "0.4"],
            ["keyboard", "--templates", "/nope"],
            ["keyboard", "--templates", ""],
            ["keyboard", "--trap-presses", "0"],
            ["tree", "--browser", "firefox"],
            ["all"],
        ],
    )
    def test_impossible_arguments_are_refused(self, argv: list[str]) -> None:
        with pytest.raises(SystemExit):
            manual.parse_args(argv)

    def test_the_keyboard_mode_takes_firefox(self) -> None:
        assert manual.parse_args(["keyboard", "--browser", "firefox"]).browser == (
            "firefox"
        )

    def test_the_e2e_workflow_runs_when_the_tool_changes(self) -> None:
        workflow = yaml.safe_load((REPO / ".github/workflows/e2e.yml").read_text())
        triggers = workflow[True]
        for event in ("pull_request", "push"):
            assert "scripts/a11y_manual.py" in triggers[event]["paths"], event


# --- the copies of dashboard facts (D131(a)) ----------------------------------------


class TestDashboardCopies:
    """Each selector the tool copies from the dashboard, held to its source. The tool
    may not import ``dashboard/`` (D131(a)); this test may. Dash's own menu class
    (``.dash-dropdown-content``) is pinned by the e2e run instead, where a menu that
    does not open is the page's error."""

    source = (SCRIPTS / "a11y_manual.py").read_text()
    components_source = (REPO / "dashboard" / "explore" / "components.py").read_text()

    def test_the_theme_button_ids_are_the_toggles(self) -> None:
        from explore import components

        ids = sorted(components.THEME_BUTTON_IDS.values())
        assert ids == ["theme-auto", "theme-dark", "theme-light"]
        for ident in ids:
            assert f"'{ident}'" in manual.FORCED_JS
        assert 'className=f"theme-icon theme-icon-{value}"' in self.components_source
        assert ".theme-icon" in manual.FORCED_JS

    def test_the_popular_vote_checklist_id_is_the_pages(self) -> None:
        from explore import elections_view

        assert f'"#{elections_view.PV_ID} input"' in self.source

    def test_the_chart_markup_is_the_chart_builders(self) -> None:
        assert 'classes = "chart chart-map" if row.map_ramp else "chart"' in (
            self.components_source
        )
        assert 'title_id = f"{dom}-title"' in self.components_source
        assert 'className="chart-caption"' in self.components_source
        for token in ("figure.chart[id]", "'-title'", "details.chart-caption"):
            assert token in manual.CHARTS_JS

    def test_the_site_ring_is_the_stylesheets(self) -> None:
        css = (REPO / "dashboard" / "explore" / "assets" / "style.css").read_text()
        ring = "outline: 2px solid var(--accent); outline-offset: 2px;"
        assert css.count(ring) >= 4
        assert "var(--accent)" in manual.ACCENT_JS
        site = stop(outline_width="2px", outline_offset="2px")
        assert manual.ring_kind(site, ACCENT) == "site"


# --- driving the modes against scripted pages ---------------------------------------

FACE = "rgb(233, 233, 237)"


class Keyboard:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def press(self, key: str) -> None:
        self.log.append(f"press:{key}")


class Mouse:
    def move(self, x: float, y: float) -> None:
        pass

    def click(self, x: float, y: float) -> None:
        pass


class ScriptedPage(FakePage):
    """A page answering the tool's scripts from what it was given."""

    def __init__(
        self, events: Events, browser: ScriptedBrowser, theme: str | None = None
    ) -> None:
        super().__init__(events, browser.opted)
        self.browser = browser
        self.theme = theme
        self.keyboard = Keyboard(events.log)
        self.mouse = Mouse()
        self.selected = "auto"
        self.url = ""

    def goto(self, url: str, **_: Any) -> None:
        super().goto(url)
        self.url = url

    def get_attribute(self, selector: str, name: str) -> str | None:
        if self.browser.theme_attr is not None:
            return self.browser.theme_attr
        return self.theme

    def bring_to_front(self) -> None:
        pass

    def click(self, selector: str) -> None:
        self.events.log.append(f"click:{selector}")
        self.selected = selector.removeprefix("#theme-")

    def focus(self, selector: str) -> None:
        self.events.log.append(f"focus:{selector}")

    def wait_for_selector(self, selector: str, **_: Any) -> None:
        if not self.browser.menus_open:
            raise TimeoutError(f"waiting for {selector}")

    def evaluate(self, script: str, *args: Any) -> Any:
        if script == manual.LABELS_JS:
            return [dict(c) for c in self.browser.labels]
        if script == manual.FOCUS_TARGET_JS:
            return self.browser.focusable
        if script == manual.FORCED_JS:
            return self.forced_state()
        if script == manual.DROPDOWNS_JS:
            return self.browser.dropdowns
        if script == manual.FOCUS_JS:
            return None
        return super().evaluate(script, *args)

    def forced_state(self) -> dict[str, Any]:
        return {
            "system": {"ButtonFace": FACE},
            "forced": True,
            "dark": False,
            "buttons": [
                {
                    "id": f"theme-{c}",
                    "pressed": "true" if c == self.selected else "false",
                    "face": self.browser.face,
                    "border": "solid 2px",
                    "border_color": "rgb(143, 143, 157)",
                    "icon": "rgb(0, 0, 0)",
                    "focused": False,
                    "hovered": False,
                    "outline": "solid 2px",
                }
                for c in ("dark", "auto", "light")
            ],
        }


class ScriptedContext(FakeContext):
    def new_page(self) -> ScriptedPage:
        assert isinstance(self.browser, ScriptedBrowser)
        pinned = [t for t in audit.THEMES if audit.theme_init_script(t) in self.scripts]
        theme = pinned[0] if pinned else None
        return ScriptedPage(self.browser.events, self.browser, theme)


class ScriptedBrowser(FakeBrowser):
    def __init__(self, **given: Any) -> None:
        super().__init__(given.pop("opted", "1"))
        self.theme_attr: str | None = given.pop("theme_attr", None)
        self.labels: list[dict[str, Any]] = given.pop("labels", [])
        self.focusable: bool = given.pop("focusable", True)
        self.face: str = given.pop("face", FACE)
        self.dropdowns: list[str] = given.pop("dropdowns", [])
        self.menus_open: bool = given.pop("menus_open", True)
        assert not given, given

    def new_context(self, **options: Any) -> ScriptedContext:
        context = ScriptedContext(self, options)
        self.contexts.append(context)
        return context


def run_mode(mode: str, browser: FakeBrowser, templates: list[str], **kw: Any) -> Any:
    return manual.run(
        mode,
        browser,
        "http://h",
        templates=templates,
        pacer=FakePacer(browser.events),
        **kw,
    )


class TestForcedMode:
    def test_each_selection_is_measured_in_an_auto_forced_context(self) -> None:
        browser = ScriptedBrowser()
        record = run_mode("forced", browser, ["/"])
        assert record["errors"] == []
        assert [c.options.get("color_scheme") for c in browser.contexts] == [
            "light",
            "dark",
        ]
        for context in browser.contexts:
            assert context.options["forced_colors"] == "active"
            assert context.scripts == [audit.OPT_OUT_INIT_SCRIPT]
        page = record["pages"]["/"]["light"]
        assert page["visit"]["applied_theme"] is None
        assert list(page["selections"]) == ["dark", "auto", "light"]
        for choice, measured in page["selections"].items():
            assert measured["selected"] == [f"theme-{choice}"]
            assert (measured["border_contrast"], measured["icon_min"]) == (2.63, 17.34)
        clicks = [e for e in browser.events.log if e.startswith("click:")]
        assert (
            clicks
            == ["click:#theme-dark", "click:#theme-auto", "click:#theme-light"] * 2
        )
        assert page["focus"] == dict.fromkeys(
            ("theme-dark", "theme-auto", "theme-light"), "solid 2px"
        )

    def test_a_transparent_face_is_the_pages_error(self) -> None:
        record = run_mode("forced", ScriptedBrowser(face="rgba(0, 0, 0, 0)"), ["/"])
        assert record["pages"]["/"]["light"] == {
            "error": "a color that is not opaque: 'rgba(0, 0, 0, 0)'"
        }
        assert len(record["errors"]) == 2

    def test_a_pinned_theme_fails_the_auto_visit(self) -> None:
        record = run_mode("forced", ScriptedBrowser(theme_attr="light"), ["/"])
        assert record["pages"]["/"]["light"] == {
            "error": "theme auto requested, light applied"
        }


SLIDER = {"control": "elections-years handle 1", "kind": "slider", "index": 0}
TREE_JSON = json.dumps(
    {"role": "document web", "children": [{"role": "heading", "level": "1"}]}
)


def helper(
    monkeypatch: pytest.MonkeyPatch, answers: dict[str, list[Done]]
) -> list[list[str]]:
    """Fakes the helper: ``answers`` maps ``tree``/``focused`` to the outcomes it
    gives, in turn (the last repeating)."""
    seen: list[list[str]] = []
    given = {k: list(v) for k, v in answers.items()}

    def fake_run(command: list[str], **_: Any) -> Done:
        seen.append(command)
        queue = given["focused" if "--focused" in command else "tree"]
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(manual.subprocess, "run", fake_run)
    return seen


FOCUSED = Done(0, json.dumps({"focused": [{"name": "frame"}, {"name": "Minimum"}]}))
NO_DOCUMENT = Done(4, '{"error": "no-document", "applications": []}')
PY = "/usr/bin/python3"


class TestAtspiMode:
    def test_each_control_is_read_by_url_after_focus_landed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen = helper(monkeypatch, {"tree": [Done(0, TREE_JSON)], "focused": [FOCUSED]})
        browser = ScriptedBrowser(labels=[SLIDER])
        record = run_mode("atspi", browser, ["/elections"], system_python=PY)
        assert record["errors"] == []
        url = "http://h/elections"
        base = [PY, "-I", str(manual.DUMP_SCRIPT), "--url", url]
        assert seen == [base, [*base, "--focused"]]
        page = record["pages"]["/elections"]
        assert page["headings"] == [{"level": "1", "name": ""}]
        assert page["names"][0]["firefox"] == "Minimum"

    def test_a_control_focus_did_not_land_on_is_not_read(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen = helper(monkeypatch, {"tree": [Done(0, TREE_JSON)], "focused": [FOCUSED]})
        browser = ScriptedBrowser(labels=[SLIDER], focusable=False)
        record = run_mode("atspi", browser, ["/elections"], system_python=PY)
        (control,) = record["pages"]["/elections"]["names"]
        assert control["firefox_error"] == manual.CANNOT_FOCUS
        assert "firefox" not in control
        assert not any("--focused" in c for c in seen)

    def test_a_later_pages_failure_is_that_pages_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        tree = Done(0, TREE_JSON)
        helper(monkeypatch, {"tree": [tree, NO_DOCUMENT, tree], "focused": [FOCUSED]})
        record = run_mode(
            "atspi", ScriptedBrowser(), ["/", "/elections", "/states"], system_python=PY
        )
        assert record["pages"]["/elections"] == {"error": manual.PAGE_NO_DOCUMENT}
        assert "error" not in record["pages"]["/"]
        assert "error" not in record["pages"]["/states"]
        assert record["errors"] == [f"atspi /elections: {manual.PAGE_NO_DOCUMENT}"]

    def test_a_later_pages_timeout_has_its_own_message(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls = 0

        def fake_run(command: list[str], **_: Any) -> Done:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise subprocess.TimeoutExpired(command, 120)
            return Done(0, TREE_JSON)

        monkeypatch.setattr(manual.subprocess, "run", fake_run)
        record = run_mode(
            "atspi", ScriptedBrowser(), ["/", "/states"], system_python=PY
        )
        assert record["pages"]["/states"] == {
            "error": "the AT-SPI helper gave no answer in 120 s"
        }

    def test_a_first_page_walk_error_is_that_pages_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        walk = Done(5, '{"error": "walk", "detail": "gone"}')
        helper(monkeypatch, {"tree": [walk, Done(0, TREE_JSON)], "focused": [FOCUSED]})
        record = run_mode(
            "atspi", ScriptedBrowser(), ["/", "/states"], system_python=PY
        )
        assert record["pages"]["/"] == {"error": "the AT-SPI helper failed (walk)"}
        assert "error" not in record["pages"]["/states"]

    def test_once_a_tree_is_read_firefox_missing_is_a_pages_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        tree = Done(0, TREE_JSON)
        broken = Done(5, '{"error": "walk"}')
        helper(monkeypatch, {"tree": [tree, NO_DOCUMENT], "focused": [broken]})
        browser = ScriptedBrowser(labels=[SLIDER])
        record = run_mode("atspi", browser, ["/elections", "/states"], system_python=PY)
        assert record["pages"]["/elections"] == {
            "error": "the AT-SPI helper failed (walk)"
        }
        assert record["pages"]["/states"] == {"error": manual.PAGE_NO_DOCUMENT}

    def test_firefox_missing_at_the_first_page_stops_the_run(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        helper(monkeypatch, {"tree": [NO_DOCUMENT], "focused": [FOCUSED]})
        with pytest.raises(manual.CouldNotStart) as caught:
            run_mode("atspi", ScriptedBrowser(), ["/", "/states"], system_python=PY)
        assert str(caught.value) == manual.NO_FIREFOX

    def test_the_session_lets_a_start_failure_through(self) -> None:
        browser = FakeBrowser()
        session = manual.Session(browser, "http://h", FakePacer(browser.events))

        def work() -> None:
            raise manual.CouldNotStart("no bus")

        with pytest.raises(manual.CouldNotStart):
            session.check("atspi /", {}, "/", work)
        assert session.errors == []


class TestKeyboardChecks:
    def test_a_control_focus_did_not_land_on_is_never_moved(self) -> None:
        page = ScriptedPage(Events(), ScriptedBrowser(focusable=False))
        result = manual.leave(page, "input[type=radio]:checked", 0, "Tab")
        assert result == {"key": "Tab", "focused_target": False, "moved": False}
        assert "press:Tab" not in page.events.log

    def test_a_menu_that_does_not_open_is_the_pages_error(self) -> None:
        page = ScriptedPage(
            Events(), ScriptedBrowser(dropdowns=["election-state"], menus_open=False)
        )
        with pytest.raises(
            manual.PageError, match="election-state's menu did not open"
        ):
            manual.dropdown_traps(page, 3)


# --- launching, and the command line's plumbing ---------------------------------------


class FakeLauncher:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.launched: list[dict[str, Any]] = []

    def launch(self, **options: Any) -> Any:
        if self.error:
            raise self.error
        self.launched.append(options)
        return FakeBrowser()


class FakePlaywright:
    def __init__(self, error: Exception | None = None) -> None:
        self.chromium = FakeLauncher(error)
        self.firefox = FakeLauncher(error)

    def __enter__(self) -> FakePlaywright:
        return self

    def __exit__(self, *_: Any) -> None:
        pass


class TestLaunch:
    def test_a_browser_that_will_not_launch_is_one_message(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        tmp_path: Path,
    ) -> None:
        error = manual.PlaywrightError("Executable doesn't exist at /x/firefox")
        monkeypatch.setattr(manual, "sync_playwright", lambda: FakePlaywright(error))
        assert manual.main(["forced", "--out", str(tmp_path)]) == 2
        err = capsys.readouterr().err
        assert err == (
            "Playwright could not launch firefox: Executable doesn't exist at"
            " /x/firefox. Install it with `uv run playwright install firefox`, and run"
            " atspi on a desktop with an X or XWayland display.\n"
        )
        assert "Traceback" not in err


class TestPlumbing:
    def test_the_command_line_reaches_the_run(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        got: dict[str, Any] = {}

        def fake_run(mode: str, browser: Any, base: str, **kw: Any) -> dict[str, Any]:
            got.update(kw, mode=mode, base=base)
            return {"meta": {}, "errors": [], "pages": {}}

        playwright = FakePlaywright()
        monkeypatch.setattr(manual, "sync_playwright", lambda: playwright)
        monkeypatch.setattr(manual, "run", fake_run)
        argv = ["keyboard", "--browser", "firefox", "--interval", "2.5"]
        argv += ["--templates", "/", "--trap-presses", "7", "--base", "http://b"]
        argv += ["--system-python", "/opt/py", "--out", str(tmp_path)]
        assert manual.main(argv) == 0
        assert got == {
            "mode": "keyboard",
            "base": "http://b",
            "templates": ["/"],
            "interval": 2.5,
            "trap_presses": 7,
            "system_python": "/opt/py",
        }
        assert playwright.firefox.launched == [{}]
        assert (tmp_path / "keyboard-firefox.json").exists()
        assert not (tmp_path / "keyboard.json").exists()

    def test_the_run_paces_with_the_interval_it_was_given(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        browser = FakeBrowser()
        built: list[float] = []

        class RecordingPacer:
            def __init__(self, interval: float) -> None:
                built.append(interval)
                self.interval = interval

            def wait(self) -> None:
                browser.events.log.append("wait")

        monkeypatch.setattr(audit, "Pacer", RecordingPacer)
        record = manual.run(
            "reflow", browser, "http://h", templates=["/"], interval=2.0
        )
        assert built == [2.0]
        assert record["meta"]["interval"] == 2.0
        log = browser.events.log
        loads = [i for i, e in enumerate(log) if e.startswith("goto:")]
        assert loads and all(log[i - 1] == "wait" for i in loads)


class TestOpaqueColors:
    def test_a_color_that_is_not_opaque_is_refused(self) -> None:
        with pytest.raises(ValueError, match="not opaque"):
            manual.parse_rgb("rgba(0, 0, 0, 0)")
        assert manual.parse_rgb("rgba(1, 2, 3, 1)") == (1.0, 2.0, 3.0)


class TestDumpScriptOnItsPython:
    def test_it_parses_as_python_3_10(self) -> None:
        source = (SCRIPTS / "a11y_atspi_dump.py").read_text()
        ast.parse(source, feature_version=(3, 10))

    def test_an_error_mid_walk_is_reported_not_raised(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        dump = _load("a11y_atspi_dump")

        class Gone:
            def get_role_name(self) -> str:
                return "application"

            def get_child_count(self) -> int:
                raise RuntimeError("the node went away")

        class Desktop:
            def get_child_count(self) -> int:
                return 1

            def get_child_at_index(self, index: int) -> Gone:
                return Gone()

        class Api:
            @staticmethod
            def get_desktop(index: int) -> Desktop:
                return Desktop()

        monkeypatch.setattr(dump, "atspi", lambda: Api)
        with pytest.raises(SystemExit) as caught:
            dump.main(["--url", "http://h/"])
        assert caught.value.code == 5
        assert json.loads(capsys.readouterr().out) == {
            "error": "walk",
            "detail": "the node went away",
        }


# --- the acceptance gate's mutation survivors, pinned --------------------------------


class FocusSequencePage:
    """A page whose focused element follows ``keys``: a FOCUS_JS read after ``n`` key
    presses returns ``keys[n]`` (None past the end, as when focus leaves the page, or a
    fresh stop each time with ``repeat_last``)."""

    def __init__(self, keys: list[str | None], repeat_last: bool = False) -> None:
        self.keys = keys
        self.repeat_last = repeat_last
        self.keyboard = self
        self.mouse = Mouse()
        self.pressed: list[str] = []

    def press(self, key: str) -> None:
        self.pressed.append(key)

    def wait_for_timeout(self, ms: float) -> None:
        pass

    def stop(self) -> dict[str, Any] | None:
        n = len(self.pressed)
        if n < len(self.keys):
            key: str | None = self.keys[n]
        elif self.repeat_last:
            key = f"k{n}"
        else:
            key = None
        if key is None:
            return None
        return {
            "key": key,
            "tag": "a",
            "id": key,
            "role": None,
            "text": key,
            "in_menu": False,
            "aria_hidden": False,
            "focus_visible": True,
            "outline_style": "auto",
            "outline_width": "1px",
            "outline_offset": "0px",
            "outline_color": ACCENT,
        }

    def evaluate(self, script: str, *args: Any) -> Any:
        if script == manual.FOCUS_JS:
            return self.stop()
        if script == manual.FOCUS_TARGET_JS:
            return True
        if script == manual.ACCENT_JS:
            return ACCENT
        if script in (manual.SLIDER_COUNT_JS,):
            return 0
        if script == manual.DROPDOWNS_JS:
            return []
        return None

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(0)


class TestWalk:
    def test_focus_leaving_the_page_is_the_end(self) -> None:
        stops, end = manual.walk(
            FocusSequencePage(["start", "a", "b", None]), "Tab", 10
        )
        assert ([s["key"] for s in stops], end) == (["a", "b"], "end")

    def test_coming_back_to_the_first_stop_is_wrapped(self) -> None:
        _, end = manual.walk(FocusSequencePage(["start", "a", "b", "a"]), "Tab", 10)
        assert end == "wrapped"

    def test_repeating_another_stop_is_a_repeat(self) -> None:
        stops, end = manual.walk(FocusSequencePage(["start", "a", "b", "b"]), "Tab", 10)
        assert ([s["key"] for s in stops], end) == (["a", "b"], "repeat")

    def test_a_walk_that_never_ends_stops_at_the_limit(self) -> None:
        page = FocusSequencePage([], repeat_last=True)
        stops, end = manual.walk(page, "Tab", 3)
        assert (len(stops), end) == (3, "limit")

    def test_a_page_whose_walk_hits_the_limit_does_not_reach_its_end(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(manual, "WALK_LIMIT", 3)
        browser = FakeBrowser()
        session = manual.Session(browser, "http://h", FakePacer(browser.events))
        page = FocusSequencePage([], repeat_last=True)

        class OnePage:
            def __init__(self, *_: Any, **__: Any) -> None:
                pass

            def __enter__(self) -> FocusSequencePage:
                return page

            def __exit__(self, *_: Any) -> None:
                pass

        monkeypatch.setattr(session, "page", OnePage)
        monkeypatch.setattr(session, "visit", lambda *a, **k: {"rendered": "data"})
        result = manual.keyboard_page(session, "/", "/", "light", 3)
        assert result["end"] == "limit"
        assert result["reaches_end"] is False


class TestLeave:
    def test_focus_that_stays_put_has_not_moved(self) -> None:
        # Read before the press (keys[0]), then after it (keys[1]).
        result = manual.leave(FocusSequencePage(["a", "a"]), "#x", 0, "Tab")
        assert (result["focused_target"], result["moved"]) == (True, False)

    def test_focus_that_changes_or_leaves_has_moved(self) -> None:
        sequences: list[list[str | None]] = [["a", "b"], ["a", None]]
        for keys in sequences:
            page = FocusSequencePage(keys)
            assert manual.leave(page, "#x", 0, "Tab")["moved"] is True, keys


class TestVisitState:
    def test_a_page_not_in_its_expected_state_is_an_error(self) -> None:
        browser = FakeBrowser()
        session = manual.Session(browser, "http://h", FakePacer(browser.events))
        page = FakePage(browser.events, "1")  # renders data: no not-found marker
        with pytest.raises(manual.PageError, match="expected not-found, rendered data"):
            session.visit(page, audit.NOT_FOUND_404_PATH, audit.UNKNOWN_PATH, "light")


class TestAtspiLaunch:
    def test_firefox_is_launched_on_the_desktop_with_accessibility_on(self) -> None:
        playwright = FakePlaywright()
        manual.launch(playwright, "atspi", "firefox")
        (options,) = playwright.firefox.launched
        assert options["headless"] is False
        assert options["env"]["GNOME_ACCESSIBILITY"] == "1"
        assert options["firefox_user_prefs"] == {"accessibility.force_disabled": -1}
        assert playwright.chromium.launched == []


class TestTablesSurvivors:
    def test_a_firefox_tree_record_is_not_pasteable(self) -> None:
        tree = TREE_RECORD | {"meta": {"browser": "firefox"}}
        _, problems = manual.tables_from(KEYBOARD_RECORD, tree, None)
        assert problems == ["tree.json is firefox's, not Chromium's"]

    def test_an_atspi_record_with_errors_is_not_pasteable(self) -> None:
        atspi = {"meta": {"browser": "firefox"}, "errors": ["atspi /: x"], "pages": {}}
        _, problems = manual.tables_from(KEYBOARD_RECORD, TREE_RECORD, atspi)
        assert problems == ["atspi.json: atspi /: x"]

    def test_a_dark_theme_error_alone_gives_an_error_row(self) -> None:
        record = {
            "pages": {
                "/": {
                    "light": keyboard_page(14, {"site": 7, "browser": 7}),
                    "dark": {"error": "x"},
                }
            }
        }
        assert manual.keyboard_table(record)[2] == "| `/` | `/` | error |  |  |  |  |"

    def test_a_chart_not_named_by_its_title_says_so(self) -> None:
        pages: Any = TREE_RECORD["pages"]
        chart = pages["/elections"]["charts"][0] | {"figure_named": False}
        record = {"pages": {"/elections": {"charts": [chart], "names": []}}}
        row = manual.chart_table(record)[2]
        assert row.split(" | ")[2] == (
            'not exposed (title "Candidates with electoral votes in each election")'
        )

    def test_a_color_that_is_not_rgb_is_refused(self) -> None:
        with pytest.raises(ValueError, match="not a color"):
            manual.parse_rgb("hsl(10, 20, 30)")


class TestRunErrorsExitOne:
    def test_a_record_with_errors_exits_one_and_names_them(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(manual, "sync_playwright", lambda: FakePlaywright())
        monkeypatch.setattr(
            manual,
            "run",
            lambda *a, **k: {"meta": {}, "errors": ["reflow /: boom"], "pages": {}},
        )
        assert manual.main(["reflow", "--out", str(tmp_path)]) == 1
        assert "error: reflow /: boom" in capsys.readouterr().err
        assert (tmp_path / "reflow.json").exists()


class TestDumpNodeError:
    def test_a_node_that_cannot_be_read_is_recorded_in_the_tree(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        dump = _load("a11y_atspi_dump")

        class States:
            def get_states(self) -> list[Any]:
                return []

        class Acc:
            def __init__(
                self, role: str, kids: list[Any], url: str | None = None
            ) -> None:
                self.role, self.kids, self.url = role, kids, url

            def get_role_name(self) -> str:
                return self.role

            def get_name(self) -> str:
                return self.role

            def get_state_set(self) -> States:
                return States()

            def get_attributes(self) -> dict[str, str]:
                return {}

            def get_child_count(self) -> int:
                return len(self.kids)

            def get_child_at_index(self, index: int) -> Any:
                return self.kids[index]

        class Broken(Acc):
            def get_role_name(self) -> str:
                raise RuntimeError("defunct")

        document = Acc("document web", [Broken("x", [])], url="http://h/")
        desktop = Acc("desktop", [Acc("application", [document])])

        class Document:
            @staticmethod
            def get_document_attribute_value(acc: Acc, name: str) -> str | None:
                return acc.url

        class Api:
            StateType = int

            @staticmethod
            def get_desktop(index: int) -> Acc:
                return desktop

        Api.Document = Document  # type: ignore[attr-defined]
        monkeypatch.setattr(dump, "atspi", lambda: Api)
        dump.main(["--url", "http://h/"])
        tree = json.loads(capsys.readouterr().out)
        assert tree["role"] == "document web"
        assert tree["children"] == [{"error": "defunct"}]
