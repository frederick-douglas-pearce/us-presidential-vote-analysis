"""The candidate page's shared pieces (#508).

A page module cannot import another (Dash executes it before it is in ``sys.modules``),
so what the candidate history (``pages/candidate.py``) shares lives here, as
:mod:`explore.state_view` holds the state pages' pieces: the candidate index's rows,
the slugs it lists, read all or nothing (:func:`index_slugs`), and the judge built on
them. The sitemap (:mod:`explore.crawl`) lists the candidate pages through the same
:func:`index_slugs`, so a slug the router refuses is never in the sitemap, and a
malformed index makes the sitemap answer 503 rather than leave them out.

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


def index_slugs(body: Any) -> set[str]:
    """The slugs the candidate index lists, read all or nothing; else ``TypeError``.

    One item that is not an object whose ``candidate_slug`` is a slug
    (:func:`explore.query.is_slug`), or no item at all, refuses the whole index, as
    :func:`explore.state_view.roster` refuses a roster with one bad row: a listed value
    is formatted into an API path, so it is checked as a path variable is. The one
    enumerator the judge (:func:`on_index`) and the sitemap (:mod:`explore.crawl`,
    #508, D126) share.
    """
    items = rows_of(body)
    if not items or not all(
        isinstance(item, dict)
        and isinstance(slug := item.get("candidate_slug"), str)
        and query.is_slug(slug)
        for item in items
    ):
        raise TypeError("the candidate index carries a malformed or no slug")
    return {item["candidate_slug"] for item in items}


def listed(body: Any) -> set[str]:
    """:func:`index_slugs`, or no slug for a malformed index."""
    try:
        return index_slugs(body)
    except TypeError:
        return set()


def on_index(path_vars: dict[str, Any], body: Any) -> bool:
    """Whether ``path_vars["slug"]`` is a slug the candidate index lists.

    Pure and total: a slug (:func:`explore.query.is_slug`) that is exactly one of the
    index's own, never a literal. No letter case is folded.
    """
    slug = path_vars.get("slug")
    if not isinstance(slug, str) or not query.is_slug(slug):
        return False
    return slug in listed(body)
