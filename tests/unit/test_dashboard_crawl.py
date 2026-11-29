"""``/robots.txt`` and ``/sitemap.xml`` (#508, D126), offline against the recordings.

The expected URL set is built here, independently of :mod:`explore.crawl`: the years,
state codes and slugs are read straight from the recorded bodies, and crossed with a
hand-written list of the site's page paths, never with the page registry, so a page
added, removed or moved changes this list by hand or fails it.
"""

from __future__ import annotations

import copy
import logging
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

import dash
import pytest

from explore import api, crawl
from explore import app as appmod
from tests.unit.test_dashboard_app import (
    RECORDED,
    fake_fetch,
    get,
    offline_client,
)

#: Written out, not imported from ``explore.config``, as ``test_dashboard_app`` does.
HOST = "https://explore.us-presidential-election-center.org"

#: Every page with no path variable, by hand.
STATIC_PATHS = [
    "/",
    "/elections",
    "/elections/majority",
    "/elections/over-time",
    "/states",
    "/privacy",  # #505: a page with no API read, listed as any other
]
#: Every templated page, by hand, with its variable's values below.
ELECTION_TEMPLATES = ["/election/{}", "/election/{}/states", "/election/{}/per-capita"]
STATE_TEMPLATES = ["/state/{}", "/state/{}/elections", "/state/{}/per-capita"]
CANDIDATE_TEMPLATES = ["/candidate/{}"]

ROSTER = "/v1/elections/2024"  # the recorded index's coverage.year_max
YEARS = sorted({row["year"] for row in RECORDED[api.ELECTIONS_PATH]["data"]})
STATES = sorted({row["state_usps"] for row in RECORDED[ROSTER]["data"]})
SLUGS = sorted(
    {item["candidate_slug"] for item in RECORDED[api.CANDIDATES_PATH]["data"]}
)

EXPECTED_PATHS = sorted(
    [
        *STATIC_PATHS,
        *(t.format(y) for t in ELECTION_TEMPLATES for y in YEARS),
        *(t.format(s) for t in STATE_TEMPLATES for s in STATES),
        *(t.format(s) for t in CANDIDATE_TEMPLATES for s in SLUGS),
    ]
)
EXPECTED_URLS = sorted(HOST + path for path in EXPECTED_PATHS)

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def serve(monkeypatch: pytest.MonkeyPatch, bodies: dict[str, Any]) -> list[str]:
    """Make the process client serve a snapshot of ``bodies``; return its fetch log,
    cleared after the snapshot is in place."""
    fetch, calls = fake_fetch(bodies)
    client = offline_client(fetch)
    client.ensure_refresher = lambda: None  # type: ignore[method-assign]
    client._snapshot = api.Snapshot(version="v", responses=dict(bodies))
    monkeypatch.setattr(api, "CLIENT", client)
    calls.clear()
    return calls


def sources() -> dict[str, Any]:
    """The three bodies the sitemap reads, as recorded."""
    return {p: RECORDED[p] for p in (api.ELECTIONS_PATH, ROSTER, api.CANDIDATES_PATH)}


def assert_unavailable(response: Any) -> None:
    """The not-ready answer: 503, empty, retry in a minute, stored by nothing."""
    assert response.status_code == 503, response.status_code
    assert response.data == b""
    assert response.headers["Retry-After"] == "60"
    assert response.headers["Cache-Control"] == "no-store"


def warm(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A process client warmed by a real refresh over the registered prefetch paths."""
    fetch, calls = fake_fetch(RECORDED)
    client = offline_client(fetch, prefetch_paths=api.registered_prefetch_paths)
    client.ensure_refresher = lambda: None  # type: ignore[method-assign]
    client.refresh()
    monkeypatch.setattr(api, "CLIENT", client)
    calls.clear()
    return calls


def locs(body: bytes) -> list[str]:
    root = ET.fromstring(body)
    assert root.tag == f"{{{NS['sm']}}}urlset"
    return [loc.text or "" for loc in root.findall("sm:url/sm:loc", NS)]


def test_the_oracle_is_not_empty() -> None:
    assert len(YEARS) == 51 and len(STATES) == 51 and len(SLUGS) == 96
    assert len(EXPECTED_PATHS) == 6 + 3 * 51 + 3 * 51 + 96


class TestSitemap:
    def test_it_lists_every_page_once_from_a_warm_cache(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        calls = warm(monkeypatch)
        with caplog.at_level(logging.ERROR):
            response = appmod.server.test_client().get("/sitemap.xml")
        assert response.status_code == 200
        assert response.headers["Content-Type"] == "application/xml; charset=utf-8"
        assert response.headers["Cache-Control"] == "public, max-age=3600"
        urls = locs(response.data)
        assert urls == EXPECTED_URLS  # exact set, sorted, so no duplicate either
        assert len(urls) == len(set(urls))
        assert not [r for r in caplog.records if "sitemap" in r.getMessage()]
        assert calls == []  # read from the snapshot, never a fetch

    def test_every_url_is_its_own_canonical_page(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        warm(monkeypatch)
        urls = locs(appmod.server.test_client().get("/sitemap.xml").data)
        for url in urls:
            assert url.startswith(HOST + "/"), url
            assert "?" not in url and "#" not in url, url
            status, head, _ = get(url.removeprefix(HOST))
            assert status == 200, url
            assert head.canonical == url, (url, head.canonical)
            assert not head.noindex, url

    def test_a_cold_cache_answers_503_with_no_fetch_or_wait(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # No snapshot yet: the route must neither fill (refresh) nor wait (view) on the
        # request thread (D071(g)); both are spied, and the transport too.
        fetch, calls = fake_fetch({api.META_PATH: RECORDED[api.META_PATH]})
        client = offline_client(fetch)
        client.ensure_refresher = lambda: None  # type: ignore[method-assign]

        def forbidden(*_args: Any, **_kwargs: Any) -> Any:
            raise AssertionError("the sitemap waited on or filled the cache")

        monkeypatch.setattr(client, "view", forbidden)
        monkeypatch.setattr(client, "refresh", forbidden)
        monkeypatch.setattr(api, "CLIENT", client)
        assert client.snapshot is None
        response = appmod.server.test_client().get("/sitemap.xml")
        assert_unavailable(response)
        assert calls == []

    @pytest.mark.parametrize(
        "missing", [api.ELECTIONS_PATH, ROSTER, api.CANDIDATES_PATH]
    )
    def test_a_cache_without_a_source_answers_503_never_a_partial_list(
        self, monkeypatch: pytest.MonkeyPatch, missing: str
    ) -> None:
        bodies = sources()
        bodies.pop(missing)
        calls = serve(monkeypatch, bodies)
        assert_unavailable(appmod.server.test_client().get("/sitemap.xml"))
        assert calls == []  # the fake fetch logs a path before it fails on it

    @pytest.mark.parametrize(
        ("source", "break_it"),
        [
            # A roster row with no USPS code.
            (ROSTER, lambda b: b["data"][0].update(state_usps="georgia")),
            # CR1: a roster whose rows name another year than its coverage.year_max,
            # which the state judge refuses: 503, never 200 with no state pages.
            (
                ROSTER,
                lambda b: b["meta"]["provenance"]["coverage"].update(year_max=2020),
            ),
            # A candidate index with one bad slug names no slug: 503, never a list with
            # no candidate pages (the owner's ruling, D126(e) amended).
            (api.CANDIDATES_PATH, lambda b: b["data"].append({"candidate_slug": "No"})),
            (api.CANDIDATES_PATH, lambda b: b.update(data=[])),
            # An index with no coverage at all, and one serving no readable year: both
            # fault in api.coverage_vars, before any enumerator runs.
            (api.ELECTIONS_PATH, lambda b: b.pop("meta")),
            (api.ELECTIONS_PATH, lambda b: b.update(data=[{"year": "x"}])),
        ],
    )
    def test_a_malformed_source_answers_503_never_a_partial_list(
        self,
        monkeypatch: pytest.MonkeyPatch,
        source: str,
        break_it: Callable[[dict[str, Any]], Any],
    ) -> None:
        bodies = sources()
        bodies[source] = copy.deepcopy(bodies[source])
        break_it(bodies[source])
        serve(monkeypatch, bodies)
        assert_unavailable(appmod.server.test_client().get("/sitemap.xml"))

    @pytest.mark.parametrize(
        "change",
        [
            lambda b: b["meta"]["provenance"]["coverage"].pop("year_min"),
            # A row whose year is refused: the judge skips it, so the sitemap must too.
            lambda b: b["data"].append({"year": "x"}),
        ],
    )
    def test_an_index_the_router_serves_from_lists_every_page(
        self,
        monkeypatch: pytest.MonkeyPatch,
        change: Callable[[dict[str, Any]], Any],
    ) -> None:
        # CR2: the election judge reads the index's rows, not its span, and skips a row
        # whose year it refuses, so an index the router still serves from must not make
        # the sitemap 503.
        bodies = sources()
        index = copy.deepcopy(bodies[api.ELECTIONS_PATH])
        change(index)
        bodies[api.ELECTIONS_PATH] = index
        serve(monkeypatch, bodies)
        response = appmod.server.test_client().get("/sitemap.xml")
        assert response.status_code == 200
        assert locs(response.data) == EXPECTED_URLS

    @pytest.mark.parametrize(
        ("extra", "bodies"),
        [
            # Not found: no page matches.
            ("/no-such-view", None),
            # Found, but not its own canonical URL: resolve strips the slash.
            ("/elections/", None),
            # Found and canonical, but unchecked: the roster is not cached, so the
            # state judge never ran (``path_vars is None``).
            ("/state/GA", {api.ELECTIONS_PATH: RECORDED[api.ELECTIONS_PATH]}),
        ],
    )
    def test_any_path_that_does_not_resolve_to_itself_answers_503(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
        extra: str,
        bodies: dict[str, Any] | None,
    ) -> None:
        serve(monkeypatch, sources() if bodies is None else bodies)
        monkeypatch.setattr(crawl, "sitemap_paths", lambda _pages, _r: ["/", extra])
        with caplog.at_level(logging.ERROR, logger="explore.app"):
            response = appmod.server.test_client().get("/sitemap.xml")
        assert_unavailable(response)
        logged = [r for r in caplog.records if "do not resolve" in r.getMessage()]
        assert len(logged) == 1 and repr(extra) in logged[0].getMessage()

    def test_a_template_with_no_reader_is_a_server_error_not_a_503(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # CR6: a programming error must not read as "not ready" forever.
        warm(monkeypatch)
        registry = {**dash.page_registry, "fake.party": {"path_template": "/p/<party>"}}
        monkeypatch.setattr(dash, "page_registry", registry)
        monkeypatch.setattr(appmod.server, "testing", False)  # Flask's own 500
        response = appmod.server.test_client().get("/sitemap.xml")
        assert response.status_code == 500


class TestCrawlModule:
    def test_a_template_with_an_unknown_variable_fails_loudly(self) -> None:
        responses = {
            p: RECORDED[p] for p in (api.ELECTIONS_PATH, ROSTER, api.CANDIDATES_PATH)
        }
        with pytest.raises(ValueError, match="party"):
            crawl.sitemap_paths([{"path_template": "/party/<party>"}], responses)

    def test_a_static_page_joins_with_no_change(self) -> None:
        responses = {
            p: RECORDED[p] for p in (api.ELECTIONS_PATH, ROSTER, api.CANDIDATES_PATH)
        }
        assert crawl.sitemap_paths([{"path": "/privacy"}], responses) == ["/privacy"]

    def test_a_duplicate_path_is_kept_so_it_can_be_seen(self) -> None:
        # Two pages naming one path must reach the caller twice, never be merged
        # quietly: the exact-list test then fails on the duplicate.
        pages = [{"path": "/x"}, {"path": "/x"}, {"path_template": "/candidate/<slug>"}]
        paths = crawl.sitemap_paths([*pages, pages[2]], sources())
        assert paths.count("/x") == 2
        assert paths.count("/candidate/andrew-jackson") == 2

    def test_the_xml_escapes_what_it_writes(self) -> None:
        body = crawl.sitemap_xml(["https://h/a&b<c"])
        assert "<loc>https://h/a&amp;b&lt;c</loc>" in body
        assert locs(body.encode()) == ["https://h/a&b<c"]

    def test_the_values_are_read_from_the_sources_alone(self) -> None:
        # The readings and SOURCES cannot drift: the keys read are exactly SOURCES,
        # resolved over the index's coverage.
        coverage = api.coverage_vars(RECORDED[api.ELECTIONS_PATH])
        read: list[str] = []

        class Spy(dict[str, Any]):
            def get(self, key: str, default: Any = None) -> Any:
                read.append(key)
                return super().get(key, default)

        crawl.variable_values(Spy(sources()))
        assert set(read) == {source.format(**coverage) for source in crawl.SOURCES}

    def test_every_source_is_prefetched(self) -> None:
        coverage = api.coverage_vars(RECORDED[api.ELECTIONS_PATH])
        prefetched = {p.format(**coverage) for p in api.registered_prefetch_paths()}
        for source in crawl.SOURCES:
            assert source.format(**coverage) in prefetched, source


class TestRobots:
    def test_the_body_and_headers(self) -> None:
        response = appmod.server.test_client().get("/robots.txt")
        assert response.status_code == 200
        assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
        assert response.headers["Cache-Control"] == "public, max-age=3600"
        assert response.get_data(as_text=True) == (
            f"User-agent: *\nAllow: /\n\nSitemap: {HOST}/sitemap.xml\n"
        )

    def test_it_disallows_nothing(self) -> None:
        body = appmod.server.test_client().get("/robots.txt").get_data(as_text=True)
        assert "Disallow" not in body


class TestRefresh:
    def test_the_roster_is_prefetched_after_the_index(self) -> None:
        fetch, calls = fake_fetch(RECORDED)
        client = offline_client(
            fetch, prefetch_paths=lambda: [api.ROSTER_PATH, api.ELECTIONS_PATH]
        )
        client.refresh()
        assert calls == [api.META_PATH, api.ELECTIONS_PATH, ROSTER]
        assert client.snapshot is not None and ROSTER in client.snapshot.responses
        assert api.ROSTER_PATH not in client.snapshot.responses

    @pytest.mark.parametrize("failing", [ROSTER, api.CANDIDATES_PATH])
    def test_a_failing_source_keeps_the_old_snapshot_serving(
        self, failing: str
    ) -> None:
        bodies = dict(RECORDED)
        fetch, _ = fake_fetch(bodies)
        client = offline_client(fetch, prefetch_paths=api.registered_prefetch_paths)
        client.refresh()
        old = client.snapshot

        meta = copy.deepcopy(RECORDED[api.META_PATH])
        meta["provenance"]["snapshot_version"] = "next"  # a new version: a full refresh

        def broken(path: str, timeout: float = api.FETCH_TIMEOUT_S) -> api.Response:
            if path == failing:
                raise api.ApiUnavailable(f"GET {path}: HTTP 503")
            body = meta if path == api.META_PATH else bodies[path]
            return api.Response(body=body, version="next")

        client._fetch = broken
        with pytest.raises(api.ApiUnavailable):
            client.refresh()
        assert client.snapshot is old

    def test_a_malformed_coverage_fails_the_refresh(self) -> None:
        index = copy.deepcopy(RECORDED[api.ELECTIONS_PATH])
        index["meta"]["provenance"]["coverage"]["year_max"] = 1999
        fetch, _ = fake_fetch({**RECORDED, api.ELECTIONS_PATH: index})
        client = offline_client(fetch, prefetch_paths=api.registered_prefetch_paths)
        with pytest.raises(TypeError):
            client.refresh()
        assert client.snapshot is None


def next_version(bodies: dict[str, Any]) -> tuple[Any, list[str]]:
    """A fetch answering ``bodies`` under a new snapshot version, ``next``."""
    meta = copy.deepcopy(RECORDED[api.META_PATH])
    meta["provenance"]["snapshot_version"] = "next"
    return fake_fetch({**bodies, api.META_PATH: meta}, version="next")


class TestRefreshFromTheFreshIndex:
    def test_a_new_election_prefetches_the_new_roster_not_the_serving_one(
        self,
    ) -> None:
        # GE4: the template is resolved from the fresh index. The serving snapshot's
        # index names 2024; the new version's names 2028. Resolving from the serving
        # one would fetch /v1/elections/2024, which the new version does not answer.
        fetch, _ = fake_fetch(RECORDED)
        client = offline_client(fetch, prefetch_paths=api.registered_prefetch_paths)
        client.refresh()
        assert client.snapshot is not None and ROSTER in client.snapshot.responses

        index = copy.deepcopy(RECORDED[api.ELECTIONS_PATH])
        index["data"].append({**index["data"][-1], "year": 2028})
        index["meta"]["provenance"]["coverage"]["year_max"] = 2028
        roster = copy.deepcopy(RECORDED[ROSTER])
        for row in roster["data"]:
            row["year"] = 2028
        roster["meta"]["provenance"]["coverage"]["year_max"] = 2028
        bodies = {
            api.ELECTIONS_PATH: index,
            "/v1/elections/2028": roster,
            api.CANDIDATES_PATH: RECORDED[api.CANDIDATES_PATH],
        }
        client._fetch, calls = next_version(bodies)
        fresh = client.refresh()
        assert "/v1/elections/2028" in calls and ROSTER not in calls
        assert fresh.version == "next" and "/v1/elections/2028" in fresh.responses
        assert client.snapshot is fresh

    def test_a_malformed_coverage_keeps_the_old_snapshot_serving(self) -> None:
        fetch, _ = fake_fetch(RECORDED)
        client = offline_client(fetch, prefetch_paths=api.registered_prefetch_paths)
        old = client.refresh()
        index = copy.deepcopy(RECORDED[api.ELECTIONS_PATH])
        index["meta"]["provenance"]["coverage"]["year_max"] = 1999
        client._fetch, _ = next_version({**RECORDED, api.ELECTIONS_PATH: index})
        with pytest.raises(TypeError):
            client.refresh()
        assert client.snapshot is old
