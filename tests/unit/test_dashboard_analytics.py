"""The dashboard's analytics tag (#506, D128): the Umami tracker tag and the analytics
head script, and the facts that must agree with them elsewhere.

The browser behavior (each event firing, the hook's event branch, a blocked script) is
pinned by ``tests/e2e/test_dashboard_analytics_e2e.py``; the real tracker by the
probe's tagged mode (``scripts/probe_umami_tracking.py --tagged``). These tests pin
what the server sends and what the script's text can and cannot do.
"""

from __future__ import annotations

import html.parser
import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from explore import app as appmod
from explore import (
    components,
    config,
    election_view,
    elections_view,
    export,
    labels,
    query,
)
from tests.unit.test_dashboard_guards import DOWNLOAD_IDS
from tests.unit.test_dashboard_theme import HeadScripts, inner

REPO = Path(__file__).resolve().parents[2]
PACKAGE = REPO / "dashboard" / "explore"

#: Independent literals (config's docstring: tests pin against literals, not against
#: the module).
SCRIPT_URL = "https://cloud.umami.is/script.js"
COLLECT_HOST = "gateway.umami.is"
CANONICAL = "explore.us-presidential-election-center.org"
OPT_OUT_KEY = "umami.disabled"
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

PATHS = [
    "/",
    "/elections",
    "/election/1824",
    "/states",
    "/privacy",
    "/no-such-view",
    "/state/ZZ",
]


class Tags(html.parser.HTMLParser):
    """Every ``<script src=...>`` tag's attributes, in document order."""

    def __init__(self, body: str) -> None:
        super().__init__()
        self.srcs: list[dict[str, str | None]] = []
        self.feed(body)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("src"):
            self.srcs.append(dict(attrs))


def body_of(path: str) -> str:
    body: str = appmod.server.test_client().get(path).get_data(as_text=True)
    return body


def load_script(name: str) -> ModuleType:
    """A module under ``scripts/``, which is no package."""
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --- config ----------------------------------------------------------------------------


class TestConfig:
    def test_the_umami_facts(self) -> None:
        assert config.UMAMI_SCRIPT_URL == SCRIPT_URL
        assert config.UMAMI_SCRIPT_URL.startswith("https://")
        assert config.UMAMI_SCRIPT_HOST == "cloud.umami.is"
        assert config.UMAMI_COLLECT_HOST == COLLECT_HOST
        assert config.UMAMI_OPT_OUT_KEY == OPT_OUT_KEY
        assert UUID.match(config.UMAMI_WEBSITE_ID)

    def test_the_website_is_the_blogs(self) -> None:
        # Read from the blog's published tag on 2026-11-29 (#504: one shared website).
        assert config.UMAMI_WEBSITE_ID == "62937af2-8c10-446c-b7d9-9429a0dd1bbe"


# --- the tag ---------------------------------------------------------------------------


class TestTag:
    @pytest.mark.parametrize("path", PATHS)
    def test_every_index_response_carries_the_tag_once(self, path: str) -> None:
        tags = [t for t in Tags(body_of(path)).srcs if t["src"] == SCRIPT_URL]
        assert len(tags) == 1, path

    def test_its_attributes_are_exactly_these(self) -> None:
        """Exactly five: anything else (``data-performance``, ``data-host-url``,
        ``data-salt``, ``data-exclude-search``, ``data-do-not-track``, ``data-tag``,
        ``data-auto-track``, ...) would change what the privacy page says is sent."""
        (tag,) = [t for t in Tags(body_of("/")).srcs if t["src"] == SCRIPT_URL]
        assert tag == {
            "src": SCRIPT_URL,
            "data-website-id": config.UMAMI_WEBSITE_ID,
            "data-domains": CANONICAL,
            "data-before-send": "__exploreBeforeSend",
            "defer": None,
        }

    def test_data_domains_is_the_canonical_host_from_config(self) -> None:
        assert f'data-domains="{config.CANONICAL_HOST}"' in appmod.ANALYTICS_TAG
        assert config.CANONICAL_HOST == CANONICAL

    @pytest.mark.parametrize("path", PATHS)
    def test_the_script_runs_once_in_the_head_before_the_tag(self, path: str) -> None:
        body = body_of(path)
        items = HeadScripts(body).items
        ours = [
            i
            for i, item in enumerate(items)
            if item[2] == inner(appmod.ANALYTICS_HEAD_SCRIPT)
        ]
        assert len(ours) == 1, path
        assert items[ours[0]][1], "the analytics script is not in <head>"
        assert body.find(appmod.ANALYTICS_HEAD_SCRIPT) < body.find(appmod.ANALYTICS_TAG)

    @pytest.mark.parametrize("path", ["/", "/elections", "/no-such-view"])
    def test_no_element_carries_an_umami_attribute(self, path: str) -> None:
        # Umami's data-umami-event clicks would be a fifth, unlisted action (#506).
        assert "data-umami" not in body_of(path)

    def test_no_runtime_module_names_an_umami_attribute(self) -> None:
        for module in PACKAGE.rglob("*.py"):
            assert "data-umami" not in module.read_text(), module


# --- the script's text -----------------------------------------------------------------


SENDS = re.compile(r'send\("([a-z-]+)"(?:, \{(\w+):)?')


class TestScript:
    def test_it_sends_exactly_the_four_events_each_with_its_one_property(self) -> None:
        sends = SENDS.findall(appmod.ANALYTICS_HEAD_SCRIPT)
        assert sorted(sends) == sorted(
            [
                ("csv-download", "table"),
                ("theme-choice", "theme"),
                ("api-docs-link", ""),
                ("filter-change", "filter"),
            ]
        )
        assert {name for name, _ in sends} == set(appmod.ANALYTICS_EVENTS)
        assert len(appmod.ANALYTICS_EVENTS) == 4

    def test_it_identifies_no_one_and_calls_the_tracker_only_through_send(self) -> None:
        script = appmod.ANALYTICS_HEAD_SCRIPT
        assert "identify" not in script
        # The one guarded call site: tracker.track inside send(), nothing else.
        assert script.count(".track(") == 2  # with and without data
        assert script.count("umami") == 1  # window.umami, read once in send()

    def test_the_hook_is_the_global_the_tag_names(self) -> None:
        assert appmod.ANALYTICS_BEFORE_SEND == "__exploreBeforeSend"
        assert f"window.{appmod.ANALYTICS_BEFORE_SEND} = " in (
            appmod.ANALYTICS_HEAD_SCRIPT
        )

    def test_the_hooks_pageview_branch_is_the_reference_hook(self) -> None:
        # #504's reference hook (scripts/probe_umami_tracking.py), unchanged: drop a
        # pageview whose path equals the previous pageview's.
        script = appmod.ANALYTICS_HEAD_SCRIPT
        assert (
            " var path = new URL(payload.url, window.location.href).pathname;"
            " if (path === last) { return null; }"
            " last = path;"
            " return payload; };"
        ) in script

    def test_the_hooks_event_branch_strips_the_address_of_a_copy(self) -> None:
        script = appmod.ANALYTICS_HEAD_SCRIPT
        assert "if (payload.name) { var copy = {};" in script
        assert "copy.url = bare(payload.url, false);" in script
        assert "copy.referrer = bare(payload.referrer, true);" in script
        assert "return copy; }" in script
        assert "payload.url =" not in script and "payload.referrer =" not in script

    def test_no_click_is_cancelled(self) -> None:
        assert "preventDefault" not in appmod.ANALYTICS_HEAD_SCRIPT
        assert "stopPropagation" not in appmod.ANALYTICS_HEAD_SCRIPT

    def test_no_inline_script_can_close_its_own_tag(self) -> None:
        assert "</" not in inner(appmod.ANALYTICS_HEAD_SCRIPT)

    def test_the_head_order(self) -> None:
        body = body_of("/elections")
        positions = [
            body.find('<meta charset="UTF-8">'),
            body.find(appmod.THEME_HEAD_SCRIPT),
            body.find(appmod.ANALYTICS_HEAD_SCRIPT),
            body.find(appmod.ANALYTICS_TAG),
            body.find('<meta name="description"'),
            body.find('<link rel="canonical"'),
        ]
        assert -1 not in positions and positions == sorted(positions), positions


# --- what each event can carry ---------------------------------------------------------


class TestEventProperties:
    def test_filter_keys_are_the_parsers_keys(self) -> None:
        # The page module as Dash registered it (``pages.states``), never a second
        # import under another name, which would register the page twice.
        states = sys.modules["pages.states"]
        assert appmod.FILTER_EVENT_KEYS == {
            query.YEAR_FROM: "years",
            query.YEAR_TO: "years",
            elections_view.PV: "pv",
            election_view.STATE: "state",
            election_view.CANDIDATE: "candidate",
            election_view.PV_STATUS: "pv_status",
            election_view.COUNT_STATUS: "electoral_count_status",
            states.METRIC: "metric",
        }

    def test_every_elections_control_key_is_reported(self) -> None:
        owned = {k for keys in elections_view.CONTROL_KEYS.values() for k in keys}
        assert owned <= set(appmod.FILTER_EVENT_KEYS)

    def test_no_campaign_tag_or_click_code_is_a_filter_key(self) -> None:
        for key in appmod.FILTER_EVENT_KEYS:
            assert not key.startswith("utm_"), key
            assert key not in {"gclid", "fbclid", "msclkid", "ttclid", "li_fat_id"}

    def test_every_download_link_is_a_csv_download(self) -> None:
        assert export.link_id("t") == "t" + export.LINK_ID_SUFFIX
        assert f'var csvSuffix = "{export.LINK_ID_SUFFIX}";' in (
            appmod.ANALYTICS_HEAD_SCRIPT
        )
        for link in DOWNLOAD_IDS:
            assert link.endswith(export.LINK_ID_SUFFIX), link
            assert link != export.LINK_ID_SUFFIX

    def test_a_theme_choice_sends_one_of_the_three_choices(self) -> None:
        expected = {
            components.THEME_BUTTON_IDS[v]: v for v in ("dark", "auto", "light")
        }
        assert expected == appmod._THEME_EVENT_VALUES
        assert set(expected.values()) == set(labels.THEME_CHOICES)

    def test_the_docs_link_is_the_navs(self) -> None:
        assert f'var docsLink = "{components.NAV_API_DOCS_ID}";' in (
            appmod.ANALYTICS_HEAD_SCRIPT
        )


class TestCommittedActions:
    def test_no_slider_updates_while_dragging(self) -> None:
        """A range slider writes its URL on release (Dash's default ``updatemode``),
        so a ``filter-change`` is sent once per release, never while dragging."""
        for module in PACKAGE.rglob("*.py"):
            source = module.read_text()
            assert "updatemode" not in source, module
            assert "drag_value" not in source, module


# --- the copies elsewhere --------------------------------------------------------------


class TestCopies:
    def test_the_privacy_pages_opt_out_code_names_the_key(self) -> None:
        assert f"'{config.UMAMI_OPT_OUT_KEY}'" in labels.PRIVACY_OPT_OUT_CODE

    def test_the_probe_names_configs_facts(self) -> None:
        probe = load_script("probe_umami_tracking")
        assert probe.DEFAULT_SCRIPT == config.UMAMI_SCRIPT_URL
        assert probe.COLLECT_HOST == config.UMAMI_COLLECT_HOST
        assert probe.UMAMI_OPT_OUT_KEY == config.UMAMI_OPT_OUT_KEY
        assert f"https://{config.CANONICAL_HOST}" == probe.DEFAULT_BASE

    def test_the_cold_start_tool_opts_out(self) -> None:
        tool = load_script("measure_dashboard_cold_start")
        assert tool.UMAMI_OPT_OUT_KEY == config.UMAMI_OPT_OUT_KEY
        assert f'"{config.UMAMI_OPT_OUT_KEY}"' in tool.OPT_OUT_INIT_SCRIPT

        class Context:
            def __init__(self) -> None:
                self.scripts: list[str] = []

            def add_init_script(self, script: str) -> None:
                self.scripts.append(script)

        context = Context()
        assert tool.configure_context(context) is context
        assert context.scripts == [tool.OPT_OUT_INIT_SCRIPT]

    def test_every_context_goes_through_configure_context(self) -> None:
        source = (REPO / "scripts" / "measure_dashboard_cold_start.py").read_text()
        assert source.count("new_context(") == 1
        assert "configure_context(browser.new_context(" in source


def test_probe_tagged_failures_reads_a_clean_visit_as_clean() -> None:
    """Non-vacuity for the probe's tagged checks: a visit sending exactly
    ``EXPECTED_TAGGED`` passes, and a query left on an event fails."""
    probe = load_script("probe_umami_tracking")
    base = f"https://{CANONICAL}"

    def send(step: str, name: str | None, url: str, **data: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {"url": url, "referrer": ""}
        if name:
            payload.update(name=name, data=data or None)
        return {"step": step, "body": {"type": "event", "payload": payload}}

    sends = []
    for step, (pageviews, events) in probe.EXPECTED_TAGGED.items():
        sends += [send(step, None, f"{base}/elections?utm_source=x")] * pageviews
        for name, count in events.items():
            sends += [send(step, name, "/elections")] * count
    assert probe.tagged_failures("tagged", sends) == []
    # The same visit, with one event's address keeping its query: the only defect.
    leaky = [
        send(s["step"], "csv-download", "/states?pv=1")
        if s["body"]["payload"].get("name") == "csv-download"
        else s
        for s in sends
    ]
    assert probe.tagged_failures("tagged", leaky) == [
        "download the states table: event url keeps its query"
    ]
    assert probe.tagged_failures("opt-out", sends)
    assert probe.tagged_failures("opt-out", []) == []
