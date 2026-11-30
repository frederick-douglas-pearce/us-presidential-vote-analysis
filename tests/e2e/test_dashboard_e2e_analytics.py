"""The analytics script in a browser (#506, D128): each of the four events fires once,
with its one property, on its action and on nothing else; the tag's before-send hook;
and the page with Umami's script blocked.

The browser guard (``conftest.py``) serves Umami's script address from
``umami_stub.js``, which only records ``umami.track`` calls on
``window.__umamiCalls``, so what these tests read is what the dashboard's own script
called. The stand-in never calls the hook, so the hook is called here directly, with
payloads shaped as the tracker's. The real tracker is the probe's
(``scripts/probe_umami_tracking.py --tagged``).

The API docs link goes off the loopback host, which the guard fails, so a test that
clicks it cancels the navigation in a bubble-phase listener of its own, after the
analytics listener (capture phase) has run, and records whether anything earlier had
cancelled it.
"""

from __future__ import annotations

import re
import sys
from typing import Any

import pytest
from playwright.sync_api import Page, expect

from explore import app as appmod  # noqa: F401  (registers the pages)
from explore import components, labels
from tests.e2e.dashboard_pages import (
    ELECTIONS_SUCCESS,
    LOWER_THUMB,
    PV,
    PV_BOX,
    RESOURCE_ERROR,
    assert_rendered,
)

pytestmark = pytest.mark.e2e

#: Long enough for a spurious send to land after the action that could have caused it.
SETTLE_MS = 1000
DOCS = f"#{components.NAV_API_DOCS_ID}"
CSV = "#elections-table-csv"
#: The /states page's success marker (``pages/states.py``'s ``PAGE_ID``), read from the
#: module as Dash registered it, ``pages.states``: importing it again under another name
#: would register the page twice.
STATES_PAGE = f"#{sys.modules['pages.states'].PAGE_ID}"


def calls(page: Page) -> list[list[Any]]:
    result: list[list[Any]] = page.evaluate("window.__umamiCalls || []")
    return result


def settled_calls(page: Page) -> list[list[Any]]:
    page.wait_for_timeout(SETTLE_MS)
    return calls(page)


def hold_the_docs_link(page: Page) -> None:
    """Cancel the API docs link's navigation after every other listener has run, and
    record whether one had already cancelled it."""
    page.evaluate(
        """(selector) => {
        window.__docsDefaultPrevented = null;
        document.querySelector(selector).addEventListener("click", (event) => {
            window.__docsDefaultPrevented = event.defaultPrevented;
            event.preventDefault();
        });
    }""",
        DOCS,
    )


def landed(page: Page, path: str = "/elections") -> None:
    page.goto(path)
    assert_rendered(page, ELECTIONS_SUCCESS)
    assert settled_calls(page) == [], "a page load sends no custom event"


def test_a_filter_change_sends_one_filter_change_with_its_key(page: Page) -> None:
    landed(page)
    page.locator(PV).get_by_role("option").click()
    expect(page).to_have_url(re.compile(r"/elections\?.*pv=1"))
    assert settled_calls(page) == [["filter-change", {"filter": "pv"}]]


def test_the_year_range_sends_years_once_on_release(page: Page) -> None:
    landed(page)
    thumb = page.locator(LOWER_THUMB)
    box = thumb.bounding_box()
    assert box is not None
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y, steps=8)
    assert settled_calls(page) == [], "a drag not yet released sends nothing"
    page.mouse.up()
    expect(page).to_have_url(re.compile(r"/elections\?.*year_from="))
    assert settled_calls(page) == [["filter-change", {"filter": "years"}]]


def test_back_and_forward_send_no_filter_change(page: Page) -> None:
    landed(page)
    page.locator(PV).get_by_role("option").click()
    expect(page).to_have_url(re.compile(r"pv=1"))
    page.go_back()
    expect(page).to_have_url(re.compile(r"/elections$"))
    page.go_forward()
    expect(page).to_have_url(re.compile(r"pv=1"))
    assert settled_calls(page) == [["filter-change", {"filter": "pv"}]]


def test_leaving_a_filtered_page_for_another_page_sends_no_filter_change(
    page: Page,
) -> None:
    """A write that changes the path is a page change, not a filter change, even when
    it drops the old page's filters: the States link from a filtered /elections."""
    landed(page, "/elections?pv=1")
    page.locator(f"#{components.NAV_LINK_IDS['states']}").click()
    page.locator(STATES_PAGE).wait_for()
    assert settled_calls(page) == []


def test_a_page_change_sends_no_filter_change(page: Page) -> None:
    landed(page)
    page.locator(f"#{components.NAV_LINK_IDS['states']}").click()
    page.locator(STATES_PAGE).wait_for()
    assert settled_calls(page) == []


def test_a_nav_link_that_clears_the_filters_sends_filter_change(page: Page) -> None:
    """D128 (owner, PR #671 round 1, DQ1): a same-path write that changes an
    allow-listed key is a filter change whatever made it, so the Elections link
    clicked on a filtered /elections, which clears the filter, sends one."""
    landed(page, "/elections?pv=1")
    page.locator(f"#{components.NAV_LINK_IDS['elections']}").click()
    expect(page).to_have_url(re.compile(r"/elections$"))
    assert settled_calls(page) == [["filter-change", {"filter": "pv"}]]


def test_the_states_map_figure_sends_metric(page: Page) -> None:
    page.goto("/states")
    page.locator(STATES_PAGE).wait_for()
    page.locator("#states-metric").click()
    page.get_by_role(
        "option", name=labels.STATES_HISTORY_HEADERS["state_first_election"]
    ).click()
    expect(page).to_have_url(re.compile(r"\?metric=state_first_election$"))
    assert settled_calls(page) == [["filter-change", {"filter": "metric"}]]


def test_an_election_states_filter_sends_its_key(page: Page) -> None:
    page.goto("/election/2016/states")
    page.locator("#election-states-page").wait_for()
    page.locator("#election-state").click()
    page.keyboard.type("Georgia")
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"\?state=GA$"))
    assert settled_calls(page) == [["filter-change", {"filter": "state"}]]


def test_campaign_tags_and_click_codes_are_never_reported(page: Page) -> None:
    landed(page, "/elections?utm_source=x&gclid=y")
    page.locator(PV).get_by_role("option").click()
    expect(page).to_have_url(re.compile(r"pv=1"))
    assert settled_calls(page) == [["filter-change", {"filter": "pv"}]]


def test_a_csv_download_sends_its_table(page: Page) -> None:
    landed(page)
    with page.expect_download():
        page.locator(CSV).click()
    assert settled_calls(page) == [["csv-download", {"table": "elections-table"}]]


def test_each_theme_button_sends_its_choice(page: Page) -> None:
    landed(page)
    for choice in ("dark", "auto", "light", "light"):
        # Through the button's icon: a click target can be the control's child.
        page.locator(f"#{components.THEME_BUTTON_IDS[choice]} > *").first.click()
    assert settled_calls(page) == [
        ["theme-choice", {"theme": "dark"}],
        ["theme-choice", {"theme": "auto"}],
        ["theme-choice", {"theme": "light"}],
        ["theme-choice", {"theme": "light"}],
    ]


def test_the_api_docs_link_sends_api_docs_link_without_holding_the_click(
    page: Page,
) -> None:
    landed(page)
    hold_the_docs_link(page)
    page.locator(DOCS).click()
    assert settled_calls(page) == [["api-docs-link", None]]
    assert page.evaluate("window.__docsDefaultPrevented") is False


def test_a_filtered_views_title_is_the_unfiltered_views(page: Page) -> None:
    """Every custom event carries ``document.title``; titles come from path
    variables only (D083), so a filter's value never reaches one."""
    landed(page)
    before = page.title()
    page.locator(PV).get_by_role("option").click()
    expect(page).to_have_url(re.compile(r"pv=1"))
    page.wait_for_timeout(SETTLE_MS)
    assert page.title() == before


# --- the hook ---------------------------------------------------------------------------


HOOK = "(args) => window.__exploreBeforeSend(args[0], args[1])"


def hook(page: Page, kind: str, payload: Any) -> Any:
    return page.evaluate(HOOK, [kind, payload])


def test_the_hook_passes_a_path_change_and_drops_a_same_path_pageview(
    page: Page,
) -> None:
    landed(page)
    base = page.evaluate("location.origin")
    first = {"url": f"{base}/elections?utm_source=x", "referrer": ""}
    assert hook(page, "event", first) == first
    assert hook(page, "event", {"url": f"{base}/elections?pv=1"}) is None
    second = {"url": f"{base}/states", "referrer": f"{base}/elections?pv=1"}
    assert hook(page, "event", second) == second, "a pageview keeps its referrer"
    assert hook(page, "identify", {"id": "x"}) == {"id": "x"}


def test_the_hook_strips_an_events_address_of_its_query(page: Page) -> None:
    landed(page)
    base = page.evaluate("location.origin")
    same_site = {
        "name": "csv-download",
        "data": {"table": "elections-table"},
        "url": f"{base}/elections?pv=1&year_from=1900#x",
        "referrer": f"{base}/states?metric=margin",
        "title": "Elections",
    }
    assert hook(page, "event", same_site) == {
        **same_site,
        "url": f"{base}/elections",
        "referrer": f"{base}/states",
    }
    relative = {"name": "filter-change", "url": "/elections?pv=1", "referrer": ""}
    assert hook(page, "event", relative)["url"] == "/elections"
    external = {
        "name": "api-docs-link",
        "url": f"{base}/elections",
        "referrer": "https://example.org/a?q=1",
    }
    assert hook(page, "event", external)["referrer"] == "https://example.org/a?q=1"


def test_the_hook_never_mutates_its_payload(page: Page) -> None:
    landed(page)
    unchanged = page.evaluate(
        """() => {
        const payload = {name: "theme-choice", url: "/elections?pv=1",
                         referrer: location.origin + "/states?pv=1"};
        const before = JSON.stringify(payload);
        window.__exploreBeforeSend("event", payload);
        return JSON.stringify(payload) === before;
    }"""
    )
    assert unchanged is True


# --- with Umami's script blocked --------------------------------------------------------


@pytest.mark.umami_script(abort=True)
@pytest.mark.expected_console_error(RESOURCE_ERROR)
def test_with_umamis_script_blocked_every_control_still_works(page: Page) -> None:
    """The privacy page's "nothing on this site breaks when Umami's script fails to
    load" (#505's review), for the controls the analytics script instruments and the
    URL writes it wraps: the page renders; the popular-vote filter and the year slider
    write the URL and apply (the box is checked; the lower bound moves); the CSV link stays its ``data:`` download; the Dark and
    Auto buttons apply their choice; the API docs link's click is not cancelled; a
    client-side navigation works; and nothing throws (the guard fails on a page error).
    The one console error is the blocked script's."""
    page.goto("/elections")
    assert_rendered(page, ELECTIONS_SUCCESS)
    assert page.evaluate("typeof window.umami") == "undefined"
    page.locator(PV).get_by_role("option").click()
    expect(page).to_have_url(re.compile(r"pv=1"))
    expect(page.locator(PV_BOX)).to_be_checked()
    with page.expect_download():
        page.locator(CSV).click()
    expect(page.locator(CSV)).to_have_attribute("href", re.compile(r"^data:text/csv"))
    page.locator(f"#{components.THEME_BUTTON_IDS['dark']}").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.locator(f"#{components.THEME_BUTTON_IDS['auto']}").click()
    expect(page.locator("html")).not_to_have_attribute("data-theme", re.compile(".+"))
    before = page.locator(LOWER_THUMB).get_attribute("aria-valuenow")
    assert before is not None
    page.locator(LOWER_THUMB).press("ArrowRight")
    expect(page).to_have_url(re.compile(r"year_from="))
    # The router re-renders the slider from the new URL: located afresh.
    expect(page.locator(LOWER_THUMB)).to_have_attribute(
        "aria-valuenow", str(int(before) + 1)
    )
    hold_the_docs_link(page)
    page.locator(DOCS).click()
    assert page.evaluate("window.__docsDefaultPrevented") is False
    page.locator(f"#{components.NAV_LINK_IDS['states']}").click()
    page.locator(STATES_PAGE).wait_for()
    assert page.evaluate("window.__umamiCalls") is None
