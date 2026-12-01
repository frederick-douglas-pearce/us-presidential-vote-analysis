"""The on-demand accessibility audit, ``scripts/a11y_audit.py`` (#515).

Offline: fakes stand in for the browser. The tool copies its facts rather than importing
the dashboard (it audits the deployed site), so these tests pin each copy to its source,
and pin the tool's page table to the pages the dashboard registers: a page added
without the tool covering it fails here (owner ruling at #515's plan gate). Its opt-out
copy is checked with the other scripts' in ``test_dashboard_analytics.TestCopies``.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import urlsplit

import dash
import pytest
import yaml
from dash._pages import _path_to_page

from explore import app as appmod
from explore import components, config
from tests.dashboard_fixtures import RECORDED_FILES

REPO = Path(__file__).resolve().parents[2]
PAGES_DIR = REPO / "dashboard" / "explore" / "pages"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "a11y_audit", REPO / "scripts" / "a11y_audit.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["a11y_audit"] = module
    spec.loader.exec_module(module)
    return module


tool = _load()


def real_pages() -> dict[str, dict[str, Any]]:
    """The dashboard's own pages: other tests register fake ones and serve.py adds
    e2e-only pages, none of which is under ``pages.``."""
    return {
        p["module"]: p
        for p in dash.page_registry.values()
        if p["module"].startswith("pages.")
    }


def module_of(name: str) -> ModuleType:
    """A page's own module, as Dash imported it. Never ``import_module`` under another
    name: a second import registers the page a second time."""
    return sys.modules[name]


def template_of(page: dict[str, Any]) -> str:
    return str(page.get("path_template") or page["path"])


# --- the copies -----------------------------------------------------------------------


class TestCopies:
    def test_the_host_is_the_dashboards(self) -> None:
        assert tool.CANONICAL_HOST == config.CANONICAL_HOST
        assert f"https://{config.CANONICAL_HOST}" == tool.DEFAULT_BASE

    def test_the_theme_key_and_choices_are_the_apps(self) -> None:
        assert tool.THEME_STORAGE_KEY == appmod.THEME_STORAGE_KEY
        assert set(tool.THEMES) == set(appmod.THEME_EXPLICIT)

    def test_the_focus_target_is_the_theme_toggles_light_button(self) -> None:
        assert f"#{components.THEME_BUTTON_IDS['light']}" == tool.THEME_FOCUS_TARGET

    def test_the_degraded_selector_is_the_unavailable_state(self) -> None:
        props = components.unavailable().to_plotly_json()["props"]
        assert f"#{props['id']}" == tool.UNAVAILABLE

    def test_every_not_found_state_matches_the_not_found_selector(self) -> None:
        suffix = re.fullmatch(r'\[id\$="(.+)"\]', tool.NOT_FOUND)
        assert suffix is not None
        pages = real_pages()
        with_state = {m for m in pages if hasattr(module_of(m), "NOT_FOUND_ID")}
        # Every validated (templated) page has one, and so does the custom 404 page.
        assert with_state == {m for m, p in pages.items() if "<" in template_of(p)} | {
            "pages.not_found_404"
        }
        ids = [module_of(m).NOT_FOUND_ID for m in with_state]
        assert all(i.endswith(suffix.group(1)) for i in ids), ids

    def test_each_templates_success_marker_is_the_one_its_page_registers(
        self,
    ) -> None:
        """The registry's ``success`` id, which the dashboard itself waits on; the
        custom 404 page registers none, so its own not-found id stands in."""
        by_template = {template_of(p): p for p in real_pages().values()}
        for template, spec in tool.TEMPLATES.items():
            page = by_template[template]
            if template == tool.NOT_FOUND_404_PATH:
                assert page.get("success") is None
                expected = module_of(page["module"]).NOT_FOUND_ID
            else:
                expected = page["success"]
            assert f"#{expected}" == spec.success, template

    def test_the_theme_attribute_is_the_one_the_head_script_sets(self) -> None:
        assert (
            f'setAttribute("{tool.THEME_ATTRIBUTE}", saved)' in appmod.THEME_HEAD_SCRIPT
        )

    def test_the_recorded_values_are_the_fixtures(self) -> None:
        years = {
            int(m.group(1))
            for path in RECORDED_FILES
            if (m := re.fullmatch(r"/v1/elections/(\d{4})", path))
        }
        states = {
            m.group(1)
            for path in RECORDED_FILES
            if (m := re.fullmatch(r"/v1/states/([A-Z]{2})", path))
        }
        assert set(tool.RECORDED_YEARS) == years
        assert set(tool.RECORDED_STATES) == states
        assert f"/v1/candidates/{tool.RECORDED_CANDIDATE}" in RECORDED_FILES


# --- coverage: every registered page, and the router decides --------------------------


class TestCoverage:
    def test_the_real_pages_are_the_pages_directory(self) -> None:
        stems = {p.stem for p in PAGES_DIR.glob("*.py") if p.stem != "__init__"}
        assert {m.removeprefix("pages.") for m in real_pages()} == stems

    def test_the_tool_covers_every_registered_page(self) -> None:
        """Both directions: a new page (#519's statement, say) fails until the tool
        audits it, and so does a retired one the tool still lists."""
        assert set(tool.TEMPLATES) == {template_of(p) for p in real_pages().values()}

    @pytest.mark.parametrize(
        ("template", "path"),
        [(t, p) for t, spec in tool.TEMPLATES.items() for p in spec.paths],
    )
    def test_each_path_routes_to_its_page(self, template: str, path: str) -> None:
        """Dash's router decides, never a pattern (#465: the overview's ``<year>``
        would otherwise claim ``/election/2016/states``)."""
        page, _ = _path_to_page(appmod.router_key(path))
        if template == tool.NOT_FOUND_404_PATH:
            # The custom 404 page is what Dash serves for a path no page matches.
            assert page == {}
        else:
            assert template_of(page) == template

    def test_every_validated_template_audits_one_not_found_state(self) -> None:
        for template, spec in tool.TEMPLATES.items():
            not_found = [p for p in spec.paths if p in tool.NOT_FOUND_PATHS]
            if template == tool.NOT_FOUND_404_PATH:
                assert spec.paths == (tool.UNKNOWN_PATH,)
                assert not_found == [tool.UNKNOWN_PATH]
            else:
                # Every template audits at least one page rendered from data, so no
                # template is covered by its not-found state alone.
                assert len(spec.paths) > len(not_found), template
                assert len(not_found) == ("<" in template), template

    def test_the_not_found_paths_are_all_representative(self) -> None:
        assert tool.NOT_FOUND_PATHS <= tool.REPRESENTATIVE_PATHS

    def test_the_plan_is_every_representative_path_then_the_sample(self) -> None:
        sample = [("/election/<year>", "/election/1828")]
        planned = tool.plan_paths(sample)
        table = [(t, p) for t, spec in tool.TEMPLATES.items() for p in spec.paths]
        assert planned == table + sample
        assert {t for t, _ in tool.plan_paths([])} == set(tool.TEMPLATES)

    @pytest.mark.parametrize(
        ("path", "expected"),
        [
            ("/election/2016", "data"),
            ("/privacy", "data"),
            ("/election/1825", "not-found"),
            ("/no-such-page", "not-found"),
            ("/election/1828", None),
        ],
    )
    def test_each_path_has_its_expected_state(
        self, path: str, expected: str | None
    ) -> None:
        assert tool.expected_state(path) == expected

    def test_the_e2e_workflow_runs_when_the_script_changes(self) -> None:
        workflow = yaml.safe_load((REPO / ".github/workflows/e2e.yml").read_text())
        # PyYAML reads the bare key ``on`` as True.
        triggers = workflow[True]
        for event in ("pull_request", "push"):
            assert "scripts/a11y_audit.py" in triggers[event]["paths"], event


# --- the logic ------------------------------------------------------------------------


def violation(rule: str, tags: list[str], nodes: int = 1) -> dict[str, Any]:
    return {
        "id": rule,
        "impact": "serious",
        "help": "h",
        "helpUrl": "u",
        "tags": tags,
        "nodes": [{"target": ["#a", "b"], "html": "x" * 400, "failureSummary": "s"}]
        * nodes,
    }


class TestPartition:
    def test_a_level_tag_is_conformance_and_the_rest_best_practice(self) -> None:
        conformance, best = tool.partition(
            [
                violation("color-contrast", ["cat.color", "wcag2aa", "wcag143"]),
                violation("target-size", ["wcag22aa", "wcag258"]),
                violation("region", ["cat.keyboard", "best-practice"]),
            ]
        )
        assert [v["id"] for v in conformance] == ["color-contrast", "target-size"]
        assert [v["id"] for v in best] == ["region"]

    def test_a_success_criterion_tag_alone_is_not_conformance(self) -> None:
        """``wcag143`` names a criterion, not a level in the audited set: no prefix
        test may count it."""
        conformance, best = tool.partition([violation("r", ["wcag143", "wcag2aaa"])])
        assert conformance == []
        assert [v["id"] for v in best] == ["r"]

    def test_nodes_are_flattened_and_trimmed(self) -> None:
        (record,), _ = tool.partition([violation("r", ["wcag2a"])])
        assert record["nodes"] == [
            {"target": "#a b", "html": "x" * 300, "summary": "s"}
        ]


class TestTemplates:
    @pytest.mark.parametrize(
        ("path", "template"),
        [
            ("/", "/"),
            ("/elections", "/elections"),
            ("/elections/majority", "/elections/majority"),
            ("/election/1860", "/election/<year>"),
            ("/election/1860/states", "/election/<year>/states"),
            ("/state/GA/elections", "/state/<usps>/elections"),
            ("/candidate/abraham-lincoln", "/candidate/<slug>"),
            ("/election/1860/nope", None),
            ("/elsewhere", None),
        ],
    )
    def test_a_path_is_classified_by_a_full_match(
        self, path: str, template: str | None
    ) -> None:
        assert tool.classify(path) == template

    def test_a_variable_matches_one_segment(self) -> None:
        pattern = tool.template_pattern("/state/<usps>/per-capita")
        assert pattern.match("/state/TX/per-capita")
        assert not pattern.match("/state/TX/x/per-capita")
        assert not pattern.match("/state//per-capita")


SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://explore.us-presidential-election-center.org/</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/election/1824</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/election/1828</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/election/1832</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/election/1836</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/state/OH</loc></url>
<url><loc>https://explore.us-presidential-election-center.org/new-page</loc></url>
<url><loc>https://elsewhere.example/state/OH?a=1&amp;b=2</loc></url>
</urlset>"""


class TestSitemap:
    def test_locs_are_taken_as_paths_on_the_canonical_host(self) -> None:
        paths, errors = tool.sitemap_paths(SITEMAP)
        assert paths[:2] == ["/", "/election/1824"]
        assert len(paths) == 7
        assert errors == [
            "sitemap loc off the canonical host: "
            "https://elsewhere.example/state/OH?a=1&amp;b=2"
        ]

    def test_the_sample_is_per_template_seeded_and_skips_representative_paths(
        self,
    ) -> None:
        paths, _ = tool.sitemap_paths(SITEMAP)
        chosen, errors = tool.sample_sitemap(paths, 2, seed=7)
        again, _ = tool.sample_sitemap(paths, 2, seed=7)
        assert chosen == again
        years = [p for t, p in chosen if t == "/election/<year>"]
        assert len(years) == 2
        assert set(years) <= {"/election/1828", "/election/1832", "/election/1836"}
        assert ("/state/<usps>", "/state/OH") in chosen
        # Representative paths are audited anyway, so never sampled.
        assert all(p not in {"/", "/election/1824"} for _, p in chosen)
        assert errors == [
            "unclassified: the site has a page the tool does not cover: /new-page"
        ]

    def test_a_different_seed_can_choose_differently(self) -> None:
        paths = [f"/election/{y}" for y in range(1828, 1900, 4)]
        picks = {tuple(tool.sample_sitemap(paths, 2, seed=s)[0]) for s in range(10)}
        assert len(picks) > 1

    def test_sample_zero_chooses_nothing(self) -> None:
        paths, _ = tool.sitemap_paths(SITEMAP)
        assert tool.sample_sitemap(paths, 0, seed=0)[0] == []


class TestPacing:
    def test_loads_are_held_an_interval_apart(self) -> None:
        now = [100.0]
        slept: list[float] = []

        def sleep(seconds: float) -> None:
            slept.append(seconds)
            now[0] += seconds

        pacer = tool.Pacer(1.0, clock=lambda: now[0], sleep=sleep)
        pacer.wait()
        now[0] += 0.25
        pacer.wait()
        # Measured from the start the sleep ended on, not the call before it.
        now[0] += 0.5
        pacer.wait()
        now[0] += 2.0
        pacer.wait()
        assert slept == [pytest.approx(0.75), pytest.approx(0.5)]

    def test_an_interval_below_the_floor_is_refused(self) -> None:
        with pytest.raises(ValueError, match="at least 0.5"):
            tool.Pacer(0.4)
        with pytest.raises(SystemExit):
            tool.parse_args(["--interval", "0.4"])

    def test_the_default_stays_well_below_the_load_knee(self) -> None:
        """1 load/s by default, well below the 2.5 loads/s that
        ``docs/deploy-dashboard.md`` §12 measured healthy (its knee lies between 2.5
        and 5); 2 loads/s at the floor, below it."""
        assert tool.parse_args([]).interval == 1.0
        assert 1 / tool.MIN_INTERVAL < 2.5


class TestCli:
    def test_defaults(self) -> None:
        args = tool.parse_args([])
        assert args.base == tool.DEFAULT_BASE
        assert args.themes == ["light", "dark"]
        assert args.widths == [390, 1280]
        assert args.sample == 2

    def test_auto_is_not_a_theme_it_audits(self) -> None:
        with pytest.raises(SystemExit):
            tool.parse_args(["--themes", "auto"])

    @pytest.mark.parametrize(
        "argv",
        [["--themes", ""], ["--widths", ""], ["--widths", "390,0"], ["--widths", "x"]],
    )
    def test_an_empty_or_impossible_list_is_refused(self, argv: list[str]) -> None:
        with pytest.raises(SystemExit):
            tool.parse_args(argv)

    def test_the_theme_script_sets_the_key(self) -> None:
        assert tool.theme_init_script("dark") == (
            'try { window.localStorage.setItem("explore-theme", "dark"); }'
            " catch (error) {}"
        )


# --- one load and one audit, against fakes --------------------------------------------


class FakeLocator:
    def __init__(self, count: int) -> None:
        self._count = count
        self.first = self

    def wait_for(self, **_: Any) -> None:
        pass

    def count(self) -> int:
        return self._count


class FakePage:
    def __init__(self, present: set[str], theme: str | None, opted: str | None) -> None:
        self.present = present
        self.theme = theme
        self.opted = opted
        self.visited: list[str] = []

    def goto(self, url: str, **_: Any) -> None:
        self.visited.append(url)

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(1 if selector in self.present else 0)

    def wait_for_load_state(self, *_: Any, **__: Any) -> None:
        pass

    def get_attribute(self, selector: str, name: str) -> str | None:
        assert (selector, name) == ("html", "data-theme")
        return self.theme

    def evaluate(self, script: str) -> str | None:
        assert tool.UMAMI_OPT_OUT_KEY in script
        return self.opted


def run_for(theme: str = "dark") -> Any:
    return tool.Run(path="/states", template="/states", theme=theme, width=390)


class TestLoad:
    def test_a_rendered_page_in_its_theme_and_opted_out_is_clean(self) -> None:
        page = FakePage(set(), "dark", "1")
        run = run_for()
        tool.load(page, "http://h", "/states", "/states", run)
        assert page.visited == ["http://h/states"]
        assert (run.rendered, run.applied_theme, run.opted_out, run.error) == (
            "data",
            "dark",
            True,
            None,
        )

    @pytest.mark.parametrize(
        ("present", "rendered"),
        [({tool.UNAVAILABLE}, "degraded"), ({tool.NOT_FOUND}, "not-found")],
    )
    def test_the_rendered_state_is_recorded(
        self, present: set[str], rendered: str
    ) -> None:
        run = run_for()
        tool.load(FakePage(present, "dark", "1"), "http://h", "/states", "/states", run)
        assert run.rendered == rendered

    def test_a_run_without_the_opt_out_is_an_error(self) -> None:
        run = run_for()
        tool.load(FakePage(set(), "dark", None), "http://h", "/states", "/states", run)
        assert run.opted_out is False
        assert run.error == "the analytics opt-out was not set"

    def test_a_theme_that_did_not_apply_is_an_error(self) -> None:
        run = run_for("light")
        tool.load(FakePage(set(), "dark", "1"), "http://h", "/states", "/states", run)
        assert run.error == "theme light requested, dark applied"

    def test_an_auto_run_expects_no_theme_attribute(self) -> None:
        run = run_for(tool.AUTO)
        tool.load(FakePage(set(), None, "1"), "http://h", "/states", "/states", run)
        assert (run.applied_theme, run.error) == (None, None)

    def test_an_auto_run_with_a_theme_applied_is_an_error(self) -> None:
        run = run_for(tool.AUTO)
        tool.load(FakePage(set(), "light", "1"), "http://h", "/states", "/states", run)
        assert run.error == "theme auto requested, light applied"

    @pytest.mark.parametrize(
        ("value", "expected"), [("1", True), (None, False), ("0", False), ("", False)]
    )
    def test_opted_out_reads_the_key_from_the_page(
        self, value: str | None, expected: bool
    ) -> None:
        assert tool.opted_out(FakePage(set(), None, value)) is expected


class RecordingBrowser:
    def __init__(self) -> None:
        self.options: list[dict[str, Any]] = []
        self.contexts: list[RecordingContext] = []

    def new_context(self, **options: Any) -> RecordingContext:
        self.options.append(options)
        context = RecordingContext()
        self.contexts.append(context)
        return context


class RecordingContext:
    def __init__(self) -> None:
        self.scripts: list[str] = []

    def add_init_script(self, script: str) -> None:
        self.scripts.append(script)


class TestOpenContext:
    def test_a_theme_is_pinned_after_the_opt_out(self) -> None:
        browser = RecordingBrowser()
        tool.open_context(browser, "dark", 390)
        assert browser.options == [{"viewport": {"width": 390, "height": tool.HEIGHT}}]
        assert browser.contexts[0].scripts == [
            tool.OPT_OUT_INIT_SCRIPT,
            tool.theme_init_script("dark"),
        ]

    def test_auto_pins_no_theme_and_options_reach_the_context(self) -> None:
        browser = RecordingBrowser()
        tool.open_context(
            browser, tool.AUTO, 1280, forced_colors="active", color_scheme="dark"
        )
        assert browser.options == [
            {
                "viewport": {"width": 1280, "height": tool.HEIGHT},
                "forced_colors": "active",
                "color_scheme": "dark",
            }
        ]
        assert browser.contexts[0].scripts == [tool.OPT_OUT_INIT_SCRIPT]

    def test_a_viewport_option_is_refused(self) -> None:
        with pytest.raises(TypeError, match="sets the viewport from width"):
            tool.open_context(RecordingBrowser(), "light", 390, viewport={})

    def test_on_context_sees_the_context(self) -> None:
        seen: list[Any] = []
        tool.open_context(RecordingBrowser(), "light", 390, seen.append)
        assert len(seen) == 1 and isinstance(seen[0], RecordingContext)


class FakeAxe:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.options: list[Any] = []

    def run(self, page: Any, options: Any = None) -> Any:
        self.options.append(options)
        return self


class TestAuditState:
    def test_conformance_and_best_practice_are_kept_apart(self) -> None:
        axe = FakeAxe(
            {
                "passes": [{}] * 3,
                "violations": [
                    violation("color-contrast", ["wcag2aa"], nodes=2),
                    violation("region", ["best-practice"]),
                ],
                "incomplete": [violation("aria", ["wcag2a"], nodes=4)],
            }
        )
        run = run_for()
        tool.audit_state(axe, object(), run)
        assert axe.options == [tool.AXE_OPTIONS]
        assert tool.AXE_OPTIONS["runOnly"]["values"] == [
            "wcag2a",
            "wcag2aa",
            "wcag21a",
            "wcag21aa",
            "wcag22aa",
            "best-practice",
        ]
        assert run.passes == 3
        assert [v["id"] for v in run.conformance] == ["color-contrast"]
        assert [v["id"] for v in run.best_practice] == ["region"]
        assert run.incomplete == [{"id": "aria", "impact": "serious", "count": 4}]
        assert run.error is None

    def test_no_passes_means_the_page_never_rendered(self) -> None:
        run = run_for()
        tool.audit_state(FakeAxe({"passes": [], "violations": []}), object(), run)
        assert run.error == "axe reported no passes: the page did not render"


# --- the outputs ----------------------------------------------------------------------


def record(
    runs: list[dict[str, Any]], errors: list[str] | None = None
) -> dict[str, Any]:
    return {
        "base": "http://h",
        "axe_version": "4.14.0",
        "started": "2026-11-29T00:00:00+00:00",
        "errors": errors or [],
        "runs": runs,
    }


def run_dict(**overrides: Any) -> dict[str, Any]:
    base = tool.Run(path="/", template="/", theme="dark", width=390, passes=5)
    return {**tool.asdict(base), **overrides}


class TestSummary:
    def test_best_practice_never_enters_the_conformance_table(self) -> None:
        conformance, best = tool.partition(
            [
                violation("color-contrast", ["wcag2aa"], 3),
                violation("region", ["best-practice"]),
            ]
        )
        text = tool.summarize(
            record([run_dict(conformance=conformance, best_practice=best)])
        )
        head, tail = text.split("## Best practice (not conformance)")
        assert "| color-contrast | serious | 3 | 1 |" in head
        assert "region" not in head
        assert "| region | serious | 1 | 1 |" in tail

    def test_a_rule_is_counted_once_per_run_it_appears_in(self) -> None:
        (v,), _ = tool.partition([violation("color-contrast", ["wcag2aa"], 2)])
        runs = [
            run_dict(conformance=[v]),
            run_dict(conformance=[v], theme="light"),
            run_dict(conformance=[v], state="dropdown:x"),
        ]
        assert "| color-contrast | serious | 6 | 3 |" in tool.summarize(record(runs))

    def test_a_rules_impact_is_the_worst_seen(self) -> None:
        serious = {**violation("r", ["wcag2a"]), "impact": "serious"}
        critical = {**violation("r", ["wcag2a"]), "impact": "critical"}
        minor = {**violation("r", ["wcag2a"]), "impact": "minor"}
        runs = [
            run_dict(conformance=tool.partition([serious])[0]),
            run_dict(conformance=tool.partition([critical])[0], theme="light"),
            run_dict(conformance=tool.partition([minor])[0], width=1280),
        ]
        assert "| r | critical | 3 | 3 |" in tool.summarize(record(runs))

    def test_errors_skips_and_degraded_renders_are_counted(self) -> None:
        runs = [
            run_dict(),
            run_dict(rendered="degraded"),
            run_dict(state="dropdown:a", skipped="not visible", passes=None),
            run_dict(error="boom", passes=None),
        ]
        text = tool.summarize(record(runs, ["sitemap: down"]))
        assert "- Audited: 2" in text
        assert "- Skipped: 1" in text
        assert "- Degraded renders: 1" in text
        assert "- Errors: 2" in text
        assert "  - sitemap: down" in text
        assert "  - / dark 390 page: boom" in text


class TestExitStatus:
    def test_clean_runs_exit_zero_even_with_violations(self) -> None:
        (v,), _ = tool.partition([violation("r", ["wcag2a"])])
        assert tool.exit_status(record([run_dict(conformance=[v])])) == 0

    def test_a_run_error_exits_one(self) -> None:
        assert tool.exit_status(record([run_dict(error="x")])) == 1

    def test_a_sitemap_error_exits_one(self) -> None:
        assert tool.exit_status(record([run_dict()], ["sitemap: x"])) == 1


# --- the interaction runs, against a fake page ----------------------------------------


class FakeKeyboard:
    def __init__(self, log: list[str], fail: bool = False) -> None:
        self.log = log
        self.fail = fail

    def press(self, key: str) -> None:
        self.log.append(f"press:{key}")
        if self.fail:
            raise RuntimeError("Target page closed")


class FakeDropdown:
    def __init__(self, page: InteractionPage, ident: str, visible: bool) -> None:
        self.page = page
        self.ident = ident
        self.visible = visible

    def evaluate(self, script: str) -> Any:
        if script == tool.MENU_OPEN:
            return self.page.menu_open
        return self.ident

    def is_visible(self) -> bool:
        return self.visible

    def click(self) -> None:
        self.page.log.append(f"click:{self.ident}")

    def element_handle(self) -> FakeDropdown:
        return self


class FakeDropdowns:
    def __init__(self, items: list[FakeDropdown]) -> None:
        self.items = items

    def count(self) -> int:
        return len(self.items)

    def nth(self, index: int) -> FakeDropdown:
        return self.items[index]


class FakeFocusTarget:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def focus(self) -> None:
        self.log.append("focus")


class InteractionPage:
    def __init__(
        self,
        dropdowns: list[tuple[str, bool]],
        *,
        menu_open: bool = True,
        focus: list[list[Any]] | None = None,
        escape_fails: bool = False,
    ) -> None:
        self.log: list[str] = []
        self.menu_open = menu_open
        # One focus state per read, the last repeating.
        self.focus = focus if focus is not None else [["theme-light", True]]
        self.focus_reads = 0
        self.dropdowns = [FakeDropdown(self, i, v) for i, v in dropdowns]
        self.keyboard = FakeKeyboard(self.log, fail=escape_fails)

    def locator(self, selector: str) -> Any:
        if selector == ".dash-dropdown":
            return FakeDropdowns(self.dropdowns)
        assert selector == tool.THEME_FOCUS_TARGET
        return FakeFocusTarget(self.log)

    def wait_for_function(self, script: str, **_: Any) -> None:
        self.log.append(
            "wait:menu-open"
            if script == tool.MENU_OPEN
            else "wait:no-menu"
            if script == tool.NO_MENU
            else "wait:focus"
        )

    def get_attribute(self, selector: str, name: str) -> str:
        return "dark"

    def evaluate(self, script: str) -> Any:
        if script == tool.FOCUS_STATE:
            state = self.focus[min(self.focus_reads, len(self.focus) - 1)]
            self.focus_reads += 1
            return state
        assert tool.UMAMI_OPT_OUT_KEY in script
        return "1"

    def wait_for_timeout(self, ms: float) -> None:
        self.log.append("settle")


def page_run() -> Any:
    return tool.Run(
        path="/states", template="/states", theme="dark", width=390, rendered="data"
    )


def clean_axe() -> FakeAxe:
    return FakeAxe({"passes": [{}], "violations": [], "incomplete": []})


class TestInteractionRuns:
    def test_an_open_menu_and_a_focused_toggle_are_audited(self) -> None:
        axe = clean_axe()
        page = InteractionPage([("states-metric", True)])
        runs = tool.interaction_runs(axe, page, page_run())
        assert [(r.state, r.error) for r in runs] == [
            ("dropdown:states-metric", None),
            ("theme-toggle-focus", None),
        ]
        assert len(axe.options) == 2
        # Read back from the page, not inherited from the page's run.
        assert all(r.opted_out is True and r.applied_theme == "dark" for r in runs)
        # The toggle is focused only once the menu has unmounted, which hands focus
        # back to its dropdown.
        assert page.log == [
            "click:states-metric",
            "wait:menu-open",
            "press:Escape",
            "wait:no-menu",
            "press:Shift",
            "focus",
            "settle",
        ]

    def test_a_menu_that_is_not_open_is_an_error_and_is_not_audited(self) -> None:
        axe = clean_axe()
        page = InteractionPage([("states-metric", True)], menu_open=False)
        runs = tool.interaction_runs(axe, page, page_run())
        assert runs[0].error == "the dropdown's menu was not open"
        assert runs[0].passes is None
        # Only the toggle was audited.
        assert len(axe.options) == 1

    def test_focus_taken_back_is_retried_and_then_audited(self) -> None:
        """A just-closed dropdown can take focus back once; the tool focuses again."""
        axe = clean_axe()
        page = InteractionPage(
            [], focus=[["states-metric", True], ["theme-light", True]]
        )
        runs = tool.interaction_runs(axe, page, page_run())
        assert [(r.state, r.error) for r in runs] == [("theme-toggle-focus", None)]
        assert page.log.count("focus") == 2
        assert len(axe.options) == 1

    @pytest.mark.parametrize("focus", [["theme-dark", True], ["theme-light", False]])
    def test_a_toggle_without_keyboard_focus_is_an_error(
        self, focus: list[Any]
    ) -> None:
        axe = clean_axe()
        page = InteractionPage([], focus=[focus])
        runs = tool.interaction_runs(axe, page, page_run())
        # Every attempt is made before the run is called an error.
        assert page.log.count("focus") == tool.FOCUS_ATTEMPTS
        assert [(r.state, r.error) for r in runs] == [
            (
                "theme-toggle-focus",
                "the theme toggle did not have keyboard focus"
                f" (focus on {focus[0]!r}, focus-visible {focus[1]})",
            )
        ]
        assert axe.options == []

    def test_a_hidden_dropdown_is_skipped_not_audited(self) -> None:
        axe = clean_axe()
        page = InteractionPage([("in-details", False)])
        runs = tool.interaction_runs(axe, page, page_run())
        assert (runs[0].state, runs[0].skipped, runs[0].error) == (
            "dropdown:in-details",
            "not visible",
            None,
        )
        assert "click:in-details" not in page.log

    def test_a_failing_escape_is_recorded_on_its_run(self) -> None:
        page = InteractionPage([("states-metric", True)], escape_fails=True)
        runs = tool.interaction_runs(clean_axe(), page, page_run())
        assert runs[0].error == "Target page closed"


# --- audit() end to end, against a fake browser ---------------------------------------


class Events:
    def __init__(self) -> None:
        self.log: list[str] = []


class FakePacer:
    def __init__(self, events: Events) -> None:
        self.events = events

    def wait(self) -> None:
        self.events.log.append("wait")


class FakeResponse:
    def __init__(self, text: str, status: int = 200) -> None:
        self.ok = 200 <= status < 300
        self.status = status
        self._text = text

    def text(self) -> str:
        return self._text


class FakeRequest:
    def __init__(self, browser: FakeBrowser) -> None:
        self.browser = browser

    def get(self, url: str) -> FakeResponse:
        self.browser.events.log.append(f"get:{url}")
        if self.browser.sitemap_raises:
            raise RuntimeError("net::ERR_CONNECTION_REFUSED at sitemap.xml")
        return FakeResponse(self.browser.sitemap, self.browser.sitemap_status)


class AuditPage:
    """A page whose render for each path is given by ``renders`` (one state per load,
    the last repeating); a path it does not name renders its expected state."""

    def __init__(
        self,
        events: Events,
        theme: str,
        renders: dict[str, list[str]],
        *,
        broken_interactions: bool = False,
    ) -> None:
        self.events = events
        self.theme = theme
        self.renders = renders
        self.loads: dict[str, int] = {}
        self.state = "data"
        self.broken_interactions = broken_interactions
        self.keyboard = FakeKeyboard([])

    def goto(self, url: str, **_: Any) -> None:
        self.events.log.append(f"goto:{url}")
        path = urlsplit(url).path
        n = self.loads.get(path, 0)
        self.loads[path] = n + 1
        states = self.renders.get(path) or [tool.expected_state(path) or "data"]
        self.state = states[min(n, len(states) - 1)]

    def locator(self, selector: str) -> Any:
        if selector == ".dash-dropdown" and self.broken_interactions:
            raise RuntimeError("Target page crashed")
        present = {
            tool.UNAVAILABLE: self.state == "degraded",
            tool.NOT_FOUND: self.state == "not-found",
            ".dash-dropdown": False,
        }.get(selector, True)
        return FakeLocator(1 if present else 0)

    def wait_for_load_state(self, *_: Any, **__: Any) -> None:
        pass

    def get_attribute(self, selector: str, name: str) -> str:
        return self.theme

    def evaluate(self, script: str, *args: Any) -> Any:
        if script == tool.FOCUS_STATE:
            return ["theme-light", True]
        if tool.UMAMI_OPT_OUT_KEY in script:
            return "1"
        if script.startswith("axe.run("):
            self.events.log.append("axe")
            return {"passes": [{}], "violations": [], "incomplete": []}
        return None  # the axe script itself, injected

    def wait_for_function(self, *_: Any, **__: Any) -> None:
        pass


class FakeContext:
    def __init__(self, browser: FakeBrowser) -> None:
        self.browser = browser
        self.scripts: list[str] = []
        self.request = FakeRequest(browser)

    def add_init_script(self, script: str) -> None:
        self.scripts.append(script)

    def new_page(self) -> AuditPage:
        theme = "light" if tool.theme_init_script("light") in self.scripts else "dark"
        return AuditPage(
            self.browser.events,
            theme,
            self.browser.renders,
            broken_interactions=self.browser.broken_interactions,
        )

    def close(self) -> None:
        pass


class FakeBrowser:
    def __init__(
        self,
        sitemap: str = "",
        renders: dict[str, list[str]] | None = None,
        broken_interactions: bool = False,
        sitemap_status: int = 200,
        sitemap_raises: bool = False,
    ) -> None:
        self.events = Events()
        self.sitemap = sitemap
        self.sitemap_status = sitemap_status
        self.sitemap_raises = sitemap_raises
        self.renders = renders or {}
        self.broken_interactions = broken_interactions

    def new_context(self, **_: Any) -> FakeContext:
        return FakeContext(self)


def run_audit(browser: FakeBrowser, **kwargs: Any) -> dict[str, Any]:
    options: dict[str, Any] = {
        "themes": ["dark"],
        "widths": [390],
        "interactions": False,
        "pacer": FakePacer(browser.events),
        "log": lambda _: None,
    }
    result: dict[str, Any] = tool.audit(browser, "http://h", **{**options, **kwargs})
    return result


class TestAudit:
    def test_every_load_and_the_sitemap_fetch_wait_for_the_pacer(self) -> None:
        browser = FakeBrowser(sitemap=SITEMAP)
        run_audit(browser, themes=["dark", "light"], sample=2)
        log = browser.events.log
        fetches = [i for i, e in enumerate(log) if e.startswith(("goto:", "get:"))]
        assert len(fetches) > 2 * len(tool.REPRESENTATIVE_PATHS)
        assert all(log[i - 1] == "wait" for i in fetches)
        assert log.count("wait") == len(fetches)

    def test_the_sitemap_feeds_the_sample_and_its_errors(self) -> None:
        browser = FakeBrowser(sitemap=SITEMAP)
        result = run_audit(browser, sample=2)
        assert browser.events.log[1] == "get:http://h/sitemap.xml"
        assert "goto:http://h/state/OH" in browser.events.log
        assert (
            "unclassified: the site has a page the tool does not cover: /new-page"
            in result["errors"]
        )
        assert any("off the canonical host" in e for e in result["errors"])
        assert tool.exit_status(result) == 1

    @pytest.mark.parametrize(
        ("browser", "error"),
        [
            (
                FakeBrowser(sitemap=SITEMAP, sitemap_status=503),
                "sitemap: sitemap.xml answered 503",
            ),
            (
                FakeBrowser(sitemap_raises=True),
                "sitemap: net::ERR_CONNECTION_REFUSED at sitemap.xml",
            ),
        ],
        ids=["non-ok", "raises"],
    )
    def test_a_failed_sitemap_is_an_error_and_the_audit_goes_on(
        self, browser: FakeBrowser, error: str
    ) -> None:
        """A sitemap that cannot be read samples nothing, so the run says so and
        exits 1; the representative paths are still audited."""
        result = run_audit(browser, sample=2)
        assert result["errors"] == [error]
        assert tool.exit_status(result) == 1
        assert {r["path"] for r in result["runs"]} == tool.REPRESENTATIVE_PATHS

    def test_every_representative_path_is_audited_with_no_error(self) -> None:
        result = run_audit(FakeBrowser(), sample=0)
        runs = result["runs"]
        assert {r["path"] for r in runs} == tool.REPRESENTATIVE_PATHS
        assert [r["error"] for r in runs] == [None] * len(runs)
        assert tool.exit_status(result) == 0

    def test_a_degraded_first_load_is_retried_and_only_the_retry_audited(self) -> None:
        browser = FakeBrowser(renders={"/states": ["degraded", "data"]})
        result = run_audit(browser, paths=[("/states", "/states")])
        (run,) = result["runs"]
        assert (run["rendered"], run["error"], run["passes"]) == ("data", None, 1)
        assert browser.events.log == [
            "wait",
            "goto:http://h/states",
            "wait",
            "goto:http://h/states",
            "axe",
        ]

    @pytest.mark.parametrize(
        ("template", "path", "renders", "error"),
        [
            ("/states", "/states", ["degraded"], "expected data, rendered degraded"),
            (
                "/election/<year>",
                "/election/2016",
                ["not-found"],
                "expected data, rendered not-found",
            ),
            (
                "/election/<year>",
                "/election/1825",
                ["data"],
                "expected not-found, rendered data",
            ),
            ("/election/<year>", "/election/1828", ["degraded"], None),
        ],
    )
    def test_a_representative_path_must_render_its_expected_state(
        self, template: str, path: str, renders: list[str], error: str | None
    ) -> None:
        browser = FakeBrowser(renders={path: renders})
        result = run_audit(browser, paths=[(template, path)])
        assert [r["error"] for r in result["runs"]] == [error]
        assert tool.exit_status(result) == (error is not None)

    def test_an_interaction_failure_is_one_error_run_not_a_lost_audit(self) -> None:
        browser = FakeBrowser(broken_interactions=True)
        result = run_audit(
            browser,
            interactions=True,
            paths=[("/states", "/states"), ("/elections", "/elections")],
        )
        states = [(r["path"], r["state"], r["error"]) for r in result["runs"]]
        assert states == [
            ("/states", "page", None),
            ("/states", "interactions", "Target page crashed"),
            ("/elections", "page", None),
            ("/elections", "interactions", "Target page crashed"),
        ]
        assert tool.exit_status(result) == 1
