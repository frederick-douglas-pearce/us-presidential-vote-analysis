"""The API's search-engine instruction: ``X-Robots-Tag: noindex`` by default (#509, D136).

Search engines should index the ``/docs`` page and nothing else on the API host: raw
``/v1`` JSON, ``/openapi.json``, ``/health`` and ``/redoc`` (which repeats ``/docs``)
are written for programs. The app sends the header on **every** response except the
docs page and the bare ``/`` that redirects to it, so a route added later inherits it
with no change. These tests pin:

* the header on every ``/v1`` response class: 200, 304, both kinds of 404, 405, 422,
  and the origin guard's 403. The two 304 tests reach ``NotModified``'s two raise sites
  (the router's blanket dependency, and a data route that runs it by hand); both are
  rendered by ``not_modified_handler``;
* the header on the non-``/v1`` machine responses and on paths no route serves;
* its absence on ``/docs`` and ``/``, with the exemption following ``docs_url`` rather
  than a retyped ``"/docs"``, and nothing exempt in an app built without docs.

The expected value is written out here, not imported, so a change to the app's
constant fails a test instead of moving both sides together.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import usvote.api.app as app_module
from usvote.api import create_app
from usvote.api.config import ApiSettings

HEADER = "x-robots-tag"
NOINDEX = "noindex"


def _assert_noindex(resp: Any) -> None:
    assert resp.headers.get(HEADER) == NOINDEX, (
        f"{resp.request.method} {resp.request.url.path} answered {resp.status_code} "
        f"with {HEADER}={resp.headers.get(HEADER)!r}"
    )


def _assert_indexable(resp: Any) -> None:
    assert HEADER not in resp.headers, (
        f"{resp.request.url.path} must stay indexable, got {resp.headers[HEADER]!r}"
    )


# --- /v1 response classes ------------------------------------------------------


def test_v1_200(client: TestClient) -> None:
    resp = client.get("/v1/meta")
    assert resp.status_code == 200
    _assert_noindex(resp)


def test_v1_data_route_200(client: TestClient) -> None:
    resp = client.get("/v1/elections/2020")
    assert resp.status_code == 200
    _assert_noindex(resp)


def test_v1_304_from_the_router_dependency(client: TestClient) -> None:
    etag = client.get("/v1/meta").headers["etag"]
    resp = client.get("/v1/meta", headers={"If-None-Match": etag})
    assert resp.status_code == 304
    _assert_noindex(resp)


def test_v1_304_from_a_data_route(client: TestClient) -> None:
    # Data routes call cache_dependency by hand after their existence check
    # (routes.py), a separate path to the 304 handler.
    etag = client.get("/v1/elections/2020").headers["etag"]
    resp = client.get("/v1/elections/2020", headers={"If-None-Match": etag})
    assert resp.status_code == 304
    _assert_noindex(resp)


def test_v1_404_unknown_resource(client: TestClient) -> None:
    # ResourceNotFound → resource_not_found_handler.
    resp = client.get("/v1/elections/1800")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"]
    _assert_noindex(resp)


def test_v1_404_unknown_route(client: TestClient) -> None:
    resp = client.get("/v1/nope")
    assert resp.status_code == 404
    _assert_noindex(resp)


def test_v1_422(client: TestClient) -> None:
    resp = client.get("/v1/elections", params={"year_from": "abc"})
    assert resp.status_code == 422
    _assert_noindex(resp)


def test_v1_403_from_the_origin_guard(snapshot_path: str) -> None:
    # The header middleware is registered after the guard, so it is outermost and
    # the guard's early 403 still passes through it.
    settings = ApiSettings(snapshot_path=snapshot_path, origin_secret="s3cret")
    with TestClient(create_app(settings)) as c:
        resp = c.get("/v1/meta")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden_origin"
    _assert_noindex(resp)


# --- everything else except the docs page --------------------------------------


@pytest.mark.parametrize(
    "path", ["/openapi.json", "/health", "/redoc", "/docs/oauth2-redirect"]
)
def test_machine_and_secondary_pages(client: TestClient, path: str) -> None:
    resp = client.get(path)
    assert resp.status_code == 200
    _assert_noindex(resp)


@pytest.mark.parametrize("path", ["/nope", "/v1x", "/docs/"])
def test_paths_no_route_serves(client: TestClient, path: str) -> None:
    # A route added later at any of these gets the header with no change: the
    # default is noindex, and only the docs page and its redirect are exempt.
    resp = client.get(path)
    assert resp.status_code == 404
    _assert_noindex(resp)


def test_405(client: TestClient) -> None:
    resp = client.post("/v1/meta")
    assert resp.status_code == 405
    _assert_noindex(resp)


def test_docs_is_indexable(client: TestClient) -> None:
    resp = client.get("/docs")
    assert resp.status_code == 200
    _assert_indexable(resp)


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_root_redirect_is_indexable(client: TestClient, method: str) -> None:
    resp = client.request(method, "/", follow_redirects=False)
    assert resp.status_code == 307
    _assert_indexable(resp)


# --- the exemption follows docs_url ---------------------------------------------


def _client_with_docs_url(
    monkeypatch: pytest.MonkeyPatch, settings: ApiSettings, docs_url: str | None
) -> TestClient:
    """The real app with its docs served at ``docs_url`` instead of ``/docs``."""

    class _DocsAt(FastAPI):
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(**{**kwargs, "docs_url": docs_url})

    monkeypatch.setattr(app_module, "FastAPI", _DocsAt)
    return TestClient(create_app(settings))


@pytest.fixture
def docs_elsewhere(
    monkeypatch: pytest.MonkeyPatch, settings: ApiSettings
) -> Iterator[TestClient]:
    """The real app with its docs served at ``/reference`` instead of ``/docs``."""
    with _client_with_docs_url(monkeypatch, settings, "/reference") as c:
        yield c


def test_exemption_follows_docs_url(docs_elsewhere: TestClient) -> None:
    moved = docs_elsewhere.get("/reference")
    assert moved.status_code == 200
    _assert_indexable(moved)
    # The old address is no longer the docs page, so it is not exempt.
    old = docs_elsewhere.get("/docs")
    assert old.status_code == 404
    _assert_noindex(old)
    root = docs_elsewhere.get("/", follow_redirects=False)
    assert root.headers["location"] == "/reference"
    _assert_indexable(root)


def test_no_docs_exempts_nothing(
    monkeypatch: pytest.MonkeyPatch, settings: ApiSettings
) -> None:
    # Without docs there is no / redirect either, so / is a 404 like any unknown
    # path and must carry the header.
    with _client_with_docs_url(monkeypatch, settings, None) as c:
        for path in ("/", "/docs"):
            resp = c.get(path, follow_redirects=False)
            assert resp.status_code == 404, path
            _assert_noindex(resp)
