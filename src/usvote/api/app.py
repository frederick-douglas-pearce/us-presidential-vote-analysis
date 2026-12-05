"""The FastAPI application factory (E8-S2, #96) — skeleton, config, health, ``/v1``.

:func:`create_app` builds an app that loads the read-only SQLite snapshot at startup and
serves it with **no live DB** (D028). This story is the skeleton: centralized config,
the
:class:`~usvote.api.repository.SnapshotRepository` seam, a root ``/health`` probe, and a
minimal ``/v1/meta`` endpoint that exercises the ETag/``Cache-Control`` machinery. The
data endpoints (by year / state / candidate + national summary) are E8-S3.

Import boundary (D028, enforced by ``tests/unit/test_api_import_graph.py``): everything
under ``usvote/api/`` imports only the snapshot artifact + the thin repository +
stdlib-only contract modules — never :mod:`usvote.db`, psycopg2, :mod:`usvote.snapshot`,
or pandas.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from usvote.api import provenance, routes
from usvote.api.cache import NotModified, cache_dependency, not_modified_handler
from usvote.api.config import ApiSettings
from usvote.api.models import (
    ErrorBody,
    ErrorDetail,
    Provenance,
    SnapshotMetaResponse,
)
from usvote.api.origin_guard import install_origin_guard
from usvote.api.repository import SnapshotRepository
from usvote.api.routes import ResourceNotFound
from usvote.snapshot_schema import (
    CENSUS_LICENSE,
    CENSUS_SOURCE,
    CURATED_LICENSE,
    CURATED_SOURCE,
    EC_LICENSE,
    EC_SOURCE,
)

#: ``Cache-Control`` for the liveness probe — never cached, unlike the ``/v1`` surface.
_HEALTH_CACHE_CONTROL = "no-store"

#: ``Cache-Control`` for a 404: a not-found body must never be cached as if it were the
#: resource (the #97 architect note — a 404 is not a representation of the URL).
_ERROR_CACHE_CONTROL = "no-store"

#: The search-engine instruction sent on every response except the docs page and the
#: ``/`` redirect to it (#509, D136): it asks search engines to index ``/docs`` and to
#: keep the JSON and the other pages out of their results. ``noindex`` alone, the same
#: value the dashboard's 404 puts in its robots meta tag (D073).
_ROBOTS_HEADER = "X-Robots-Tag"
_ROBOTS_NOINDEX = "noindex"

# --- OpenAPI metadata (E8-S4, #98) --------------------------------------------
# The "advertising surface" the epic (#94/D031) chose REST+OpenAPI for. Titles, a
# real description, grouped tags, and a first-class provenance/licensing statement,
# so the docs are hand-off-ready (e.g. to the MIT Election Lab).

#: D016 policy defaults, used only for the *static fallback* schema (the constructor
#: description + license block, served if the schema is somehow built before the
#: snapshot is open). The **served** schema re-derives source/license/coverage from the
#: loaded snapshot in :func:`_install_live_openapi`, so the advertised provenance always
#: matches ``meta.provenance`` rather than a literal that could drift.
_MIT = provenance.source_display("MIT")
_CC0 = provenance.license_display("CC0-1.0")
# Imported, not re-typed: `snapshot_schema` is where the build gets these codes, so a
# change there moves the fallback schema with it. Re-typing them would let the static
# OpenAPI block advertise one code while every live response 500'd on the other.
_NARA = provenance.source_display(EC_SOURCE)
_US_PD = provenance.license_display(EC_LICENSE)
_USCB = provenance.source_display(CENSUS_SOURCE)
_CENSUS_LICENSE = provenance.license_display(CENSUS_LICENSE)
_USGOV = provenance.source_display(CURATED_SOURCE)
_USGOV_LICENSE = provenance.license_display(CURATED_LICENSE)

#: The popular-vote window quoted in the **static fallback** description only — the path
#: taken when the schema is built before the lifespan opens the snapshot. The served
#: schema reads the real numbers off the snapshot (:func:`_install_live_openapi`), so
#: these literals never reach a running deployment. They will go stale when a new
#: election is ingested; that is tolerable precisely because they are unreachable in
#: production, and preferable to a fallback that says nothing about coverage at all.
_FALLBACK_PV_WINDOW = (1976, 2024)

API_TITLE = "US Presidential Vote API"

#: Bumped 0.2.0 -> 0.3.0 by #139. The **served contract changed**, so leaving it would
#: have told a pinned consumer nothing had: pre-1976 years went from 404 to 200,
#: ``info.license`` flipped from CC0 to the EC public-domain statement, and ``EcPvRow``
#: gained four required fields. ``SNAPSHOT_SCHEMA_VERSION`` moved for the same event —
#: this is the half of it external consumers can actually see.
#:
#: 0.3.0 -> 0.4.0 by #102, on the same rule: ``NationalSummaryRow`` gained five hybrid
#: fields, both year endpoints gained an ``election`` object, and ``/summary`` returns a
#: new response model. Additive, hence minor. ``SNAPSHOT_SCHEMA_VERSION`` moved 2 -> 3
#: for the same event.
#:
#: 0.4.0 -> 0.5.0 by #245: two per-capita routes, a ``PerCapitaRow`` model, and four
#: ``census_*`` fields on every response's ``meta.provenance``. Additive, hence minor.
#: ``SNAPSHOT_SCHEMA_VERSION`` moved 3 -> 4 for the same event.
#:
#: 0.5.0 -> 0.6.0 by #330: the ``/v1/candidates`` index and its ``CandidateListItem``
#: model. Additive, hence minor. It reads an existing table, so
#: ``SNAPSHOT_SCHEMA_VERSION`` did not move (D070(c)).
#:
#: 0.6.0 -> 0.7.0 by #386: three ``nominating_party`` fields on ``EcPvRow`` and
#: ``NationalSummaryRow``, and four ``usgov_*`` fields on ``meta.provenance``. Additive,
#: hence minor. ``SNAPSHOT_SCHEMA_VERSION`` moved 4 -> 5 for the same event.
#:
#: 0.7.0 -> 0.8.0 by #431: the ``/v1/elections/summary`` route and its
#: ``AllElectionsSummaryResponse`` model. Additive, hence minor. It reads existing
#: tables, so ``SNAPSHOT_SCHEMA_VERSION`` did not move (D070(c)). The rows of
#: ``/v1/elections/{year}/summary`` and the ``summary`` list on ``/v1/elections/{year}``
#: (both read by ``rollup_by_year``) also gained a defined order for tied ranks
#: (``candidate_slug``), where SQLite's order was undefined before.
#:
#: 0.8.0 -> 0.9.0 by #428: the ``/v1/elections/states`` route and its
#: ``ElectionStateRow`` model. Additive, hence minor. It reads existing tables, so
#: ``SNAPSHOT_SCHEMA_VERSION`` did not move (D070(c)).
#:
#: 0.9.0 -> 0.10.0 by #570: two fields on ``ElectionSummary``,
#: ``electoral_votes_outside_top_two`` and ``electors_without_a_counted_vote``.
#: Additive, hence minor. ``SNAPSHOT_SCHEMA_VERSION`` moved 5 -> 6 for the same event.
API_VERSION = "0.10.0"

API_SUMMARY = (
    "Electoral College results for every US presidential election from 1824 on, "
    "popular votes for recent elections, and how the two compare."
)

#: Tokens filled per-schema by :func:`_render_description` — from the loaded snapshot
#: for the served schema, or the D016 defaults for the static fallback.
_COVERAGE_TOKEN = "{coverage_window}"
_NOTE_TOKEN = "{provenance_note}"

#: A plain template, **not** an f-string: the literal ``{data, meta}`` must survive, and
#: the two tokens above are filled by :func:`_render_description`.
_DESCRIPTION_TEMPLATE = """\
Electoral College results and popular votes for US presidential elections, as results
by state (one row per state and candidate) and national results (one row per candidate)
for each election. The API is read-only.

It makes one comparison easy to check: who won the Electoral College and who won the
popular vote across the country, including the elections in which the two differ, when
a candidate who lost the national popular vote still took office. Each candidate's
national results give their electoral votes, their finishing place and whether they
took office beside their popular votes. Popular-vote figures cover fewer years than the
Electoral College results (see the years covered, below).

**Three methods, compared for you.** Each election also has a three-method comparison
(`election`; on `/v1/elections/summary`, each item of `elections`). It names the winner
under three methods: the Electoral College; the popular vote; and the hybrid, this
project's proposal, which averages a candidate's electoral share and popular-vote
share. Where no candidate won a majority of the electors appointed, it names the
Electoral College's leader rather than a winner. It says whether the popular vote or
the hybrid picks a different winner from the Electoral College, and gives each
method's margin in percentage points. All of it is worked out for you, so you do not
have to work it out from the totals. In years outside the popular-vote window (see the
years covered, below), its popular-vote and hybrid winners, their public ids, flips and
margins are null; everything else in it has a value in every year this dataset serves.

**People per electoral vote.** How many people each of a state's electoral votes stood
for in an election (`persons_per_electoral_vote`): the state's population in the census
used for that election (`governing_census_year`), divided by the electors the state
appointed. Get it for every state in one election (`/v1/elections/{year}/per-capita`),
for one state across the elections in this dataset (`/v1/states/{usps}/per-capita`), or
for every state in every election at once (`/v1/elections/states`, which also gives each
state's total popular vote and whether it held a popular vote). The population figures
come from the U.S. Census Bureau (see the sources below).

**Years covered:** {coverage_window}. Every election year in that span has its Electoral
College results; popular-vote figures cover a narrower span, which the next paragraph
gives. `meta.provenance.coverage` gives both spans as numbers.

**Where the data comes from, and its licenses.** {provenance_note} Every successful
`/v1` data response carries the sources, their licenses, the years covered and the data
version under `meta.provenance`. `/v1/meta` returns the same object as `provenance`,
with details of the data being served.

**Not an official source.** This is a derived dataset, assembled from published sources
by an independent project. It has no official standing and is not affiliated with, or
endorsed by, the National Archives, the MIT Election Lab, the U.S. Census Bureau, the
UCSB American Presidency Project, or any election authority. Nothing served here is an
official count of an election, a certification of its result, or a legal record of it.

**Getting started.** These docs are served at `/docs` (Swagger UI) and `/redoc`
(ReDoc), and as OpenAPI at `/openapi.json`. Every successful `/v1` data response is JSON
in the `{data, meta}` shape: `data` holds the items, and `meta` says where they come
from and how many there are. Some responses add a key beside them, such as `summary` on
`/v1/elections/{year}`. A year, state or candidate not in this dataset returns a 404
whose JSON `error` holds a `code` and a `message`. Every successful `/v1` response,
`/v1/meta` included, carries an `ETag` header (the data version) and a `Cache-Control`
header. Send the `ETag` back in an `If-None-Match` header and, while the data version is
unchanged, the API answers 304 Not Modified with no body.
"""


def _render_description(coverage_window: str, provenance_note: str) -> str:
    """Fill the description template's coverage + provenance-note tokens."""
    return _DESCRIPTION_TEMPLATE.replace(_COVERAGE_TOKEN, coverage_window).replace(
        _NOTE_TOKEN, provenance_note
    )


#: The static fallback description — valid standalone (a generic coverage phrase + the
#: D016 note). The served schema overwrites it with live snapshot values.
API_DESCRIPTION = _render_description(
    "every US presidential election from 1824 onward",
    provenance.redistributable_note(
        _MIT,
        _CC0,
        ec_source=_NARA,
        ec_license=_US_PD,
        census_source=_USCB,
        census_license=_CENSUS_LICENSE,
        usgov_source=_USGOV,
        usgov_license=_USGOV_LICENSE,
        pv_year_min=_FALLBACK_PV_WINDOW[0],
        pv_year_max=_FALLBACK_PV_WINDOW[1],
    ),
)

#: Tag groups, ordered as they should read in Swagger UI / ReDoc.
_OPENAPI_TAGS: list[dict[str, Any]] = [
    {
        "name": "Elections",
        "description": (
            "Results by election year: the years in this dataset, one year's results, "
            "and every year's national results, or every year state by state, in one "
            "response."
        ),
    },
    {
        "name": "States",
        "description": (
            "One state's results, candidate by candidate, from its first election in "
            "this dataset to the latest."
        ),
    },
    {
        "name": "Candidates",
        "description": (
            "Every candidate in this dataset, and one candidate's results by state in "
            "every election in which they received an electoral vote."
        ),
    },
    {
        "name": "Per capita",
        "description": (
            "How many people each of a state's electoral votes stood for: every state "
            "in one election, or one state across the elections in this dataset. "
            "Population figures come from the U.S. Census Bureau."
        ),
    },
    {
        "name": "Meta",
        "description": (
            "Where the data comes from, its licenses and the years it covers, with "
            "details of the data being served."
        ),
    },
    {
        "name": "Ops",
        "description": (
            "Whether the service is running. Not one of the versioned `/v1` endpoints."
        ),
    },
]

API_CONTACT = {
    "name": "us-presidential-vote-analysis on GitHub",
    "url": provenance.REPO_URL,
}

#: The OpenAPI ``license`` block advertises the **data** license — this API serves
#: public-domain data and carries no separate API terms.
#:
#: OpenAPI's ``info.license`` holds exactly one entry, and this surface has two data
#: licenses (CC0 for the popular vote, U.S. Government public domain for the electoral
#: college). The **electoral-college** license is the one advertised here, because it
#: covers every row while CC0 covers only the popular-vote window; both are stated in
#: full in the description's provenance note and in every response's
#: ``meta.provenance``. Advertising CC0 as *the* license — as this did before #139 —
#: would put the narrower claim on the broader dataset.
API_LICENSE_INFO = {"name": _US_PD.name, "url": _US_PD.url}


def _install_live_openapi(app: FastAPI) -> None:
    """Override ``app.openapi()`` so provenance + coverage are read from the snapshot.

    Delegates to FastAPI's own ``openapi()`` — so every constructor option is honored
    and nothing is silently dropped — then overwrites only the dynamic bits (the
    description's coverage window + provenance note, and the license block) with values
    resolved from the loaded snapshot, so the advertised provenance matches
    ``meta.provenance`` exactly.

    FastAPI builds the schema lazily on the first ``/openapi.json`` / ``/docs`` /
    ``/redoc`` request — normally **after** the lifespan opened the snapshot. If it is
    somehow built first (e.g. ``create_app(...).openapi()`` offline, with no lifespan),
    the repository is absent and the **static fallback** schema is served, never a 500.
    """
    base_openapi = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        # Builds + caches app.openapi_schema from the constructor config (this same dict
        # object is what we patch and return, so the cache holds the live version).
        schema = base_openapi()
        repo: SnapshotRepository | None = getattr(app.state, "repository", None)
        if repo is not None:
            meta = repo.meta()
            src = provenance.source_display(meta.source)
            lic = provenance.license_display(meta.license)
            ec_src = provenance.source_display(meta.ec_source)
            ec_lic = provenance.license_display(meta.ec_license)
            census_src = provenance.source_display(meta.census_source)
            census_lic = provenance.license_display(meta.census_license)
            usgov_src = provenance.source_display(meta.usgov_source)
            usgov_lic = provenance.license_display(meta.usgov_license)
            info = schema["info"]
            info["description"] = _render_description(
                f"{meta.year_min}–{meta.year_max}",
                provenance.redistributable_note(
                    src,
                    lic,
                    ec_source=ec_src,
                    ec_license=ec_lic,
                    census_source=census_src,
                    census_license=census_lic,
                    usgov_source=usgov_src,
                    usgov_license=usgov_lic,
                    pv_year_min=meta.pv_year_min,
                    pv_year_max=meta.pv_year_max,
                ),
            )
            # The EC license, for the reason API_LICENSE_INFO gives: it is the one that
            # covers every row.
            info["license"] = {"name": ec_lic.name, "url": ec_lic.url}
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def resource_not_found_handler(request: Request, exc: Exception) -> JSONResponse:
    """Render :class:`~usvote.api.routes.ResourceNotFound` as a typed, uncached 404."""
    assert isinstance(exc, ResourceNotFound)
    body = ErrorBody(error=ErrorDetail(code=exc.code, message=exc.message))
    return JSONResponse(
        status_code=404,
        content=body.model_dump(),
        headers={"Cache-Control": _ERROR_CACHE_CONTROL},
    )


def _install_robots_header(app: FastAPI) -> None:
    """Send ``X-Robots-Tag: noindex`` on every response except the docs page (#509).

    The default is noindex, so a route added later inherits it. The exempt paths are
    built from ``app.docs_url`` (and the ``/`` that redirects there), never a retyped
    ``"/docs"``; an app built without docs exempts nothing. The app sets the header
    rather than the Cloudflare Worker so it is tested here; the documented Worker
    copies the origin's headers into the ``/v1`` 200s it caches (D136). An unhandled
    500 is answered by Starlette's ``ServerErrorMiddleware``, outside this one, and
    carries no header.
    """
    exempt = frozenset({app.docs_url, "/"}) if app.docs_url is not None else frozenset()

    @app.middleware("http")
    async def robots_header(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        if request.url.path not in exempt:
            response.headers[_ROBOTS_HEADER] = _ROBOTS_NOINDEX
        return response


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open the snapshot repository at startup; expose it on ``app.state``.

    Opening validates the snapshot (meta row present, ``schema_version`` compatible) and
    caches the immutable provenance — so a bad snapshot fails **loud at boot**, not per
    request. No teardown: connections are per-read (see the repository), so there is no
    long-lived handle to close.
    """
    settings: ApiSettings = app.state.settings
    app.state.repository = SnapshotRepository.open(settings.snapshot_path)
    yield


def _meta_block(repo: SnapshotRepository) -> dict[str, object]:
    """The provenance ``meta`` block shared by ``/health`` and ``/v1/meta``."""
    meta = repo.meta()
    return {
        "snapshot_version": meta.snapshot_version,
        "schema_version": meta.schema_version,
        "row_count": meta.row_count,
        "candidate_count": meta.candidate_count,
        "coverage": {
            "year_min": meta.year_min,
            "year_max": meta.year_max,
            "pv_year_min": meta.pv_year_min,
            "pv_year_max": meta.pv_year_max,
        },
        "source": meta.source,
        "license": meta.license,
        "ec_source": meta.ec_source,
        "ec_license": meta.ec_license,
        "census_source": meta.census_source,
        "census_license": meta.census_license,
        "usgov_source": meta.usgov_source,
        "usgov_license": meta.usgov_license,
        "build_timestamp": meta.build_timestamp,
    }


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    """Build the FastAPI app, resolving config from the environment if not injected.

    Config is resolved **eagerly** here (``ApiSettings.from_env`` with
    ``must_exist=True`` when ``settings`` is ``None``): an unset/missing snapshot raises
    the typed :class:`usvote.config.ConfigError` before the server starts, never a
    request-time 500. ``settings`` is injectable so tests drive a synthetic snapshot
    without touching the process environment.
    """
    settings = settings or ApiSettings.from_env()

    app = FastAPI(
        title=API_TITLE,
        version=API_VERSION,
        summary=API_SUMMARY,
        description=API_DESCRIPTION,
        contact=API_CONTACT,
        license_info=API_LICENSE_INFO,
        openapi_tags=_OPENAPI_TAGS,
        lifespan=_lifespan,
        # Off on purpose (D090). Starlette's trailing-slash redirect builds an absolute
        # Location from the request's Host, and the Cloudflare Worker rewrites Host to
        # the raw run.app origin (D035), so it sent public visitors to
        # http://<run.app host>/<path>. A trailing-slash path now 404s instead.
        redirect_slashes=False,
    )
    app.state.settings = settings
    app.add_exception_handler(NotModified, not_modified_handler)
    app.add_exception_handler(ResourceNotFound, resource_not_found_handler)
    # No credentials mode: this is unauthenticated, read-only public data with no
    # cookies, so `allow_credentials` buys nothing — and enabling it turns an operator's
    # explicit `USVOTE_API_CORS_ORIGINS=*` into reflect-any-origin-*with-credentials*
    # (Starlette echoes the caller's Origin instead of a static `*`), the exact silent-
    # wildcard hazard D031 forbids. With credentials off, an explicit `*` degrades to a
    # plain `Access-Control-Allow-Origin: *` — the correct, safe behavior for a public
    # reference API. Methods are GET-only; no custom request headers are needed.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
    )
    # Origin lock-down (D034): reject direct-to-run.app /v1 hits that skip Cloudflare.
    # Opt-in + fail-open — active only when the secret is configured (deployed env); the
    # returned flag is surfaced on /health so the posture is observable, never silent.
    app.state.origin_guard_enforced = install_origin_guard(
        app, secret=settings.origin_secret, protected_prefix=settings.version_prefix
    )
    # Registered after the origin guard so it is the outer of the two (Starlette runs
    # the last-added middleware first) and the guard's 403 carries the header too.
    _install_robots_header(app)

    @app.get("/health", tags=["Ops"], summary="Check that the service is running.")
    def health() -> JSONResponse:
        """Whether the service is running: it answers with `status` 'ok' once it has
        loaded its data. It is for checking the service, not for reading data: it is not
        one of the versioned `/v1` endpoints, and `/v1/meta` gives the details of the
        data being served. Never cached.
        """
        # An infrastructure liveness probe, not part of the versioned API: uncached
        # (no-store), and exempt from the origin guard.
        repo: SnapshotRepository = app.state.repository
        origin_guard = "enforced" if app.state.origin_guard_enforced else "open"
        return JSONResponse(
            content={
                "status": "ok",
                "snapshot_loaded": True,
                "origin_guard": origin_guard,
                **_meta_block(repo),
            },
            headers={"Cache-Control": _HEALTH_CACHE_CONTROL},
        )

    # The bare address published posts link (#461) lands on the docs. The Location is
    # the relative docs_url, never a URL built from the request: through the Worker the
    # request's host is the raw run.app origin (D035, D090). include_in_schema=False
    # keeps the route off /docs and openapi.json, so it publishes no API text (#374).
    # Registered only while the app serves docs (docs_url is set, as it always is
    # today); an app built without them would answer / with 404 again.
    if app.docs_url is not None:
        docs_url = app.docs_url

        @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
        def root() -> RedirectResponse:
            return RedirectResponse(url=docs_url, status_code=307)

    v1 = APIRouter(
        prefix=settings.version_prefix,
        dependencies=[Depends(cache_dependency)],
    )

    @v1.get(
        "/meta",
        tags=["Meta"],
        response_model=SnapshotMetaResponse,
        summary=(
            "Where the data comes from, its licenses and the years it covers, and "
            "details of the data being served."
        ),
    )
    def meta() -> SnapshotMetaResponse:
        """Where the data comes from (`provenance`), and details of the data being
        served: `schema_version`, `row_count`, `candidate_count` and `build_timestamp`.
        `provenance` is the same object every successful `/v1` data response carries as
        `meta.provenance`. Like those responses, this one carries an `ETag` header, the
        data version (`snapshot_version`), and answers 304 Not Modified when a request's
        `If-None-Match` header holds it.
        """
        # Inherits the ETag / Cache-Control / conditional-304 behavior from the v1
        # router's cache_dependency.
        m = app.state.repository.meta()
        return SnapshotMetaResponse(
            provenance=Provenance.from_snapshot_meta(m),
            schema_version=m.schema_version,
            row_count=m.row_count,
            candidate_count=m.candidate_count,
            build_timestamp=m.build_timestamp,
        )

    app.include_router(v1)
    # The data endpoints (E8-S3) live on their own router: they must NOT carry the
    # blanket ``cache_dependency`` (which would 304 an unknown resource before the
    # handler's 404 check), so each calls it manually after existence. See routes.py.
    app.include_router(routes.router, prefix=settings.version_prefix)
    # Override openapi() so the docs' coverage line reflects the live snapshot (E8-S4).
    _install_live_openapi(app)
    return app
