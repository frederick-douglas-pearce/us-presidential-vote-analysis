"""Page section cards in a browser (#567, D111).

Each page section is one ``.card``: a top and a bottom rule in ``--card-edge`` and the
space around them, with no side edge and no side padding. The edge is decorative
(below 3:1, ``DECORATIVE`` in ``tests/unit/test_dashboard_theme.py``), so the space is
what separates the sections, and these tests measure it, on every page that shows a
card at each layout width: the space between a card and what is before and after it,
the space between a card's edge and what it holds, and that the space into a card is
larger than any space between the things inside it. Under forced colors the edge stays
a visible solid rule. No console error and no off-host request are asserted for every
test by ``conftest._browser_guard``.
"""

from __future__ import annotations

from typing import Any

import pytest
from playwright.sync_api import Page

from tests.e2e.dashboard_pages import (
    CANDIDATE_SUCCESS,
    ELECTION_SUCCESS,
    ELECTIONS_SUCCESS,
    HOME_SUCCESS,
    MAJORITY_SUCCESS,
    MEASURE_PX,
    NARROW_DESKTOP,
    OVER_TIME_SUCCESS,
    PER_CAPITA_SUCCESS,
    PHONE_WIDTHS,
    STATE_PER_CAPITA_SUCCESS,
    STATE_RESULTS_SUCCESS,
    STATE_SUCCESS,
    STATES_SUCCESS,
    WIDE_WIDTHS,
    assert_layout_holds,
    contrast_ratio,
)

pytestmark = pytest.mark.e2e

#: Every page that shows a card, at a recorded value, with its success marker and how
#: many cards it shows (the unit suite's ``CARD_COUNTS``).
CARD_PAGES: dict[str, tuple[str, int]] = {
    "/": (HOME_SUCCESS, 1),
    "/states": ("#states", 2),  # the history table (#641), then the list
    "/elections": (ELECTIONS_SUCCESS, 1),
    "/elections/majority": (MAJORITY_SUCCESS, 1),
    "/elections/over-time": (OVER_TIME_SUCCESS, 1),
    "/election/2016": (ELECTION_SUCCESS, 1),
    "/election/2016/states": (STATES_SUCCESS, 1),
    "/election/2016/per-capita": (PER_CAPITA_SUCCESS, 1),
    "/state/GA": (STATE_SUCCESS, 1),  # C7 and C10 with their one table (#618)
    # T4, on its own page since #619.
    "/state/GA/elections": (STATE_RESULTS_SUCCESS, 1),
    "/state/GA/per-capita": (STATE_PER_CAPITA_SUCCESS, 1),
    "/candidate/andrew-jackson": (CANDIDATE_SUCCESS, 1),
    # One card per section, each opened by its H2 (#505).
    "/privacy": ("#privacy-page", 6),
}
WIDTHS = [*WIDE_WIDTHS, NARROW_DESKTOP, *PHONE_WIDTHS]

#: The least space between a card's rule and the nearest thing outside it (1.5rem).
GAP_OUTSIDE_PX = 24
#: The least space between a card's rule and what it holds (0.75rem).
INSET_PX = 12


def open_page(page: Page, path: str, width: int) -> str:
    """``path`` at ``width``, its charts drawn; returns its success marker."""
    success, _ = CARD_PAGES[path]
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(path)
    page.locator(success).wait_for()
    # A chart's height settles only once plotly.js has drawn it.
    page.wait_for_function(
        """() => [...document.querySelectorAll("figure.chart")]
            .every(f => f.querySelector(".main-svg"))"""
    )
    return success


GEOMETRY = """() => {
    // Drawn: a box with height, not inside a closed <details> (a closed column-name
    // list or chart caption keeps layout boxes Chromium never paints).
    const shown = el => el.getBoundingClientRect().height > 0
        && el.checkVisibility({visibilityProperty: true, contentVisibilityAuto: true});
    // What is painted before and after a card in document order, anywhere in the
    // page's main content (not only the card's siblings: home's and the States list's
    // card is its body's first child, under a lede outside that body; #567's review),
    // and in the site footer after it, which is what follows the last card on a page
    // with no provenance footer (the privacy page, #505).
    const painted = [
        ...document.querySelectorAll("main *, .site-footer, .site-footer *"),
    ].filter(shown);
    const before = card => painted.filter(el => !el.contains(card)
        && !card.contains(el)
        && (el.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING));
    const after = card => painted.filter(el => !el.contains(card)
        && !card.contains(el)
        && (el.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_PRECEDING));
    return [...document.querySelectorAll(".card")].map(card => {
        const r = card.getBoundingClientRect();
        const s = getComputedStyle(card);
        const top = r.top + parseFloat(s.borderTopWidth);
        const bottom = r.bottom - parseFloat(s.borderBottomWidth);
        const inside = [...card.querySelectorAll("*")].filter(shown)
            .map(el => el.getBoundingClientRect());
        const first = Math.min(...inside.map(b => b.top));
        const last = Math.max(...inside.map(b => b.bottom));
        const kids = [...card.children].filter(shown)
            .map(el => el.getBoundingClientRect());
        const between = kids.slice(1).map((b, i) => b.top - kids[i].bottom);
        const ups = before(card).map(el => el.getBoundingClientRect().bottom);
        const downs = after(card).map(el => el.getBoundingClientRect().top);
        const above = ups.length ? Math.max(...ups) : null;
        const below = downs.length ? Math.min(...downs) : null;
        const holder = card.parentElement.getBoundingClientRect();
        return {
            gapBefore: above === null ? null : r.top - above,
            gapAfter: below === null ? null : below - r.bottom,
            insetTop: first - top,
            insetBottom: bottom - last,
            into: above === null ? null : first - above,
            widestWithin: Math.max(0, ...between),
            left: r.left, width: r.width, holder: holder.width,
            side: [s.borderLeftWidth, s.borderRightWidth,
                   s.paddingLeft, s.paddingRight],
            wide: [...card.querySelectorAll("p, figcaption")]
                .filter(el => el.getBoundingClientRect().width > MEASURE_PX + 0.5).length,
        };
    });
}""".replace("MEASURE_PX", str(MEASURE_PX))


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("path", list(CARD_PAGES))
def test_space_separates_every_card(page: Page, path: str, width: int) -> None:
    open_page(page, path, width)
    _, count = CARD_PAGES[path]
    found: list[dict[str, Any]] = page.evaluate(GEOMETRY)
    assert len(found) == count, found
    for card in found:
        # No side edge or side padding: a card is exactly as wide as the page body
        # that holds it, so it takes no width from a table or a chart (the owner's
        # choice at #567's plan gate).
        assert card["side"] == ["0px", "0px", "0px", "0px"], card
        assert abs(card["width"] - card["holder"]) <= 1, card
        # Running text keeps the measure inside a card (D102(f)).
        assert card["wide"] == 0, card
        # Every card has something painted above it (at least the page's heading)
        # and below it (the provenance footer, or the site footer on a page without one,
        # #505), so no check is skipped.
        assert card["gapBefore"] is not None and card["gapAfter"] is not None, card
        # The space around a card, and inside its rules.
        assert card["gapBefore"] >= GAP_OUTSIDE_PX, card
        assert card["gapAfter"] >= GAP_OUTSIDE_PX, card
        assert card["insetTop"] >= INSET_PX, card
        assert card["insetBottom"] >= INSET_PX, card
        # Spacing alone separates the sections: the way into a card is wider than any
        # gap between the things inside it.
        assert card["into"] > card["widestWithin"], card


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize(
    ("path", "tables"),
    [("/", ()), ("/states", ("#states-history",)), ("/privacy", ())],
)
def test_every_width_keeps_order_measure_and_tables(
    page: Page, path: str, tables: tuple[str, ...], width: int
) -> None:
    """Home, the States page and the privacy page take the layout checks every other
    page's own suite runs (#567's 360 px criterion; none had a layout test; the privacy
    page since #505, whose text wraps anywhere so its hosts and its line of code never
    scroll the page sideways at 360 px). The checks root at ``main``, which holds the
    cards, their headings, home's browse links and, where a page has one, the
    provenance footer (#567's review, round 2); the privacy page has none. Home and the
    privacy page show no table; the States page shows its history table since #641,
    which the table check holds."""
    open_page(page, path, width)
    assert_layout_holds(page, "main", tables, width, tables_expected=bool(tables))


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_forced_colors_keep_each_card_s_rules(page: Page, scheme: str) -> None:
    """In both forced palettes (Chromium's emulation), the state history's one card
    (C7 and C10 with their one table since #618; T4's left with #619) keeps a solid top
    and bottom rule at least 1 px wide, at 3:1 against the page's backdrop: the edge
    stays visible rather than being lost."""
    page.emulate_media(color_scheme=scheme, forced_colors="active")  # type: ignore[arg-type]
    open_page(page, "/state/GA", 390)
    painted = page.evaluate(
        """() => ({
            cards: [...document.querySelectorAll(".card")].map(card => {
                const s = getComputedStyle(card);
                return {
                    top: [parseFloat(s.borderTopWidth), s.borderTopStyle,
                          s.borderTopColor],
                    bottom: [parseFloat(s.borderBottomWidth), s.borderBottomStyle,
                             s.borderBottomColor],
                };
            }),
            backdrop: getComputedStyle(document.body).backgroundColor,
        })"""
    )
    assert len(painted["cards"]) == 1, painted
    for card in painted["cards"]:
        for width, style, color in (card["top"], card["bottom"]):
            assert width >= 1 and style == "solid", painted
            assert contrast_ratio(color, painted["backdrop"]) >= 3.0, (color, painted)
