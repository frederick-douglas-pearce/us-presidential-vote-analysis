"""The privacy page (#505): what this site records when you visit, who keeps it, and
how to opt out, linked from the site footer on every page.

It reads no API data: it declares no prefetch and no fill on a miss, so app.py counts it
a static page (``app.is_static_page``), which must render its success marker with every
connection refused and with the API answering (the D070(b) guard's static branch,
``STATIC_PAGES`` in ``test_dashboard_guards.py``), and whose module imports
nothing from ``explore.api`` and registers no callback (the guard's source lint,
``test_a_static_page_imports_no_api_and_registers_no_callback``). All its text is
``labels.PRIVACY_*`` (ba spec, #505).
"""

from __future__ import annotations

import re
from typing import Any

import dash
from dash import html
from dash.development.base_component import Component

from explore import components, labels
from explore.config import (
    CANONICAL_HOST,
    SITE_TITLE,
    UMAMI_COLLECT_HOST,
    UMAMI_SCRIPT_HOST,
)

#: The element only this page renders: its body, under the lede.
PAGE_ID = "privacy-page"

dash.register_page(
    __name__,
    path=components.PRIVACY_PATH,
    title=f"{labels.PRIVACY_HEADING} — {SITE_TITLE}",
    description=labels.PRIVACY_DESCRIPTION,
    # It reads no API data: no prefetch and no fill on a miss (#505).
    prefetch=(),
    on_miss=(),
    # Always rendered: the guard requires it in both its runs (#505).
    success=PAGE_ID,
    # The site navigation link this page marks (#448): none; its link is the site
    # footer's.
    nav=None,
)

#: A ``{name}`` placeholder in a ``labels.PRIVACY_*`` sentence.
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


#: What each ``{name}`` that is not a link from ``labels.PRIVACY_LINKS`` stands for.
_FILLS: dict[str, Any] = {
    "code": lambda: html.Code(labels.PRIVACY_OPT_OUT_CODE),
    "email": lambda: html.A(
        labels.PRIVACY_CONTACT_LINK, href=f"mailto:{labels.PRIVACY_CONTACT_EMAIL}"
    ),
    # The canonical host, from config, so the page names the address the app serves.
    "host": lambda: CANONICAL_HOST,
    # Umami's two hosts, from config, the one source the tag is built from (#506).
    "script_host": lambda: UMAMI_SCRIPT_HOST,
    "collect_host": lambda: UMAMI_COLLECT_HOST,
}


def _filled(name: str) -> Any:
    if name in _FILLS:
        return _FILLS[name]()
    text, href = labels.PRIVACY_LINKS[name]
    return html.A(text, href=href)


def sentence(template: str) -> html.P:
    """One paragraph from a ``labels.PRIVACY_*`` sentence, each ``{name}`` filled from
    :data:`_FILLS` (``code``, set as code; ``email``, the contact link; ``host``, the
    canonical host as text; ``script_host`` and ``collect_host``, Umami's hosts as
    text) or built as its link from ``labels.PRIVACY_LINKS``. A name
    with no meaning raises ``KeyError``, a bug that fails the page's tests
    (``test_a_sentence_naming_no_link_fails``)."""
    parts: list[Any] = []
    last = 0
    for match in _PLACEHOLDER.finditer(template):
        if match.start() > last:
            parts.append(template[last : match.start()])
        parts.append(_filled(match.group(1)))
        last = match.end()
    if last < len(template):
        parts.append(template[last:])
    return html.P(parts)


def _section(heading: str, *body: Component) -> html.Div:
    return components.card([html.H2(heading), *body])


def layout(**_query: Any) -> html.Div:
    return html.Div(
        [
            html.H1(labels.PRIVACY_HEADING),
            html.P(labels.PRIVACY_LEDE, className="lede"),
            html.Div(
                [
                    _section(
                        labels.PRIVACY_MEASURED_HEADING,
                        sentence(labels.PRIVACY_MEASURED),
                        sentence(labels.PRIVACY_HOSTS),
                        sentence(labels.PRIVACY_THEME_STORED),
                    ),
                    _section(
                        labels.PRIVACY_PAGEVIEW_HEADING,
                        sentence(labels.PRIVACY_PAGEVIEW_INTRO),
                        html.Ul([html.Li(i) for i in labels.PRIVACY_PAGEVIEW_ITEMS]),
                        sentence(labels.PRIVACY_SESSIONS),
                        sentence(labels.PRIVACY_IP_LOGS),
                        sentence(labels.PRIVACY_PAGE_CHANGES),
                        sentence(labels.PRIVACY_EVENTS_INTRO),
                        html.Ul([html.Li(i) for i in labels.PRIVACY_EVENT_ITEMS]),
                        sentence(labels.PRIVACY_RETENTION),
                    ),
                    _section(
                        labels.PRIVACY_OPT_OUT_HEADING,
                        sentence(labels.PRIVACY_OPT_OUT_BLOCK),
                        sentence(labels.PRIVACY_OPT_OUT_STORAGE),
                    ),
                    _section(
                        labels.PRIVACY_SEARCH_HEADING, sentence(labels.PRIVACY_SEARCH)
                    ),
                    _section(
                        labels.PRIVACY_HOSTING_HEADING,
                        sentence(labels.PRIVACY_HOSTING_GOOGLE),
                        sentence(labels.PRIVACY_HOSTING_CLOUDFLARE),
                        sentence(labels.PRIVACY_HOSTING_PLOTLY),
                    ),
                    _section(
                        labels.PRIVACY_CONTACT_HEADING,
                        sentence(labels.PRIVACY_CONTACT),
                    ),
                ],
                id=PAGE_ID,
            ),
        ]
    )
