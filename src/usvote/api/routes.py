"""The ``/v1`` data endpoints (E8-S3, #97) — by year / state / candidate + summary.

Every handler reads **only** through :class:`~usvote.api.repository.SnapshotRepository`
(no SQL, parsing, aggregation, or computation; the roll-up and slug are precomputed
in the snapshot, #95) and returns a typed Pydantic model carrying ``data`` and ``meta``
(``meta.count == len(data)``); some add route-specific sibling keys (``summary`` and
``election`` on a year, ``elections`` on ``/v1/elections/summary``).

**Why the cache logic is called manually, not as a router dependency.** The ``/v1`` ETag
is a whole-snapshot constant, so a blanket ``cache_dependency`` (as ``/v1/meta`` uses)
would raise a 304 for *any* matching ``If-None-Match`` **before** the handler could tell
whether the resource exists — an unknown year would 304 instead of 404. So each data
handler validates existence first (→ 404), and only then calls
:func:`~usvote.api.cache.cache_dependency` to stamp the ETag / ``Cache-Control`` and
short-circuit a genuine conditional hit. A 404 never carries cacheable headers.

Import boundary (D028): fastapi + the models/repository/cache siblings only — no pandas,
no DB.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request, Response
from starlette.status import HTTP_404_NOT_FOUND

from usvote.api import models
from usvote.api.cache import cache_dependency
from usvote.api.repository import SnapshotRepository

#: 422 Unprocessable Content. Spelled as the literal to dodge starlette's churn on the
#: constant's name (``…_ENTITY`` → ``…_CONTENT``); the code itself is stable.
_HTTP_422 = 422

router = APIRouter()

_NOT_FOUND_RESPONSE: dict[int | str, dict[str, object]] = {
    HTTP_404_NOT_FOUND: {"model": models.ErrorBody}
}


class ResourceNotFound(Exception):
    """A requested path identifier (year / state / candidate) is not in the snapshot.

    Rendered as a typed :class:`~usvote.api.models.ErrorBody` 404 by an app handler — a
    clean, uncacheable body, never a stack trace (#97).
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _repo(request: Request) -> SnapshotRepository:
    repo: SnapshotRepository = request.app.state.repository
    return repo


def _meta(repo: SnapshotRepository, count: int) -> models.Meta:
    """Build the envelope ``meta`` — snapshot provenance + this response's ``count``.

    Provenance comes straight from the cached snapshot metadata (drift-proof),
    resolved to its public display via ``Provenance.from_snapshot_meta``.
    """
    return models.Meta(
        provenance=models.Provenance.from_snapshot_meta(repo.meta()),
        count=count,
    )


def _validate_year_range(year_from: int | None, year_to: int | None) -> None:
    """Reject an inverted window with a 422 (a bad param, not a silently-empty 200)."""
    if year_from is not None and year_to is not None and year_from > year_to:
        raise HTTPException(
            status_code=_HTTP_422,
            detail=f"year_from ({year_from}) must not exceed year_to ({year_to}).",
        )


_YEAR_FROM = Query(
    None,
    description=(
        "Only election years from this year on, including this year. If it is later "
        "than `year_to`, the response is a 422."
    ),
)
_YEAR_TO = Query(
    None,
    description=(
        "Only election years up to this year, including this year. If it is earlier "
        "than `year_from`, the response is a 422."
    ),
)
_STATE = Query(
    None,
    description=(
        "Narrows `data` to one state, by its two-letter postal code (`state_usps`), "
        "such as 'GA'; letter case does not matter."
    ),
)
_CANDIDATE = Query(
    None,
    description=(
        "Narrows `data` to one candidate, by their public id (`candidate_slug`), such "
        "as 'george-w-bush'; letter case does not matter. `/v1/candidates` lists every "
        "`candidate_slug`."
    ),
)


@router.get(
    "/elections",
    response_model=models.Envelope[models.YearListItem],
    summary="List the election years in this dataset.",
    tags=["Elections"],
)
def list_elections(
    request: Request,
    response: Response,
    year_from: int | None = _YEAR_FROM,
    year_to: int | None = _YEAR_TO,
) -> models.Envelope[models.YearListItem]:
    """Every election year in this dataset, oldest first, one item per year: the year
    (`year`), how many candidates received electoral votes in it (`candidate_count`),
    and whether this dataset has popular-vote figures for it (`has_popular_vote`).
    `year_from` and `year_to` narrow the list. `meta.count` is the number of items. The
    list changes only when the data version does.
    """
    _validate_year_range(year_from, year_to)
    repo = _repo(request)
    cache_dependency(request, response)
    rows = repo.list_years(year_from, year_to)
    data = [models.YearListItem.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


# Declared BEFORE "/elections/{year}": Starlette matches routes in declaration order,
# and `{year}` has no path convertor (the int is checked after matching), so declared
# after it this path would match `{year}` and answer 422 (#431, D094).
@router.get(
    "/elections/summary",
    response_model=models.AllElectionsSummaryResponse,
    summary=(
        "Every election year's national results and three-method comparison, in one "
        "response."
    ),
    tags=["Elections"],
)
def get_all_election_summaries(
    request: Request,
    response: Response,
) -> models.AllElectionsSummaryResponse:
    """Every election year's national results and three-method comparison, in one
    response: for each year, the same `data` and `election` that
    `/v1/elections/{year}/summary` returns.

    `data` has one item per candidate per election year, with that candidate's national
    results, oldest year first; within a year, by `electoral_rank`, with candidates who
    share a rank ordered by `candidate_slug`. `elections` has one item per election
    year, oldest first, including each method's winner (`ec_winner`, `pv_winner` and
    `hybrid_winner`; in a year in which no candidate won a majority of the electors
    appointed, `ec_winner` is the Electoral College's leader), whether the popular-vote
    or hybrid winner differs from the Electoral College's winner or leader, the three
    margins, whether any candidate won a majority of the electors appointed, and the
    share of electors from states that held a popular vote. Match the two on `year`.
    `meta.count` is the number of items in `data`; items in `elections` are not
    included.

    The years are the ones `/v1/elections` lists. Years outside the popular-vote window
    (`meta.provenance.coverage.pv_year_min` to `pv_year_max`) have no popular-vote
    figures in this dataset; each field's description says when it is null. For one
    election, use `/v1/elections/{year}/summary`. The response changes only when the
    data version does.
    """
    # #431 / D094: the whole docstring above publishes on /docs, so notes stay here.
    # Reads the national_rollup and hybrid_summary tables whole, through one repository
    # method that fails loud (SnapshotError -> 500) if their years differ; the per-year
    # route renders a missing summary as `election: null` instead, because there a
    # failure would withhold that year's good rows, while here a missing year would be a
    # silent gap in a list. No identifier, so the cache check runs first, as in
    # list_elections and list_candidates. A 304 needs this snapshot's tag for this URL,
    # which only a 200 from this snapshot gives; a snapshot that fails the year check
    # never serves one (as with list_candidates' two-name check).
    repo = _repo(request)
    cache_dependency(request, response)
    rows, summaries = repo.national_summary_all()
    data = [models.NationalSummaryRow.model_validate(r) for r in rows]
    elections = [models.ElectionSummary.model_validate(s) for s in summaries]
    return models.AllElectionsSummaryResponse(
        data=data, elections=elections, meta=_meta(repo, len(data))
    )


@router.get(
    "/elections/states",
    response_model=models.Envelope[models.ElectionStateRow],
    summary=(
        "Every election year, state by state: electors appointed, population, people "
        "per electoral vote and total popular vote, in one response."
    ),
    tags=["Elections"],
)
def get_all_election_states(
    request: Request,
    response: Response,
) -> models.Envelope[models.ElectionStateRow]:
    """Every election year, state by state, in one response: one item per state per
    election year, oldest year first and, within a year, by state name (`state`). For
    each year, the items are the states `/v1/elections/{year}/per-capita` returns, in
    the same order and with the same value in every field that route serves. Each item
    adds the state's total popular vote (`state_popular_total`) and whether the state
    held a popular vote that year (`pv_status`). A state that took no part in an
    election has an item for it too, with `pv_status` 'not_participating'. There are no
    candidate rows: for each candidate's results in each state, use
    `/v1/elections/{year}`. `meta.count` is the number of items.

    A year's `state_electoral_votes` add up to that year's `electoral_denominator` on
    `/v1/elections/{year}/summary`. Years outside the popular-vote window
    (`meta.provenance.coverage.pv_year_min` to `pv_year_max`) have no popular-vote
    figures in this dataset, so every item in those years has a null
    `state_popular_total`. Inside the window, a year's `state_popular_total` values add
    up to the `national_pv_denominator` that `/v1/elections/{year}/summary` gives for
    that year (on each item of its `data`). Each field's description says when it is
    null.

    The years are the ones `/v1/elections` lists. For one election, use
    `/v1/elections/{year}/per-capita`, which has no popular-vote fields; for one state,
    `/v1/states/{usps}/per-capita` and `/v1/states/{usps}`. The response changes only
    when the data version does.
    """
    # #428 / D098: the whole docstring above publishes on /docs, so notes stay here.
    # Declared before /elections/{year}, which would otherwise match it (D094(ii)).
    # Reads per_capita whole and ec_pv grouped to (year, state), through one repository
    # method that fails loud (SnapshotError -> 500) on two totals or two statuses in a
    # state, or on the two tables covering different (year, state) keys (D094(iii)).
    # No identifier, so the cache check runs first, as in /elections/summary.
    repo = _repo(request)
    cache_dependency(request, response)
    rows = repo.state_rows_all()
    data = [models.ElectionStateRow.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


@router.get(
    "/elections/{year}",
    response_model=models.ElectionResponse,
    responses=_NOT_FOUND_RESPONSE,
    summary=(
        "One election's results by state, national results and three-method comparison."
    ),
    tags=["Elections"],
)
def get_election(
    year: int,
    request: Request,
    response: Response,
    state: str | None = _STATE,
    candidate: str | None = _CANDIDATE,
) -> models.ElectionResponse:
    """One election's results by state (`data`), national results (`summary`) and
    three-method comparison (`election`).

    `data` has one row per state and candidate, by state name (`state`), then
    `candidate_slug`. `summary` has one row per candidate, by `electoral_rank`, then
    `candidate_slug`. The `state` and `candidate` filters narrow `data`, and
    `meta.count`, to one state or one candidate; a filter that matches nothing returns
    200 with an empty `data`. `summary` and `election` always cover the whole election,
    and the filters do not narrow them. `election` is null when this data version has no
    three-method comparison for the year.

    A year outside the popular-vote window (`meta.provenance.coverage.pv_year_min` to
    `pv_year_max`) still returns its Electoral College results, but this dataset has no
    popular-vote figures for it; each field's description says when it is null, and
    `pv_status` on each row of `data` says whether the state held a popular vote. A year
    with no election in this dataset, such as 1800, returns 404; `/v1/elections` lists
    the years served.
    """
    # D132: the whole docstring above publishes on /docs, so notes stay here.
    # A pre-1976 election is **not** a 404 — since #139 it returns 200 with its
    # electoral-college facts and null popular votes. The nulls come from the
    # popular-vote window; each row's ``pv_status`` says whether the state held a
    # popular vote, not why a figure is missing.
    # ``summary`` is the **national** roll-up for the whole year and is deliberately
    # *not* narrowed by the ``state`` and ``candidate`` filters — national totals are
    # the flip context, unchanged by a per-state/candidate view of the rows.
    repo = _repo(request)
    if not repo.year_exists(year):
        raise ResourceNotFound("year_not_found", _unknown_year_message(repo, year))
    cache_dependency(request, response)
    rows = repo.rows_by_year(year, state=state, candidate=candidate)
    summary = repo.rollup_by_year(year)
    data = [models.EcPvRow.model_validate(r) for r in rows]
    return models.ElectionResponse(
        data=data,
        summary=[models.NationalSummaryRow.model_validate(s) for s in summary],
        election=_election_summary(repo, year),
        meta=_meta(repo, len(data)),
    )


@router.get(
    "/elections/{year}/summary",
    response_model=models.ElectionSummaryResponse,
    responses=_NOT_FOUND_RESPONSE,
    summary="One election year's national results and three-method comparison.",
    tags=["Elections"],
)
def get_election_summary(
    year: int,
    request: Request,
    response: Response,
) -> models.ElectionSummaryResponse:
    """One election year's national results (`data`) and three-method comparison
    (`election`): the same `summary` and `election` that `/v1/elections/{year}` returns,
    without the results by state.

    `data` has one row per candidate, with that candidate's national results (among them
    electoral votes, popular votes, shares and hybrid score), by `electoral_rank`, then
    `candidate_slug`. `election` is one object for the year, including each method's
    winner (`ec_winner`, `pv_winner` and `hybrid_winner`; in a year in which no
    candidate won a majority of the electors appointed, `ec_winner` is the Electoral
    College's leader), whether the popular-vote or hybrid winner differs from the
    Electoral College's winner or leader, the three margins, whether any candidate won a
    majority of the electors appointed, and the share of electors from states that held
    a popular vote. It is null when this data version has no three-method comparison for
    the year. `meta.count` is the number of rows in `data`.

    Years outside the popular-vote window (`meta.provenance.coverage.pv_year_min` to
    `pv_year_max`) have no popular-vote figures in this dataset; each field's
    description says when it is null. A year with no election in this dataset returns
    404; `/v1/elections` lists the years served. For every year in one response, use
    `/v1/elections/summary`.
    """
    # D132: the whole docstring above publishes on /docs, so notes stay here.
    # Reads the precomputed ``national_rollup`` and ``hybrid_summary`` — no aggregation
    # in the handler. `election` from #102.
    repo = _repo(request)
    # Gate on the roll-up itself (not ``ec_pv`` via ``year_exists``): existence and the
    # data served are then the *same* source, so this can't 200-with-empty on a
    # (build-regression) year present in the fact but absent from the roll-up.
    rows = repo.rollup_by_year(year)
    if not rows:
        raise ResourceNotFound("year_not_found", _unknown_year_message(repo, year))
    cache_dependency(request, response)
    data = [models.NationalSummaryRow.model_validate(r) for r in rows]
    return models.ElectionSummaryResponse(
        data=data, election=_election_summary(repo, year), meta=_meta(repo, len(data))
    )


@router.get(
    "/states/{usps}",
    response_model=models.Envelope[models.EcPvRow],
    responses=_NOT_FOUND_RESPONSE,
    summary=(
        "One state's results, candidate by candidate, from its first election in this "
        "dataset to the latest."
    ),
    tags=["States"],
)
def get_state(
    usps: str,
    request: Request,
    response: Response,
    year_from: int | None = _YEAR_FROM,
    year_to: int | None = _YEAR_TO,
) -> models.Envelope[models.EcPvRow]:
    """One state's results in every election from the state's first in this dataset to
    the latest: its rows of the results by state that `/v1/elections/{year}` returns,
    one row per election year and candidate, oldest year first, then by
    `candidate_slug`. An election in which the state took no part, such as 1864 in
    Georgia, is included: its rows have `pv_status` 'not_participating' and
    `state_electoral_votes` 0. `{usps}` is the state's two-letter postal code
    (`state_usps`), such as 'GA'; letter case does not matter. `year_from` and `year_to`
    narrow the years; a range that matches none of the state's years returns 200 with an
    empty `data`. `meta.count` is the number of rows. Years outside the popular-vote
    window (`meta.provenance.coverage.pv_year_min` to `pv_year_max`) have no
    popular-vote figures in this dataset; each field's description says when it is null,
    and `pv_status` on each row says whether the state held a popular vote. A code that
    matches no state returns 404.
    """
    _validate_year_range(year_from, year_to)
    repo = _repo(request)
    if not repo.state_exists(usps):
        raise ResourceNotFound(
            "state_not_found",
            models.unknown_state_message(usps),
        )
    cache_dependency(request, response)
    rows = repo.rows_by_state(usps, year_from=year_from, year_to=year_to)
    data = [models.EcPvRow.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


@router.get(
    "/candidates",
    response_model=models.Envelope[models.CandidateListItem],
    summary=(
        "List every candidate in this dataset, with the election years they appear in."
    ),
    tags=["Candidates"],
)
def list_candidates(
    request: Request,
    response: Response,
) -> models.Envelope[models.CandidateListItem]:
    """Every candidate in this dataset, one item per candidate, in `candidate_slug`
    order. Each item gives the candidate's public id (`candidate_slug`), name
    (`candidate`) and election years (`years`): the years in which they received at
    least one electoral vote cast. Candidates who received popular votes only are not
    in this dataset.

    Each `candidate_slug` listed is one that `/v1/candidates/{slug}` returns rows for.
    That route ignores letter case: a slug that matches none on this list, in any
    letter case, returns 404 there. Use the list to check a slug before you request
    that route, or to build a candidate picker. The list changes only when the data
    version does.
    """
    # #330 / D070(c): derived from ec_pv at serve time, so no snapshot table and no
    # schema bump. The whole docstring above publishes on /docs, so notes stay here.
    # The index always exists, so the cache check runs first, as in list_elections.
    repo = _repo(request)
    cache_dependency(request, response)
    data = [models.CandidateListItem.model_validate(r) for r in repo.list_candidates()]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


@router.get(
    "/candidates/{slug}",
    response_model=models.Envelope[models.EcPvRow],
    responses=_NOT_FOUND_RESPONSE,
    summary=(
        "One candidate's results by state, in every election in which they received an "
        "electoral vote."
    ),
    tags=["Candidates"],
)
def get_candidate(
    slug: str,
    request: Request,
    response: Response,
    year_from: int | None = _YEAR_FROM,
    year_to: int | None = _YEAR_TO,
) -> models.Envelope[models.EcPvRow]:
    """One candidate's results by state, in each election year in which they received at
    least one electoral vote cast: their rows of the results by state that
    `/v1/elections/{year}` returns, one row per election year and state, oldest year
    first, then by state name (`state`). Each year has a row for every state in that
    year's results by state, including states whose electors cast no votes for the
    candidate (`electoral_votes` 0) and states that took no part in the election
    (`pv_status` 'not_participating', with `state_electoral_votes` 0). `{slug}` is the
    candidate's public id (`candidate_slug`); letter case does not matter.
    `/v1/candidates` lists every `candidate_slug` served, with the years each appears
    in. `year_from` and `year_to` narrow the years; a range that matches none of the
    candidate's years returns 200 with an empty `data`. `meta.count` is the number of
    rows. Years outside the popular-vote window (`meta.provenance.coverage.pv_year_min`
    to `pv_year_max`) have no popular-vote figures in this dataset; each field's
    description says when it is null, and `pv_status` on each row says whether the state
    held a popular vote. A slug that matches no candidate returns 404.
    """
    # D132: the whole docstring above publishes on /docs, so notes stay here.
    # The slug is the durable public candidate id (D006); ``candidate_id`` is never a
    # path key or a response field.
    _validate_year_range(year_from, year_to)
    repo = _repo(request)
    if not repo.candidate_exists(slug):
        raise ResourceNotFound(
            "candidate_not_found",
            models.unknown_candidate_message(slug),
        )
    cache_dependency(request, response)
    rows = repo.rows_by_candidate(slug, year_from=year_from, year_to=year_to)
    data = [models.EcPvRow.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


@router.get(
    "/elections/{year}/per-capita",
    response_model=models.Envelope[models.PerCapitaRow],
    responses=_NOT_FOUND_RESPONSE,
    summary="People per electoral vote for every state in one election.",
    tags=["Per capita"],
)
def get_election_per_capita(
    year: int,
    request: Request,
    response: Response,
    state: str | None = _STATE,
) -> models.Envelope[models.PerCapitaRow]:
    """How many people each state's electoral votes stood for in one election
    (`persons_per_electoral_vote`): one row per state, by state name (`state`),
    including a state that took no part in the election ('not_participating' on
    `/v1/elections/states`), whose `state_electoral_votes` is 0 and whose
    `persons_per_electoral_vote` is null. The `state` filter narrows the rows to one
    state; a code that matches no row returns 200 with an empty `data`. `meta.count` is
    the number of rows. The population figures come from the U.S. Census Bureau;
    `meta.provenance` names this source and its license (`census_source`,
    `census_license`). A year with no election in this dataset returns 404;
    `/v1/elections` lists the years served. For every election in one response, with
    each state's total popular vote, use `/v1/elections/states`.
    """
    # #245.
    repo = _repo(request)
    if not repo.year_exists(year):
        raise ResourceNotFound("year_not_found", _unknown_year_message(repo, year))
    cache_dependency(request, response)
    rows = repo.per_capita_by_year(year, state=state)
    data = [models.PerCapitaRow.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


@router.get(
    "/states/{usps}/per-capita",
    response_model=models.Envelope[models.PerCapitaRow],
    responses=_NOT_FOUND_RESPONSE,
    summary=(
        "People per electoral vote for one state, from its first election in this "
        "dataset to the latest."
    ),
    tags=["Per capita"],
)
def get_state_per_capita(
    usps: str,
    request: Request,
    response: Response,
    year_from: int | None = _YEAR_FROM,
    year_to: int | None = _YEAR_TO,
) -> models.Envelope[models.PerCapitaRow]:
    """How many people each of one state's electoral votes stood for, in every election
    from the state's first in this dataset to the latest (`persons_per_electoral_vote`):
    one row per election year, oldest first. `{usps}` is the state's two-letter postal
    code (`state_usps`), such as 'GA'; letter case does not matter. `year_from` and
    `year_to` narrow the years; a range that matches none of the state's years returns
    200 with an empty `data`. `meta.count` is the number of rows. In a year in which the
    state took no part in the election, its row has `state_electoral_votes` 0 and a null
    `persons_per_electoral_vote`; each field's description says when it is null. The
    population figures come from the U.S. Census Bureau; `meta.provenance` names this
    source and its license (`census_source`, `census_license`). A code that matches no
    state returns 404.
    """
    # #245.
    _validate_year_range(year_from, year_to)
    repo = _repo(request)
    if not repo.state_exists(usps):
        raise ResourceNotFound(
            "state_not_found",
            models.unknown_state_message(usps),
        )
    cache_dependency(request, response)
    rows = repo.per_capita_by_state(usps, year_from=year_from, year_to=year_to)
    data = [models.PerCapitaRow.model_validate(r) for r in rows]
    return models.Envelope(data=data, meta=_meta(repo, len(data)))


def _election_summary(
    repo: SnapshotRepository, year: int
) -> models.ElectionSummary | None:
    """The per-election hybrid summary for a year, or ``None`` if the snapshot has none.

    A missing row is rendered as a null ``election`` key rather than a 404 or a 500: the
    caller has already established the year exists, so absence here is a build gap in a
    derived table, and the fact rows and roll-up beside it are still correct. Failing
    the whole response would withhold good data over a missing derivation.
    """
    row = repo.hybrid_summary_by_year(year)
    return models.ElectionSummary.model_validate(row) if row is not None else None


def _unknown_year_message(repo: SnapshotRepository, year: int) -> str:
    """The 404 body for a year the snapshot does not contain.

    Names the **served** window, and the popular-vote sub-window separately. Before
    #139 they were the same span, so one number pair said everything; now conflating
    them would tell a reader asking for 1860 that the data stops at 1976 when in fact
    1860 is served — the coverage confusion the widening exists to remove.
    """
    m = repo.meta()
    return models.unknown_year_message(
        year, m.year_min, m.year_max, m.pv_year_min, m.pv_year_max
    )
