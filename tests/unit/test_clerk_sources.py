"""The Clerk edition catalog: its pins, and the checks it runs on itself (D138 (d)).

The pin test compares the catalog with a **hand-written literal**, not with anything
derived from it, so an edit to a hash in ``usvote/clerk/sources.py`` cannot pass by
moving both sides together. The literal was taken from the owner's corpus manifest
(the files #727 and #730 read) and the 2026-12-07 clerk.house.gov fetch that
``research-pv-source.md`` §13.2 records as byte-identical.
"""

from __future__ import annotations

import pytest

from usvote.clerk.sources import (
    ACQUISITION_MODES,
    CLERK_EDITIONS,
    EDITIONS_BY_YEAR,
    ClerkCatalogError,
    Edition,
    check_catalog,
)

#: year -> sha256 of the edition the transcriptions are read from.
PINNED_SHA256 = {
    1920: "5743a4dc705e870d8ac2c122ef024c338794a50f86b00e6d991bba4d45ce89a8",
    1924: "4c4e3e0e69de7ab0d56354ff854801bf4df3fb0ce04a5751c080bbc7080d4291",
    1928: "f2db273fe736383d9e85a1e205e2cc6e57655759f0c11bc7178affd6f8b51b3d",
    1932: "b28a55cbb94ee4a1103f03394d9a176145ffa2226dd00ecb3e698f7e5a8fb34c",
    1936: "c24f201b5a77b2e705973ee641d88d3fa3fc4b1f344603c92d499e06b047485b",
    1940: "807bfcc928e5ddd9d41fc904021a958873211813141e34423b76b76bf396b9a0",
    1944: "26ac7068f9962c8d1259162c5a1998d12e4267100712e4aff86976e4b0b5d330",
    1948: "5a68f3a1558b8cb66fc30e80ae410ec42404526ac62fe5bd177e07908231c86e",
    1952: "d463ab65a8a64abd09619caec5a64f8e73b2a0f039d75d5139a4368c8ae6e4a3",
    1956: "8cd5ee1f7cf82a8678c4ba50ad459fc757facb198bd08d928e9f6e01cba5e323",
    1960: "8fecd0f95cefae1c5a337c362b9e6cbcbcc247a6a56dbeead2439b66f9dcb555",
    1964: "0acfe227643d4ef98872b33a4d111fe614d97b04d9cf3e1279cf8c1c87d65cfd",
    1968: "0d85f20859a2c5308d9106f4da942ad2161eafbb6b2b5e3d5e30ae757138f58d",
    1972: "154ec5627a2ad3bd7d914af246fc3306f974f4fdf9e01405cb7d6c40c9649be6",
    1976: "98dcd1da28b455312664ca57bafc1986035e57d663015b7093f902e6b231bd5b",
    1980: "57df745d0245d3815cd7fd3a2bde14eb13904cb9af55dcd2630d5323bdb58a99",
    1984: "c61c6af3f87cb860e1836e93f47d920e5dbba736a3b56da49f9ef2e95f963b0e",
    1988: "2d0f86d166d17ddbe053f830f590224c4805087c7ff241813f8d52e65a0bffd3",
    1992: "0a4e0ec4eb3ca9d8a900fbcea86eddd5b3b403df5df02f17cae99306ce430648",
    1996: "1ae69aa0ab102a8eedaf1a5b002d13b3cff24e42c0c187fd08f54a3e0a5aa32f",
    2000: "358230d84d1c9d85d859e9f311b1f994b6646c0f51da1967bec490a0cfd4d975",
    2004: "58543113de9d3bcda4e3a5d315d321fda96a61cdc10d9c32abe81fac7fad075c",
    2008: "ca9fea3dc2259cee9ead5e92c78f577f1309b28e07428164121a40521d91c333",
    2012: "008405203a2f7fd9258852de449309b430fb0c7dc441ba08b2480845d8413616",
    2016: "6d2eba0e60e3f32153a5ba9c369a42a04616ccc73b5b3bca927ea6a11cade3a3",
    2020: "666b2a1f673f263087c141c4d44b0dce47cbddc8f4df27fbc8b415cf05842b76",
    2024: "d4ba800fc17135b616ae556c92861080ab962d95916ace34b546c5aac824aec4",
}

_BASE = "https://clerk.house.gov/member_info/electionInfo/"


def test_the_catalog_pins_every_edition_to_the_literal() -> None:
    assert {e.year: e.sha256 for e in CLERK_EDITIONS} == PINNED_SHA256


def test_there_are_27_editions_oldest_first() -> None:
    years = [e.year for e in CLERK_EDITIONS]
    assert years == list(range(1920, 2025, 4))
    assert len(years) == 27


@pytest.mark.parametrize(
    ("year", "url"),
    [
        (1920, _BASE + "1920election.pdf"),
        (2012, _BASE + "2012election.pdf"),
        (2016, _BASE + "2016/statistics2016.pdf"),
        (2024, _BASE + "2024/statistics2024.pdf"),
    ],
)
def test_each_url_follows_its_era_s_path_pattern(year: int, url: str) -> None:
    """§13.2: ``<year>election.pdf`` to 2012, ``<year>/statistics<year>.pdf`` from 2016."""
    assert EDITIONS_BY_YEAR[year].source_url == url


def test_every_edition_is_fetched_today_and_confirmed_on_the_d138_date() -> None:
    assert {e.acquisition for e in CLERK_EDITIONS} == {"fetch"}
    assert {e.access_date for e in CLERK_EDITIONS} == {"2026-12-07"}


def test_the_acquisition_modes_are_the_two_d138_names() -> None:
    assert ACQUISITION_MODES == ("fetch", "owner")


def _replace(year: int, **changes: object) -> tuple[Edition, ...]:
    return tuple(
        e._replace(**changes) if e.year == year else e  # type: ignore[arg-type]
        for e in CLERK_EDITIONS
    )


def test_the_shipped_catalog_passes_its_own_checks() -> None:
    check_catalog(CLERK_EDITIONS)


@pytest.mark.parametrize(
    ("editions", "message"),
    [
        (CLERK_EDITIONS[:-1], "years must be"),
        (CLERK_EDITIONS + (CLERK_EDITIONS[0],), "years must be"),
        (_replace(1924, filename="1920election.pdf"), "filenames must be unique"),
        (
            _replace(
                1920,
                source_url="https://history.house.gov/x/1920election.pdf",
            ),
            "is not on clerk.house.gov",
        ),
        (_replace(1920, filename="other.pdf"), "is not the last segment"),
        (_replace(1920, sha256="ABC"), "is not 64 lowercase hex"),
        (_replace(1920, sha256="A" * 64), "is not 64 lowercase hex"),
        (_replace(1920, size_bytes=0), "size_bytes must be positive"),
        (_replace(1920, pages=0), "pages must be positive"),
        (_replace(1920, acquisition="browser"), "acquisition 'browser'"),
        (_replace(1920, access_date="7 Dec 2026"), "is not YYYY-MM-DD"),
    ],
)
def test_each_check_refuses_its_defect(
    editions: tuple[Edition, ...], message: str
) -> None:
    with pytest.raises(ClerkCatalogError, match=message):
        check_catalog(editions)


def test_the_catalog_checks_itself_at_import() -> None:
    """``sources.py`` calls ``check_catalog(CLERK_EDITIONS)`` at module top level, so a bad
    edit fails the first import rather than the first fetch."""
    import ast
    from pathlib import Path

    import usvote.clerk.sources as sources

    tree = ast.parse(Path(sources.__file__).read_text(encoding="utf-8"))
    calls = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
    ]
    assert any(
        isinstance(call.func, ast.Name)
        and call.func.id == "check_catalog"
        and [ast.unparse(a) for a in call.args] == ["CLERK_EDITIONS"]
        for call in calls
    ), "sources.py must call check_catalog(CLERK_EDITIONS) at import"
