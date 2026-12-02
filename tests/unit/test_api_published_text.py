"""The API's published text carries no maintainer notes (#692, D132).

Everything a docstring, ``summary=`` or ``description=`` puts into ``/openapi.json`` is
read by API users on ``/docs`` and ``/redoc``, so it follows ``docs/glossary.md``'s
Wording rules for the API. This guard fails on the forms those rules ban that a pattern
can find: project tracking references, internal table, column and key names, the
abbreviations "EC", "PV" and "EV" in prose, and Python's ``None``.

Text not yet rewritten is tolerated by ``ALLOW_LIST``, which can only shrink: each part
of #379 (#693–#699) deletes the entries it rewrites, and #699 deletes the dict. The
guard itself stays. Response examples are out of scope here (#697 extends the walk).

Where a maintainer note goes instead (D132): a model's in a ``#`` comment above its
class, an endpoint's in ``#`` comments at the top of its function body, and a field's or
query parameter's in a ``#`` comment on the line above it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.fixtures.api_snapshot import (
    SNAPSHOT_TS,
    synthetic_ec_pv_frame,
    synthetic_party_keys_frame,
    synthetic_per_capita_frame,
    synthetic_pv_status_frame,
)
from usvote.api import create_app
from usvote.api.config import ApiSettings
from usvote.snapshot import build_snapshot

# --- the scanner ------------------------------------------------------------

# Matched as written, case-sensitive.
PATTERNS: tuple[str, ...] = (
    # Project tracking references: an issue number, a decision id, a story id, and an
    # issue's acceptance-criterion number.
    r"#\d+",
    r"\bD\d{3}\b",
    r"\bE\d+-S\d+\b",
    r"\bAC point \d+",
    # Abbreviations prose spells out. Uppercase whole words only, so the lowercase
    # `ec_` and `pv_` inside a public field name never match here.
    r"\bEC\b",
    r"\bPVs?\b",
    r"\bEVs?\b",
    # Python's None; the JSON value is null. An English "None of ..." is not it.
    r"\bNone\b(?! of)",
)

# Internal names, matched by containment within an identifier token: `president_` is a
# prefix and `_` is a word character, so a word-bounded pattern would miss
# `president_electoral_votes`, and `per_capita` would miss `election_per_capita`.
INTERNAL_NAMES: tuple[str, ...] = (
    "dwh.",
    "ec_pv",
    "national_rollup",
    "hybrid_summary",
    "per_capita",
    "president_",
    "candidate_votes",
    "total_electoral_votes",
    "candidate_id",
)

_TOKEN = re.compile(r"[A-Za-z0-9_.]+")
# The rule says `ec_` and `pv_` appear only inside field names: any other such token is
# an internal name the list above does not spell out (`pv_preferred`, `ec_share_full`).
_EC_PV_TOKEN = re.compile(r"(?:ec|pv)_\w+")

_PROSE_KEYS = frozenset({"description", "summary"})
_SKIPPED_KEYS = frozenset({"example", "examples"})


def _escape(key: str) -> str:
    return key.replace("~", "~0").replace("/", "~1")


def prose_locations(schema: dict[str, Any]) -> dict[str, str]:
    """Every prose string in an OpenAPI schema, keyed by its location.

    A location is a JSON pointer, except that a tag is keyed by its name and a parameter
    by its name (``.../parameters/<name>/description``), so an entry does not move when
    a tag or parameter is added before it. Every ``str`` under ``description`` or
    ``summary`` at any depth is prose, plus ``info.title``; the keys of a ``properties``
    map are field names, never prose keys (``ElectionResponse`` has a field named
    ``summary``). Example subtrees are skipped, and so are generated ``title``s.
    """
    found: dict[str, str] = {}
    title = schema.get("info", {}).get("title")
    if isinstance(title, str):
        found["/info/title"] = title

    def walk(node: Any, pointer: str, in_properties: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in _SKIPPED_KEYS and not in_properties:
                    continue
                here = f"{pointer}/{_escape(key)}"
                if not in_properties and key in _PROSE_KEYS and isinstance(value, str):
                    found[here] = value
                elif not in_properties and key in ("tags", "parameters"):
                    _walk_named(value, here)
                else:
                    walk(value, here, key == "properties" and not in_properties)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{pointer}/{i}", False)

    def _walk_named(items: Any, pointer: str) -> None:
        if not isinstance(items, list):
            walk(items, pointer, False)
            return
        for i, item in enumerate(items):
            name = item.get("name") if isinstance(item, dict) else None
            label = _escape(name) if isinstance(name, str) else str(i)
            walk(item, f"{pointer}/{label}", False)

    walk(schema, "", False)
    return found


def public_names(schema: dict[str, Any]) -> frozenset[str]:
    """The names API users code against: field names, parameter names, served values.

    Read from the schema itself: every key of a ``properties`` map, every parameter's
    ``name`` and every string in an ``enum``.
    """
    names: set[str] = set()

    def walk(node: Any, in_properties: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if in_properties:
                    names.add(key)
                elif key == "enum" and isinstance(value, list):
                    names.update(v for v in value if isinstance(v, str))
                elif key == "parameters" and isinstance(value, list):
                    names.update(
                        p["name"]
                        for p in value
                        if isinstance(p, dict) and isinstance(p.get("name"), str)
                    )
                walk(value, key == "properties" and not in_properties)
        elif isinstance(node, list):
            for item in node:
                walk(item, False)

    walk(schema, False)
    return frozenset(names)


def banned_matches(text: str, public: frozenset[str]) -> Counter[str]:
    """Each banned form in ``text``, counted; a public name is never one."""
    hits: Counter[str] = Counter()
    for pattern in PATTERNS:
        hits.update(re.findall(pattern, text))
    for raw in _TOKEN.findall(text):
        token = raw.strip(".")
        if token in public:
            continue
        if any(name in token for name in INTERNAL_NAMES) or _EC_PV_TOKEN.fullmatch(
            token
        ):
            hits[token] += 1
    return hits


def scan(schema: dict[str, Any]) -> dict[str, Counter[str]]:
    public = public_names(schema)
    return {
        location: hits
        for location, text in prose_locations(schema).items()
        if (hits := banned_matches(text, public))
    }


# --- the allow-list ---------------------------------------------------------

# Published text not yet rewritten: location -> the exact banned matches tolerated there.
# Keys are the locations `prose_locations` reports (JSON pointers; tags and parameters
# keyed by name). A key names a Pydantic component, so an upgrade that renames one fails
# `test_every_tolerated_match_still_occurs` loudly, and the fix is a rename here.
# Each part of #379 deletes its own entries when it rewrites them; #699 deletes the dict.
_S = "/components/schemas"
_P = "/paths"
ALLOW_LIST: dict[str, Counter[str]] = {
    # #693: EcPvRow.
    f"{_S}/EcPvRow/description": Counter(
        {
            "D005": 1,
            "D046": 1,
            "EC": 1,
            "PV": 2,
            "None": 1,
            "president_": 1,
            "candidate_votes": 1,
        }
    ),
    f"{_S}/EcPvRow/properties/electoral_count_status_reason/description": Counter(
        {"None": 1}
    ),
    f"{_S}/EcPvRow/properties/electoral_rank/description": Counter(
        {"EC": 1, "EVs": 1}
    ),
    f"{_S}/EcPvRow/properties/popular_votes/description": Counter(
        {"PV": 1, "None": 1}
    ),
    f"{_S}/EcPvRow/properties/reliability/description": Counter({"PV": 2, "None": 1}),
    f"{_S}/EcPvRow/properties/source/description": Counter({"PV": 2, "None": 1}),
    f"{_S}/EcPvRow/properties/state_popular_total/description": Counter(
        {"PV": 1, "None": 1}
    ),
    # #694: NationalSummaryRow.
    f"{_S}/NationalSummaryRow/description": Counter(
        {"D005": 1, "E8-S8": 1, "EC": 1, "PV": 2, "national_rollup": 1}
    ),
    f"{_S}/NationalSummaryRow/properties/electoral_rank/description": Counter(
        {"EC": 1, "EVs": 1}
    ),
    f"{_S}/NationalSummaryRow/properties/hybrid_score/description": Counter(
        {"None": 1}
    ),
    f"{_S}/NationalSummaryRow/properties/national_pv_votes/description": Counter(
        {"PV": 1, "None": 1}
    ),
    f"{_S}/NationalSummaryRow/properties/pv_share/description": Counter({"None": 1}),
    # #695: ElectionSummary, PerCapitaRow, ElectionStateRow.
    f"{_S}/ElectionSummary/description": Counter({"#102": 1, "E8-S8": 1}),
    f"{_S}/PerCapitaRow/description": Counter(
        {
            "D069": 1,
            "#245": 1,
            "#184": 1,
            "per_capita": 1,
            "dwh.election_per_capita": 1,
        }
    ),
    f"{_S}/PerCapitaRow/properties/persons_per_electoral_vote/description": Counter(
        {"None": 2}
    ),
    f"{_S}/PerCapitaRow/properties/population/description": Counter({"None": 1}),
    f"{_S}/PerCapitaRow/properties/population_series/description": Counter(
        {"None": 1}
    ),
    f"{_S}/ElectionStateRow/properties/persons_per_electoral_vote/description": (
        Counter({"None": 2})
    ),
    f"{_S}/ElectionStateRow/properties/population/description": Counter({"None": 1}),
    f"{_S}/ElectionStateRow/properties/population_series/description": Counter(
        {"None": 1}
    ),
    # #696: lists, coverage and response envelopes.
    f"{_S}/SnapshotMetaResponse/properties/row_count/description": Counter(
        {"ec_pv": 1}
    ),
    f"{_S}/YearListItem/properties/has_popular_vote/description": Counter({"PV": 1}),
    # #697: the Provenance model.
    f"{_S}/Provenance/description": Counter(
        {"D030": 1, "D048": 1, "D069": 1, "#139": 1, "#245": 1, "E8-S1": 1}
    ),
    f"{_S}/Provenance/properties/ec_license_url/description": Counter({"EC": 1}),
    f"{_S}/Provenance/properties/ec_source_name/description": Counter({"EC": 1}),
    # #698: endpoint docstrings.
    f"{_P}/~1v1~1candidates~1{{slug}}/get/description": Counter(
        {"D006": 1, "EC": 1, "PV": 1, "candidate_id": 1}
    ),
    f"{_P}/~1v1~1elections~1{{year}}/get/description": Counter({"#139": 1}),
    f"{_P}/~1v1~1elections~1{{year}}~1per-capita/get/description": Counter(
        {"#245": 1}
    ),
    f"{_P}/~1v1~1elections~1{{year}}~1summary/get/description": Counter(
        {"#102": 1, "EC": 1, "PV": 1, "national_rollup": 1, "hybrid_summary": 1}
    ),
    f"{_P}/~1v1~1states~1{{usps}}/get/description": Counter({"EC": 1, "PV": 1}),
    f"{_P}/~1v1~1states~1{{usps}}~1per-capita/get/description": Counter(
        {"#245": 1}
    ),
    # #699: tags.
    "/tags/States/description": Counter({"EC": 1, "PV": 1}),
}


# --- the two schemas --------------------------------------------------------


def _fallback_schema(tmp_path: Path) -> dict[str, Any]:
    """The schema built before startup (no lifespan), with the static description."""
    out = str(tmp_path / "snapshot.sqlite")
    build_snapshot(
        synthetic_ec_pv_frame(),
        out,
        pv_status_df=synthetic_pv_status_frame(),
        per_capita_df=synthetic_per_capita_frame(),
        party_keys_df=synthetic_party_keys_frame(),
        build_timestamp=SNAPSHOT_TS,
    )
    settings = ApiSettings(snapshot_path=out, cors_origins=["http://localhost:5173"])
    return create_app(settings).openapi()


@pytest.fixture(params=["served", "fallback"])
def published_schema(
    request: pytest.FixtureRequest, client: TestClient, tmp_path: Path
) -> Iterator[dict[str, Any]]:
    if request.param == "served":
        yield client.get("/openapi.json").json()
    else:
        yield _fallback_schema(tmp_path)


# --- the guard --------------------------------------------------------------


def test_no_banned_form_beyond_the_allow_list(
    published_schema: dict[str, Any],
) -> None:
    extra = {}
    for location, hits in scan(published_schema).items():
        beyond = hits - ALLOW_LIST.get(location, Counter())
        if beyond:
            extra[location] = dict(beyond)
    assert not extra, (
        "Published text names a form the API Wording rules ban (docs/glossary.md); "
        "move maintainer notes to a # comment (D132) or reword on a ba spec: "
        f"{extra}"
    )


def test_every_tolerated_match_still_occurs(
    published_schema: dict[str, Any],
) -> None:
    """The allow-list only shrinks: a rewritten symbol's entry must be deleted."""
    found = scan(published_schema)
    stale = {}
    for location, tolerated in ALLOW_LIST.items():
        missing = tolerated - found.get(location, Counter())
        if missing:
            stale[location] = dict(missing)
    assert not stale, f"Allow-list entries no longer match; delete them: {stale}"


def test_no_public_name_is_a_banned_internal_name(
    published_schema: dict[str, Any],
) -> None:
    """The exemption cannot swallow what the guard bans.

    Response schemas are generated in serialization mode, so property keys are the
    public field names. Were they generated in validation mode, they would be the
    `validation_alias` snapshot columns (`president_electoral_votes`, ...), and the
    exemption would quietly let those through.
    """
    public = public_names(published_schema)
    clashes = sorted(n for n in public if any(i in n for i in INTERNAL_NAMES))
    assert not clashes, clashes


def test_the_reference_model_carries_no_maintainer_note(client: TestClient) -> None:
    """``ElectionResponse`` applies D132: its notes moved to a comment."""
    schema = client.get("/openapi.json").json()
    description = schema["components"]["schemas"]["ElectionResponse"]["description"]
    assert not banned_matches(description, public_names(schema))
    assert "sibling key" not in description
    assert "``election`` is nullable" in description


# --- the guard can fail -----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("See #379.", "#379"),
        ("Per D046.", "D046"),
        ("Shipped in E8-S8.", "E8-S8"),
        ("The shape (AC point 2).", "AC point 2"),
        ("The EC winner.", "EC"),
        ("A PV figure.", "PV"),
        ("Several PVs.", "PVs"),
        ("One EV.", "EV"),
        ("Thirty EVs.", "EVs"),
        ("None where absent.", "None"),
        ("Read from dwh.votes.", "dwh.votes"),
        ("The ec_pv table.", "ec_pv"),
        ("From national_rollup.", "national_rollup"),
        ("From hybrid_summary.", "hybrid_summary"),
        ("The per_capita table.", "per_capita"),
        ("Was president_electoral_votes.", "president_electoral_votes"),
        ("Was candidate_votes.", "candidate_votes"),
        ("Was total_electoral_votes.", "total_electoral_votes"),
        ("Not candidate_id.", "candidate_id"),
        ("From pv_preferred.", "pv_preferred"),
        ("The ec_share_full share.", "ec_share_full"),
    ],
)
def test_each_banned_form_is_found(text: str, expected: str) -> None:
    assert banned_matches(text, frozenset({"pv_status"}))[expected] == 1


@pytest.mark.parametrize(
    "text",
    [
        "See pv_status for why.",  # a public field name
        "The value is JSON null.",
        "None of the states held a popular vote.",
        "A PVC pipe; an ECG; DEVS.",
        "Served at /v1/elections/{year}/per-capita.",
        "Electoral College and popular vote, spelled out.",
    ],
)
def test_allowed_prose_is_not_flagged(text: str) -> None:
    assert not banned_matches(text, frozenset({"pv_status"}))


def test_the_walk_reaches_every_place_text_can_sit() -> None:
    """A token planted in each location kind is reported there, and only there.

    The pattern tests above exercise the regexes; this exercises the walk, so a walker
    that skipped parameters, responses or nested schemas fails here.
    """
    t = "See #1."
    schema: dict[str, Any] = {
        "info": {"title": t, "summary": t, "description": t},
        "tags": [{"name": "Things", "description": t}],
        "paths": {
            "/v1/things": {
                "get": {
                    "summary": t,
                    "description": t,
                    "parameters": [{"name": "year", "in": "query", "description": t}],
                    "responses": {"200": {"description": t}},
                }
            }
        },
        "components": {
            "schemas": {
                "Thing": {
                    "description": t,
                    "properties": {
                        # A field named like a prose key is a schema, not prose.
                        "summary": {"description": t, "type": "string"},
                        "nested": {"anyOf": [{"$ref": "#/x"}, {"type": "null"}]},
                        "maybe": {
                            "anyOf": [{"$ref": "#/x"}, {"type": "null"}],
                            "description": t,
                        },
                        "items_of": {
                            "type": "array",
                            "items": {"type": "object", "description": t},
                        },
                    },
                    "examples": [{"summary": t, "description": t}],
                    "$defs": {"Inner": {"description": t}},
                }
            }
        },
    }
    thing = "/components/schemas/Thing"
    assert set(scan(schema)) == {
        "/info/title",
        "/info/summary",
        "/info/description",
        "/tags/Things/description",
        "/paths/~1v1~1things/get/summary",
        "/paths/~1v1~1things/get/description",
        "/paths/~1v1~1things/get/parameters/year/description",
        "/paths/~1v1~1things/get/responses/200/description",
        f"{thing}/description",
        f"{thing}/properties/summary/description",
        f"{thing}/properties/maybe/description",
        f"{thing}/properties/items_of/items/description",
        f"{thing}/$defs/Inner/description",
    }
