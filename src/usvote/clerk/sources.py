"""The Clerk edition catalog: the committed sha256 pin for every edition (D138 (d)).

The House Clerk's *Statistics of the Presidential and Congressional Election* is
published once per presidential election. The project reads 27 editions, 1920–2024
(D137, accepted by D143). This module is the **one catalog** of them: per edition it
holds the year, the clerk.house.gov URL, the sha256 and size of the bytes the
transcriptions are read from, the page count, how the project acquires the file
(``fetch`` or ``owner``) and the access date.

Both stages that touch the PDFs read it, after the :mod:`usvote.census.sources`
precedent: the fetch stage (:func:`usvote.clerk.scrape.snapshot_clerk_corpus`), which
refuses any file whose bytes differ from the pin, and the verify stage
(:func:`usvote.clerk.scrape.assert_corpus_matches_catalog`). The ``manifest.json`` a
fetch run writes into the corpus directory is uncommitted and is checked against this
catalog; it is never a second authority (D138 (d)).

**Stdlib-only by contract.** The transcription validator (E17-S8) and the transform
(E17-S14) will import this catalog to bind each transcription to its pin, and neither
may pull in ``requests`` to do it.
``tests/unit/test_layering.py::test_the_clerk_edition_catalog_is_stdlib_only`` enforces
it.

**The values** come from the owner's corpus manifest (sha256, size, pages; the owner's
saved copies, 2026-12-05) and the 2026-12-07 fetch from clerk.house.gov that
``research-pv-source.md`` §13.2 records, which matched all 27 files byte for byte. The
1920–2012 editions are served at ``/member_info/electionInfo/<year>election.pdf`` and
2016–2024 at ``/member_info/electionInfo/<year>/statistics<year>.pdf``.

E17-S15, which adds the Clerk floor pair D139 (6) puts in :mod:`usvote.pv.source`, is
expected to add a test tying this catalog's year range to it (recorded on #771). This
module cannot import that one, which needs pandas.
"""

from __future__ import annotations

import re
from typing import Literal, NamedTuple, get_args

Acquisition = Literal["fetch", "owner"]

#: The two acquisition modes (D138 (a)). ``fetch``: clerk.house.gov serves the pinned
#: bytes and ``python -m usvote.clerk corpus`` downloads them. ``owner``: it does not,
#: and the owner's saved copy is the only holder of the bytes the transcription was
#: read from, so the command checks a copy placed by hand and never downloads it. An
#: edition moves from ``fetch`` to ``owner`` only by a human ruling.
ACQUISITION_MODES: tuple[str, ...] = get_args(Acquisition)

#: The host every edition is served from (D138; §13.2).
CLERK_HOST_PREFIX = "https://clerk.house.gov/"

_URL_BASE = "https://clerk.house.gov/member_info/electionInfo/"

#: The first and last editions the project reads.
FIRST_EDITION_YEAR = 1920
LAST_EDITION_YEAR = 2024

_SHA256 = re.compile(r"[0-9a-f]{64}")


class Edition(NamedTuple):
    """One edition of the Clerk's *Statistics*, as the project pins it.

    ``source_url`` is the URL the project fetches from and credits (D138 (c)).
    ``filename`` is the URL's last path segment, the name the file has in the corpus
    directory. ``sha256`` and ``size_bytes`` describe the exact bytes the transcriptions
    are read from. ``pages`` is the PDF's page count. ``acquisition`` is ``fetch`` or
    ``owner`` (:data:`ACQUISITION_MODES`).

    ``access_date`` is **the date the project confirmed that this URL served these
    bytes**, not a fetch log. A later run's fetch time is recorded in the uncommitted
    corpus ``manifest.json`` (its ``timestamp``), never here, so this field changes only
    when the pin itself is re-confirmed or changed.
    """

    year: int
    source_url: str
    filename: str
    sha256: str
    size_bytes: int
    pages: int
    acquisition: Acquisition
    access_date: str


def _edition(year: int, path: str, sha256: str, *, pages: int, size: int) -> Edition:
    """Build an Edition from its path under :data:`_URL_BASE`."""
    url = _URL_BASE + path
    return Edition(
        year=year,
        source_url=url,
        filename=url.rsplit("/", 1)[1],
        sha256=sha256,
        size_bytes=size,
        pages=pages,
        acquisition="fetch",
        access_date="2026-12-07",
    )


# fmt: off
#: The 27 editions, oldest first. Every one is ``fetch`` today (D138 (a)).
CLERK_EDITIONS: tuple[Edition, ...] = (
    _edition(1920, "1920election.pdf", "5743a4dc705e870d8ac2c122ef024c338794a50f86b00e6d991bba4d45ce89a8", pages=21, size=1195121),  # noqa: E501
    _edition(1924, "1924election.pdf", "4c4e3e0e69de7ab0d56354ff854801bf4df3fb0ce04a5751c080bbc7080d4291", pages=23, size=1268457),  # noqa: E501
    _edition(1928, "1928election.pdf", "f2db273fe736383d9e85a1e205e2cc6e57655759f0c11bc7178affd6f8b51b3d", pages=38, size=1315931),  # noqa: E501
    _edition(1932, "1932election.pdf", "b28a55cbb94ee4a1103f03394d9a176145ffa2226dd00ecb3e698f7e5a8fb34c", pages=43, size=1574441),  # noqa: E501
    _edition(1936, "1936election.pdf", "c24f201b5a77b2e705973ee641d88d3fa3fc4b1f344603c92d499e06b047485b", pages=43, size=1484435),  # noqa: E501
    _edition(1940, "1940election.pdf", "807bfcc928e5ddd9d41fc904021a958873211813141e34423b76b76bf396b9a0", pages=39, size=1323670),  # noqa: E501
    _edition(1944, "1944election.pdf", "26ac7068f9962c8d1259162c5a1998d12e4267100712e4aff86976e4b0b5d330", pages=55, size=2375348),  # noqa: E501
    _edition(1948, "1948election.pdf", "5a68f3a1558b8cb66fc30e80ae410ec42404526ac62fe5bd177e07908231c86e", pages=53, size=2390227),  # noqa: E501
    _edition(1952, "1952election.pdf", "d463ab65a8a64abd09619caec5a64f8e73b2a0f039d75d5139a4368c8ae6e4a3", pages=57, size=2383933),  # noqa: E501
    _edition(1956, "1956election.pdf", "8cd5ee1f7cf82a8678c4ba50ad459fc757facb198bd08d928e9f6e01cba5e323", pages=56, size=2218197),  # noqa: E501
    _edition(1960, "1960election.pdf", "8fecd0f95cefae1c5a337c362b9e6cbcbcc247a6a56dbeead2439b66f9dcb555", pages=55, size=2150470),  # noqa: E501
    _edition(1964, "1964election.pdf", "0acfe227643d4ef98872b33a4d111fe614d97b04d9cf3e1279cf8c1c87d65cfd", pages=57, size=2159799),  # noqa: E501
    _edition(1968, "1968election.pdf", "0d85f20859a2c5308d9106f4da942ad2161eafbb6b2b5e3d5e30ae757138f58d", pages=57, size=2172344),  # noqa: E501
    _edition(1972, "1972election.pdf", "154ec5627a2ad3bd7d914af246fc3306f974f4fdf9e01405cb7d6c40c9649be6", pages=56, size=2251020),  # noqa: E501
    _edition(1976, "1976election.pdf", "98dcd1da28b455312664ca57bafc1986035e57d663015b7093f902e6b231bd5b", pages=62, size=2585668),  # noqa: E501
    _edition(1980, "1980election.pdf", "57df745d0245d3815cd7fd3a2bde14eb13904cb9af55dcd2630d5323bdb58a99", pages=79, size=2964920),  # noqa: E501
    _edition(1984, "1984election.pdf", "c61c6af3f87cb860e1836e93f47d920e5dbba736a3b56da49f9ef2e95f963b0e", pages=74, size=2784672),  # noqa: E501
    _edition(1988, "1988election.pdf", "2d0f86d166d17ddbe053f830f590224c4805087c7ff241813f8d52e65a0bffd3", pages=62, size=2705080),  # noqa: E501
    _edition(1992, "1992election.pdf", "0a4e0ec4eb3ca9d8a900fbcea86eddd5b3b403df5df02f17cae99306ce430648", pages=88, size=3479297),  # noqa: E501
    _edition(1996, "1996election.pdf", "1ae69aa0ab102a8eedaf1a5b002d13b3cff24e42c0c187fd08f54a3e0a5aa32f", pages=84, size=3483869),  # noqa: E501
    _edition(2000, "2000election.pdf", "358230d84d1c9d85d859e9f311b1f994b6646c0f51da1967bec490a0cfd4d975", pages=80, size=363824),  # noqa: E501
    _edition(2004, "2004election.pdf", "58543113de9d3bcda4e3a5d315d321fda96a61cdc10d9c32abe81fac7fad075c", pages=68, size=330155),  # noqa: E501
    _edition(2008, "2008election.pdf", "ca9fea3dc2259cee9ead5e92c78f577f1309b28e07428164121a40521d91c333", pages=77, size=340249),  # noqa: E501
    _edition(2012, "2012election.pdf", "008405203a2f7fd9258852de449309b430fb0c7dc441ba08b2480845d8413616", pages=76, size=271350),  # noqa: E501
    _edition(2016, "2016/statistics2016.pdf", "6d2eba0e60e3f32153a5ba9c369a42a04616ccc73b5b3bca927ea6a11cade3a3", pages=87, size=663410),  # noqa: E501
    _edition(2020, "2020/statistics2020.pdf", "666b2a1f673f263087c141c4d44b0dce47cbddc8f4df27fbc8b415cf05842b76", pages=81, size=602172),  # noqa: E501
    _edition(2024, "2024/statistics2024.pdf", "d4ba800fc17135b616ae556c92861080ab962d95916ace34b546c5aac824aec4", pages=87, size=608100),  # noqa: E501
)
# fmt: on


class ClerkCatalogError(ValueError):
    """Raised when the Clerk edition catalog breaks one of its own invariants."""


def check_catalog(editions: tuple[Edition, ...]) -> None:
    """Raise :class:`ClerkCatalogError` listing every way ``editions`` is malformed.

    Runs on :data:`CLERK_EDITIONS` at import, so a bad edit fails the first import
    rather than the first fetch. Checks:

    - the years are exactly every fourth year from :data:`FIRST_EDITION_YEAR` to
      :data:`LAST_EDITION_YEAR`, each once;
    - every filename is unique (the corpus directory is flat, so two editions sharing
      one would overwrite each other);
    - every URL is on clerk.house.gov, and the filename is its last path segment;
    - every sha256 is 64 lowercase hex digits;
    - every size and page count is positive;
    - every acquisition mode is one of :data:`ACQUISITION_MODES`;
    - every access date is an ISO ``YYYY-MM-DD`` date.
    """
    problems: list[str] = []
    years = [e.year for e in editions]
    expected = list(range(FIRST_EDITION_YEAR, LAST_EDITION_YEAR + 1, 4))
    if sorted(years) != expected or len(set(years)) != len(years):
        problems.append(
            f"years must be each of {FIRST_EDITION_YEAR}..{LAST_EDITION_YEAR} every "
            f"4 years exactly once; got {sorted(years)}"
        )
    filenames = [e.filename for e in editions]
    dupes = sorted({f for f in filenames if filenames.count(f) > 1})
    if dupes:
        problems.append(f"filenames must be unique; repeated: {dupes}")
    for e in editions:
        if not e.source_url.startswith(CLERK_HOST_PREFIX):
            problems.append(
                f"{e.year}: source_url {e.source_url!r} is not on clerk.house.gov"
            )
        if e.source_url.rsplit("/", 1)[-1] != e.filename:
            problems.append(
                f"{e.year}: filename {e.filename!r} is not the last segment of "
                f"{e.source_url!r}"
            )
        if not _SHA256.fullmatch(e.sha256):
            problems.append(f"{e.year}: sha256 {e.sha256!r} is not 64 lowercase hex")
        if e.size_bytes <= 0:
            problems.append(
                f"{e.year}: size_bytes must be positive, got {e.size_bytes}"
            )
        if e.pages <= 0:
            problems.append(f"{e.year}: pages must be positive, got {e.pages}")
        if e.acquisition not in ACQUISITION_MODES:
            problems.append(
                f"{e.year}: acquisition {e.acquisition!r} is not one of "
                f"{ACQUISITION_MODES}"
            )
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", e.access_date):
            problems.append(
                f"{e.year}: access_date {e.access_date!r} is not YYYY-MM-DD"
            )
    if problems:
        raise ClerkCatalogError(
            "The Clerk edition catalog is malformed:\n- " + "\n- ".join(problems)
        )


check_catalog(CLERK_EDITIONS)

#: ``{year: Edition}``, for callers that look an edition up by its election year.
EDITIONS_BY_YEAR: dict[int, Edition] = {e.year: e for e in CLERK_EDITIONS}
