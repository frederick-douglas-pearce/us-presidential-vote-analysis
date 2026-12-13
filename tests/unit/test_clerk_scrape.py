"""The Clerk corpus fetch and verify (D138 (a), (d)), offline.

Every test injects ``fetch`` and ``sleep`` and builds a tiny catalog in-test whose pins
are the sha256 of synthetic ``%PDF-`` bodies, so nothing reaches the network.
``TestRealCorpus`` is the one exception to "synthetic": it checks a real local corpus
against the real catalog, and skips unless ``USVOTE_CLERK_CORPUS_DIR`` is set.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
import requests

from usvote.clerk import scrape
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR
from usvote.clerk.scrape import (
    CRAWL_DELAY_SECONDS,
    ROBOTS_URL,
    ClerkCorpusError,
    Response,
    assert_corpus_matches_catalog,
    check_robots,
    editions_needing_work,
    http_get,
    snapshot_clerk_corpus,
    verify_clerk_corpus,
)
from usvote.clerk.sources import Edition

_BASE = "https://clerk.house.gov/member_info/electionInfo/"
_PDF = "application/pdf"
BODIES = {1920: b"%PDF-1.4 first edition", 1924: b"%PDF-1.4 second edition, longer"}


def _edition(year: int, acquisition: str = "fetch") -> Edition:
    body = BODIES[year]
    return Edition(
        year=year,
        source_url=f"{_BASE}{year}election.pdf",
        filename=f"{year}election.pdf",
        sha256=sha256(body).hexdigest(),
        size_bytes=len(body),
        pages=1,
        acquisition=acquisition,  # type: ignore[arg-type]
        access_date="2026-12-07",
    )


EDITIONS = (_edition(1920), _edition(1924))
ROBOTS_404 = Response(404, "text/html", b"not found")


class FakeWeb:
    """A fetch stub serving fixed responses, recording every URL asked for."""

    def __init__(self, responses: dict[str, Response | Exception]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def __call__(self, url: str) -> Response:
        self.calls.append(url)
        answer = self.responses[url]
        if isinstance(answer, Exception):
            raise answer
        return answer


def _web(robots: Response = ROBOTS_404, **overrides: Response) -> FakeWeb:
    responses: dict[str, Response | Exception] = {ROBOTS_URL: robots}
    for edition in EDITIONS:
        responses[edition.source_url] = Response(200, _PDF, BODIES[edition.year])
    for year, response in overrides.items():
        responses[f"{_BASE}{year[1:]}election.pdf"] = response
    return FakeWeb(responses)


def _no_network(url: str) -> Response:
    raise AssertionError(f"no request expected, got {url}")


def _run(
    corpus: Path,
    web: Callable[[str], Response],
    editions: tuple[Edition, ...] = EDITIONS,
    sleeps: list[float] | None = None,
) -> dict[str, Any]:
    recorder = sleeps if sleeps is not None else []
    return snapshot_clerk_corpus(
        corpus, editions=editions, fetch=web, sleep=recorder.append
    )


def _manifest(corpus: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((corpus / "manifest.json").read_text())
    return loaded


def _fill(corpus: Path) -> None:
    corpus.mkdir(exist_ok=True)
    for edition in EDITIONS:
        (corpus / edition.filename).write_bytes(BODIES[edition.year])


# --- the happy path, and resuming ---------------------------------------------


def test_a_fresh_corpus_is_fetched_robots_first_and_recorded(tmp_path: Path) -> None:
    corpus, web = tmp_path / "clerk", _web()
    sleeps: list[float] = []
    _run(corpus, web, sleeps=sleeps)
    assert web.calls == [ROBOTS_URL] + [e.source_url for e in EDITIONS]
    for edition in EDITIONS:
        assert (corpus / edition.filename).read_bytes() == BODIES[edition.year]
        record = _manifest(corpus)[str(edition.year)]
        assert record["sha256"] == edition.sha256
        assert record["http_status"] == 200
        assert record["acquisition"] == "fetch"
        assert record["url"] == edition.source_url
    # A delay between the two editions, none before the first.
    assert sleeps == [CRAWL_DELAY_SECONDS]


def test_the_delay_is_ten_seconds() -> None:
    assert CRAWL_DELAY_SECONDS == 10.0


def test_a_complete_corpus_makes_no_request_at_all(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    _run(corpus, _no_network)


def test_an_interrupted_run_resumes_with_only_the_missing_edition(
    tmp_path: Path,
) -> None:
    corpus = tmp_path / "clerk"
    corpus.mkdir()
    (corpus / EDITIONS[0].filename).write_bytes(BODIES[1920])
    web = _web()
    _run(corpus, web)
    assert web.calls == [ROBOTS_URL, EDITIONS[1].source_url]


def test_a_file_differing_from_its_pin_is_fetched_again(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    (corpus / EDITIONS[0].filename).write_bytes(b"%PDF-1.4 tampered!!!!!")
    assert editions_needing_work(corpus, EDITIONS) == [EDITIONS[0]]
    web = _web()
    _run(corpus, web)
    assert web.calls == [ROBOTS_URL, EDITIONS[0].source_url]
    assert (corpus / EDITIONS[0].filename).read_bytes() == BODIES[1920]


def test_a_missing_parent_directory_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ClerkCorpusError, match="parent does not exist"):
        _run(tmp_path / "unmounted" / "clerk", _no_network)


def test_the_directory_comes_from_the_environment(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    snapshot_clerk_corpus(
        editions=EDITIONS,
        fetch=_web(),
        sleep=lambda _: None,
        environ={CLERK_CORPUS_DIR_VAR: str(corpus)},
    )
    assert sorted(p.name for p in corpus.glob("*.pdf")) == [
        e.filename for e in EDITIONS
    ]


# --- robots.txt (D138 (a): re-read before fetching) ----------------------------


@pytest.mark.parametrize("status", [404, 410])
def test_no_robots_txt_means_no_restriction(status: int) -> None:
    delay = check_robots(
        [EDITIONS[0].source_url],
        fetch=FakeWeb({ROBOTS_URL: Response(status, "text/html", b"")}),
    )
    assert delay == CRAWL_DELAY_SECONDS


def _robots(text: str) -> FakeWeb:
    return FakeWeb({ROBOTS_URL: Response(200, "text/plain", text.encode())})


def test_a_robots_txt_that_allows_is_obeyed_and_passes() -> None:
    web = _robots("User-agent: *\nDisallow: /private/\n")
    assert check_robots([EDITIONS[0].source_url], fetch=web) == CRAWL_DELAY_SECONDS


def test_a_robots_txt_that_disallows_halts_before_any_edition(tmp_path: Path) -> None:
    web = _web(
        robots=Response(200, "text/plain", b"User-agent: *\nDisallow: /member_info/\n")
    )
    with pytest.raises(ClerkCorpusError, match="now disallows 2 edition URL"):
        _run(tmp_path / "clerk", web)
    assert web.calls == [ROBOTS_URL]
    assert not list((tmp_path / "clerk").glob("*.pdf"))


def test_a_crawl_delay_longer_than_ours_is_honored(tmp_path: Path) -> None:
    text = b"User-agent: *\nCrawl-delay: 30\nDisallow: /private/\n"
    sleeps: list[float] = []
    _run(
        tmp_path / "clerk",
        _web(robots=Response(200, "text/plain", text)),
        sleeps=sleeps,
    )
    assert sleeps == [30.0]


def test_a_crawl_delay_shorter_than_ours_does_not_lower_it() -> None:
    web = _robots("User-agent: *\nCrawl-delay: 1\nDisallow: /private/\n")
    assert check_robots([EDITIONS[0].source_url], fetch=web) == CRAWL_DELAY_SECONDS


@pytest.mark.parametrize("status", [301, 302, 401, 403, 429, 500, 503])
def test_any_other_robots_status_halts(tmp_path: Path, status: int) -> None:
    web = _web(robots=Response(status, "text/html", b""))
    with pytest.raises(ClerkCorpusError, match=f"returned HTTP {status}"):
        _run(tmp_path / "clerk", web)
    assert web.calls == [ROBOTS_URL]


def test_a_network_error_on_robots_halts(tmp_path: Path) -> None:
    web = FakeWeb({ROBOTS_URL: ClerkCorpusError("Network error fetching robots")})
    with pytest.raises(ClerkCorpusError, match="Network error"):
        _run(tmp_path / "clerk", web)


# --- what a response must be to be accepted -----------------------------------


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (Response(301, "text/html", b""), "HTTP 301"),
        (Response(302, "text/html", b""), "HTTP 302"),
        (Response(404, "text/html", b""), "HTTP 404"),
        (Response(200, "text/html", BODIES[1924]), "Content-Type 'text/html'"),
        (
            Response(200, _PDF, b"<html>" + BODIES[1924][6:]),
            "body does not begin %PDF-",
        ),
        (Response(200, _PDF, BODIES[1924] + b"x"), "bytes, pinned"),
        (
            Response(200, _PDF, BODIES[1924][:-1] + b"X"),
            f"pinned {EDITIONS[1].sha256}",
        ),
    ],
)
def test_a_refused_response_halts_writes_nothing_and_is_recorded(
    tmp_path: Path, response: Response, reason: str
) -> None:
    corpus = tmp_path / "clerk"
    web = _web(y1924=response)
    with pytest.raises(ClerkCorpusError, match="stops the run for a human ruling"):
        _run(corpus, web)
    assert not (corpus / EDITIONS[1].filename).exists()
    record = _manifest(corpus)["1924"]
    assert reason in record["error"]
    assert record["http_status"] == response.status
    assert "sha256" not in record


def test_a_pin_mismatch_names_both_hashes_and_the_owner_remedy(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    other = BODIES[1924][:-1] + b"X"
    with pytest.raises(ClerkCorpusError) as caught:
        _run(corpus, _web(y1924=Response(200, _PDF, other)))
    message = str(caught.value)
    assert sha256(other).hexdigest() in message
    assert EDITIONS[1].sha256 in message
    assert "'owner'" in message


@pytest.mark.parametrize(
    "content_type", ["application/pdf; charset=binary", "Application/PDF"]
)
def test_a_pdf_content_type_is_read_case_insensitively_without_parameters(
    tmp_path: Path, content_type: str
) -> None:
    corpus = tmp_path / "clerk"
    _run(corpus, _web(y1924=Response(200, content_type, BODIES[1924])))
    assert (corpus / EDITIONS[1].filename).exists()


# --- owner editions, and the D138 (a) flip -------------------------------------


def test_an_absent_owner_edition_is_never_fetched_and_halts(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    editions = (_edition(1920, "owner"),)
    with pytest.raises(ClerkCorpusError, match="owner's saved copy") as caught:
        _run(corpus, _no_network, editions=editions)
    assert str(corpus / "1920election.pdf") in str(caught.value)


def test_a_placed_owner_copy_is_recorded_without_a_request(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    corpus.mkdir()
    (corpus / "1920election.pdf").write_bytes(BODIES[1920])
    _run(corpus, _no_network, editions=(_edition(1920, "owner"),))
    record = _manifest(corpus)["1920"]
    assert record["acquisition"] == "owner"
    assert record["sha256"] == EDITIONS[0].sha256
    assert "http_status" not in record


def test_the_flip_to_owner_path_end_to_end(tmp_path: Path) -> None:
    """D138 (a): mismatch halts → human flips the edition → places the copy → re-run."""
    corpus = tmp_path / "clerk"
    with pytest.raises(ClerkCorpusError):
        _run(corpus, _web(y1924=Response(200, _PDF, BODIES[1924][:-1] + b"X")))
    assert not (corpus / "1924election.pdf").exists()
    assert "error" in _manifest(corpus)["1924"]

    flipped = (EDITIONS[0], _edition(1924, "owner"))
    (corpus / "1924election.pdf").write_bytes(BODIES[1924])  # the owner's copy
    _run(corpus, _no_network, editions=flipped)
    assert _manifest(corpus)["1924"]["acquisition"] == "owner"
    assert verify_clerk_corpus(corpus, editions=flipped) == 2


# --- verify (the check that a local corpus matches the catalog) -----------------


def test_a_matching_corpus_verifies(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    assert verify_clerk_corpus(corpus, editions=EDITIONS) == 2


def test_verify_reports_a_missing_file(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    (corpus / "1924election.pdf").unlink()
    with pytest.raises(ClerkCorpusError, match="1924: 1924election.pdf is not in"):
        assert_corpus_matches_catalog(corpus, EDITIONS)


def test_verify_reports_one_altered_byte(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    (corpus / "1920election.pdf").write_bytes(BODIES[1920][:-1] + b"X")
    with pytest.raises(ClerkCorpusError, match="1920: 1920election.pdf differs"):
        assert_corpus_matches_catalog(corpus, EDITIONS)


def test_verify_checks_the_manifest_record_against_the_catalog(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    (corpus / "manifest.json").write_text(
        json.dumps({"1920": {"url": EDITIONS[0].source_url, "sha256": "0" * 64}})
    )
    with pytest.raises(ClerkCorpusError, match="1920: manifest sha256"):
        assert_corpus_matches_catalog(corpus, EDITIONS)


def test_verify_reads_a_stale_error_record_as_stale(tmp_path: Path) -> None:
    corpus = tmp_path / "clerk"
    _fill(corpus)
    (corpus / "manifest.json").write_text(
        json.dumps({"1920": {"url": EDITIONS[0].source_url, "error": "HTTP 503"}})
    )
    assert_corpus_matches_catalog(corpus, EDITIONS)


def test_verify_needs_the_directory_to_exist(tmp_path: Path) -> None:
    from usvote.config import ConfigError

    with pytest.raises(ConfigError, match="does not exist"):
        verify_clerk_corpus(environ={CLERK_CORPUS_DIR_VAR: str(tmp_path / "absent")})


# --- the real HTTP call ----------------------------------------------------------


class _FakeRequestsResponse:
    status_code = 200
    headers = {"Content-Type": _PDF}
    content = b"%PDF-1.4"


def test_http_get_follows_no_redirect_and_sends_the_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def fake_get(url: str, **kwargs: Any) -> _FakeRequestsResponse:
        seen.update(kwargs, url=url)
        return _FakeRequestsResponse()

    monkeypatch.setattr(scrape.requests, "get", fake_get)
    assert http_get("https://clerk.house.gov/x.pdf") == Response(200, _PDF, b"%PDF-1.4")
    assert seen["allow_redirects"] is False
    assert seen["headers"] == {"User-Agent": scrape.USER_AGENT}
    assert seen["timeout"] == scrape.FETCH_TIMEOUT_SECONDS


def test_http_get_turns_a_network_error_into_a_corpus_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_get(url: str, **kwargs: Any) -> None:
        raise requests.ConnectionError("down")

    monkeypatch.setattr(scrape.requests, "get", fake_get)
    with pytest.raises(ClerkCorpusError, match="Network error"):
        http_get("https://clerk.house.gov/x.pdf")


# --- the real corpus (local only) -------------------------------------------------


@pytest.mark.skipif(
    not os.environ.get(CLERK_CORPUS_DIR_VAR),
    reason=f"{CLERK_CORPUS_DIR_VAR} not set; the real Clerk corpus is local-only",
)
class TestRealCorpus:
    def test_the_real_corpus_matches_every_pin(self) -> None:
        assert verify_clerk_corpus(environ=os.environ) == 27
