"""Fetch the Clerk's PDFs into a local corpus, and verify a corpus against the pins.

``python -m usvote.clerk corpus`` downloads every edition in the Clerk edition catalog
(:mod:`usvote.clerk.sources`) from clerk.house.gov into ``USVOTE_CLERK_CORPUS_DIR``, a
directory outside the repository: the PDFs are never committed (D138 (b)).
``python -m usvote.clerk verify`` checks a local corpus against the catalog offline.

It builds on the Archives corpus pattern (#89, ``python -m usvote corpus``): a truthful
User-Agent, a delay between requests, a corpus directory named by an environment
variable, a recorded sha256 per file, and a halt on any non-200 response. D138 (a) adds
four things #89 does not have, and this module does each of them:

- **robots.txt is re-read before fetching** (:func:`check_robots`). The terms D138 read
  on 2026-12-07 can change.
- **No redirect is followed.** Every request is sent with ``allow_redirects=False`` and
  any status other than 200 halts, so a redirect to another host (or the same one) is
  recorded and never fetched.
- **A response is accepted only if it is a PDF**: ``Content-Type`` ``application/pdf``
  and a body that begins ``%PDF-``.
- **Every file is verified against its committed pin** (size and sha256) before it is
  written. A mismatch on a ``fetch`` edition stops the run for a human ruling, which may
  flip the edition to ``owner`` in the catalog (D138 (a)).

Every failure halts **before** the file is written, and records the failure in the
corpus ``manifest.json`` first, so the reason is on disk.

The corpus is a **verification input, not a build input** (D138 (e)). Nothing in the
warehouse build imports this module; ``tests/unit/test_clerk_scrape.py`` holds that
only :mod:`usvote.clerk.__main__` does.

Named ``scrape.py`` so the loop config's ``usvote/**/scrape.py`` security rule covers
this network stage, as it covers the Archives, UCSB and Census fetchers.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Collection, Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any, NamedTuple
from urllib.robotparser import RobotFileParser

import requests

from usvote import config, corpus
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR, clerk_corpus_dir_from_env
from usvote.clerk.sources import CLERK_EDITIONS, Edition

__all__ = [
    "CRAWL_DELAY_SECONDS",
    "ROBOTS_URL",
    "ClerkCorpusError",
    "Response",
    "assert_corpus_matches_catalog",
    "check_robots",
    "describe_corpus",
    "editions_needing_work",
    "http_get",
    "snapshot_clerk_corpus",
    "verify_clerk_corpus",
]

#: Identify truthfully, exactly as the Archives, UCSB and Census fetchers do.
USER_AGENT = config.USER_AGENT

#: Seconds to wait on a request before giving up.
FETCH_TIMEOUT_SECONDS = 60

#: Seconds between requests. clerk.house.gov publishes no robots.txt (HTTP 404 on
#: 2026-12-05, 2026-12-07 and 2026-12-12), so this is courtesy: the spacing
#: ``research-pv-source.md`` §13.1 used. A ``Crawl-delay`` the site later publishes
#: raises it (:func:`check_robots`); nothing lowers it.
CRAWL_DELAY_SECONDS = 10.0

#: The one robots.txt that covers every edition URL (robots.txt applies per host).
ROBOTS_URL = "https://clerk.house.gov/robots.txt"

#: robots.txt statuses that mean "no restrictions" (RFC 9309 §2.3.1.3 lets a crawler
#: read any 4xx this way; this fetcher accepts only the two that say the file is not
#: there, and halts for a human on the rest).
_ROBOTS_ABSENT = frozenset({404, 410})

_PDF_MAGIC = b"%PDF-"
_PDF_CONTENT_TYPE = "application/pdf"


class ClerkCorpusError(RuntimeError):
    """Raised when the corpus cannot be fetched, or does not match the catalog."""


class Response(NamedTuple):
    """The parts of an HTTP response this module reads."""

    status: int
    content_type: str
    body: bytes


Fetch = Callable[[str], Response]


def http_get(url: str) -> Response:
    """GET ``url`` with the project's User-Agent, **following no redirect**.

    Surfaces the status rather than raising on it, so the caller can record a failure
    before halting. A network error raises :class:`ClerkCorpusError`.
    """
    try:
        response = requests.get(
            url,
            timeout=FETCH_TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise ClerkCorpusError(
            f"Network error fetching {url}: {exc}. Files already saved are kept; "
            f"re-run `python -m usvote.clerk corpus` to resume."
        ) from exc
    return Response(
        response.status_code, response.headers.get("Content-Type", ""), response.content
    )


def check_robots(urls: Collection[str], *, fetch: Fetch = http_get) -> float:
    """Re-read clerk.house.gov's robots.txt; return the delay to use between requests.

    - **404 or 410**: no robots.txt, so no restriction (RFC 9309 §2.3.1.3). This is what
      the site returned when D138 was decided.
    - **200**: parse it; halt if it disallows any of ``urls`` for this User-Agent, and
      honor any ``Crawl-delay`` it sets, never going below
      :data:`CRAWL_DELAY_SECONDS`.
    - **Anything else** (a redirect, 401, 403, 429, a 5xx) **halts** for a human ruling.
      RFC 9309 lets a crawler read other 4xx codes as "no restriction" and requires it
      to read 5xx as "disallow everything"; halting on all of them is this fetcher's
      stricter posture. A network error halts too.
    """
    response = fetch(ROBOTS_URL)
    if response.status in _ROBOTS_ABSENT:
        return CRAWL_DELAY_SECONDS
    if response.status != 200:
        raise ClerkCorpusError(
            f"{ROBOTS_URL} returned HTTP {response.status}. Halting for a human ruling "
            f"before fetching anything (D138 (a)): only 404 or 410 (no robots.txt) and "
            f"200 (read and obeyed) are accepted."
        )
    parser = RobotFileParser(ROBOTS_URL)
    parser.parse(response.body.decode("utf-8", errors="replace").splitlines())
    blocked = sorted(url for url in urls if not parser.can_fetch(USER_AGENT, url))
    if blocked:
        raise ClerkCorpusError(
            f"{ROBOTS_URL} now disallows {len(blocked)} edition URL(s) for this "
            f"User-Agent, e.g. {blocked[0]}. Halting for a human ruling (D138 (a)); "
            f"the ruling may move those editions to acquisition 'owner'."
        )
    site_delay = parser.crawl_delay(USER_AGENT)
    return max(CRAWL_DELAY_SECONDS, float(site_delay or 0))


def _key(edition: Edition) -> str:
    """The corpus manifest key for ``edition``: its year, as EC and UCSB key theirs."""
    return str(edition.year)


def _matches_pin(path: Path, edition: Edition) -> bool:
    """Whether the file at ``path`` exists and is exactly the pinned bytes."""
    if not path.is_file() or path.stat().st_size != edition.size_bytes:
        return False
    return sha256(path.read_bytes()).hexdigest() == edition.sha256


def editions_needing_work(
    corpus_dir: str | Path, editions: Collection[Edition] = CLERK_EDITIONS
) -> list[Edition]:
    """Return the editions whose file is absent or differs from its pin, in order.

    Offline: it reads the corpus directory and nothing else, so a complete corpus
    costs no request at all.
    """
    directory = Path(corpus_dir)
    return [e for e in editions if not _matches_pin(directory / e.filename, e)]


def _response_problems(edition: Edition, response: Response) -> list[str]:
    """What, if anything, stops ``response`` being accepted as ``edition``'s bytes."""
    if response.status != 200:
        return [f"HTTP {response.status}"]
    problems = []
    content_type = response.content_type.split(";", 1)[0].strip().lower()
    if content_type != _PDF_CONTENT_TYPE:
        problems.append(
            f"Content-Type {response.content_type!r}, not {_PDF_CONTENT_TYPE}"
        )
    if not response.body.startswith(_PDF_MAGIC):
        problems.append("body does not begin %PDF-")
    if len(response.body) != edition.size_bytes:
        problems.append(f"{len(response.body)} bytes, pinned {edition.size_bytes}")
    digest = sha256(response.body).hexdigest()
    if digest != edition.sha256:
        problems.append(f"sha256 {digest}, pinned {edition.sha256}")
    return problems


def _owner_entry(edition: Edition, body: bytes) -> dict[str, Any]:
    """The manifest record for an ``owner`` edition whose placed copy matches its pin.

    Like :func:`usvote.corpus.provenance_entry` but with no ``http_status``, because no
    request was made: the bytes are the owner's saved copy.
    """
    return {
        "acquisition": "owner",
        "bytes": len(body),
        "file": edition.filename,
        "sha256": sha256(body).hexdigest(),
        "timestamp": corpus.utc_timestamp(),
        "url": edition.source_url,
    }


def _resolve(
    corpus_dir: str | Path | None,
    environ: Mapping[str, str] | None,
    *,
    must_exist: bool,
) -> Path:
    if corpus_dir is not None:
        return Path(corpus_dir)
    if environ is not None:
        return Path(clerk_corpus_dir_from_env(environ, must_exist=must_exist))
    return Path(clerk_corpus_dir_from_env(must_exist=must_exist))


def read_manifest(corpus_dir: str | Path) -> dict[str, Any]:
    """Read the corpus ``manifest.json``, or return an empty dict when absent."""
    return corpus.read_manifest(
        corpus_dir,
        error_cls=ClerkCorpusError,
        remedy="Delete it and re-run `python -m usvote.clerk corpus`; the files and "
        "the catalog's pins are the authority, not this record.",
    )


def snapshot_clerk_corpus(
    corpus_dir: str | Path | None = None,
    *,
    editions: Collection[Edition] = CLERK_EDITIONS,
    fetch: Fetch = http_get,
    sleep: Callable[[float], None] = time.sleep,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Bring the corpus to the catalog's pins; return the corpus manifest.

    1. Work out offline which editions need work (:func:`editions_needing_work`). A
       file already matching its pin is never re-downloaded, so an interrupted run
       resumes and a complete corpus makes **no request**.
    2. ``owner`` editions are never fetched. One whose placed copy matches its pin gets
       an ``owner`` record in the manifest (replacing any stale error record left by
       the fetch that failed before the edition was flipped); one whose copy is absent
       or differs halts, naming where to put the owner's saved copy.
    3. If any ``fetch`` edition needs work: re-read robots.txt (:func:`check_robots`),
       then fetch each, waiting the delay between requests. A response that is not a
       200, not a PDF, or not the pinned bytes halts before anything is written, after
       recording the failure in the manifest.
    4. Finish with :func:`assert_corpus_matches_catalog`.
    """
    directory = _resolve(corpus_dir, environ, must_exist=False)
    # parents=False, as in the Archives and Census corpora: a missing *parent* is
    # nearly always a wrong or unmounted path, and creating it would hide the corpus.
    try:
        directory.mkdir(exist_ok=True)
    except FileNotFoundError as exc:
        raise ClerkCorpusError(
            f"Cannot create {directory}: its parent does not exist. Check "
            f"{CLERK_CORPUS_DIR_VAR}; if it points into an external volume, that "
            f"volume may not be mounted."
        ) from exc

    manifest = read_manifest(directory)
    needing = editions_needing_work(directory, editions)

    for edition in editions:
        if edition.acquisition != "owner" or edition in needing:
            continue
        record = manifest.get(_key(edition))
        if not (isinstance(record, dict) and record.get("acquisition") == "owner"):
            body = (directory / edition.filename).read_bytes()
            manifest[_key(edition)] = _owner_entry(edition, body)
            corpus.write_manifest(directory, manifest)
            print(f"{edition.year}: owner copy matches its pin; recorded")

    owner_missing = [e for e in needing if e.acquisition == "owner"]
    if owner_missing:
        places = ", ".join(
            f"{e.year} → {directory / e.filename}" for e in owner_missing
        )
        raise ClerkCorpusError(
            f"{len(owner_missing)} edition(s) are acquired from the owner's saved copy "
            f"and are absent or differ from their pins: {places}. Place the owner's "
            f"copy there and re-run; these are never downloaded (D138 (a))."
        )

    to_fetch = [e for e in needing if e.acquisition == "fetch"]
    if to_fetch:
        delay = check_robots([e.source_url for e in to_fetch], fetch=fetch)
        for index, edition in enumerate(to_fetch):
            if index:
                sleep(delay)
            response = fetch(edition.source_url)
            problems = _response_problems(edition, response)
            if problems:
                manifest[_key(edition)] = corpus.error_entry(
                    url=edition.source_url,
                    status=response.status,
                    error="; ".join(problems),
                )
                corpus.write_manifest(directory, manifest)
                raise ClerkCorpusError(
                    f"{edition.year}: not accepted from {edition.source_url}: "
                    f"{'; '.join(problems)}. Nothing was written for it. This stops "
                    f"the run for a human ruling (D138 (a)). If clerk.house.gov now "
                    f"serves different bytes, the ruling may set this edition's "
                    f"acquisition to 'owner' in usvote/clerk/sources.py and place the "
                    f"owner's saved copy at {directory / edition.filename}."
                )
            corpus.atomic_write_bytes(directory / edition.filename, response.body)
            entry = corpus.provenance_entry(
                url=edition.source_url,
                file=edition.filename,
                status=response.status,
                body=response.body,
            )
            manifest[_key(edition)] = {**entry, "acquisition": "fetch"}
            corpus.write_manifest(directory, manifest)
            print(
                f"{edition.year}: 200 {len(response.body)}b saved as {edition.filename}"
            )

    assert_corpus_matches_catalog(directory, editions)
    return manifest


def assert_corpus_matches_catalog(
    corpus_dir: str | Path, editions: Collection[Edition] = CLERK_EDITIONS
) -> None:
    """Raise unless the local corpus holds exactly the catalog's pinned bytes.

    Two checks, reporting every miss at once:

    - **The files.** Every edition's file is present, and its size and sha256 equal
      the pin. This is what decides whether the corpus matches.
    - **The record.** Every manifest record naming an edition that is not an error
      record agrees with the catalog's URL and sha256. The record is checked, never
      trusted (D138 (d)). An error record is not a failure in itself: if the file now
      matches its pin, the record is stale (the edition was repaired or flipped to
      ``owner`` after the failure); if it does not, the file check has already failed.
    """
    directory = Path(corpus_dir)
    manifest = read_manifest(directory)
    problems: list[str] = []
    for edition in editions:
        path = directory / edition.filename
        if not path.is_file():
            problems.append(f"{edition.year}: {edition.filename} is not in the corpus")
        elif not _matches_pin(path, edition):
            problems.append(
                f"{edition.year}: {edition.filename} differs from its pin "
                f"(sha256 {edition.sha256})"
            )
        record = manifest.get(_key(edition))
        if isinstance(record, dict) and "error" not in record:
            if record.get("url") != edition.source_url:
                problems.append(
                    f"{edition.year}: manifest url {record.get('url')!r} is not the "
                    f"catalog's {edition.source_url!r}"
                )
            if record.get("sha256") != edition.sha256:
                problems.append(
                    f"{edition.year}: manifest sha256 {record.get('sha256')!r} is not "
                    f"the pinned {edition.sha256}"
                )
    if problems:
        raise ClerkCorpusError(
            f"The Clerk corpus at {directory} does not match the Clerk edition "
            f"catalog:\n- " + "\n- ".join(problems)
        )


def verify_clerk_corpus(
    corpus_dir: str | Path | None = None,
    *,
    editions: Collection[Edition] = CLERK_EDITIONS,
    environ: Mapping[str, str] | None = None,
) -> int:
    """Check an existing corpus against the catalog, offline; return the count."""
    directory = _resolve(corpus_dir, environ, must_exist=True)
    assert_corpus_matches_catalog(directory, editions)
    return len(editions)


def describe_corpus(corpus_dir: str | Path) -> str:
    """Summarize the corpus manifest for the command's closing line."""
    stamps = sorted(
        entry["timestamp"]
        for entry in read_manifest(corpus_dir).values()
        if isinstance(entry, dict) and "timestamp" in entry and "error" not in entry
    )
    if not stamps:
        return "no recorded files"
    oldest, newest = stamps[0][:10], stamps[-1][:10]
    span = oldest if oldest == newest else f"{oldest} .. {newest}"
    return f"{len(stamps)} recorded files, {span}"
