"""The privacy page and the site footer (#505), and the index template's ``lang``
(#683, ``TestIndexTemplate``).

The page reads no data (``app.is_static_page``); the D070(b) guard's static branch and
source lint (``test_dashboard_guards.py``) hold it to that, and the sitemap's exact list
(``test_dashboard_crawl.py``) to being listed. These tests pin what it says and where it
is linked from.
"""

from __future__ import annotations

from typing import Any

import dash
import pytest

from explore import api, components, labels
from explore import app as appmod
from explore.config import (
    CANONICAL_HOST,
    SITE_TITLE,
    UMAMI_COLLECT_HOST,
    UMAMI_SCRIPT_HOST,
)
from tests.unit.test_dashboard_app import (
    cached_client,
    get,
    offline_client,
    route,
    url,
)
from tests.unit.test_dashboard_nav import nodes, text

PRIVACY = dash.page_registry["pages.privacy"]


class _DownClient:
    """Every view fails, as when the API is down."""

    def view(self) -> Any:
        raise api.ApiUnavailable("GET: HTTP 503")


@pytest.fixture(autouse=True)
def _offline_process_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "CLIENT", offline_client())


def page() -> Any:
    return PRIVACY["layout"]()


def of_type(tree: Any, name: str) -> list[Any]:
    return [n for n in nodes(tree) if type(n).__name__ == name]


class TestRegistry:
    def test_it_is_the_one_static_page_at_its_path(self) -> None:
        assert PRIVACY["path"] == components.PRIVACY_PATH == "/privacy"
        assert appmod.is_static_page(PRIVACY)
        assert appmod.static_page_problems(PRIVACY) == []
        assert (PRIVACY["prefetch"], PRIVACY["on_miss"], PRIVACY["nav"]) == ((), (), None)

    def test_its_title_and_description(self) -> None:
        assert PRIVACY["title"] == f"{labels.PRIVACY_HEADING} — {SITE_TITLE}"
        assert PRIVACY["description"] == labels.PRIVACY_DESCRIPTION

    @pytest.mark.parametrize(
        ("change", "problem"),
        [
            ({"success": None}, "declares no success marker"),
            ({"validate": object()}, "declares a validate"),
            ({"query": lambda s: []}, "declares a query parser"),
        ],
    )
    def test_a_static_page_out_of_contract_is_named(
        self, change: dict[str, Any], problem: str
    ) -> None:
        assert appmod.static_page_problems({**PRIVACY, **change}) == [problem]

    def test_a_page_that_reads_data_is_not_static(self) -> None:
        assert not appmod.is_static_page({**PRIVACY, "prefetch": (api.META_PATH,)})
        assert not appmod.is_static_page({**PRIVACY, "on_miss": ("/v1/x",)})
        assert not appmod.is_static_page(appmod.NOT_FOUND_PAGE)


class TestIndex:
    @pytest.mark.parametrize("path", ["/privacy", "/privacy?x=1"])
    def test_it_answers_200_with_its_canonical_link(self, path: str) -> None:
        status, head, body = get(path)
        assert (status, head.canonical, head.noindex) == (200, url("/privacy"), False)
        assert f"<title>{labels.PRIVACY_HEADING} — " in body


class TestContent:
    def test_the_sections_follow_the_content_model_in_order(self) -> None:
        tree = page()
        assert [h.children for h in of_type(tree, "H1")] == [labels.PRIVACY_HEADING]
        assert [h.children for h in of_type(tree, "H2")] == [
            labels.PRIVACY_MEASURED_HEADING,
            labels.PRIVACY_PAGEVIEW_HEADING,
            labels.PRIVACY_OPT_OUT_HEADING,
            labels.PRIVACY_SEARCH_HEADING,
            labels.PRIVACY_HOSTING_HEADING,
            labels.PRIVACY_CONTACT_HEADING,
        ]

    def test_every_sentence_is_its_label_with_its_links_filled(self) -> None:
        shown = [text(p) for p in of_type(page(), "P")]
        links = {k: t for k, (t, _) in labels.PRIVACY_LINKS.items()}
        filled = {
            **links,
            "code": labels.PRIVACY_OPT_OUT_CODE,
            "email": labels.PRIVACY_CONTACT_LINK,
            "host": CANONICAL_HOST,
            "script_host": UMAMI_SCRIPT_HOST,
            "collect_host": UMAMI_COLLECT_HOST,
        }
        assert shown == [
            labels.PRIVACY_LEDE,
            *(
                s.format(**filled)
                for s in (
                    labels.PRIVACY_MEASURED,
                    labels.PRIVACY_HOSTS,
                    labels.PRIVACY_THEME_STORED,
                    labels.PRIVACY_PAGEVIEW_INTRO,
                    labels.PRIVACY_SESSIONS,
                    labels.PRIVACY_IP_LOGS,
                    labels.PRIVACY_PAGE_CHANGES,
                    labels.PRIVACY_EVENTS_INTRO,
                    labels.PRIVACY_RETENTION,
                    labels.PRIVACY_OPT_OUT_BLOCK,
                    labels.PRIVACY_OPT_OUT_STORAGE,
                    labels.PRIVACY_SEARCH,
                    labels.PRIVACY_HOSTING_GOOGLE,
                    labels.PRIVACY_HOSTING_CLOUDFLARE,
                    labels.PRIVACY_HOSTING_PLOTLY,
                    labels.PRIVACY_CONTACT,
                )
            ),
        ]
        items = [li.children for li in of_type(page(), "Li")]
        assert items == [*labels.PRIVACY_PAGEVIEW_ITEMS, *labels.PRIVACY_EVENT_ITEMS]

    def test_each_link_goes_where_its_label_says(self) -> None:
        anchors = {a.children: a.href for a in of_type(page(), "A")}
        assert anchors == {
            **dict(labels.PRIVACY_LINKS.values()),
            labels.PRIVACY_CONTACT_LINK: f"mailto:{labels.PRIVACY_CONTACT_EMAIL}",
        }

    def test_the_contact_is_the_blogs_address_and_not_shown(self) -> None:
        # The blog's privacy page links "email" to this address (the owner, #505).
        assert labels.PRIVACY_CONTACT_EMAIL == "frederick.douglas.pearce@gmail.com"
        assert labels.PRIVACY_CONTACT_EMAIL not in text(page())

    def test_it_names_the_provider_its_hosts_and_its_retention(self) -> None:
        shown = text(page())
        for fact in ("Umami Cloud", "cloud.umami.is", "gateway.umami.is", "six months"):
            assert fact in shown, fact

    def test_the_only_address_umami_sends_from_is_the_canonical_host(self) -> None:
        """The host comes from config, never a second literal in labels (#505)."""
        assert "{host}" in labels.PRIVACY_HOSTS
        assert CANONICAL_HOST not in labels.PRIVACY_HOSTS
        assert f"own address, {CANONICAL_HOST}." in text(page())

    def test_the_opt_out_code_is_code(self) -> None:
        assert [c.children for c in of_type(page(), "Code")] == [
            labels.PRIVACY_OPT_OUT_CODE
        ]

    def test_it_no_longer_says_umami_is_not_on_yet(self) -> None:
        """#506 ships the tracker, so #505's stand-in sentence is gone (its AC: the
        privacy page matches what shipped)."""
        assert not hasattr(labels, "PRIVACY_NOT_YET_ON")
        shown = text(page())
        assert "not turned on" not in shown
        assert "This site measures its traffic with" in shown

    def test_umamis_hosts_come_from_config(self) -> None:
        """The page names the hosts the tag is built from, never second literals in
        labels (#505's review; #506)."""
        for sentence in (labels.PRIVACY_HOSTS, labels.PRIVACY_OPT_OUT_BLOCK):
            assert "{script_host}" in sentence
            assert UMAMI_SCRIPT_HOST not in sentence
        assert "{collect_host}" in labels.PRIVACY_HOSTS
        assert UMAMI_COLLECT_HOST not in labels.PRIVACY_HOSTS
        shown = text(page())
        assert f"loads from {UMAMI_SCRIPT_HOST} and sends its data to" in shown
        assert f"to {UMAMI_COLLECT_HOST}, only from" in shown
        assert f"that blocks {UMAMI_SCRIPT_HOST} will do it" in shown

    def test_no_action_record_says_what_a_filter_was_set_to(self) -> None:
        """Every custom event's address loses its query in the tag's hook (#506,
        option A), and the page says so."""
        assert "not the filters in its address" in labels.PRIVACY_EVENTS_INTRO
        assert "with which ones changed but not what they were set to" in (
            labels.PRIVACY_EVENT_ITEMS[3]
        )

    def test_it_says_a_pageviews_referrer_carries_the_previous_pages_filters(
        self,
    ) -> None:
        """The hook's pageview branch leaves the referrer whole, so after a move within
        the site it carries the previous page's filters (PR #671 round 1, DQ2)."""
        assert labels.PRIVACY_PAGEVIEW_ITEMS[2].endswith(
            "including, when that page was on this site, any filters in it"
        )

    def test_it_renders_the_same_with_the_api_down(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        before = str(page().to_plotly_json())
        monkeypatch.setattr(api, "CLIENT", _DownClient())
        assert str(page().to_plotly_json()) == before
        assert components.UNAVAILABLE_MESSAGE not in before

    def test_a_sentence_naming_no_link_fails(self) -> None:
        layout_globals = PRIVACY["layout"].__globals__
        with pytest.raises(KeyError):
            layout_globals["sentence"]("A {nothing} here.")


class TestSiteFooter:
    def test_the_layout_holds_one_footer_after_main_with_the_privacy_link(self) -> None:
        children = appmod.app.layout.children
        kinds = [type(c).__name__ for c in children]
        assert kinds == ["Header", "Main", "Footer", "Store"]
        footer = children[2]
        assert (footer.id, footer.className) == (components.SITE_FOOTER_ID, "site-footer")
        (link,) = of_type(footer, "Link")
        assert (link.children, link.href) == (labels.SITE_FOOTER_PRIVACY_LINK, "/privacy")
        # Outside the page container: every page state shows it, the not-found and
        # degraded states included; a second footer anywhere is not another one.
        assert [f for f in nodes(appmod.app.layout) if type(f).__name__ == "Footer"] == [
            footer
        ]
        assert not hasattr(footer, "aria-label")

    def test_the_page_itself_holds_no_privacy_link(self) -> None:
        """The footer's is the one; the page's links all leave the site."""
        response = route("/privacy")
        assert response.status_code == 200
        assert "'href': '/privacy'" not in str(response.get_json())
        assert "'href': '/privacy'" in str({"href": "/privacy"})  # the form it reads


class TestIndexTemplate:
    """The index template's two rewrites: Dash's scripts wrapper is a ``div``, so the
    site footer is the one footer (#505); and ``<html>`` names the page's language
    (#683, WCAG 3.1.1)."""

    @pytest.mark.parametrize(
        ("path", "cached", "status"),
        [
            ("/", False, 200),
            ("/privacy", False, 200),  # the static page
            ("/election/1825", False, 200),  # a validated page, its source cold
            ("/election/1825", True, 404),  # its source cached: refused, not found
            ("/election/2016", True, 200),  # its source cached: accepted
            ("/no-such-page", False, 404),  # the custom-404 page
        ],
    )
    def test_every_served_index_names_its_language(
        self, monkeypatch: pytest.MonkeyPatch, path: str, cached: bool, status: int
    ) -> None:
        """Each branch ``ExploreDash.index`` renders a page by serves the one template
        (a moved path's 302 renders none). The
        degraded state has no index of its own: it renders in the routing callback,
        inside a page whose index is one of these."""
        if cached:
            cached_client(monkeypatch)
        code, _, body = get(path)
        assert code == status
        start = body.index("<html")
        assert body[start : body.index(">", start) + 1] == '<html lang="en">'
        assert body.count("<html") == 1

    def test_dashs_default_template_has_one_bare_html_tag(self) -> None:
        """The premise (Dash 4.5.0): a template without it fails the import."""
        template = dash.dash._default_index
        assert template.count("<html") == 1 and template.count("<html>") == 1
        rewritten = appmod.index_with_language(template)
        assert '<html lang="en">' in rewritten and "<html>" not in rewritten
        assert appmod.HTML_LANG == "en"
        with pytest.raises(RuntimeError):  # no bare <html>
            appmod.index_with_language(rewritten)
        with pytest.raises(RuntimeError):  # two bare <html>
            appmod.index_with_language(template.replace("<html>", "<html>" * 2))
        with pytest.raises(RuntimeError):  # one bare <html> beside another <html
            appmod.index_with_language(
                template.replace("<html>", '<html><html lang="fr">')
            )

    def test_the_served_index_has_no_footer_element(self) -> None:
        _, _, body = get("/")
        # The layout renders in the browser; the index itself carries no footer.
        assert "<footer" not in body
        assert '<script id="_dash-config"' in body

    def test_dashs_default_template_still_wraps_its_scripts_in_a_footer(self) -> None:
        """The premise (Dash 4.5.0): a template without the wrapper fails the import."""
        template = dash.dash._default_index
        assert template.count("<footer>") == 1
        rewritten = appmod.index_without_a_footer(template)
        assert "<footer>" not in rewritten and rewritten.count("<div>") >= 1
        with pytest.raises(RuntimeError):
            appmod.index_without_a_footer(rewritten)
