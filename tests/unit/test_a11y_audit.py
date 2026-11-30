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

import dash
import pytest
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

    def test_each_templates_success_marker_is_its_pages_id(self) -> None:
        by_template = {template_of(p): m for m, p in real_pages().items()}
        for template, spec in tool.TEMPLATES.items():
            module = module_of(by_template[template])
            if template == tool.NOT_FOUND_404_PATH:
                expected = module.NOT_FOUND_ID
            elif template == "/":
                expected = module.COVERAGE_ID
            else:
                expected = module.PAGE_ID
            assert f"#{expected}" == spec.success, template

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

    def test_every_validated_template_audits_its_not_found_state(self) -> None:
        for template, spec in tool.TEMPLATES.items():
            if "<" in template:
                assert any(
                    p.split("/")[2] in {"1825", "ZZ", "no-such-candidate"}
                    for p in spec.paths
                ), template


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
        now[0] += 2.0
        pacer.wait()
        assert slept == [pytest.approx(0.75)]

    def test_an_interval_below_the_floor_is_refused(self) -> None:
        with pytest.raises(ValueError, match="at least 0.5"):
            tool.Pacer(0.4)
        with pytest.raises(SystemExit):
            tool.parse_args(["--interval", "0.4"])

    def test_the_default_stays_well_below_the_load_knee(self) -> None:
        """At most 1 load/s by default and 2 at the floor: below the 2.5 loads/s
        knee in ``docs/deploy-dashboard.md`` §12."""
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
            "rendered",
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
