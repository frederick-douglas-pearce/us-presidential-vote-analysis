"""The accessibility audit's recorded run (#515): the tool, in this suite's browser,
against the recorded-fixture dashboard, under this suite's routing.

It is the "recorded run" form of #506's AC7, which #515 inherits: every audited
document carries the analytics opt-out (``opted_out``, which the tool reads back from
the page), the tracker script did load (served from the stand-in), and nothing reached
the network. Umami's stand-in never sends anything, so "no send was seen" would hold
with the opt-out removed and proves nothing; what this asserts is the opt-out's
presence in every document. That the real tracker honors the key is the probe's
``opt-out`` scenario (``docs/traffic.md`` §10.4).

The tool opens its own contexts, which the suite's guard (``conftest._browser_guard``)
does not route, so the hook below routes them the same way: the tracker from the
stand-in, plotly.js from the installed package, everything else off the loopback host
aborted and recorded.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
from playwright.sync_api import Browser, BrowserContext, Route

from tests.e2e.conftest import (
    UMAMI_STUB,
    _off_host,
    plotlyjs_file,
    plotlyjs_url,
    umami_script_url,
)

pytestmark = pytest.mark.e2e

REPO = Path(__file__).resolve().parents[2]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "a11y_audit", REPO / "scripts" / "a11y_audit.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["a11y_audit"] = module
    spec.loader.exec_module(module)
    return module


def test_the_audit_runs_opted_out_and_offline(
    browser: Browser, dashboard_server: str
) -> None:
    tool = _load()
    off_host: list[str] = []
    tracker_fetches: list[str] = []
    contexts: list[BrowserContext] = []
    tracker, cdn = umami_script_url(), plotlyjs_url()

    def route(context: BrowserContext) -> None:
        contexts.append(context)

        def answer(r: Route) -> None:
            if r.request.url == tracker:
                tracker_fetches.append(r.request.frame.url)
                r.fulfill(path=UMAMI_STUB, content_type="application/javascript")
            elif r.request.url == cdn:
                r.fulfill(path=plotlyjs_file(), content_type="application/javascript")
            else:
                off_host.append(r.request.url)
                r.abort()

        context.route(_off_host, answer)

    # A page with four dropdowns; the candidate page, whose year pills are a listbox
    # visible before its dropdown opens (so only the dropdown's own menu can attest
    # that it opened); and a not-found state, which has no dropdown.
    record = tool.audit(
        browser,
        dashboard_server,
        themes=["dark"],
        widths=[390],
        interval=0.5,
        paths=[
            ("/election/<year>/states", "/election/2016/states"),
            ("/candidate/<slug>", "/candidate/andrew-jackson"),
            ("/election/<year>", "/election/1825"),
        ],
        on_context=route,
        log=lambda _: None,
    )

    assert len(contexts) == 1
    assert off_host == []
    # The tag loaded the tracker in each audited document: its silence is the opt-out's.
    assert len(tracker_fetches) == 3
    runs = record["runs"]
    # No error means each run's own attestations held: the opt-out and the theme read
    # back from the page, each dropdown's own menu open and the toggle keyboard-focused
    # when axe ran, and each path in its expected state.
    assert [r["error"] for r in runs] == [None] * len(runs)
    assert all(r["opted_out"] is True for r in runs)
    assert all(r["applied_theme"] == "dark" for r in runs)
    assert record["axe_version"] == "4.14.0"
    states = [(r["path"], r["state"], r["rendered"]) for r in runs]
    assert states == [
        ("/election/2016/states", "page", "data"),
        ("/election/2016/states", "dropdown:election-state", "data"),
        ("/election/2016/states", "dropdown:election-candidate", "data"),
        ("/election/2016/states", "dropdown:election-pv-status", "data"),
        ("/election/2016/states", "dropdown:election-count-status", "data"),
        ("/election/2016/states", "theme-toggle-focus", "data"),
        ("/candidate/andrew-jackson", "page", "data"),
        ("/candidate/andrew-jackson", "dropdown:candidate-state", "data"),
        ("/candidate/andrew-jackson", "theme-toggle-focus", "data"),
        ("/election/1825", "page", "not-found"),
        ("/election/1825", "theme-toggle-focus", "not-found"),
    ]
    # Every audited state was audited: axe passed rules in each.
    assert all(r["passes"] > 0 for r in runs)
