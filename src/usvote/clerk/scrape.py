"""Fetch the Clerk's PDFs into a local corpus, and verify a corpus against the pins.

``python -m usvote.clerk corpus`` brings ``USVOTE_CLERK_CORPUS_DIR``, a directory
outside the repository, to the pins in the Clerk edition catalog
(:mod:`usvote.clerk.sources`): it downloads from clerk.house.gov each ``fetch`` edition
that is absent or differs from its pin, and checks every file. The PDFs are never
committed (D138 (b)). ``python -m usvote.clerk verify`` checks a local corpus against
the catalog, offline.

It builds on the Archives corpus pattern (#89, ``python -m usvote corpus``): a truthful
User-Agent, a delay between requests, a corpus directory named by an environment
variable, a recorded sha256 per file, and a halt on any non-200 response. D138 (a) adds
four things #89 does not have, and this module does each of them:

- **robots.txt is re-read before fetching** (:func:`check_robots`). D138 was decided on
  a robots.txt that returned HTTP 404 (``research-pv-source.md`` §13.1). Any other
  answer is a change from the state D138 ruled on, so it halts for a human ruling.
- **No redirect is followed.** Every request is sent with ``allow_redirects=False`` and
  any status other than 200 halts, so a redirect to another host (or the same one) is
  never fetched.
- **A response is accepted only if it is a PDF**: ``Content-Type`` ``application/pdf``
  and a body that begins ``%PDF-``.
- **Every file is verified against its committed pin** (size and sha256) before it is
  written. A mismatch on a ``fetch`` edition stops the run for a human ruling, which may
  flip the edition to ``owner`` in the catalog (D138 (a)).

Every failure halts before the edition's file is written. A refused edition response
(not a 200, not a PDF, or not the pinned bytes) is first recorded in the corpus
``manifest.json`` as an error record, so the reason is on disk. A robots.txt halt, a
network error or a missing owner copy is reported in the error message only.

The corpus is a **verification input, not a build input** (D138 (e)).
``tests/unit/test_layering.py::test_only_the_corpus_commands_reach_the_clerk_corpus``
holds that only :mod:`usvote.clerk.__main__` imports this module, and
``test_nothing_imports_the_clerk_command`` that nothing imports
:mod:`usvote.clerk.__main__`.

Named ``scrape.py`` so the loop config's ``usvote/**/scrape.py`` security rule covers
this network stage, as it covers the Archives, UCSB and Census fetchers.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Collection, Mapping
from hashlib import sha256
from pathlib import Path
from typing import Any, NamedTuple

import requests

from usvote import config, corpus
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR, clerk_corpus_dir_from_env
from usvote.clerk.sources import CLERK_EDITIONS, CLERK_HOST_PREFIX, Edition

__all__ = [
    "CRAWL_DELAY_SECONDS",
    "ROBOTS_URL",
    "ClerkCorpusError",
    "Response",
    "Verification",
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

#: Seconds to wait before each edition request. clerk.house.gov publishes no
#: robots.txt (HTTP 404 on 2026-12-05 and 2026-12-07, ``research-pv-source.md``
#: §13.1) and so no ``Crawl-delay``; this is courtesy, the spacing §13.1 used. A
#: robots.txt the site later publishes halts the run (:func:`check_robots`), and the
#: ruling on it decides any new delay.
CRAWL_DELAY_SECONDS = 10.0

#: The one robots.txt that covers every edition URL (robots.txt applies per host).
ROBOTS_URL = "https://clerk.house.gov/robots.txt"

#: robots.txt statuses that mean "no robots.txt", the state D138 ruled on. RFC 9309
#: §2.3.1.3 lets a crawler read any 4xx as "no restriction"; this fetcher accepts only
#: the two that say the file is not there.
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


class Verification(NamedTuple):
    """What :func:`verify_clerk_corpus` checked.

    ``records_checked`` is false when the corpus ``manifest.json`` was not written by
    this tool (see :func:`_manifest_is_foreign`), so only the files were checked.
    """

    editions: int
    records_checked: bool


Fetch = Callable[[str], Response]


def http_get(url: str) -> Response:
    """GET ``url`` with the project's User-Agent, **following no redirect**.

    Surfaces the status rather than raising on it, so the caller can record a refused
    response before halting. A network error raises :class:`ClerkCorpusError`.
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


def check_robots(*, fetch: Fetch = http_get) -> None:
    """Re-read clerk.house.gov's robots.txt; halt unless it is still absent.

    - **404 or 410**: no robots.txt, the state D138 was decided on (§13.1). Pass.
    - **Anything else halts for a human ruling, a 200 included.** A robots.txt that
      appears is the change D138 (a) re-reads for. This module does not parse one:
      Python's ``urllib.robotparser`` is not RFC 9309 (it applies the first matching
      rule rather than the longest, ignores the ``*`` and ``$`` wildcards, and drops a
      fractional ``Crawl-delay``), so "read and obeyed" would sometimes permit a fetch
      the file forbids. The Archives and UCSB fetchers likewise encode a robots policy a
      person read, as a constant. The ruling may flip editions to ``owner``, or accept
      the file with a code change that encodes what it allows. A redirect, 401, 403,
      429 or 5xx halts too, as does a network error.
    """
    response = fetch(ROBOTS_URL)
    if response.status in _ROBOTS_ABSENT:
        return
    if response.status == 200:
        raise ClerkCorpusError(
            f"{ROBOTS_URL} now returns a robots.txt (HTTP 200); D138 was decided on "
            f"its absence (HTTP 404). Halting for a human ruling before fetching "
            f"anything (D138 (a)): read the file, then either flip the editions it "
            f"forbids to acquisition 'owner' in usvote/clerk/sources.py, or encode "
            f"what it allows in usvote/clerk/scrape.py."
        )
    raise ClerkCorpusError(
        f"{ROBOTS_URL} returned HTTP {response.status}. Halting for a human ruling "
        f"before fetching anything (D138 (a)): only 404 or 410 (no robots.txt) is "
        f"accepted."
    )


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


def _on_disk_entry(edition: Edition, body: bytes) -> dict[str, Any]:
    """The manifest record for an edition whose file on disk matches its pin.

    Written without a request: for an ``owner`` edition, the owner's placed copy; for
    a ``fetch`` edition, a file already present (a run interrupted between writing the
    file and its record, or a file placed by hand). Like
    :func:`usvote.corpus.provenance_entry` but with no ``http_status``, because no
    request produced these bytes in this run.
    """
    return {
        "acquisition": edition.acquisition,
        "bytes": len(body),
        "file": edition.filename,
        "sha256": sha256(body).hexdigest(),
        "timestamp": corpus.utc_timestamp(),
        "url": edition.source_url,
    }


def _record_is_current(record: object, edition: Edition) -> bool:
    """Whether ``record`` is a non-error record agreeing with ``edition``'s pin."""
    return (
        isinstance(record, dict)
        and "error" not in record
        and record.get("url") == edition.source_url
        and record.get("sha256") == edition.sha256
        and record.get("acquisition") == edition.acquisition
    )


def _resolve(
    corpus_dir: str | Path | None,
    environ: Mapping[str, str] | None,
    *,
    must_exist: bool,
) -> Path:
    if corpus_dir is not None:
        directory = Path(corpus_dir)
    elif environ is not None:
        directory = Path(clerk_corpus_dir_from_env(environ, must_exist=must_exist))
    else:
        directory = Path(clerk_corpus_dir_from_env(must_exist=must_exist))
    if directory.exists() and not directory.is_dir():
        raise ClerkCorpusError(
            f"{directory} is not a directory. Point {CLERK_CORPUS_DIR_VAR} at a "
            f"directory outside the repository."
        )
    return directory


_FOREIGN_MANIFEST = (
    "holds a manifest.json this tool did not write (it is not a JSON object, or it "
    "holds a record whose url is not on clerk.house.gov)"
)


def _is_clerk_record(record: object) -> bool:
    """Whether ``record`` is a dict whose ``url`` is on clerk.house.gov."""
    if not isinstance(record, dict):
        return False
    url = record.get("url")
    return isinstance(url, str) and url.startswith(CLERK_HOST_PREFIX)


def _manifest_is_foreign(directory: Path) -> bool:
    """Whether the corpus ``manifest.json`` exists and holds anything this tool does not
    write: a value that is not a JSON object (the owner's own corpus carries a JSON
    list, written by another tool), or a record that is not a dict whose ``url``
    begins :data:`usvote.clerk.sources.CLERK_HOST_PREFIX`.

    Every record this tool writes, error records included, carries a catalog
    ``source_url``, and the catalog refuses one off that host. The Archives, UCSB and
    Census corpora record their own hosts' URLs, so pointing the variable at one of
    them is refused rather than overwriting its records. A file that does not parse is
    left to :func:`read_manifest` to report.
    """
    path = directory / corpus.MANIFEST_FILENAME
    if not path.is_file():
        return False
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    if not isinstance(loaded, dict):
        return True
    return not all(_is_clerk_record(record) for record in loaded.values())


def read_manifest(corpus_dir: str | Path) -> dict[str, Any]:
    """Read the corpus ``manifest.json``, or return an empty dict when absent."""
    return corpus.read_manifest(
        corpus_dir,
        error_cls=ClerkCorpusError,
        remedy="Move it aside and re-run `python -m usvote.clerk corpus`; the files "
        "and the catalog's pins are the authority, not this record.",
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

    1. Refuse a directory whose ``manifest.json`` this tool did not write, and never
       overwrite it.
    2. Work out offline which editions need work (:func:`editions_needing_work`). A
       file already matching its pin is never re-downloaded, so an interrupted run
       resumes and a complete corpus makes **no request**.
    3. For every edition whose file matches its pin, make its manifest record current:
       one that is absent, an error record, or disagrees with the catalog (a re-pin, or
       an edition flipped between ``fetch`` and ``owner``) is rewritten from the bytes
       on disk.
    4. ``owner`` editions are never fetched. One whose copy is absent or differs from
       its pin halts, naming where to put the owner's saved copy.
    5. If any ``fetch`` edition needs work: re-read robots.txt (:func:`check_robots`),
       then fetch each, waiting :data:`CRAWL_DELAY_SECONDS` before every request. A
       response that is not a 200, not a PDF, or not the pinned bytes halts before
       anything is written for it, after recording it in the manifest.
    6. Finish with :func:`assert_corpus_matches_catalog`.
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
    if _manifest_is_foreign(directory):
        raise ClerkCorpusError(
            f"{directory} {_FOREIGN_MANIFEST}. Point {CLERK_CORPUS_DIR_VAR} at a "
            f"separate directory; this command never overwrites that file. "
            f"`python -m usvote.clerk verify` can still check the PDFs there."
        )

    manifest = read_manifest(directory)
    needing = editions_needing_work(directory, editions)

    for edition in editions:
        record = manifest.get(_key(edition))
        if edition in needing or _record_is_current(record, edition):
            continue
        body = (directory / edition.filename).read_bytes()
        manifest[_key(edition)] = _on_disk_entry(edition, body)
        corpus.write_manifest(directory, manifest)
        print(f"{edition.year}: file on disk matches its pin; record updated")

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
        check_robots(fetch=fetch)
        for edition in to_fetch:
            # Before every edition, the first included: the robots.txt request has just
            # gone to the same host.
            sleep(CRAWL_DELAY_SECONDS)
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
) -> bool:
    """Raise unless the local corpus holds exactly the catalog's pinned bytes.

    Two checks, reporting every miss at once:

    - **The files.** Every edition's file is present, and its size and sha256 equal
      the pin. This is what decides whether the corpus matches.
    - **The record.** Every manifest record naming an edition that is not an error
      record agrees with the catalog's URL and sha256. The record is checked, never
      trusted (D138 (d)). An error record is not a failure in itself: if the file now
      matches its pin, the record is stale (the edition was repaired or flipped to
      ``owner`` after the failure); if it does not, the file check has already failed.

    A ``manifest.json`` this tool did not write (:func:`_manifest_is_foreign`) has no
    records to check, so the record check is skipped and only the files are checked.
    Returns whether the record check ran.
    """
    directory = Path(corpus_dir)
    foreign = _manifest_is_foreign(directory)
    manifest = {} if foreign else read_manifest(directory)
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
    return not foreign


def verify_clerk_corpus(
    corpus_dir: str | Path | None = None,
    *,
    editions: Collection[Edition] = CLERK_EDITIONS,
    environ: Mapping[str, str] | None = None,
) -> Verification:
    """Check an existing corpus against the catalog, offline."""
    directory = _resolve(corpus_dir, environ, must_exist=True)
    records_checked = assert_corpus_matches_catalog(directory, editions)
    return Verification(editions=len(editions), records_checked=records_checked)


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
