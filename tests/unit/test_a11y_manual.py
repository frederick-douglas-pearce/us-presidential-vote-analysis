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
        "attribute", ["new_context", "launch_persistent_context", "goto"]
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
    interval = 1.0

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
            "interval": 1.0,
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


class TestAtspiPreflight:
    def test_no_desktop_session_is_named(self) -> None:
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
            (FileNotFoundError(), "No system Python at /usr/bin/python3"),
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
        if not isinstance(outcome, Done) or outcome.returncode != 4:
            assert text.endswith(manual.NEEDS)

    def test_firefox_missing_from_the_bus_is_named(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        answer(monkeypatch, Done(4, '{"error": "no-document", "applications": []}'))
        with pytest.raises(manual.CouldNotStart) as caught:
            manual.run_dump("/usr/bin/python3", "--url", "http://h/")
        assert str(caught.value) == manual.NO_FIREFOX

    def test_the_command_line_exits_two_with_the_message(
        self, capsys: pytest.CaptureFixture[str], tmp_path: Path
    ) -> None:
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


KEYBOARD_RECORD = {
    "pages": {
        "/": {
            theme: keyboard_page(14, {"site": 7, "browser": 7})
            for theme in ("light", "dark")
        },
        audit.NOT_FOUND_404_PATH: {
            theme: keyboard_page(9, {"site": 7, "browser": 2})
            for theme in ("light", "dark")
        },
    }
}
TREE_RECORD = {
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
    }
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
        text, status = manual.tables(tmp_path)
        assert status == 1
        assert f"No keyboard.json in {tmp_path}." in text
        assert f"No tree.json in {tmp_path}." in text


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
