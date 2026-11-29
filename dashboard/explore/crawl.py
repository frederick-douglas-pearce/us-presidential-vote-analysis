"""What the dashboard tells search engines: ``/robots.txt`` and ``/sitemap.xml`` (#508).

The sitemap lists every page the router serves, as its canonical URL (D073), built
from two things only (D126): the page registry, and the bodies already in the
snapshot. A page with no path template is listed as its path, so a page registered
later (the privacy page, #505; the accessibility statement, #519) joins it with no
change here. A templated page is listed once for each value of its path variables,
substituted by name from :func:`variable_values`: the years the elections index
serves, the states the roster names and the slugs the candidate index lists. Each is
read by the same function the page's own ``validate`` judge reads it with, so a value
the router refuses is not in the sitemap; ``explore.app`` also resolves every path
before it lists it.

The sources (:data:`SOURCES`) are prefetched (D126, amending D072), so a warm snapshot
holds every one, and the sitemap never fetches and never waits on the API (D071(g)).
A snapshot missing one raises :class:`NotReady`, and the route answers 503 rather than
a partial list, which a crawler could read as the whole site.

``robots.txt`` allows everything. It does not disallow Dash's ``/_dash-*`` paths, nor
``/assets/``: a page's server HTML holds only its title and Open Graph tags, so a
crawler that renders pages must fetch Dash's layout, dependencies, component suites and
update callback to see any content, and they are not HTML pages a search result could
show.

Pure: functions of a registry list and a snapshot's responses. It imports ``api`` for
its path constants and :func:`~explore.api.coverage_vars` only, never ``CLIENT``, and
never ``explore.app``, which imports it. Neither response carries prose for a reader.
"""

from __future__ import annotations

import html
import itertools
import re
from collections.abc import Iterable, Mapping
from typing import Any

from explore import api, candidate_view, elections_view, state_view

#: A path template's variables, ``<year>`` and the like: the substitution the router's
#: matcher and ``explore.app.resolve`` use, shared so the two cannot drift.
PATH_VARIABLE_RE = re.compile("<(.*?)>")

#: The snapshot bodies the sitemap reads. Each is prefetched by a registered page
#: (D126); ``TestSources`` checks that, so a page that stops prefetching one fails a
#: test rather than leaving the sitemap answering 503.
SOURCES = (api.ELECTIONS_PATH, api.ROSTER_PATH, api.CANDIDATES_PATH)

#: The sitemaps protocol's namespace (sitemaps.org, version 0.9).
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


class NotReady(Exception):
    """The snapshot does not hold every source the sitemap reads."""


def variable_values(responses: Mapping[str, Any]) -> dict[str, list[str]]:
    """Every value of each path variable a page template names, sorted.

    ``year`` from the elections index (:func:`explore.elections_view.served_years`),
    ``usps`` from the roster (:func:`explore.state_view.roster`) and ``slug`` from the
    candidate index (:func:`explore.candidate_view.listed`, all or nothing, so a
    malformed index names no slug). :class:`NotReady` when a source is not in
    ``responses``; ``TypeError`` or ``KeyError`` from a malformed index or roster.
    """
    index = responses.get(api.ELECTIONS_PATH)
    if index is None:
        raise NotReady(api.ELECTIONS_PATH)
    roster_path = api.ROSTER_PATH.format(**api.coverage_vars(index))
    roster = responses.get(roster_path)
    if roster is None:
        raise NotReady(roster_path)
    candidates = responses.get(api.CANDIDATES_PATH)
    if candidates is None:
        raise NotReady(api.CANDIDATES_PATH)
    _, states = state_view.roster(roster)
    return {
        "year": [str(year) for year in sorted(elections_view.served_years(index))],
        "usps": sorted(states),
        "slug": sorted(candidate_view.listed(candidates)),
    }


def sitemap_paths(
    pages: Iterable[Mapping[str, Any]], responses: Mapping[str, Any]
) -> list[str]:
    """The path of every page, each templated one once per value of its variables.

    ``pages`` is the registry without Dash's custom-404 page. Sorted, so the sitemap's
    order is stable; a duplicate is kept, so a test can see one. ``ValueError`` for a
    template naming a variable :func:`variable_values` does not give: a new kind of
    page must say where its values come from, never be left out quietly.
    """
    values = variable_values(responses)
    paths: list[str] = []
    for page in pages:
        template = page.get("path_template")
        if not template:
            paths.append(str(page["path"]))
            continue
        names = PATH_VARIABLE_RE.findall(template)
        unknown = sorted(set(names) - values.keys())
        if unknown:
            raise ValueError(f"no sitemap values for {unknown} in {template!r}")
        for combination in itertools.product(*(values[name] for name in names)):
            chosen = dict(zip(names, combination, strict=True))
            paths.append(_concrete(template, chosen))
    return sorted(paths)


def _concrete(template: str, chosen: dict[str, str]) -> str:
    """``template`` with each ``<name>`` replaced by ``chosen[name]``."""
    return PATH_VARIABLE_RE.sub(lambda m: chosen[m.group(1)], template)


def sitemap_xml(urls: Iterable[str]) -> str:
    """A sitemaps 0.9 ``urlset`` naming each URL in a ``<loc>``. No ``lastmod``: the
    dashboard holds no date for a page, and a snapshot version is not one."""
    entries = "".join(f"<url><loc>{html.escape(url)}</loc></url>\n" for url in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="{SITEMAP_NAMESPACE}">\n{entries}</urlset>\n'
    )


def robots_txt(sitemap_url: str) -> str:
    """Allow every crawler everything, and name the sitemap."""
    return f"User-agent: *\nAllow: /\n\nSitemap: {sitemap_url}\n"
