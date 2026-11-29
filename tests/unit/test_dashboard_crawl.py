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
from typing import Any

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
    assert len(EXPECTED_PATHS) == 5 + 3 * 51 + 3 * 51 + 96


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

    @pytest.mark.parametrize(
        "missing", [None, api.ELECTIONS_PATH, ROSTER, api.CANDIDATES_PATH]
    )
    def test_a_cache_without_a_source_answers_503_never_a_partial_list(
        self, monkeypatch: pytest.MonkeyPatch, missing: str | None
    ) -> None:
        if missing is None:
            monkeypatch.setattr(api, "CLIENT", offline_client())  # no snapshot at all
            calls: list[str] = []
        else:
            bodies = {p: RECORDED[p] for p in (api.ELECTIONS_PATH, ROSTER)}
            bodies[api.CANDIDATES_PATH] = RECORDED[api.CANDIDATES_PATH]
            bodies.pop(missing)
            calls = serve(monkeypatch, bodies)
        response = appmod.server.test_client().get("/sitemap.xml")
        assert response.status_code == 503
        assert response.data == b""
        assert response.headers["Retry-After"] == "60"
        assert response.headers["Cache-Control"] == "no-store"
        assert calls == []

    def test_a_malformed_roster_answers_503(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        roster = copy.deepcopy(RECORDED[ROSTER])
        roster["data"][0]["state_usps"] = "georgia"
        serve(
            monkeypatch,
            {
                api.ELECTIONS_PATH: RECORDED[api.ELECTIONS_PATH],
                ROSTER: roster,
                api.CANDIDATES_PATH: RECORDED[api.CANDIDATES_PATH],
            },
        )
        response = appmod.server.test_client().get("/sitemap.xml")
        assert response.status_code == 503
        assert response.headers["Cache-Control"] == "no-store"

    def test_a_malformed_candidate_index_lists_no_candidate(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        candidates = copy.deepcopy(RECORDED[api.CANDIDATES_PATH])
        candidates["data"].append({"candidate_slug": "Not A Slug"})
        serve(
            monkeypatch,
            {
                api.ELECTIONS_PATH: RECORDED[api.ELECTIONS_PATH],
                ROSTER: RECORDED[ROSTER],
                api.CANDIDATES_PATH: candidates,
            },
        )
        urls = locs(appmod.server.test_client().get("/sitemap.xml").data)
        assert not [u for u in urls if "/candidate/" in u]
        # The router refuses every slug from that index too, so nothing it lists 404s.
        assert urls == [u for u in EXPECTED_URLS if "/candidate/" not in u]

    def test_a_path_that_does_not_resolve_to_itself_is_left_out_and_logged(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        warm(monkeypatch)
        real = crawl.sitemap_paths
        monkeypatch.setattr(
            crawl, "sitemap_paths", lambda pages, r: [*real(pages, r), "/no-such-view"]
        )
        with caplog.at_level(logging.ERROR):
            urls = locs(appmod.server.test_client().get("/sitemap.xml").data)
        assert urls == EXPECTED_URLS
        assert any("/no-such-view" in r.getMessage() for r in caplog.records)

    def test_an_unchecked_value_resolves_with_no_variables(self) -> None:
        # The premise of the filter's ``path_vars is not None``: with the roster absent,
        # /state/GA resolves unchecked, canonical but with no accepted variables.
        snapshot = api.Snapshot(
            version="v", responses={api.ELECTIONS_PATH: RECORDED[api.ELECTIONS_PATH]}
        )
        resolution = appmod.resolve("/state/GA", "", snapshot)
        assert resolution.found and resolution.path_vars is None

    def test_an_unserved_year_is_never_listed(self) -> None:
        index = RECORDED[api.ELECTIONS_PATH]
        values = crawl.variable_values(
            {
                api.ELECTIONS_PATH: index,
                ROSTER: RECORDED[ROSTER],
                api.CANDIDATES_PATH: RECORDED[api.CANDIDATES_PATH],
            }
        )
        assert values["year"] == [str(y) for y in YEARS]
        assert "1825" not in values["year"]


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

    def test_the_xml_escapes_what_it_writes(self) -> None:
        body = crawl.sitemap_xml(["https://h/a&b<c"])
        assert "<loc>https://h/a&amp;b&lt;c</loc>" in body
        assert locs(body.encode()) == ["https://h/a&b<c"]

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
