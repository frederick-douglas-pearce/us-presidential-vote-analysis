"""The year-range slider's handle names in a browser (#685; WCAG 2.5.3, 2.4.6).

Dash 4.5.0 names the two handles "Minimum" and "Maximum"; ``app.SLIDER_NAMES_HEAD_SCRIPT``
names each by the slider's visible label and a ``labels`` suffix. The names are those
Playwright's role selector computes from the DOM, in Chromium (the suite's browser;
Firefox's names are the manual ``scripts/a11y_manual.py atspi`` run's), never the bare
attribute, and the "from" handle must hold the lower year. Checked on each of the six
templates with a slider on load and after a value change (once the router's re-render
has landed); after a remount (two client-side navigations that replace the slider,
proven by the old handle leaving the document); and after a rewrite of a handle's name.
Under Dash 4.5.0 each mount writes Dash's names onto handles already in the document, as
an ``aria-label`` change, which is what the script's one watch answers. Each check after an
event is one read, not a retrying one: a retrying read would pass on the first good
name even if the script had stopped working.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Page, Response

import explore.app  # noqa: F401  (registers the pages)
from explore import labels
from explore.app import SLIDER_HANDLE_SUFFIXES
from tests.e2e.dashboard_pages import (
    ELECTIONS_SUCCESS,
    MAJORITY_SUCCESS,
    OVER_TIME_SUCCESS,
    ROUTER_OUTPUT,
    STATE_PER_CAPITA_SUCCESS,
    STATE_RESULTS_SUCCESS,
    STATE_SUCCESS,
    UPDATE_PATH,
)

pytestmark = pytest.mark.e2e

#: The six templates with a year-range slider, each at a recorded path, with the
#: element its success render carries.
SLIDER_PAGES = [
    ("/elections", ELECTIONS_SUCCESS),
    ("/elections/majority", MAJORITY_SUCCESS),
    ("/elections/over-time", OVER_TIME_SUCCESS),
    ("/state/GA", STATE_SUCCESS),
    ("/state/GA/elections", STATE_RESULTS_SUCCESS),
    ("/state/GA/per-capita", STATE_PER_CAPITA_SUCCESS),
]

#: What Dash calls the handles; neither may be any part of a name.
DASH_NAMES = ("Minimum", "Maximum")

#: Two animation frames: the script's observer runs as a microtask before either, so
#: once both have passed any name it was going to write is written.
FRAMES = "new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"

#: The visible label's text for the one slider on the page, read from the ``label``
#: whose ``for`` is the slider's id, as the script reads it.
LABEL_TEXT = """() => {
  const sliders = document.querySelectorAll('.dash-slider-container');
  if (sliders.length !== 1) { return null; }
  const label = [...document.getElementsByTagName('label')]
    .find(l => l.htmlFor === sliders[0].id);
  return label ? label.textContent.trim() : null;
}"""


def assert_named(page: Page) -> None:
    """One read of the page's slider handles: exactly two, each named by the visible
    label (which is ``labels.YEARS_FILTER``) then its suffix, and neither by Dash."""
    text = page.evaluate(LABEL_TEXT)
    assert text == labels.YEARS_FILTER
    sliders = page.get_by_role("slider")
    assert sliders.count() == 2
    names = [text + suffix for suffix in SLIDER_HANDLE_SUFFIXES]
    assert names[0] != names[1]
    for name in names:
        assert page.get_by_role("slider", name=name, exact=True).count() == 1, name
    for dash_name in DASH_NAMES:
        assert page.get_by_role("slider", name=dash_name).count() == 0, dash_name
    # Which handle is which: the "from" handle holds the lower year.
    low, high = (
        int(
            page.get_by_role("slider", name=name, exact=True).get_attribute(
                "aria-valuenow"
            )
            or "nan"
        )
        for name in names
    )
    assert low < high, (low, high)


def is_router_update(response: Response) -> bool:
    if urlsplit(response.url).path != UPDATE_PATH:
        return False
    body: Any = response.request.post_data_json
    return isinstance(body, dict) and body.get("output") == ROUTER_OUTPUT


def open_page(page: Page, path: str, success: str) -> None:
    page.goto(path)
    page.locator(success).wait_for()
    page.get_by_role("slider").first.wait_for()
    page.evaluate(FRAMES)


@pytest.mark.parametrize(("path", "success"), SLIDER_PAGES)
def test_the_handles_are_named_by_the_label_on_load(
    page: Page, path: str, success: str
) -> None:
    open_page(page, path, success)
    assert_named(page)


@pytest.mark.parametrize(("path", "success"), SLIDER_PAGES)
def test_the_handles_keep_their_names_after_a_value_change(
    page: Page, path: str, success: str
) -> None:
    """ArrowRight moves the lower handle a year; the filter callback writes the URL
    and the router re-renders the page, the slider included. The read waits for the
    router's response and two frames, so it sees the re-render."""
    open_page(page, path, success)
    with page.expect_response(is_router_update):
        page.get_by_role("slider").first.press("ArrowRight")
    page.locator(success).wait_for()
    page.get_by_role("slider").first.wait_for()
    page.evaluate(FRAMES)
    assert "year_from=" in page.url
    assert_named(page)


@pytest.mark.parametrize(
    ("start", "start_success", "nav_label", "link", "end_success"),
    [
        (
            "/elections",
            ELECTIONS_SUCCESS,
            labels.ELECTIONS_SECTIONS_LABEL,
            labels.SECTION_MAJORITY,
            MAJORITY_SUCCESS,
        ),
        (
            "/state/GA",
            STATE_SUCCESS,
            labels.STATE_SECTIONS_LABEL,
            labels.SECTION_RESULTS_BY_ELECTION,
            STATE_RESULTS_SUCCESS,
        ),
    ],
)
def test_the_handles_are_named_after_a_remount(
    page: Page,
    start: str,
    start_success: str,
    nav_label: str,
    link: str,
    end_success: str,
) -> None:
    """A client-side navigation to another slider page replaces the slider: the old
    handle leaves the document, so the new handles are new elements, onto which React
    writes Dash's names once they are in the document; the script names them
    again."""
    open_page(page, start, start_success)
    old = page.get_by_role("slider").first.element_handle()
    page.evaluate("window.__e2e_mark = 1")
    nav = page.get_by_role("navigation", name=nav_label)
    with page.expect_response(is_router_update):
        nav.get_by_role("link", name=link).click()
    page.locator(end_success).wait_for()
    page.get_by_role("slider").first.wait_for()
    page.evaluate(FRAMES)
    assert page.evaluate("window.__e2e_mark") == 1, "a document load, not a remount"
    assert old.evaluate("e => e.isConnected") is False, "the slider was not remounted"
    assert_named(page)


def test_a_rewritten_name_is_restored(page: Page) -> None:
    """Whatever writes a handle's ``aria-label`` back to Dash's name, the script
    names it again: a bare ``setAttribute`` on a named handle, after the mount, so
    this fails when the script stops watching ``aria-label`` (as the on-load tests
    do). It also shows the script's own write settles (the page stays responsive and
    named). Which page does not matter, so one is enough."""
    open_page(page, "/elections", ELECTIONS_SUCCESS)
    assert_named(page)
    for index, dash_name in enumerate(DASH_NAMES):
        page.get_by_role("slider").nth(index).evaluate(
            f"e => e.setAttribute('aria-label', '{dash_name}')"
        )
    page.evaluate(FRAMES)
    assert_named(page)
