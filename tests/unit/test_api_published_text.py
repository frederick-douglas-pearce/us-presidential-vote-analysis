"""The API's published text carries no maintainer notes (#692, D132).

Everything a docstring, ``summary=`` or ``description=`` puts into ``/openapi.json`` is
read by API users on ``/docs`` and ``/redoc``, so it follows ``docs/glossary.md``'s
Wording rules for the API. This guard fails on the forms those rules ban that a pattern
can find: project tracking references (issue numbers, decision ids, story ids and "AC
point N"), the abbreviations "EC", "PV" and "EV" in prose, Python's ``None``,
maintainer-note markup (reStructuredText double backticks and Sphinx roles), words the
rules replace ("counted once", "durable", "roll-up", "rolled-up", "fact rows", "in
force", "footprint"; and, outside a public name, "snapshot...", "persons", "rollup" and
"apportion..."), and internal names by three rules:

- a name containing an entry of ``INTERNAL_NAMES``, a hand-written list of names matched
  by containment;
- a non-public name segment beginning ``ec_`` or ``pv_``;
- a non-public name segment containing a column that a ``usvote.api`` model renames
  through ``validation_alias`` (``RENAMED_COLUMNS``, derived from the models), so a
  plural or suffixed form of one is caught too.

A public name (a field or parameter name, or a served value, read from the schema) is
never banned: a public whole name is exempt first, the last two rules exempt public
segments, and ``test_no_public_name_is_a_banned_internal_name`` keeps every public name
clear of the first rule. Names outside these three rules are not checked.

The guard has no exceptions. The allow-list that tolerated text not yet rewritten while
#379's parts landed was deleted with the last of them (#699, D135). Inside response
examples, only an error ``message`` and the ``redistributable_note`` are prose and are
scanned; every other example value is data.

Where a maintainer note goes instead (D132): a model's in a ``#`` comment above its
class, an endpoint's in ``#`` comments at the top of its function body (a note about the
route's declaration, such as its order, stays above the decorator), and a field's or
query parameter's in a ``#`` comment on the line above it. The schema scan enforces the
notes' **absence** from published text; where they went instead is enforced by review,
except for FastAPI's ``\\f`` cut, which D132(c) rejects and a source scan here forbids.
"""

from __future__ import annotations

import ast
import copy
import importlib
import inspect
import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import AliasChoices, BaseModel, Field

import usvote.api
from usvote.api import create_app, models, provenance
from usvote.api.config import ApiSettings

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
    # Python's None; the JSON value is null. An English "None of ..." is not it, nor is
    # the HTTP header name `If-None-Match`; "non-None" and "None-valued" are.
    r"\bNone\b(?! of)(?!(?<=\bIf-None)-Match)",
    # Maintainer-note markup: reStructuredText double backticks and any Sphinx role
    # (`:class:`, `:func:`, `:meth:`, ...). Published text is Markdown.
    r"``",
    r":[a-z]+:`",
)

# Words the Wording rules replace that may also be part of a public name
# (`snapshot_version`, `persons_per_electoral_vote`), so they are matched against the
# non-public name segments `banned_matches` already reads, one `_`-separated word part at
# a time and ignoring case: "Snapshot" in prose is caught, `snapshot_version` is not, and
# no public name is written into a pattern. A non-public name such as `snapshot_path` is
# caught too. "snapshot" is a prefix, so "Snapshotted" and a name written in prose that
# starts with it (`SnapshotMetaResponse`) are caught; a name with it mid-word is not.
PROSE_WORDS: tuple[str, ...] = (
    r"snapshot\w*",
    r"persons",
    r"rollups?",
    r"apportion\w*",
)

# Phrases the Wording rules replace, matched in the raw text ignoring case. A phrase
# cannot go through the name path above (a token stops at a space or a hyphen), so
# nothing that could be part of a public name or a URL belongs here.
PHRASES: tuple[str, ...] = (
    r"\bcounted once\b",
    r"\bdurable\b",
    r"\brol(?:l|led)-ups?\b",
    r"\bfact rows?\b",
    r"\bin force\b",
    r"\bfootprints?\b",
)

# Internal names, matched by containment within an identifier token: `president_` is a
# prefix and `_` is a word character, so a word-bounded pattern would miss
# `president_electoral_votes`, and `per_capita` would miss `election_per_capita`. Some
# entries are also in RENAMED_COLUMNS (below), on purpose: this list is a check that does
# not depend on the derivation.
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
# The rule says `ec_` and `pv_` appear only inside field names: any other such name is
# an internal one the list above does not spell out (`pv_preferred`, `ec_share_full`).
# Checked per dot-separated segment, so `pv_preferred.share` is caught too.
_EC_PV_SEGMENT = re.compile(r"(?:ec|pv)_\w+")


def api_source_files() -> list[Path]:
    return sorted(Path(usvote.api.__file__).parent.glob("*.py"))


def api_modules() -> list[ModuleType]:
    """Every top-level module of ``usvote.api``, imported.

    Importing runs each module's top-level code; none has side effects outside the
    process (``__main__`` guards its entry point). A subpackage is not walked.
    """
    return [
        importlib.import_module(
            "usvote.api" if path.stem == "__init__" else f"usvote.api.{path.stem}"
        )
        for path in api_source_files()
    ]


def renamed_columns(modules: Iterable[ModuleType]) -> frozenset[str]:
    """Every snapshot column a model in ``modules`` renames through ``validation_alias``.

    It reads the ``model_fields`` of each ``BaseModel`` subclass bound at the top level
    of a given module and defined there, so a re-export is read once, where it is
    defined. It raises on a ``validation_alias`` that is not a string (``AliasChoices``,
    ``AliasPath``), which it cannot read as one column, and on any
    ``serialization_alias`` (which ``alias=`` and a callable ``alias_generator`` also
    set), which would make a response property key something other than the field
    name. It does not read ``computed_field`` aliases, nested or dynamically created
    models, pydantic dataclasses or ``TypedDict``s, or ``Query``/``Path`` aliases; none
    of these renames a column today.
    """
    names: set[str] = set()
    for module in modules:
        for obj in vars(module).values():
            if not (
                isinstance(obj, type)
                and issubclass(obj, BaseModel)
                and obj.__module__ == module.__name__
            ):
                continue
            for field_name, info in obj.model_fields.items():
                where = f"{obj.__module__}.{obj.__qualname__}.{field_name}"
                if info.serialization_alias is not None:
                    raise TypeError(f"{where}: serialization_alias is not supported")
                alias = info.validation_alias
                if alias is None:
                    continue
                if not isinstance(alias, str):
                    raise TypeError(f"{where}: validation_alias {alias!r} is not a str")
                names.add(alias)
    return frozenset(names)


RENAMED_COLUMNS: frozenset[str] = renamed_columns(api_modules())

_PROSE_KEYS = frozenset({"description", "summary"})
_SKIPPED_KEYS = frozenset({"example", "examples"})
# Inside an example, only these keys hold prose an API user reads (D134): an error
# body's `message` and the provenance block's `redistributable_note`. Every other example
# value is data, which the Wording rules leave alone.
_EXAMPLE_PROSE_KEYS = frozenset({"message", "redistributable_note"})


def _escape(key: str) -> str:
    return key.replace("~", "~0").replace("/", "~1")


def prose_locations(schema: dict[str, Any]) -> dict[str, str]:
    """Every prose string in an OpenAPI schema, keyed by its location.

    A location is a JSON pointer, except that a tag is keyed by its name and a parameter
    by its name (``.../parameters/<name>/description``), so an entry does not move when
    a tag or parameter is added before it. Every ``str`` under ``description`` or
    ``summary`` at any depth is prose, plus ``info.title``, ``info.contact.name`` and
    ``info.license.name`` (the live schema rewrites the license from the data's
    provenance); the keys of a ``properties`` map are field names, never prose keys
    (``ElectionResponse`` has a field named ``summary``). Inside an example subtree only
    the ``_EXAMPLE_PROSE_KEYS`` strings are prose, at any depth; everything else there
    is a data value and is skipped, as are generated ``title``s.
    """
    found: dict[str, str] = {}
    info = schema.get("info", {})
    for pointer, value in (
        ("/info/title", info.get("title")),
        ("/info/contact/name", info.get("contact", {}).get("name")),
        ("/info/license/name", info.get("license", {}).get("name")),
    ):
        if isinstance(value, str):
            found[pointer] = value

    def walk(node: Any, pointer: str, in_properties: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in _SKIPPED_KEYS and not in_properties:
                    walk_example(value, f"{pointer}/{_escape(key)}")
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

    def walk_example(node: Any, pointer: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{pointer}/{_escape(key)}"
                if key in _EXAMPLE_PROSE_KEYS and isinstance(value, str):
                    found[here] = value
                else:
                    walk_example(value, here)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk_example(item, f"{pointer}/{i}")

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
    for phrase in PHRASES:
        hits.update(m.lower() for m in re.findall(phrase, text, flags=re.IGNORECASE))
    for raw in _TOKEN.findall(text):
        token = raw.strip(".")
        if token in public:
            continue
        segments = [s for s in token.split(".") if s not in public]
        parts = [part.lower() for s in segments for part in s.split("_")]
        if (
            any(name in token for name in INTERNAL_NAMES)
            or any(_EC_PV_SEGMENT.fullmatch(segment) for segment in segments)
            or any(name in s for s in segments for name in RENAMED_COLUMNS)
            or any(re.fullmatch(word, part) for word in PROSE_WORDS for part in parts)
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


# --- the two schemas --------------------------------------------------------


# Both schemas are scanned: the one served after startup, and the static fallback built
# before it, whose description is rendered separately.
SCHEMA_KINDS = ("served", "fallback")


@pytest.fixture
def served_schema(client: TestClient) -> dict[str, Any]:
    schema: dict[str, Any] = client.get("/openapi.json").json()
    return schema


@pytest.fixture
def fallback_schema(settings: ApiSettings) -> dict[str, Any]:
    app = create_app(settings)  # no lifespan, so no repository is opened
    schema = app.openapi()
    assert getattr(app.state, "repository", None) is None
    return schema


@pytest.fixture(params=SCHEMA_KINDS)
def published_schema(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    """The served ``/openapi.json``, and the static fallback built before startup."""
    yield request.getfixturevalue(f"{request.param}_schema")


def test_both_schemas_are_scanned(request: pytest.FixtureRequest) -> None:
    """Pins the kinds, and that the guard really runs once per kind.

    Read from the collected items, so a fixture whose params drifted from
    ``SCHEMA_KINDS`` fails here instead of silently dropping the fallback scan.
    It skips only when the run was narrowed (``-k`` or a node id), which can
    legitimately leave the guard uncollected; in any other run, finding no guard
    item fails, so a stale name here cannot turn this check into a skip.
    """
    assert SCHEMA_KINDS == ("served", "fallback")
    kinds = {
        item.callspec.params["published_schema"]
        for item in request.session.items
        if isinstance(item, pytest.Function)
        and item.originalname == test_no_banned_form_is_published.__name__
    }
    if not kinds:
        narrowed = bool(request.config.option.keyword) or any(
            "::" in arg for arg in request.config.args
        )
        if narrowed:
            pytest.skip("the guard test was not collected in this narrowed run")
        pytest.fail("the guard test was not collected, though the run was not narrowed")
    assert kinds == set(SCHEMA_KINDS), kinds


def test_the_fallback_is_a_different_schema(
    served_schema: dict[str, Any], fallback_schema: dict[str, Any]
) -> None:
    """The ``fallback`` param scans the static description, not the served one again."""
    assert served_schema["info"]["description"] != fallback_schema["info"]["description"]


def test_each_param_is_the_schema_it_names(
    published_schema: dict[str, Any], request: pytest.FixtureRequest
) -> None:
    kind = request.node.callspec.params["published_schema"]
    assert published_schema is request.getfixturevalue(f"{kind}_schema")


# --- the guard --------------------------------------------------------------


def check_no_banned_form(found: dict[str, Counter[str]]) -> None:
    """Fail on any banned match anywhere: the guard has no exceptions."""
    assert not found, (
        "Published text names a form the API Wording rules ban (docs/glossary.md); "
        "move maintainer notes to a # comment (D132) or reword on a ba spec: "
        f"{ {location: dict(hits) for location, hits in found.items()} }"
    )


def test_no_banned_form_is_published(published_schema: dict[str, Any]) -> None:
    check_no_banned_form(scan(published_schema))


def test_a_banned_form_fails() -> None:
    check_no_banned_form({})
    with pytest.raises(AssertionError, match="Wording rules ban"):
        check_no_banned_form({"/a": Counter({"EC": 1})})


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


# --- the renamed columns ----------------------------------------------------


def test_the_derived_set_is_not_empty() -> None:
    """An empty derivation would ban nothing and pass every scan."""
    assert RENAMED_COLUMNS
    assert "state_total_votes" in RENAMED_COLUMNS


def test_the_derived_set_matches_the_models() -> None:
    """A hand-written oracle: a new rename in the models fails here until it is added."""
    expected = {
        "candidate_votes",
        "count_status",
        "count_status_reason",
        "ec_denominator",
        "national_counted_electoral_votes",
        "president_electoral_rank",
        "president_electoral_votes",
        "president_electoral_votes_counted",
        "state_total_votes",
        "total_electoral_votes",
    }
    assert expected == RENAMED_COLUMNS


def test_the_alias_walk_reads_the_api_modules() -> None:
    """The walk imports every top-level API module."""
    expected = {
        "usvote.api" if path.stem == "__init__" else f"usvote.api.{path.stem}"
        for path in api_source_files()
    }
    assert {m.__name__ for m in api_modules()} == expected
    assert "usvote.api.models" in expected


def test_the_derived_set_comes_from_every_api_module() -> None:
    """``RENAMED_COLUMNS`` is built from the walk over every API module. Every rename
    is in ``models`` today, so a build from ``models`` alone yields the same set and
    only the source line tells the two apart."""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    values = [
        node.value
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "RENAMED_COLUMNS"
    ]
    assert len(values) == 1
    call = values[0]
    assert isinstance(call, ast.Call) and ast.unparse(call.func) == "renamed_columns"
    assert [ast.unparse(arg) for arg in call.args] == ["api_modules()"]


def test_the_walk_unions_modules_and_reads_a_model_where_it_is_defined() -> None:
    """Each module's renames are collected, and a re-exported model is read only in
    the module that defines it."""

    class First(BaseModel):
        x: int = Field(validation_alias="first_col")

    class Second(BaseModel):
        y: int = Field(validation_alias="second_col")

    first, second = _fake_module(First), _fake_module(Second, "fake_second")
    reexport = ModuleType("fake_reexport")
    reexport.First = First  # type: ignore[attr-defined]
    assert renamed_columns([first, second]) == {"first_col", "second_col"}
    assert renamed_columns([reexport]) == frozenset()
    assert renamed_columns([reexport, second]) == {"second_col"}


def test_no_derived_name_is_public(published_schema: dict[str, Any]) -> None:
    """The exemption cannot swallow a renamed column."""
    clashes = sorted(RENAMED_COLUMNS & public_names(published_schema))
    assert not clashes, (
        f"{clashes} are public names: a response schema was generated in validation "
        "mode, or a field, parameter or served value is named like a field's "
        "validation_alias"
    )


def test_a_planted_renamed_column_is_caught_in_the_real_schema(
    published_schema: dict[str, Any],
) -> None:
    """End to end: the scan of each real schema uses ``RENAMED_COLUMNS``."""
    location = "/components/schemas/ElectionResponse/description"
    assert "state_total_votes" not in scan(published_schema).get(location, Counter())
    planted = copy.deepcopy(published_schema)
    planted["components"]["schemas"]["ElectionResponse"]["description"] += (
        " Was state_total_votes."
    )
    assert scan(planted)[location]["state_total_votes"] == 1


def _fake_module(model: type[BaseModel], name: str = "fake_api_models") -> ModuleType:
    module = ModuleType(name)
    model.__module__ = module.__name__
    module.Model = model  # type: ignore[attr-defined]
    return module


def test_a_non_string_alias_fails_loud() -> None:
    class Model(BaseModel):
        x: int = Field(validation_alias=AliasChoices("a", "b"))

    with pytest.raises(TypeError, match="is not a str"):
        renamed_columns([_fake_module(Model)])


def test_a_serialization_alias_fails_loud() -> None:
    class Model(BaseModel):
        x: int = Field(validation_alias="a", serialization_alias="y")

    with pytest.raises(TypeError, match="serialization_alias"):
        renamed_columns([_fake_module(Model)])


def _dict_valued_examples(node: Any, pointer: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{pointer}/{_escape(key)}"
            if key == "examples" and isinstance(value, dict):
                found.append(here)
            found.extend(_dict_valued_examples(value, here))
    elif isinstance(node, list):
        for i, item in enumerate(node):
            found.extend(_dict_valued_examples(item, f"{pointer}/{i}"))
    return found


def test_the_schema_has_no_example_object_map(published_schema: dict[str, Any]) -> None:
    """A floor for the walk's one known limit (D134).

    The walk reads an ``examples`` subtree as data apart from ``message`` and
    ``redistributable_note``. That is right for the JSON Schema ``examples`` arrays the
    models emit, but an OpenAPI Example Object map (``openapi_examples=`` on a parameter,
    or ``examples`` under a response's media type) carries a ``summary`` and a
    ``description`` that ``/docs`` shows as prose, which the walk would skip. None exists
    today; the first one fails here, and the walk must learn to read it.
    """
    assert _dict_valued_examples(published_schema) == []


def test_the_example_object_floor_finds_one() -> None:
    schema = {
        "paths": {
            "/v1/x": {
                "get": {
                    "parameters": [
                        {"name": "year", "examples": {"a": {"summary": "s", "value": 1}}}
                    ]
                }
            }
        },
        "components": {"schemas": {"Thing": {"examples": [{"summary": "data"}]}}},
    }
    assert _dict_valued_examples(schema) == [
        "/paths/~1v1~1x/get/parameters/0/examples"
    ]


# --- the error messages the API serves ----------------------------------------------
#
# The schema scan sees the example error message, not the messages the routes build when
# a request runs, so these call the real routes and pin each served message to the
# owner-approved wording (ba spec keys 27-30), written out by hand as the oracle, and run
# the scanner over it. The synthetic snapshot covers 1860-2020, with popular-vote figures
# for 2016-2020 (tests/unit/conftest.py).
_YEAR_1800 = (
    "No election for year 1800 in this dataset, which covers the elections of "
    "1860–2020, with popular-vote figures for 2016–2020. `/v1/elections` lists every "
    "election year served."
)
_STATE_ZZ = (
    "No state with the code 'ZZ' in this dataset. Use a two-letter USPS code, such as "
    "'GA'; letter case does not matter."
)
_CANDIDATE = (
    "No candidate with `candidate_slug` 'no-such-candidate' in this dataset. "
    "`/v1/candidates` lists every `candidate_slug` served."
)
_FORBIDDEN = (
    "This address does not accept `/v1` requests directly. Send them to the public API "
    "at https://api.us-presidential-election-center.org."
)


@pytest.mark.parametrize(
    ("path", "code", "message"),
    [
        ("/v1/elections/1800", "year_not_found", _YEAR_1800),
        ("/v1/elections/1800/summary", "year_not_found", _YEAR_1800),
        ("/v1/elections/1800/per-capita", "year_not_found", _YEAR_1800),
        ("/v1/states/zz", "state_not_found", _STATE_ZZ),
        ("/v1/states/zz/per-capita", "state_not_found", _STATE_ZZ),
        ("/v1/candidates/No-Such-Candidate", "candidate_not_found", _CANDIDATE),
    ],
)
def test_each_served_404_message_is_the_approved_wording(
    client: TestClient,
    served_schema: dict[str, Any],
    path: str,
    code: str,
    message: str,
) -> None:
    resp = client.get(path)
    assert resp.status_code == 404
    error = resp.json()["error"]
    assert error["code"] == code
    assert error["message"] == message
    assert not banned_matches(error["message"], public_names(served_schema))


def test_the_served_403_message_is_the_approved_wording(
    settings: ApiSettings, served_schema: dict[str, Any]
) -> None:
    enforced = ApiSettings(snapshot_path=settings.snapshot_path, origin_secret="s3cret")
    with TestClient(create_app(enforced)) as c:
        resp = c.get("/v1/meta")
    assert resp.status_code == 403
    message = resp.json()["error"]["message"]
    assert message == _FORBIDDEN
    assert not banned_matches(message, public_names(served_schema))


def test_the_error_example_is_the_served_year_message() -> None:
    """The /docs example is built by the function the year 404 calls, so they agree."""
    assert models._ERROR_EXAMPLE["error"]["message"] == (
        "No election for year 1800 in this dataset, which covers the elections of "
        "1824–2024, with popular-vote figures for 1976–2024. `/v1/elections` lists "
        "every election year served."
    )


def test_the_scan_reads_the_real_schema(published_schema: dict[str, Any]) -> None:
    """A floor: the walk finds the real schema's prose, so a clean scan is not an empty
    one."""
    found = prose_locations(published_schema)
    assert "/components/schemas/ElectionResponse/description" in found
    assert any("/parameters/" in location for location in found)
    assert any(location.startswith("/tags/") for location in found)
    # Example prose (D134): the 404 example's message and a provenance note.
    assert "/components/schemas/ErrorBody/examples/0/error/message" in found
    assert any(location.endswith("/redistributable_note") for location in found)


_HTTP_METHODS = frozenset(
    {"get", "put", "post", "delete", "patch", "head", "options", "trace"}
)


def described_locations(schema: dict[str, Any]) -> set[str]:
    """Where the schema itself carries prose, read without the walk under test.

    The info title, summary, description, contact name and license name; every tag
    with a description; every operation's summary and description, each parameter's
    description and each response's description; and every component schema's and
    top-level property's description, as ``prose_locations`` keys them. Nested and
    ``items`` property descriptions and the prose inside examples are not derived here:
    ``test_the_walk_reaches_every_location_kind_it_recognizes`` and
    ``test_the_scan_reads_the_real_schema`` cover them.
    """
    info = schema.get("info", {})
    expected = {
        pointer
        for pointer, present in (
            ("/info/title", info.get("title")),
            ("/info/summary", info.get("summary")),
            ("/info/description", info.get("description")),
            ("/info/contact/name", info.get("contact", {}).get("name")),
            ("/info/license/name", info.get("license", {}).get("name")),
        )
        if present
    }
    for tag in schema.get("tags", []):
        if tag.get("description"):
            expected.add(f"/tags/{_escape(tag['name'])}/description")
    for path, item in schema.get("paths", {}).items():
        for method, operation in item.items():
            if method not in _HTTP_METHODS or not isinstance(operation, dict):
                continue
            base = f"/paths/{_escape(path)}/{method}"
            for key in ("summary", "description"):
                if operation.get(key):
                    expected.add(f"{base}/{key}")
            for parameter in operation.get("parameters", []):
                if parameter.get("description"):
                    name = _escape(parameter["name"])
                    expected.add(f"{base}/parameters/{name}/description")
            for status, response in operation.get("responses", {}).items():
                if isinstance(response, dict) and response.get("description"):
                    expected.add(f"{base}/responses/{_escape(status)}/description")
    for name, component in schema.get("components", {}).get("schemas", {}).items():
        base = f"/components/schemas/{_escape(name)}"
        if component.get("description"):
            expected.add(f"{base}/description")
        for field, spec in component.get("properties", {}).items():
            if isinstance(spec, dict) and spec.get("description"):
                expected.add(f"{base}/properties/{_escape(field)}/description")
    return expected


def test_every_described_location_is_scanned(published_schema: dict[str, Any]) -> None:
    """A per-kind floor derived from the schema: every described info field, tag,
    operation, parameter, response, component schema and top-level property is
    reported by the walk, so a rewritten model cannot drop out of the scan unseen."""
    expected = described_locations(published_schema)
    assert len(expected) > 100
    assert "/info/summary" in expected
    assert any("/parameters/" in location for location in expected)
    assert any("/responses/" in location for location in expected)
    missing = expected - set(prose_locations(published_schema))
    assert not missing, missing


def test_the_floor_reads_the_schema_it_is_given() -> None:
    schema: dict[str, Any] = {
        "info": {"title": "t", "summary": "s", "description": "d"},
        "tags": [{"name": "Things/a", "description": "d"}, {"name": "Bare"}],
        "paths": {
            "/v1/x": {
                "summary": "a path-level summary is not an operation",
                "parameters": [{"name": "p", "in": "query", "description": "d"}],
                "get": {
                    "summary": "s",
                    "parameters": [{"name": "year", "in": "query", "description": "d"}],
                    "responses": {"200": {"description": "d"}},
                },
            }
        },
        "components": {
            "schemas": {"Thing": {"description": "d", "properties": {"a": {}}}}
        },
    }
    assert described_locations(schema) == {
        "/info/title",
        "/info/summary",
        "/info/description",
        "/tags/Things~1a/description",
        "/paths/~1v1~1x/get/summary",
        "/paths/~1v1~1x/get/parameters/year/description",
        "/paths/~1v1~1x/get/responses/200/description",
        "/components/schemas/Thing/description",
    }


REPO_ROOT = Path(__file__).resolve().parents[2]
_GITHUB_LINK = re.compile(r"https?://github\.com/[^\s<>\"'`)\]\\]+")


def repository_link_problems(schema: dict[str, Any], root: Path) -> list[str]:
    """Every GitHub link in ``schema`` that is not this repository or a path in ``root``.

    The whole schema is read (``json.dumps``), not only its prose, so the contact URL
    is checked too. A link must be the repository itself, a file under ``blob/main/`` or
    a folder under ``tree/main/``, and the path must exist in ``root``, the checkout
    under test (CI tests the PR head, which becomes ``main`` on merge); any other
    repository, branch or ref is a problem. A ``#fragment`` is dropped first: anchors
    are not checked.
    """
    problems = []
    for link in _GITHUB_LINK.findall(json.dumps(schema)):
        url = link.split("#", 1)[0].rstrip(".,;:")
        if url == provenance.REPO_URL:
            continue
        for kind, exists in (("blob", Path.is_file), ("tree", Path.is_dir)):
            prefix = f"{provenance.REPO_URL}/{kind}/main/"
            if url.startswith(prefix):
                if not exists(root / url.removeprefix(prefix)):
                    problems.append(f"{link}: no such path in the repository")
                break
        else:
            problems.append(f"{link}: not this repository's main branch")
    return problems


def test_every_repository_link_names_a_real_path(
    published_schema: dict[str, Any],
) -> None:
    # The contact URL is the repository itself and is skipped, so require a file link:
    # without one the check below would pass having checked nothing.
    assert f"{provenance.REPO_URL}/blob/main/" in json.dumps(published_schema)
    assert repository_link_problems(published_schema, REPO_ROOT) == []


def test_a_broken_repository_link_is_found() -> None:
    repo = provenance.REPO_URL
    schema = {
        "info": {
            "contact": {"url": repo},
            "description": (
                f"<{repo}/blob/main/docs/glossary.md#wording>, "
                f"<{repo}/tree/main/docs>, "
                f"<{repo}/blob/main/docs/no-such-file.md>, "
                f"<{repo}/blob/dev/docs/glossary.md>, "
                "<https://github.com/someone/else/blob/main/README.md>."
            ),
        }
    }
    problems = repository_link_problems(schema, REPO_ROOT)
    assert len(problems) == 3, problems
    assert "no-such-file.md: no such path" in problems[0]
    assert "blob/dev" in problems[1]
    assert "someone/else" in problems[2]


def test_the_reference_model_carries_no_maintainer_note(client: TestClient) -> None:
    """``ElectionResponse`` applies D132: its notes moved to the comment above it."""
    schema = client.get("/openapi.json").json()
    description = schema["components"]["schemas"]["ElectionResponse"]["description"]
    assert not banned_matches(description, public_names(schema))
    assert "sibling key" not in description
    assert "is nullable so" not in description
    assert (
        "`election` is null when this data version has no three-method comparison"
        in description
    )
    doc = models.ElectionResponse.__doc__ or ""
    assert "sibling key" not in doc and "\f" not in doc
    comments = inspect.getcomments(models.ElectionResponse) or ""
    assert "sibling key" in comments
    assert "is nullable so a snapshot missing" in comments


def form_feeds(source: str) -> list[int]:
    """Line numbers of string constants in ``source`` that contain a form feed."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "\f" in node.value
    ]


def test_the_source_scan_reads_the_api_modules() -> None:
    names = {path.name for path in api_source_files()}
    assert {"app.py", "models.py", "routes.py"} <= names, names


def test_no_api_string_uses_the_form_feed_cut() -> None:
    """D132(c): FastAPI's ``\\f`` cut would hide a note from the schema scan."""
    offenders = [
        f"{path.name}:{line}"
        for path in api_source_files()
        for line in form_feeds(path.read_text(encoding="utf-8"))
    ]
    assert not offenders, offenders


def test_the_form_feed_scan_finds_one() -> None:
    source = 'def f() -> None:\n    """For API users.\f Maintainer note."""\n'
    assert form_feeds(source) == [2]
    assert form_feeds('X = "no cut here"\n') == []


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
        ("Compare pv_preferred.share.", "pv_preferred.share"),
        ("The national_ec_pv view.", "national_ec_pv"),
        ("The pv_status_raw column.", "pv_status_raw"),
        ("The ec_share_full share.", "ec_share_full"),
        ("Was count_status.", "count_status"),
        ("Was count_status_reason.", "count_status_reason"),
        ("Was state_total_votes.", "state_total_votes"),
        ("Was national_counted_electoral_votes.", "national_counted_electoral_votes"),
        ("Several count_statuses.", "count_statuses"),
        ("The state_total_votes_sum.", "state_total_votes_sum"),
        ("See pv_status.count_status.", "pv_status.count_status"),
        ("The ``meta block.", "``"),
        ("See :class:`Meta`.", ":class:`"),
        ("See :meth:`open`.", ":meth:`"),
        ("Each state counted once.", "counted once"),
        ("A durable link.", "durable"),
        ("The national roll-up.", "roll-up"),
        ("National Roll-ups.", "roll-ups"),
        ("Its fact rows.", "fact rows"),
        ("The census in force.", "in force"),
        ("The state's footprint.", "footprint"),
        ("The snapshot version.", "snapshot"),
        ("Snapshot provenance.", "Snapshot"),
        ("Persons per electoral vote.", "Persons"),
        ("The national rollup.", "rollup"),
        ("The state's apportionment.", "apportionment"),
        ("Set snapshot_path.", "snapshot_path"),
        ("Two snapshots.", "snapshots"),
        ("Snapshotted data.", "Snapshotted"),
        ("See `SnapshotMetaResponse`.", "SnapshotMetaResponse"),
        ("Both rollups.", "rollups"),
        ("The rolled-up totals.", "rolled-up"),
        ("Their footprints.", "footprints"),
        ("The seats apportioned.", "apportioned"),
        ("Returns a non-None value.", "None"),
        ("A None-valued field.", "None"),
        ("An If-None header.", "None"),
        ("An X-None-Match header.", "None"),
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
        # Public names containing a word banned in prose.
        "The data version, `snapshot_version`.",
        "Under `meta.provenance.snapshot_version`.",
        "The `persons_per_electoral_vote` ratio.",
        "The census of `governing_census_year`.",
        "At <https://github.com/o/r/blob/main/docs/governing-census.md>.",
        "Code in `backticks`; a `:` in prose: here.",
        "In forceful words; durably; votes counted, once each.",
        "Send it in an `If-None-Match` header.",
    ],
)
def test_allowed_prose_is_not_flagged(text: str) -> None:
    public = frozenset(
        {
            "pv_status",
            "meta",
            "provenance",
            "snapshot_version",
            "persons_per_electoral_vote",
            "governing_census_year",
        }
    )
    assert not banned_matches(text, public)


def test_a_public_segment_containing_a_renamed_column_is_not_flagged() -> None:
    """The exemption is per segment: the whole token is not public, but each segment
    is, so ``electoral_count_status`` (which contains ``count_status``) passes."""
    public = frozenset({"pv_status", "electoral_count_status"})
    assert not banned_matches("See pv_status.electoral_count_status.", public)
    assert banned_matches(
        "See pv_status.electoral_count_status.", frozenset({"pv_status"})
    )


def test_the_walk_reaches_every_location_kind_it_recognizes() -> None:
    """A token planted in each location kind the walk recognizes is reported there,
    and only there.

    The pattern tests above exercise the regexes; this exercises the walk, so a walker
    that skipped parameters, responses or nested schemas fails here.
    """
    t = "See #1."
    schema: dict[str, Any] = {
        "info": {
            "title": t,
            "summary": t,
            "description": t,
            "contact": {"name": t, "url": "https://example.org"},
            "license": {"name": t, "url": "https://example.org"},
        },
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
                        # Prose inside a list that is neither tags nor parameters.
                        "choice": {"oneOf": [{"type": "object", "description": t}]},
                        # A field named like a skipped key is still a field.
                        "examples": {"type": "string", "description": t},
                    },
                    # Inside an example only an error `message` and a
                    # `redistributable_note` are prose, at any depth; every other
                    # value, a `summary` or `description` key included, is data.
                    "examples": [
                        {
                            "summary": t,
                            "description": t,
                            "reason": t,
                            "error": {"code": "x", "message": t},
                            "meta": {"provenance": {"redistributable_note": t}},
                        }
                    ],
                    "$defs": {"Inner": {"description": t}},
                }
            }
        },
    }
    thing = "/components/schemas/Thing"
    assert set(scan(schema)) == {
        "/info/title",
        "/info/contact/name",
        "/info/license/name",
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
        f"{thing}/properties/choice/oneOf/0/description",
        f"{thing}/properties/examples/description",
        f"{thing}/$defs/Inner/description",
        f"{thing}/examples/0/error/message",
        f"{thing}/examples/0/meta/provenance/redistributable_note",
    }
