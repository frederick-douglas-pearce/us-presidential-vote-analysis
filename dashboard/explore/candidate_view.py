"""The candidate page's shared pieces (#508).

A page module cannot import another (Dash executes it before it is in ``sys.modules``),
so what the candidate history (``pages/candidate.py``) shares lives here, as
:mod:`explore.state_view` holds the state pages' pieces: the candidate index's rows,
the slugs it lists, read all or nothing, and the judge built on them. The sitemap
(:mod:`explore.crawl`) lists the candidate pages through the same :func:`listed`, so a
slug the router refuses is never in the sitemap.

A shared module, like ``state_view``: pure functions of what a page already read,
importing nothing from ``explore`` but ``query``, never ``api`` or ``config``
(``TestSharedPieces``). The page builds its own ``VALIDATE`` from :func:`on_index` and
``api.CANDIDATES_PATH``. This module words nothing.
"""

from __future__ import annotations

from typing import Any

from explore import query


def rows_of(body: Any) -> list[Any]:
    """A body's ``data`` list, or an empty list when it has none."""
    data = body.get("data") if isinstance(body, dict) else None
    return data if isinstance(data, list) else []


def listed(body: Any) -> set[str]:
    """The slugs the candidate index lists, read all or nothing.

    One item that is not an object whose ``candidate_slug`` is a slug
    (:func:`explore.query.is_slug`) makes the index name no slug, as
    :func:`explore.state_view.roster` refuses a roster with one bad row: a listed value
    is formatted into an API path, so it is checked as a path variable is.
    """
    items = rows_of(body)
    if not items or not all(
        isinstance(item, dict)
        and isinstance(slug := item.get("candidate_slug"), str)
        and query.is_slug(slug)
        for item in items
    ):
        return set()
    return {item["candidate_slug"] for item in items}


def on_index(path_vars: dict[str, Any], body: Any) -> bool:
    """Whether ``path_vars["slug"]`` is a slug the candidate index lists.

    Pure and total: a slug (:func:`explore.query.is_slug`) that is exactly one of the
    index's own, never a literal. No letter case is folded.
    """
    slug = path_vars.get("slug")
    if not isinstance(slug, str) or not query.is_slug(slug):
        return False
    return slug in listed(body)
