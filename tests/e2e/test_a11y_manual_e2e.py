"""The manual accessibility checks' recorded run (#678): ``scripts/a11y_manual.py``, in
this suite's browser, against the recorded-fixture dashboard, under this suite's
routing, as ``test_a11y_audit_e2e.py`` runs the audit tool.

Chromium only, as CI installs no Firefox: the ``keyboard``, ``tree`` and ``reflow``
modes. ``forced`` (Firefox) is tested offline, and ``atspi`` needs a desktop session.
What it asserts beyond "each mode ran clean": every document the tool opened carries
the analytics opt-out, read back from the page, and the tracker did load in each of
them (served from the stand-in), so its silence is the opt-out's; and nothing reached
the network.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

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


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def visits(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Every page visit a record holds, whatever its nesting."""
    found: list[dict[str, Any]] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if "visit" in value:
                found.append(value["visit"])
            for child in value.values():
                walk(child)

    walk(record["pages"])
    return found


def test_the_manual_checks_run_opted_out_and_offline(
    browser: Browser, dashboard_server: str
) -> None:
    _load("a11y_audit")
    manual = _load("a11y_manual")
    off_host: list[str] = []
    tracker_fetches: list[str] = []
    tracker, cdn = umami_script_url(), plotlyjs_url()

    def route(context: BrowserContext) -> None:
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

    # The home page, and the candidate page: a dropdown filter and the year buttons.
    templates = ["/", "/candidate/<slug>"]
    records = {
        mode: manual.run(
            mode,
            browser,
            dashboard_server,
            templates=templates,
            interval=0.5,
            trap_presses=3,
            on_context=route,
        )
        for mode in ("keyboard", "tree", "reflow")
    }

    assert off_host == []
    for mode, record in records.items():
        assert record["errors"] == [], mode
    seen = [v for record in records.values() for v in visits(record)]
    # keyboard: 2 templates x 2 themes; tree: 2; reflow: 2 x 4 runs.
    assert len(seen) == 4 + 2 + 2 * len(manual.REFLOW_RUNS)
    assert all(v["opted_out"] is True and v["rendered"] == "data" for v in seen)
    assert len(tracker_fetches) == len(seen)

    keyboard = records["keyboard"]["pages"]
    for template in templates:
        for theme in ("light", "dark"):
            page = keyboard[template][theme]
            assert page["reaches_end"], (template, theme)
            assert page["shift_tab"]["reaches_first"], (template, theme)
            assert page["rings"]["none"] == 0, (template, theme)
    # Each theme's three buttons and the site navigation's links draw the site's ring.
    assert keyboard["/"]["light"]["rings"]["site"] >= 7
    traps = keyboard["/candidate/<slug>"]["light"]["dropdowns"]
    assert {(t["dropdown"], t["key"]) for t in traps} == {
        ("candidate-state", "Tab"),
        ("candidate-state", "Shift+Tab"),
    }
    assert all(t["menu_opened"] and t["escape_returns"] for t in traps)

    tree = records["tree"]["pages"]
    assert [c["id"] for c in tree["/"]["charts"]] == []
    names = {n["control"]: n for n in tree["/candidate/<slug>"]["names"]}
    assert names["candidate-state"]["label"]
    assert names["candidate-state"]["chromium"]

    text, status = manual.tables_from(records["keyboard"], records["tree"], None)
    assert status == 0
    assert "| `/` | `/` |" in text
