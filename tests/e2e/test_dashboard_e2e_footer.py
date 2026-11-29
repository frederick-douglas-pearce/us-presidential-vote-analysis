"""The site footer in a browser (#505): the privacy link on every page.

The footer sits in the shared layout after the main landmark, so it shows in every page
state; these tests load a data page, the custom 404 page and a degraded page, and check
that it is the page's one ``contentinfo`` landmark, that its link is visible and that Tab
reaches it after the page's last focusable element, and that following it opens the
privacy page as a client-side navigation. No console error and no off-host request are
asserted for every test by ``conftest._browser_guard``.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from explore import components, labels
from tests.e2e.dashboard_pages import (
    HOME_SUCCESS,
    NOT_FOUND_ERROR,
    PAGE_NOT_FOUND,
    UNAVAILABLE,
)

pytestmark = pytest.mark.e2e

FOOTER = f"#{components.SITE_FOOTER_ID}"

#: A data page, the custom 404 page and a degraded page (the e2e server answers an
#: unrecorded path ``ApiUnavailable``; ``/state/NY`` is one), each with its marker.
STATES = [
    pytest.param("/", HOME_SUCCESS, id="data"),
    pytest.param(
        "/no-such-page",
        PAGE_NOT_FOUND,
        id="not-found",
        marks=[
            pytest.mark.expected_console_error(NOT_FOUND_ERROR),
            pytest.mark.plotlyjs_fetches(0),
        ],
    ),
    pytest.param("/state/NY", UNAVAILABLE, id="degraded"),
]


@pytest.mark.parametrize(("path", "marker"), STATES)
def test_every_page_state_shows_the_privacy_link_last_in_tab_order(
    page: Page, path: str, marker: str
) -> None:
    page.goto(path)
    page.locator(marker).wait_for()
    expect(page.get_by_role("contentinfo")).to_have_count(1)
    link = page.locator(f"{FOOTER} a")
    expect(link).to_have_count(1)
    expect(link).to_be_visible()
    expect(link).to_have_text(labels.SITE_FOOTER_PRIVACY_LINK)
    expect(link).to_have_attribute("href", "/privacy")
    # With no positive tab index anywhere in the document (checked here, header and
    # footer included, in each of the three states in STATES), Tab follows document
    # order, so the last focusable element in document order is the last one Tab
    # reaches.
    order = page.evaluate(
        """footerId => {
            const all = [...document.querySelectorAll(
                "a[href], button, input, select, textarea, [tabindex]")]
                .filter(el => el.tabIndex >= 0 && el.getClientRects().length);
            return {
                positive: [...document.querySelectorAll("*")]
                    .filter(el => el.tabIndex > 0).map(el => el.outerHTML.slice(0, 80)),
                last: all[all.length - 1].closest("#" + footerId) !== null,
            };
        }""",
        components.SITE_FOOTER_ID,
    )
    assert order["positive"] == [], order["positive"]
    assert order["last"], "the footer's link is not the last focusable element"


def test_the_link_opens_the_privacy_page_without_a_document_load(page: Page) -> None:
    page.goto("/")
    page.locator(HOME_SUCCESS).wait_for()
    documents: list[str] = []
    page.on(
        "request",
        lambda r: documents.append(r.url) if r.resource_type == "document" else None,
    )
    page.locator(f"{FOOTER} a").click()
    page.locator("#privacy-page").wait_for()
    expect(page).to_have_url(re.compile(r"/privacy$"))
    assert documents == []
    expect(page.get_by_role("heading", level=1)).to_have_text(labels.PRIVACY_HEADING)
