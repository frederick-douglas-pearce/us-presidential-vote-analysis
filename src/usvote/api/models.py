"""Pydantic response models + the shared ``{data, meta}`` envelope (E8-S3, #97).

The public surface of the API. Each snapshot column (:mod:`usvote.snapshot_schema`
``DATA_COLUMNS`` / ``ROLLUP_COLUMNS`` / ``HYBRID_SUMMARY_COLUMNS``) maps to a **field on
one of these models** whose name reads naturally to an external consumer — the
``president_*`` internal prefix (this candidate's per-state electoral votes, not "the
president's") is renamed to a clearer public name. The snapshot column is the field's
``validation_alias`` (input only), so a row keyed by snapshot columns validates directly
(``model_validate(dict(row))``) while the response serializes back under the **public
field name** (FastAPI dumps ``by_alias=True``, falling back to the field name when only
a validation alias is set).

That column↔field mapping is the single source of truth a drift guard keys off
(``tests/unit/test_api_models.py``): every ``DATA_COLUMNS`` / ``ROLLUP_COLUMNS`` /
``HYBRID_SUMMARY_COLUMNS`` entry must be a field name / validation alias on its model or
on :data:`_DROPPED_COLUMNS`, so a column added to the snapshot contract cannot silently
fail to surface.

Boundary (D028): pydantic + :mod:`usvote.snapshot_schema` only (no pandas, no DB).
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from usvote.api import provenance
from usvote.snapshot_schema import (
    CENSUS_LICENSE,
    CENSUS_SOURCE,
    CURATED_LICENSE,
    CURATED_SOURCE,
    EC_LICENSE,
    EC_SOURCE,
    SNAPSHOT_SCHEMA_VERSION,
    SnapshotMeta,
)

#: Snapshot columns intentionally **not** on any public model. Empty today (every
#: ``ec_pv`` / ``national_rollup`` / ``hybrid_summary`` / ``per_capita`` column is
#: exposed under a public name), but the drift guard reads this list, so a
#: deliberately-internal future column has an explicit home here rather than silently
#: failing the completeness assert.
_DROPPED_COLUMNS: frozenset[str] = frozenset()


def _config(*examples: dict[str, Any]) -> ConfigDict:
    """Row config that also carries the OpenAPI examples (in public field names).

    ``populate_by_name=True`` lets a snapshot row validate by ``validation_alias`` *and*
    lets an example authored in the **public** field name validate — so the examples
    Swagger renders are exactly what an external consumer sends/receives, and the
    ``test_api_models`` drift guard can ``model_validate`` each one (D004: validation is
    load-bearing).

    Variadic since #139: ``EcPvRow`` now ships two, because the modern and pre-1976
    shapes differ in every way that matters to a reader — one has popular votes, the
    other has a ``pv_status`` explaining their absence and a count status explaining a
    rejected electoral vote. One example could only show half the surface.
    """
    return ConfigDict(
        populate_by_name=True, json_schema_extra={"examples": list(examples)}
    )


# Realistic examples, authored once as module constants so the drift guard can import
# and ``model_validate`` them. The 2000 Bush/Florida observation is the canonical
# figure — the election the whole thesis is built around (lost the PV, took office).
_COVERAGE_EXAMPLE: dict[str, Any] = {
    "year_min": 1824,
    "year_max": 2024,
    "pv_year_min": 1976,
    "pv_year_max": 2024,
}

_EC_PV_ROW_EXAMPLE: dict[str, Any] = {
    "year": 2000,
    "state": "Florida",
    "state_usps": "FL",
    "candidate": "George W. Bush",
    "candidate_slug": "george-w-bush",
    "state_electoral_votes": 25,
    "electoral_votes": 25,
    "electoral_votes_counted": 25,
    "national_electoral_votes": 271,
    "national_electoral_votes_counted": 271,
    "electoral_rank": 1,
    "took_office": True,
    "electoral_count_status": "counted",
    "electoral_count_status_reason": None,
    "pv_status": "popular_vote",
    "source": "MIT",
    "party": "REPUBLICAN",
    "popular_votes": 2912790,
    "state_popular_total": 5963110,
    "reliability": "exact",
    # Beside "REPUBLICAN" above: the two party fields use two vocabularies.
    "nominating_party": "republican",
    "nominating_party_source": "NARA",
    "nominating_party_note": None,
}

# The pre-1976 shape, shown deliberately: 1872 Georgia is the row where every column
# this issue added is doing work at once — votes cast but not counted, an Archives
# sentence saying why, and a popular vote that exists but is not on this surface.
_EC_PV_PRE_1976_EXAMPLE: dict[str, Any] = {
    "year": 1872,
    "state": "Georgia",
    "state_usps": "GA",
    "candidate": "Horace Greeley",
    "candidate_slug": "horace-greeley",
    "state_electoral_votes": 11,
    "electoral_votes": 3,
    "electoral_votes_counted": 0,
    "national_electoral_votes": 3,
    "national_electoral_votes_counted": 0,
    "electoral_rank": 6,
    "took_office": False,
    "electoral_count_status": "not_counted",
    "electoral_count_status_reason": (
        "In Georgia, Greeley received 3 electoral votes for President, but these were "
        "not counted by resolution of the House."
    ),
    "pv_status": "popular_vote",
    "source": None,
    "party": None,
    "popular_votes": None,
    "state_popular_total": None,
    "reliability": None,
    # A joint nomination, a note, and a nominating party where the popular-vote party
    # is null. The note is the served value verbatim; test_api_models pins it to
    # usvote.party.TABLE1_ROW_NOTES so the example cannot drift from what ships.
    "nominating_party": "liberal_republican_democratic",
    "nominating_party_source": "NARA",
    "nominating_party_note": (
        "Greeley was nominated for President by both the Liberal Republicans and the "
        "Democrats. He died on November 29, 1872, before the electors met. After his "
        "death, electors in several states split their votes."
    ),
}

_NATIONAL_SUMMARY_EXAMPLE: dict[str, Any] = {
    "year": 2000,
    "candidate": "Albert Gore Jr.",
    "candidate_slug": "albert-gore-jr",
    "party": "DEMOCRAT",
    "national_electoral_votes": 266,
    "national_electoral_votes_counted": 266,
    "national_electoral_denominator": 538,
    "electoral_rank": 2,
    "took_office": False,
    "national_pv_votes": 50996062,
    "national_pv_denominator": 105593982,
    "ec_share_full": 0.4944,
    "pv_share": 0.4829,
    "ec_share_hybrid": 0.4944,
    "pv_coverage": 1.0,
    "hybrid_score": 0.4887,
    "nominating_party": "democratic",
    "nominating_party_source": "NARA",
    "nominating_party_note": None,
}

#: 2000 is the worked example: the popular vote and the electoral college split
#: (``pv_flip`` true) but the hybrid still follows the electoral college
#: (``hybrid_flip`` false) — exactly the distinction a consumer reading one flag would
#: miss.
_ELECTION_SUMMARY_EXAMPLE: dict[str, Any] = {
    "year": 2000,
    "electoral_denominator": 538,
    "ec_winner": "George W. Bush",
    "ec_winner_slug": "george-w-bush",
    "pv_winner": "Albert Gore Jr.",
    "pv_winner_slug": "albert-gore-jr",
    "hybrid_winner": "George W. Bush",
    "hybrid_winner_slug": "george-w-bush",
    "ec_determinative": True,
    "pv_coverage": 1.0,
    "pv_flip": True,
    "hybrid_flip": False,
    "ec_margin": 0.9294,
    "pv_margin": 0.5113,
    # (ec_margin - pv_margin) / 2: the two margins point in OPPOSITE directions here
    # (Bush leads the EC, Gore the PV), so they subtract rather than add. Corrected
    # from 0.2204 at code review — a shipped OpenAPI example that does not reconcile
    # with its own siblings teaches a consumer the wrong formula.
    "hybrid_margin": 0.2090,
    # #570: no candidate ranked below second; one DC elector did not vote.
    "electoral_votes_outside_top_two": 0,
    "electors_without_a_counted_vote": 1,
}

#: 2020 California: the 2010 census (which governs 2020 — the 2020 census first governed
#: 2024) counted 37,253,956 residents, against an allotment of 55.
_PER_CAPITA_EXAMPLE: dict[str, Any] = {
    "year": 2020,
    "state": "California",
    "state_usps": "CA",
    "governing_census_year": 2010,
    "state_electoral_votes": 55,
    "population": 37253956,
    "population_series": "resident",
    # present_day, as every row but Virginia 1824-1868 reads: the Bureau's table
    # reports on modern footprints, which only Virginia's restatement changes (D066).
    "boundary_basis": "present_day",
    "coverage": "covered",
    "persons_per_electoral_vote": 677344.6545454545,
}

# Two /v1/elections/states items (#428), values read from snapshot 37af4064: one
# inside the popular-vote window, and one legislature-chosen state before it, whose
# total is null.
_ELECTION_STATE_EXAMPLE: dict[str, Any] = {
    **_PER_CAPITA_EXAMPLE,
    "state_popular_total": 17500881,
    "pv_status": "popular_vote",
}
_ELECTION_STATE_PRE_1976_EXAMPLE: dict[str, Any] = {
    "year": 1860,
    "state": "South Carolina",
    "state_usps": "SC",
    "governing_census_year": 1850,
    "state_electoral_votes": 8,
    "population": 668507,
    "population_series": "resident",
    "boundary_basis": "present_day",
    "coverage": "covered",
    "persons_per_electoral_vote": 83563.375,
    "state_popular_total": None,
    "pv_status": "legislature_chosen",
}

# The served values for 2000 (Bush and Gore received electoral votes).
# test_api_models.test_the_year_list_examples_match_the_recorded_served_rows pins
# YearListItem's published examples to the recorded /v1/elections response
# (tests/fixtures/dashboard/v1_elections.json), so they follow a later snapshot only
# once that fixture is re-recorded.
_YEAR_LIST_EXAMPLE: dict[str, Any] = {
    "year": 2000,
    "candidate_count": 2,
    "has_popular_vote": True,
}

# Cleveland's non-consecutive terms show that ``years`` is a list of the years the
# candidate appears in, not a span. Checked against the 1824–2024 data version
# (71b777de…) when #330 shipped; not yet pinned to a recorded response.
_CANDIDATE_LIST_EXAMPLE: dict[str, Any] = {
    "candidate_slug": "grover-cleveland",
    "candidate": "Grover Cleveland",
    "years": [1884, 1888, 1892],
}

# Derive every display field from the provenance maps (not literals), so the shipped
# example can't drift from _SOURCES / _LICENSES if a name or URL is ever edited.
_EX_SRC = provenance.source_display("MIT")
_EX_LIC = provenance.license_display("CC0-1.0")
# Imported rather than re-typed, so the shipped example cannot advertise a code the
# build no longer emits (see the same note in app.py).
_EX_EC_SRC = provenance.source_display(EC_SOURCE)
_EX_EC_LIC = provenance.license_display(EC_LICENSE)
_EX_CENSUS_SRC = provenance.source_display(CENSUS_SOURCE)
_EX_CENSUS_LIC = provenance.license_display(CENSUS_LICENSE)
_EX_USGOV_SRC = provenance.source_display(CURATED_SOURCE)
_EX_USGOV_LIC = provenance.license_display(CURATED_LICENSE)

_PROVENANCE_EXAMPLE: dict[str, Any] = {
    "snapshot_version": (
        "bc6056f38fd9ed04f396a2e54a38a657994a4d8f0a8a317526e47bfb92cd33f2"
    ),
    "source": _EX_SRC.code,
    "source_name": _EX_SRC.name,
    "license": _EX_LIC.code,
    "license_url": _EX_LIC.url,
    "ec_source": _EX_EC_SRC.code,
    "ec_source_name": _EX_EC_SRC.name,
    "ec_license": _EX_EC_LIC.code,
    "ec_license_url": _EX_EC_LIC.url,
    "census_source": _EX_CENSUS_SRC.code,
    "census_source_name": _EX_CENSUS_SRC.name,
    "census_license": _EX_CENSUS_LIC.code,
    "census_license_url": _EX_CENSUS_LIC.url,
    "usgov_source": _EX_USGOV_SRC.code,
    "usgov_source_name": _EX_USGOV_SRC.name,
    "usgov_license": _EX_USGOV_LIC.code,
    "usgov_license_url": _EX_USGOV_LIC.url,
    "coverage": _COVERAGE_EXAMPLE,
    "redistributable_note": provenance.redistributable_note(
        _EX_SRC,
        _EX_LIC,
        ec_source=_EX_EC_SRC,
        ec_license=_EX_EC_LIC,
        census_source=_EX_CENSUS_SRC,
        census_license=_EX_CENSUS_LIC,
        usgov_source=_EX_USGOV_SRC,
        usgov_license=_EX_USGOV_LIC,
        pv_year_min=1976,
        pv_year_max=2024,
    ),
}

_META_EXAMPLE: dict[str, Any] = {"provenance": _PROVENANCE_EXAMPLE, "count": 2}

_SNAPSHOT_META_RESPONSE_EXAMPLE: dict[str, Any] = {
    "provenance": _PROVENANCE_EXAMPLE,
    "schema_version": SNAPSHOT_SCHEMA_VERSION,
    "row_count": 5623,
    "candidate_count": 96,
    "build_timestamp": "2026-08-10T01:05:05.969957+00:00",
}

# The 404 messages the API serves, as pure functions so `routes.py` and the example
# below share one wording (#697 review, cr.5). They live here rather than in routes.py
# because routes.py imports this module, so the example could not import from there.
# Reader-facing (ba spec keys 27–29);
# `test_each_served_404_message_is_the_approved_wording` in
# `tests/unit/test_api_published_text.py` pins each one.
def unknown_year_message(
    year: int, year_min: int, year_max: int, pv_year_min: int, pv_year_max: int
) -> str:
    """The 404 message for a year this data version does not contain."""
    return (
        f"No election for year {year} in this dataset, which covers the elections of "
        f"{year_min}–{year_max}, with popular-vote figures for "
        f"{pv_year_min}–{pv_year_max}. `/v1/elections` lists every election year "
        f"served."
    )


def unknown_state_message(usps: str) -> str:
    """The 404 message for a state code this data version does not contain."""
    return (
        f"No state with the code {usps.upper()!r} in this dataset. Use a two-letter "
        f"USPS code, such as 'GA'; letter case does not matter."
    )


def unknown_candidate_message(slug: str) -> str:
    """The 404 message for a candidate slug this data version does not contain."""
    return (
        f"No candidate with `candidate_slug` {slug.lower()!r} in this dataset. "
        f"`/v1/candidates` lists every `candidate_slug` served."
    )


_ERROR_EXAMPLE: dict[str, Any] = {
    "error": {
        "code": "year_not_found",
        "message": unknown_year_message(1800, **_COVERAGE_EXAMPLE),
    }
}


# Maintainer notes (D132: published text is for API users; notes stay in comments):
# - Public fields are renamed from the snapshot's ``ec_pv`` columns: ``president_*`` ->
#   ``electoral_*``, ``candidate_votes`` -> ``popular_votes``, ``state_total_votes`` ->
#   ``state_popular_total``, ``total_electoral_votes`` -> ``state_electoral_votes``,
#   ``count_status*`` -> ``electoral_count_status*``,
#   ``national_counted_electoral_votes`` -> ``national_electoral_votes_counted``.
# - The popular-vote fields are None wherever no redistributable popular vote exists (an
#   honest gap, never a fabricated 0); since the surface widened to 1824 that is most of
#   the table. ``pv_status`` narrows the state-level case only; an in-window candidate
#   the source does not cover stays the undifferentiated D005 gap. See
#   docs/api-snapshot.md.
# - ``electoral_rank`` and ``took_office`` are on the counted basis (D046);
#   ``took_office`` is rank 1 except in ``CONTINGENT_OFFICE_HOLDERS``
#   (usvote/transform.py).
class EcPvRow(BaseModel):
    """One candidate's electoral and popular votes in one state in one election: one row
    per `year`, `state` and `candidate_slug`.

    The popular-vote fields (`popular_votes`, `state_popular_total`, `party`, `source`
    and `reliability`) are null wherever this dataset has no popular-vote figure, which
    includes every year outside the popular-vote window
    (`meta.provenance.coverage.pv_year_min` to `pv_year_max`). A null is never a zero.
    `pv_status` says whether the state held a popular vote that year at all. Inside the
    window, a state that held one can still have a null `popular_votes` for a candidate
    the popular-vote source does not cover, such as someone no party nominated for
    President that year, whose electoral votes came only from electors who did not vote
    for their own party's nominee. No field gives a reason for that null.

    **Two electoral-vote measures, and they are not interchangeable.** `electoral_votes`
    is the electoral votes cast for this candidate in this state;
    `electoral_votes_counted` is the ones Congress counted in its final tally. They
    differ only in 1868 and 1872, and `electoral_count_status` says why.
    `electoral_rank` ranks candidates by the votes counted, not the votes cast.
    """

    model_config = _config(_EC_PV_ROW_EXAMPLE, _EC_PV_PRE_1976_EXAMPLE)

    year: int = Field(description="Election year.")
    # The canonical grain key: the grain is (year, state, candidate_slug) (D006).
    state: str = Field(description="The state's full name, such as 'Florida'.")
    state_usps: str = Field(
        description=(
            "The state's two-letter postal code, such as 'CA': the `{usps}` in "
            "`/v1/states/{usps}`."
        )
    )
    # The canonical display name (D006).
    candidate: str = Field(
        description=(
            "The candidate's name as this dataset shows it, the same in every year."
        )
    )
    # A deterministic name slug (usvote/slug.py, D006).
    candidate_slug: str = Field(
        description=(
            "The candidate's public id: the `{slug}` in `/v1/candidates/{slug}`, and "
            "the same value as `candidate_slug` elsewhere in the API."
        )
    )
    state_electoral_votes: int = Field(
        validation_alias="total_electoral_votes",
        description=(
            "The state's number of electoral votes in this election: the electors it "
            "appointed, whether or not each of them voted. Can be 0, where the state "
            "appointed no electors."
        ),
    )
    electoral_votes: int = Field(
        validation_alias="president_electoral_votes",
        description=(
            "The electoral votes cast for this candidate in this state; 0, a real "
            "zero, where none were. Congress may not have counted them all: see "
            "`electoral_votes_counted`."
        ),
    )
    electoral_votes_counted: int = Field(
        validation_alias="president_electoral_votes_counted",
        description=(
            "Of the electoral votes cast for this candidate in this state, the ones "
            "Congress counted in its final tally. They differ from `electoral_votes` "
            "only in 1868 and 1872."
        ),
    )
    # A window sum over the candidate's state rows.
    national_electoral_votes: int = Field(
        description=(
            "This candidate's electoral votes cast in all states in this election, the "
            "same on each of the candidate's rows for the year."
        )
    )
    # A window sum over the candidate's state rows (column
    # national_counted_electoral_votes).
    national_electoral_votes_counted: int = Field(
        validation_alias="national_counted_electoral_votes",
        description=(
            "Of this candidate's electoral votes cast in all states in this election, "
            "the ones Congress counted, the same on each of the candidate's rows for "
            "the year. In 1872, 300 electoral votes were cast for Ulysses S. Grant and "
            "Congress counted 286."
        ),
    )
    electoral_rank: int = Field(
        validation_alias="president_electoral_rank",
        description=(
            "This candidate's national finishing place by electoral votes counted (1 = "
            "the most). It may not follow the order of the votes cast. Candidates with "
            "the same number of votes counted share a place."
        ),
    )
    took_office: bool = Field(
        description=(
            "Whether this candidate became President for the term that followed this "
            "election. In 1824, when the House of Representatives chose the President, "
            "the candidate ranked first did not take office."
        )
    )
    electoral_count_status: str = Field(
        validation_alias="count_status",
        description=(
            "Whether Congress counted the electoral votes cast for this candidate in "
            "this state: 'counted', 'not_counted' (Congress did not count them) or "
            "'disputed' (the Senate and the House of Representatives could not agree "
            "whether to count them). 'counted' is also the value where no electoral "
            "votes were cast for this candidate in this state (`electoral_votes` is "
            "0), so it does not mean any were cast. 'not_counted' and 'disputed' occur "
            "only in 1868 and 1872, `electoral_count_status_reason` says why, and "
            "those votes are not in `electoral_votes_counted`. Never null."
        ),
    )
    electoral_count_status_reason: str | None = Field(
        default=None,
        validation_alias="count_status_reason",
        description=(
            "The National Archives' own sentence, word for word, explaining a status "
            "other than 'counted'. null when the status is 'counted'."
        ),
    )
    pv_status: str = Field(
        description=(
            "Whether this state held a popular vote for President in this election: "
            "'popular_vote' (one was held), 'legislature_chosen' (the state "
            "legislature chose the electors, so none was held), or 'not_participating' "
            "(the state took no part in the election). Never null, and the same on "
            "each of this state's rows for the year. It is a fact about the election, "
            "not about this dataset: a 'popular_vote' row can still have a null "
            "`popular_votes`, because the year is outside the popular-vote window "
            "(`meta.provenance.coverage.pv_year_min` to `pv_year_max`) or because the "
            "popular-vote source has no figure for this candidate, such as someone no "
            "party nominated for President that year, whose electoral votes came only "
            "from electors who did not vote for their own party's nominee."
        ),
    )
    source: str | None = Field(
        default=None,
        description=(
            "The code of the popular-vote source for this row's popular-vote figures, "
            "such as 'MIT': the same code as `meta.provenance.source`, which "
            "`meta.provenance.source_name` spells out. null where this row has no "
            "popular-vote figure."
        ),
    )
    party: str | None = Field(
        default=None,
        description=(
            "The candidate's party as the popular-vote source records it for this "
            "state's vote, in that source's code (for example 'REPUBLICAN'). null "
            "where that source has no figure for this candidate in this state, which "
            "includes every year outside the popular-vote window. For the party that "
            "nominated the candidate, see `nominating_party`."
        ),
    )
    popular_votes: int | None = Field(
        default=None,
        validation_alias="candidate_votes",
        description=(
            "This candidate's popular votes in this state, as the popular-vote source "
            "reports them. null where this dataset has no figure: in every year "
            "outside the popular-vote window, in a state that held no popular vote "
            "(see `pv_status`), and, inside the window, for a candidate the source "
            "does not cover, such as someone no party nominated for President that "
            "year, whose electoral votes came only from electors who did not vote for "
            "their own party's nominee. A null is never a zero."
        ),
    )
    # The source's own denominator (MIT's totalvotes; column state_total_votes).
    state_popular_total: int | None = Field(
        default=None,
        validation_alias="state_total_votes",
        description=(
            "The state's total popular vote for President in this election, as the "
            "popular-vote source named in `meta.provenance` reports it: the source's "
            "own figure for the state, not a sum of candidates' figures. It includes "
            "votes for candidates who are not in this dataset, so the `popular_votes` "
            "of this state's rows can add up to less than it. It is the same on each "
            "of this state's rows, except that it is null on a row for a candidate "
            "with no popular-vote figure in this dataset, such as someone no party "
            "nominated for President that year, whose electoral votes came only from "
            "electors who did not vote for their own party's nominee. Inside the "
            "popular-vote window, a year's values, each "
            "state included once, add up to that year's `national_pv_denominator`. "
            "null where this dataset has no total for this state that year, which "
            "includes every year outside the popular-vote window."
        ),
    )
    # The D018 enum RELIABILITY_VALUES (usvote/pv/schema.py); MIT pins 'exact'.
    reliability: str | None = Field(
        default=None,
        description=(
            "The reliability tag of the popular-vote figures on this row, such as "
            "'exact'. null where this row has no popular-vote figure."
        ),
    )
    nominating_party: str | None = Field(
        default=None,
        description=(
            "The party that nominated this candidate for President in this election, "
            "as a code such as 'republican'; the same on each of the candidate's rows "
            "for the year. A nomination by two parties at once is one code: "
            "'liberal_republican_democratic' is Horace Greeley in 1872, nominated by "
            "both the Liberal Republicans and the Democrats. In 1824 and 1828, a "
            "candidate with no nomination from a national convention or caucus, and in "
            "1836 a Whig candidate, has the party that the value's source names for "
            "them. 'no_nomination' is a recorded value: no party nominated this "
            "candidate for President that year, or the nomination was withdrawn before "
            "the electors voted. It does not mean the candidate had no party. null "
            "means only that this dataset holds no nominating-party value for this "
            "candidate in this election; it never stands for 'no_nomination'. Separate "
            "from `party`, which is the popular-vote source's party."
        ),
    )
    nominating_party_source: str | None = Field(
        default=None,
        description=(
            "Where `nominating_party`'s value comes from: 'NARA', the party the "
            "National Archives prints for the candidate elected President and for the "
            "main opponent in each election; or 'USGOV', a value from a curated row "
            "that cites other U.S. Government publications. Where a U.S. Government "
            "publication records a nominating party the National Archives does not "
            "print, as for Horace Greeley's Liberal Republican nomination in 1872, the "
            "value follows that publication and the source stays 'NARA'. null exactly "
            "where `nominating_party` is null. `meta.provenance` describes each source "
            "and its license: `ec_source` for 'NARA', `usgov_source` for 'USGOV'."
        ),
    )
    nominating_party_note: str | None = Field(
        default=None,
        description=(
            "A short statement of fact about `nominating_party` for this candidate in "
            "this election, where this dataset records one. Where `nominating_party` "
            "names a party, the note says how that value arose, such as a joint "
            "nomination or a nominee who died before the electors met. Where it is "
            "'no_nomination', the note says how the candidate came to receive "
            "electoral votes for President, such as a faithless elector's vote or "
            "votes cast after a nominee's death. Its facts come from U.S. Government "
            "publications. null means no note is recorded; it says nothing about "
            "whether `nominating_party` has a value."
        ),
    )


# Maintainer notes (D132: published text is for API users; notes stay in comments):
# - Rows come from the snapshot's ``national_rollup`` table, one per
#   (year, candidate_slug), precomputed so routes read rather than compute
#   (``snapshot.build_national_rollup`` calls ``hybrid.roll_up_national``).
# - Public fields renamed from ``national_rollup`` columns:
#   ``national_counted_electoral_votes`` -> ``national_electoral_votes_counted``,
#   ``president_electoral_rank`` -> ``electoral_rank``.
# - There is deliberately no ``pv_status`` here: a year can be mixed (1824), and one
#   invented status would flatten it. A year's null popular vote is narrowed at year
#   level, by ``coverage.pv_year_min`` and ``has_popular_vote``. An in-window
#   per-candidate null (a getter the source does not cover) is the undifferentiated
#   D005 gap. See docs/api-snapshot.md.
# - ``electoral_rank`` and ``took_office`` are on the counted basis (D046);
#   ``took_office`` is rank 1 except in ``CONTINGENT_OFFICE_HOLDERS``
#   (usvote/transform.py).
class NationalSummaryRow(BaseModel):
    """One candidate's national results in one election: one row per `year` and
    `candidate_slug`. These rows are the `summary` of `/v1/elections/{year}` and the
    `data` of `/v1/elections/{year}/summary` and `/v1/elections/summary`.

    **Two electoral-vote measures, and they are not interchangeable.**
    `national_electoral_votes` is the electoral votes cast for this candidate in all
    states; `national_electoral_votes_counted` is the ones Congress counted in its final
    tally. They differ only in 1868 and 1872. `electoral_rank` and `ec_share_full` use
    the votes counted, not the votes cast. The Electoral College fields have values for
    every year served.

    The popular-vote fields (`party`, `national_pv_votes`, `national_pv_denominator` and
    `pv_share`) and `hybrid_score`, which needs `pv_share`, are null in every year
    outside the popular-vote window (`meta.provenance.coverage.pv_year_min` to
    `pv_year_max`). A null is never a zero. Inside the window, a candidate the
    popular-vote source has no figure for in any state, such as someone no party
    nominated for President that year, whose electoral votes came only from electors who
    did not vote for their own party's nominee, still has a null `party`,
    `national_pv_votes`, `pv_share` and `hybrid_score`, and no field gives a reason for
    that null. There is no `pv_status` on these rows, because one election can include
    both kinds of state: in 1824, six states' legislatures chose their electors while
    eighteen states held a popular vote. To see whether a year has popular-vote figures
    in this dataset, use `meta.provenance.coverage` or `has_popular_vote` on
    `/v1/elections`; `pv_coverage` gives the share of the year's electors from states
    that held a popular vote; and the state rows of `/v1/elections/{year}` give each
    state's `pv_status`.
    """

    model_config = _config(_NATIONAL_SUMMARY_EXAMPLE)

    year: int = Field(description="Election year.")
    # The canonical display name (D006).
    candidate: str = Field(
        description=(
            "The candidate's name as this dataset shows it, the same in every year."
        )
    )
    # A deterministic name slug (usvote/slug.py, D006).
    candidate_slug: str = Field(
        description=(
            "The candidate's public id: the `{slug}` in `/v1/candidates/{slug}`, and "
            "the same value as `candidate_slug` elsewhere in the API."
        )
    )
    # Carried with ``first`` by ``hybrid.roll_up_national`` (the first non-null in
    # (year, state, candidate_slug) order). The redistributable surface's popular-vote
    # source is MIT alone, so there is one spelling; the hybrid frame and views resolve
    # ``party`` by ``min`` instead (``hybrid._resolved_party``).
    party: str | None = Field(
        default=None,
        description=(
            "The candidate's party as the popular-vote source records it, in that "
            "source's code (for example 'DEMOCRAT'). null where that source has no "
            "figure for this candidate that year, which includes every year outside "
            "the popular-vote window. For the party that nominated the candidate, see "
            "`nominating_party`."
        ),
    )
    # The join view's per-candidate window sum of cast votes, constant per
    # candidate-year and carried with ``first`` (snapshot.build_national_rollup).
    national_electoral_votes: int = Field(
        description=(
            "This candidate's electoral votes cast in all states in this election. "
            "Congress may not have counted them all: see "
            "`national_electoral_votes_counted`."
        )
    )
    # Column national_counted_electoral_votes.
    national_electoral_votes_counted: int = Field(
        validation_alias="national_counted_electoral_votes",
        description=(
            "Of this candidate's electoral votes cast in all states in this election, "
            "the ones Congress counted in its final tally. They differ from "
            "`national_electoral_votes` only in 1868 and 1872: in 1872, 300 electoral "
            "votes were cast for Ulysses S. Grant and Congress counted 286."
        ),
    )
    # Each state's total_electoral_votes once, not summed over joined rows
    # (hybrid.ec_denominator_by_year; D041, D046): the 12th Amendment's "whole number
    # of Electors appointed".
    national_electoral_denominator: int = Field(
        description=(
            "The number of electors appointed in this election, all states together, "
            "each state included once, whether or not each elector voted. It is the "
            "same on each candidate's row for the year, and the same figure as "
            "`electoral_denominator` in the year's three-method comparison. A "
            "candidate has an Electoral College majority when the electoral votes "
            "Congress counted for them are more than half of it. In 1872 it is 366, "
            "so the 286 electoral votes Congress counted for Ulysses S. Grant were "
            "more than the 184 a majority needed."
        )
    )
    electoral_rank: int = Field(
        validation_alias="president_electoral_rank",
        description=(
            "This candidate's national finishing place by electoral votes counted (1 = "
            "the most). It may not follow the order of `national_electoral_votes`, the "
            "votes cast. Candidates with the same number of votes counted share a "
            "place."
        ),
    )
    took_office: bool = Field(
        description=(
            "Whether this candidate became President for the term that followed this "
            "election. In 1824, when the House of Representatives chose the President, "
            "the candidate ranked first did not take office."
        )
    )
    # sum(min_count=1) of candidate_votes (hybrid.roll_up_national): NULL for a
    # candidate with no popular-vote figure in any state.
    national_pv_votes: int | None = Field(
        default=None,
        description=(
            "This candidate's popular votes across the country in this election: the "
            "candidate's `popular_votes` added up over the states where this dataset "
            "has a figure for them. null where this dataset has no popular-vote figure "
            "for this candidate in any state: in every year outside the popular-vote "
            "window, and, inside the window, for a candidate the popular-vote source "
            "does not cover, such as someone no party nominated for President that "
            "year, whose electoral votes came only from electors who did not vote for "
            "their own party's nominee. A null is never a zero."
        ),
    )
    # The source's own per-state total (state_total_votes, never a re-sum of candidate
    # rows; D017), taken as the per-state max so a no-PV candidate's NULL row never
    # drops a state, then summed over the year (hybrid.roll_up_national).
    national_pv_denominator: int | None = Field(
        default=None,
        description=(
            "The total popular vote for President across the country in this "
            "election, as the popular-vote source reports it: each state's "
            "`state_popular_total` added up, each state included once. It includes "
            "votes for candidates who are not in this dataset, so a year's "
            "`national_pv_votes` can add up to less than it. It is the base of "
            "`pv_share`, and the same on each candidate's row for the year. null in "
            "every year outside the popular-vote window."
        ),
    )

    # --- #102 / E8-S8: the per-candidate hybrid fields ------------------------
    # Policy-invariant; the only input to ec_winner and ec_determinative (D037/A, D041).
    ec_share_full: float | None = Field(
        default=None,
        description=(
            "This candidate's electoral share: `national_electoral_votes_counted` "
            "divided by `national_electoral_denominator`, a fraction from 0 to 1. "
            "Because some electors appointed may not vote, or their votes may not be "
            "counted, a year's shares can add up to less than 1. `ec_winner` (the "
            "Electoral College winner, or its leader where no candidate had a "
            "majority) and `ec_determinative` (whether a candidate's share is above "
            "0.5) are worked out from this share alone. It has a value for every year "
            "served."
        ),
    )
    pv_share: float | None = Field(
        default=None,
        description=(
            "This candidate's share of the total popular vote: `national_pv_votes` "
            "divided by `national_pv_denominator`, a fraction from 0 to 1. null where "
            "`national_pv_votes` is null: in every year outside the popular-vote "
            "window, and, inside it, for a candidate with no popular-vote figure in "
            "this dataset."
        ),
    )
    # Coverage policy (b) ``mismatched`` (D038, hybrid.apply_coverage_policy) makes it
    # equal ec_share_full; shipped separately so the D037/A guarantee (no coverage rule
    # can manufacture a majority) is checkable.
    ec_share_hybrid: float | None = Field(
        default=None,
        description=(
            "The electoral share that goes into `hybrid_score`. In this dataset it "
            "equals `ec_share_full` in every year, including years in which some "
            "states held no popular vote (`pv_coverage` below 1.0): the hybrid uses "
            "the candidate's share of all the electors appointed. It is served as its "
            "own field so that you can check this. It has a value for every year "
            "served."
        ),
    )
    # Electoral-vote-weighted (D024 §8). The snapshot value comes from the in-repo
    # absence catalog: the one intended difference from hybrid_redistributable (D053).
    pv_coverage: float | None = Field(
        default=None,
        description=(
            "The share of this year's electors appointed that came from states that "
            "held a popular vote, a fraction from 0 to 1, weighted by each state's "
            "electoral votes rather than by the number of states. It is 1.0 from 1880 "
            "on, and 0.728 in 1824, when six states' legislatures chose their "
            "electors. It is the same on each candidate's row for the year, and the "
            "same value as `pv_coverage` in the year's three-method comparison. It has "
            "a value for every year served, because it says whether popular votes were "
            "held, not whether this dataset has them."
        ),
    )
    # The D037 formula; NULL whenever pv_share is NULL (D005).
    hybrid_score: float | None = Field(
        default=None,
        description=(
            "This candidate's hybrid score: the average of `ec_share_hybrid` and "
            "`pv_share`, that is (`ec_share_hybrid` + `pv_share`) / 2. In each "
            "election, the candidate with the highest score is the hybrid winner "
            "(`hybrid_winner` in the year's three-method comparison). null where "
            "`pv_share` is null: in every year outside the popular-vote window, and, "
            "inside it, for a candidate with no popular-vote figure in this dataset."
        ),
    )
    # The nominating_party* fields are carried unchanged from the candidate's ec_pv
    # rows, constant per candidate-year (D077).
    nominating_party: str | None = Field(
        default=None,
        description=(
            "The party that nominated this candidate for President in this election, "
            "as a code such as 'democratic'; the same value as `nominating_party` on "
            "this candidate's state rows. A nomination by two parties at once is one "
            "code: 'liberal_republican_democratic' is Horace Greeley in 1872, "
            "nominated by both the Liberal Republicans and the Democrats. In 1824 and "
            "1828, a candidate with no nomination from a national convention or "
            "caucus, and in 1836 a Whig candidate, has the party that the value's "
            "source names for them. 'no_nomination' is a recorded value: no party "
            "nominated this candidate for President that year, or the nomination was "
            "withdrawn before the electors voted. It does not mean the candidate had "
            "no party. null means only that this dataset holds no nominating-party "
            "value for this candidate in this election; it never stands for "
            "'no_nomination'. Separate from `party`, which is the popular-vote "
            "source's party."
        ),
    )
    nominating_party_source: str | None = Field(
        default=None,
        description=(
            "Where `nominating_party`'s value comes from: 'NARA', the party the "
            "National Archives prints for the candidate elected President and for the "
            "main opponent in each election; or 'USGOV', a value from a curated row "
            "that cites other U.S. Government publications. Where a U.S. Government "
            "publication "
            "records a nominating party the National Archives does not print, as for "
            "Horace Greeley's Liberal Republican nomination in 1872, the value "
            "follows that publication and the source stays 'NARA'. null exactly where "
            "`nominating_party` is null. `meta.provenance` describes each source and "
            "its license: `ec_source` for 'NARA', `usgov_source` for 'USGOV'."
        ),
    )
    nominating_party_note: str | None = Field(
        default=None,
        description=(
            "A short statement of fact about `nominating_party` for this candidate in "
            "this election, where this dataset records one. Where `nominating_party` "
            "names a party, the note says how that value arose, such as a joint "
            "nomination or a nominee who died before the electors met. Where it is "
            "'no_nomination', the note says how the candidate came to receive "
            "electoral votes for President, such as a faithless elector's vote or "
            "votes cast after a nominee's death. Its facts come from U.S. Government "
            "publications. null means no note is recorded; it says nothing about "
            "whether `nominating_party` has a value."
        ),
    )


# The per-election three-method comparison (#102 / E8-S8), precomputed so a consumer
# does not re-derive a contested average from the raw columns. Rows come from the
# snapshot's ``hybrid_summary`` table. ``ec_determinative`` false (no majority, the
# House decides) is the hybrid's motivating case (D041).
class ElectionSummary(BaseModel):
    """How one election comes out under each of three methods: the Electoral College,
    the popular vote and the hybrid, the average of a candidate's electoral share and
    popular-vote share (`hybrid_score` in the national results). One object per
    election year: the `election` of `/v1/elections/{year}` and
    `/v1/elections/{year}/summary`, and each item of `elections` on
    `/v1/elections/summary`. It gives each method's winner, whether the popular vote or
    the hybrid picks a different winner from the Electoral College, each method's
    margin, whether any candidate won a majority of the electors appointed, and the
    share of electors from states that held a popular vote.
    `electoral_votes_outside_top_two` and `electors_without_a_counted_vote` are tallies
    of the election's electoral votes, not part of the comparison.

    The popular-vote and hybrid fields (`pv_winner`, `hybrid_winner`, their slugs,
    `pv_flip`, `hybrid_flip`, `pv_margin` and `hybrid_margin`) are null in every year
    outside the popular-vote window (`meta.provenance.coverage.pv_year_min` to
    `pv_year_max`). A flip there is null, never false: a method with no winner neither
    agrees nor disagrees with the Electoral College. The Electoral College fields
    (`electoral_denominator`, `ec_winner`, `ec_winner_slug`, `ec_determinative` and
    `ec_margin`) and `pv_coverage` have values for every year served.
    `electoral_votes_outside_top_two` and `electors_without_a_counted_vote` are never
    null: each is a whole number for every year served, and 0 is a real value.

    `ec_determinative` false is a recorded outcome, not a missing value: no candidate
    won a majority of the electors appointed, as in 1824, when the House of
    Representatives chose the President.
    """

    model_config = _config(_ELECTION_SUMMARY_EXAMPLE)

    year: int = Field(description="Election year.")
    # The 12th Amendment's "whole number of Electors appointed": each state's
    # allotment once, from the snapshot column ``ec_denominator`` (D041, D046).
    electoral_denominator: int | None = Field(
        default=None,
        validation_alias="ec_denominator",
        description=(
            "The number of electors appointed in this election, all states together, "
            "each state included once, whether or not each elector voted. A candidate "
            "has an Electoral College majority when the electoral votes Congress "
            "counted for them are more than half of it (see `ec_determinative`). The "
            "same figure as `national_electoral_denominator` in the year's national "
            "results (the `summary` of `/v1/elections/{year}`). It has a value "
            "for every year served."
        ),
    )
    ec_winner: str | None = Field(
        default=None,
        description=(
            "The candidate with the most electoral votes counted in this election, "
            "which is the largest `ec_share_full`. Where `ec_determinative` is true, "
            "this candidate won the Electoral College; where it is false, they only "
            "led it: in 1824 Andrew Jackson led and the House of Representatives chose "
            "John Quincy Adams. `took_office` in the year's national results says who "
            "became President. It has a value for every year served."
        ),
    )
    ec_winner_slug: str | None = Field(
        default=None,
        description=(
            "`ec_winner`'s public id: the `{slug}` in `/v1/candidates/{slug}`, and the "
            "same value as `candidate_slug` elsewhere in the API. It has a value for "
            "every year served."
        ),
    )
    pv_winner: str | None = Field(
        default=None,
        description=(
            "The candidate with the largest share of the total popular vote in this "
            "election (the largest `pv_share`), which can be less than half of it. "
            "null in every year outside the popular-vote window."
        ),
    )
    pv_winner_slug: str | None = Field(
        default=None,
        description=(
            "`pv_winner`'s public id: the `{slug}` in `/v1/candidates/{slug}`, and the "
            "same value as `candidate_slug` elsewhere in the API. null where "
            "`pv_winner` is null."
        ),
    )
    hybrid_winner: str | None = Field(
        default=None,
        description=(
            "The candidate with the highest `hybrid_score` in this election. null in "
            "every year outside the popular-vote window."
        ),
    )
    hybrid_winner_slug: str | None = Field(
        default=None,
        description=(
            "`hybrid_winner`'s public id: the `{slug}` in `/v1/candidates/{slug}`, and "
            "the same value as `candidate_slug` elsewhere in the API. null where "
            "`hybrid_winner` is null."
        ),
    )
    ec_determinative: bool | None = Field(
        default=None,
        description=(
            "Whether a candidate won a majority of the electors appointed: true when "
            "`ec_winner`'s electoral votes counted are more than half of "
            "`electoral_denominator`. Exactly half is not a majority. false is a "
            "recorded outcome, not a missing value: no candidate had a majority, as in "
            "1824, when the House of Representatives chose the President. It has a "
            "value for every year served."
        ),
    )
    pv_coverage: float | None = Field(
        default=None,
        description=(
            "The share of this year's electors appointed that came from states that "
            "held a popular vote, a fraction from 0 to 1, weighted by each state's "
            "electoral votes rather than by the number of states. It is 1.0 from 1880 "
            "on, and 0.728 in 1824, when six states' legislatures chose their "
            "electors. The same value as `pv_coverage` in the year's national results. "
            "It has a value for every year served, because it says whether "
            "popular votes were held, not whether this dataset has them."
        ),
    )
    pv_flip: bool | None = Field(
        default=None,
        description=(
            "Whether the popular vote picks a different winner from the Electoral "
            "College: true when `pv_winner` is not the same candidate as `ec_winner`, "
            "false when it is. null where `pv_winner` is null, in every year outside "
            "the popular-vote window: with no popular-vote winner there is nothing to "
            "compare, so it is never false there."
        ),
    )
    hybrid_flip: bool | None = Field(
        default=None,
        description=(
            "Whether the hybrid picks a different winner from the Electoral College: "
            "true when `hybrid_winner` is not the same candidate as `ec_winner`, false "
            "when it is. null where `hybrid_winner` is null, in every year outside the "
            "popular-vote window: with no hybrid winner there is nothing to compare, "
            "so it is never false there."
        ),
    )
    ec_margin: float | None = Field(
        default=None,
        description=(
            "How far the candidate first by `ec_share_full` was ahead of the candidate "
            "second by it, in percentage points: 2000 is 0.9294, from 271 and 266 "
            "electoral votes counted of 538 appointed. It has a value for every year "
            "served."
        ),
    )
    pv_margin: float | None = Field(
        default=None,
        description=(
            "How far the candidate first by `pv_share` was ahead of the candidate "
            "second by it, in percentage points. Each method has its own top two: in "
            "2000 this is Albert Gore Jr.'s lead over George W. Bush. null in every "
            "year outside the popular-vote window."
        ),
    )
    hybrid_margin: float | None = Field(
        default=None,
        description=(
            "How far the candidate first by `hybrid_score` was ahead of the candidate "
            "second by it, in percentage points. null in every year outside the "
            "popular-vote window."
        ),
    )
    # --- #570: appended, never inserted. Wording: ba spec for #570 (plan gate);
    # restyled by the #695 ba spec (backticks, lower case).
    electoral_votes_outside_top_two: int = Field(
        description=(
            "Electoral votes cast this year for candidates ranked below second: the "
            "sum of `national_electoral_votes` over every candidate whose "
            "`electoral_rank` is 3 or more. The top two are ranks 1 and 2. "
            "`electoral_rank` orders candidates by electoral votes counted, but this "
            "sum adds votes cast, so a candidate whose votes Congress did not count "
            "can rank below second and still add to it: 1872 is 24, including Horace "
            "Greeley's 3 votes cast, none of them counted. Candidates with equal "
            "counted totals share a rank, so ranks 1 and 2 can hold more than two "
            "candidates. 0 when every candidate who received electoral votes ranks "
            "first or second."
        ),
    )
    electors_without_a_counted_vote: int = Field(
        description=(
            "Electors appointed this year whose vote is not in Congress's count: "
            "`electoral_denominator` minus the year's electoral votes counted "
            "(`national_electoral_votes_counted`, added up over the year's "
            "candidates). It includes both kinds: votes never cast, where an appointed "
            "elector did not vote (2000 is 1, in the District of Columbia), and votes "
            "cast but not counted, whose `electoral_count_status` on the year's state "
            "rows is 'not_counted' or 'disputed' (1868 is 9; 1872 is 17). It is "
            "therefore not the number of 'not_counted' votes, which are only part of "
            "the second kind. 0 when every appointed elector's vote was counted."
        ),
    )


# Persons per electoral vote for one (year, state) (#245 / D069). Read from the
# snapshot's ``per_capita`` table, which is the warehouse view
# ``dwh.election_per_capita`` (#184) carried to the public surface. There is no status
# field because none is needed: both null causes are readable off the row.
class PerCapitaRow(BaseModel):
    """How many people each of one state's electoral votes stood for in one election:
    one row per `year` and `state`. `persons_per_electoral_vote` is the state's
    `population`, from the census in `governing_census_year`, divided by
    `state_electoral_votes`, the electors the state appointed. These rows are the `data`
    of `/v1/elections/{year}/per-capita` and `/v1/states/{usps}/per-capita`. The
    population figures come from the U.S. Census Bureau; `meta.provenance` names this
    source and its license (`census_source`, `census_license`).

    Where `persons_per_electoral_vote` is null, the row says why. Either `population` is
    null and `coverage` is 'no_governing_figure': there is no census figure for the
    state, which happens once, for Texas in 1848, because Texas was not part of the
    United States at the 1840 census. Or `state_electoral_votes` is 0: the state took no
    part in the election and appointed no electors, as for eleven states in 1864 and
    three in 1868. Those states have rows too.
    """

    model_config = _config(_PER_CAPITA_EXAMPLE)

    year: int = Field(description="Election year.")
    state: str = Field(description="The state's full name, such as 'Florida'.")
    state_usps: str = Field(
        description=(
            "The state's two-letter postal code, such as 'CA': the `{usps}` in "
            "`/v1/states/{usps}`."
        ),
    )
    # ``usvote.apportionment.GOVERNING_CENSUS_BY_ELECTION``; the rule and its checks
    # are in docs/governing-census.md (#356).
    governing_census_year: int = Field(
        description=(
            "The year of the census whose population figure this row uses: the census "
            "used for the latest redistribution of House seats among the states made "
            "before this election. That is not always the census nearest the election: "
            "2020 reads 2010, because the House seats from the 2020 census were "
            "redistributed in 2021, after the 2020 election; and 1924 and 1928 read "
            "1910, because Congress did not redistribute House seats after the 1920 "
            "census. Nor is it always the census the sitting House was elected under: "
            "1912 reads 1910, although the House sitting at the November 1912 election "
            "was still the one elected on the 1900 census's seats. It has a value on "
            "every row, including the one with a null `population`. The sources for "
            "these years, and the rows where this census did not set the state's "
            "electoral votes, are at "
            "<https://github.com/frederick-douglas-pearce/us-presidential-vote-analysis/blob/main/docs/governing-census.md>."
        ),
    )
    # Snapshot column ``total_electoral_votes`` (the appointed allotment).
    state_electoral_votes: int = Field(
        validation_alias="total_electoral_votes",
        description=(
            "The state's number of electoral votes in this election: the electors it "
            "appointed, whether or not each of them voted. Can be 0, where the state "
            "appointed no electors. It is what `persons_per_electoral_vote` divides "
            "by, and the same value as `state_electoral_votes` on this state's rows on "
            "`/v1/elections/{year}`."
        ),
    )
    population: int | None = Field(
        default=None,
        description=(
            "The state's resident population in the census of `governing_census_year`, "
            "for the borders `boundary_basis` names. null where there is no census "
            "figure for this state in this election (`coverage` is "
            "'no_governing_figure'), which is only Texas in 1848. A null is never a "
            "zero."
        ),
    )
    population_series: str | None = Field(
        default=None,
        description=(
            "Which population figure `population` is: 'resident', the state's resident "
            "population, the only value. null exactly where `population` is null."
        ),
    )
    boundary_basis: str = Field(
        description=(
            "Which borders `population` describes: 'at_election' (the state's borders "
            "when this election was held) or 'present_day' (the state as the U.S. "
            "Census Bureau's table reports it today; this dataset does not say those "
            "borders match the ones at this election)."
        ),
    )
    coverage: str = Field(
        description=(
            "Whether this row has a census population figure: 'covered' (it has one, "
            "in `population`) or 'no_governing_figure' (there is no census figure for "
            "this state in this election, so `population` and "
            "`persons_per_electoral_vote` are null). 'no_governing_figure' occurs "
            "once: Texas in 1848, because Texas was not part of the United States at "
            "the 1840 census. Never null. Not the same as `meta.provenance.coverage`, "
            "which gives the years this dataset covers."
        ),
    )
    # ``usvote.snapshot.build_per_capita_table`` refuses any ratio other than
    # population / total_electoral_votes (np.isclose, rtol=1e-12)
    # (test_snapshot.py::test_a_ratio_that_drifted_from_its_operands_fails_loud).
    persons_per_electoral_vote: float | None = Field(
        default=None,
        description=(
            "How many people each of the state's electoral votes stood for in this "
            "election: `population` divided by `state_electoral_votes`, not rounded. "
            "null where `population` is null or `state_electoral_votes` is 0; never 0 "
            "and never infinite."
        ),
    )


# #428 / D098: the /v1/elections/states row. A subclass, so the PerCapitaRow fields have
# one definition and one description on both routes. The two added fields come from
# ec_pv grouped to (year, state) (SnapshotRepository.state_rows_all): the state's one
# non-null total, and its one pv_status. The docstring below publishes on /docs.
class ElectionStateRow(PerCapitaRow):
    """One state in one election year: every field `/v1/elections/{year}/per-capita`
    serves for it, with the same values, plus the state's total popular vote
    (`state_popular_total`) and whether it held a popular vote (`pv_status`).
    """

    model_config = _config(_ELECTION_STATE_EXAMPLE, _ELECTION_STATE_PRE_1976_EXAMPLE)

    state_popular_total: int | None = Field(
        default=None,
        validation_alias="state_total_votes",
        description=(
            "The total votes for President in this state in this election, as the "
            "popular-vote source named in `meta.provenance` reports them. It includes "
            "votes for candidates who are not in this dataset, so the `popular_votes` "
            "of this state's candidates on `/v1/elections/{year}` can add up to less "
            "than it. There, the same total repeats on this state's candidate rows, "
            "and is null on a row for a candidate with no popular-vote figure in this "
            "dataset, such as someone no party nominated for President that year, "
            "whose electoral votes came only from electors who did not vote for their "
            "own party's nominee. Inside the popular-vote "
            "window, a year's values add up to that year's `national_pv_denominator`. "
            "null where this dataset has no total for this state that year, which "
            "includes every year outside the popular-vote window "
            "(`meta.provenance.coverage.pv_year_min` to `pv_year_max`)."
        ),
    )
    pv_status: str = Field(
        description=(
            "Whether this state held a popular vote for President in this election: "
            "'popular_vote' (one was held), 'legislature_chosen' (the state "
            "legislature chose the electors, so none was held), or "
            "'not_participating' (the state took no part in the election). Never "
            "null. It is a fact about the election, not about this dataset: a "
            "'popular_vote' state has a null `state_popular_total` in every year "
            "outside the popular-vote window. The same value as `pv_status` on each "
            "of this state's rows on `/v1/elections/{year}`."
        ),
    )


class YearListItem(BaseModel):
    """One item of `/v1/elections`: an election year in this dataset, how many
    candidates received electoral votes in it, and whether this dataset has popular-vote
    figures for it."""

    model_config = _config(_YEAR_LIST_EXAMPLE)

    year: int = Field(description="An election year in the data.")
    candidate_count: int = Field(
        description=(
            "Number of candidates who received at least one electoral vote cast in "
            "this election, including any whose electoral votes Congress did not "
            "count, such as Horace Greeley in 1872. Candidates who received popular "
            "votes only are not in this dataset."
        )
    )
    has_popular_vote: bool = Field(
        description=(
            "Whether this dataset has popular-vote figures for this election year. "
            "False for every year outside the popular-vote window "
            "(`meta.provenance.coverage.pv_year_min` to `pv_year_max`); that year's "
            "Electoral College results are still served. It does not say whether a "
            "popular vote was held: `pv_status` on each row of `/v1/elections/{year}` "
            "says that. Use it to find the years with popular-vote figures without "
            "requesting each year."
        )
    )


# One item of ``GET /v1/candidates`` (#330), derived from ``ec_pv`` at serve time by
# ``SnapshotRepository.list_candidates``. The class docstring is the schema description
# on /docs in full, so developer notes live here, not in it.
class CandidateListItem(BaseModel):
    """One candidate in this dataset: public id, name, and the election years they
    appear in."""

    model_config = _config(_CANDIDATE_LIST_EXAMPLE)

    candidate_slug: str = Field(
        description=(
            "The candidate's public id: the `{slug}` in `/v1/candidates/{slug}`, and "
            "the same value as `candidate_slug` elsewhere in the API."
        )
    )
    candidate: str = Field(
        description=(
            "The candidate's name as this dataset shows it, the same in every year."
        )
    )
    years: list[int] = Field(
        description=(
            "The election years in which this candidate received at least one "
            "electoral vote cast, oldest first; never empty. They are the years "
            "`/v1/candidates/{slug}` returns rows for. Votes cast decide which years "
            "appear, so Horace Greeley's list includes 1872, when Congress did not "
            "count his electoral votes."
        )
    )


# The class docstring publishes on /docs, so maintainer notes stay here (D132). Two
# windows, because they genuinely differ. ``year_min``/``year_max`` is everything the
# snapshot serves; ``pv_year_min``/``pv_year_max`` is the narrower span that also
# carries popular votes. Stating both in the docstring below is what stops a reader
# inferring coverage from a field of nulls — the mistake this whole surface is built to
# make impossible.
class Coverage(BaseModel):
    """The election years this dataset covers, as two spans, because they differ.
    `year_min` to `year_max` spans the election years served, each with its Electoral
    College results. `pv_year_min` to `pv_year_max` is the popular-vote window: the
    narrower span of years that also have popular-vote figures. Both describe this data
    version, not a promise about later ones. Read the years here rather than inferring
    them from null popular-vote figures, which also occur inside the window."""

    year_min: int = Field(description="Earliest election year in this dataset.")
    year_max: int = Field(description="Latest election year in this dataset.")
    pv_year_min: int = Field(
        description="Earliest election year with popular-vote figures in this dataset."
    )
    pv_year_max: int = Field(
        description="Latest election year with popular-vote figures in this dataset."
    )


# The class docstring publishes on /docs as this schema's description, so it is written
# for API users only (D132); notes for maintainers stay in this comment.
# - The raw codes and ``coverage`` / ``snapshot_version`` are read straight from the
#   snapshot metadata (E8-S1) so they can't drift from what was actually built; the
#   human ``*_name`` / ``*_url`` / ``redistributable_note`` are the presentation of
#   those codes (:mod:`usvote.api.provenance`), built from code at serve time, so a
#   code-only deploy can change them under an unchanged ``snapshot_version``
#   (D132(f)). The note makes the D030 redistributable boundary explicit: MIT (CC0),
#   the National Archives, the Census Bureau and other U.S. Government publications
#   (all public domain), UCSB excluded.
# - Four provenances, because the surface has four. The first two arrived with #139
#   (D048): ``source`` / ``license`` describe the popular-vote data and keep their
#   original unprefixed names for backward compatibility; ``ec_source`` / ``ec_license``
#   describe the electoral-college data. Before the window widened the distinction was
#   invisible (every served row had MIT popular vote attached); now most of the table is
#   pre-1976, where the only data is the Archives'.
# - A third since #245 (D069): ``census_*`` describe the per-capita population figures,
#   which come from the Census Bureau and appear only on the per-capita routes. Carried
#   on every response, as ``ec_*`` is on popular-vote-only ones, so the block describes
#   the whole snapshot rather than varying by route.
# - A fourth, ``usgov_*``: the source and license of nominating-party values cited from
#   U.S. Government publications other than the National Archives; their rows carry
#   ``nominating_party_source`` 'USGOV'. A value the National Archives prints carries
#   'NARA' and is described by ``ec_*``.
class Provenance(BaseModel):
    """Where the data comes from, its licenses and the years it covers. Every successful
    `/v1` data response carries it as `meta.provenance`, and `/v1/meta` returns it as
    `provenance`.

    It names four sources, each with a code, a name, a license code and a link to that
    license: the Electoral College results (`ec_source`, `ec_source_name`, `ec_license`,
    `ec_license_url`); the popular-vote figures (`source`, `source_name`, `license`,
    `license_url`); the population figures behind people per electoral vote
    (`census_source`, `census_source_name`, `census_license`, `census_license_url`); and
    nominating parties cited from U.S. Government publications other than the National
    Archives (`usgov_source`, `usgov_source_name`, `usgov_license`,
    `usgov_license_url`). A row's `nominating_party_source` says which source its
    `nominating_party` comes from: `NARA`, the Electoral College source, or `USGOV`. The
    license code `US-PD` means public domain, as a work of the U.S. Government.
    `coverage` gives the years covered, `redistributable_note` describes the sources in
    words, and `snapshot_version` is the data version.
    """

    model_config = _config(_PROVENANCE_EXAMPLE)

    # Content-hash snapshot version; cache.py serves it, quoted, as the ETag.
    snapshot_version: str = Field(
        description=(
            "The data version: an identifier computed from the data served, so serving "
            "the same data keeps the same version. It is also the value of the `ETag` "
            "header on every successful `/v1` response, inside its quotes. The names, "
            "license links and `redistributable_note` in this object are not part of "
            "it, and can change while it stays the same."
        )
    )
    source: str = Field(
        description=(
            "Code for the source of the popular-vote figures, for example `MIT`."
        )
    )
    source_name: str = Field(
        description="The name of that source, for example `MIT Election Lab`."
    )
    license: str = Field(
        description=(
            "Code for the license the popular-vote figures are published under, for "
            "example `CC0-1.0`."
        )
    )
    license_url: str = Field(description="Link to a page describing that license.")
    ec_source: str = Field(
        description=(
            "Code for the source of the Electoral College results, which also supplies "
            "the nominating parties marked `NARA` in `nominating_party_source`; for "
            "example `NARA`."
        )
    )
    ec_source_name: str = Field(
        description=(
            "The name of that source, for example `U.S. National Archives and Records "
            "Administration`."
        )
    )
    ec_license: str = Field(
        description=(
            "Code for the license of the Electoral College results and of the "
            "nominating parties marked `NARA`, for example `US-PD`."
        )
    )
    ec_license_url: str = Field(description="Link to a page describing that license.")
    census_source: str = Field(
        description=(
            "Code for the source of the population figures behind people per electoral "
            "vote, for example `USCB`."
        )
    )
    census_source_name: str = Field(
        description="The name of that source, for example `U.S. Census Bureau`."
    )
    census_license: str = Field(
        description=(
            "Code for the license of those population figures, for example `US-PD`."
        )
    )
    census_license_url: str = Field(
        description="Link to a page describing that license."
    )
    usgov_source: str = Field(
        description=(
            "Code for the source of the nominating parties cited from U.S. Government "
            "publications other than the National Archives: `USGOV`, the value "
            "`nominating_party_source` carries for them."
        )
    )
    usgov_source_name: str = Field(
        description=(
            "The name of that source, for example `U.S. Government publications`."
        )
    )
    usgov_license: str = Field(
        description=(
            "Code for the license of those nominating parties, for example `US-PD`."
        )
    )
    usgov_license_url: str = Field(
        description="Link to a page describing that license."
    )
    coverage: Coverage = Field(
        description=(
            "The election years this dataset covers: every year served, and the "
            "narrower span with popular-vote figures."
        )
    )
    redistributable_note: str = Field(
        description=(
            "Where each kind of figure comes from and under which license, in "
            "sentences for people to read, including which years have popular-vote "
            "figures and what this dataset does not include."
        )
    )

    @classmethod
    def from_snapshot_meta(cls, meta: SnapshotMeta) -> Provenance:
        """Build from snapshot metadata, resolving the code → display mappings.

        Raises :class:`usvote.api.provenance.UnknownProvenanceCode` if the snapshot's
        source/license code has no public display — a new source must be mapped, never
        silently blanked.
        """
        src = provenance.source_display(meta.source)
        lic = provenance.license_display(meta.license)
        ec_src = provenance.source_display(meta.ec_source)
        ec_lic = provenance.license_display(meta.ec_license)
        census_src = provenance.source_display(meta.census_source)
        census_lic = provenance.license_display(meta.census_license)
        usgov_src = provenance.source_display(meta.usgov_source)
        usgov_lic = provenance.license_display(meta.usgov_license)
        return cls(
            snapshot_version=meta.snapshot_version,
            source=src.code,
            source_name=src.name,
            license=lic.code,
            license_url=lic.url,
            ec_source=ec_src.code,
            ec_source_name=ec_src.name,
            ec_license=ec_lic.code,
            ec_license_url=ec_lic.url,
            census_source=census_src.code,
            census_source_name=census_src.name,
            census_license=census_lic.code,
            census_license_url=census_lic.url,
            usgov_source=usgov_src.code,
            usgov_source_name=usgov_src.name,
            usgov_license=usgov_lic.code,
            usgov_license_url=usgov_lic.url,
            coverage=Coverage(
                year_min=meta.year_min,
                year_max=meta.year_max,
                pv_year_min=meta.pv_year_min,
                pv_year_max=meta.pv_year_max,
            ),
            redistributable_note=provenance.redistributable_note(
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


# The class docstring publishes on /docs, so maintainer notes stay here (D132).
# ``provenance`` is snapshot-scoped (the same on every response); ``count`` is
# response-scoped and is always ``len(data)`` for the response it accompanies — for an
# election detail response the sibling ``summary`` list is **not** counted.
class Meta(BaseModel):
    """The `meta` object of every successful `/v1` data response. `provenance` says
    where the data comes from. `count` is the number of items in this response's
    `data`; it leaves out any other list beside `data`, such as `summary` on
    `/v1/elections/{year}` or `elections` on `/v1/elections/summary`."""

    model_config = _config(_META_EXAMPLE)

    provenance: Provenance = Field(
        description=(
            "Where the data comes from, its licenses and the years it covers."
        )
    )
    count: int = Field(description="Number of items in this response's `data` array.")


# The class docstring publishes on /docs, so maintainer notes stay here (D132). The
# ``GET /v1/meta`` payload: ``provenance`` is the same block that rides in every
# response envelope's ``meta``; the remaining fields are operational (schema version,
# row/candidate counts, the informational build timestamp) — useful when inspecting the
# served snapshot.
class SnapshotMetaResponse(BaseModel):
    """What `/v1/meta` returns: where the data comes from (`provenance`), and details of
    the data being served: `schema_version`, `row_count`, `candidate_count` and
    `build_timestamp`."""

    model_config = ConfigDict(
        json_schema_extra={"examples": [_SNAPSHOT_META_RESPONSE_EXAMPLE]}
    )

    provenance: Provenance = Field(
        description=(
            "Where the data comes from, its licenses and the years it covers: the "
            "object every data response also carries as `meta.provenance`."
        )
    )
    # Snapshot serving-contract schema version.
    schema_version: int = Field(
        description=(
            "Version number of how the data behind this API is laid out and how its "
            "national results are worked out from it. It changes when either changes, "
            "and each change also gives a new data version (`snapshot_version`). It is "
            "not the data version itself, and not the API's version (`/v1`)."
        )
    )
    # Number of `ec_pv` fact rows in the snapshot.
    row_count: int = Field(
        description=(
            "Number of rows of results by state in this data version, across every "
            "year served: one per `year`, `state` and `candidate_slug`, the rows "
            "`/v1/elections/{year}`, `/v1/states/{usps}` and `/v1/candidates/{slug}` "
            "return as `data`."
        )
    )
    candidate_count: int = Field(
        description=(
            "Number of distinct candidates across every year served, each listed once "
            "however many elections they appear in. A candidate is someone who "
            "received at least one electoral vote cast in some election; candidates "
            "who received popular votes only are not in the dataset."
        )
    )
    build_timestamp: str = Field(
        description=(
            "When the data being served was built (an ISO 8601 time). For information "
            "only: it is not part of `snapshot_version`, which every successful `/v1` "
            "response, `/v1/meta` included, carries as its `ETag` header, so "
            "rebuilding the same data changes neither."
        )
    )


T = TypeVar("T")


# The standard ``{data, meta}`` response wrapper for a list payload. Its docstring does
# not publish today (the generic subclasses carry no description), but it is written for
# API users in case a later Pydantic version publishes it.
class Envelope(BaseModel, Generic[T]):
    """A list response: `data`, the items, and `meta`, which says where they come from
    and how many there are."""

    data: list[T]
    meta: Meta


# The class docstring publishes on /docs as this schema's description, so it is written
# for API users only (D132); notes for maintainers stay in this comment. Shape from #97
# (AC point 2); `election` from #102. `election` is a sibling key rather than a new
# endpoint, and rather than a field repeated on every `summary` row: its grain is the
# year, so hanging it off each candidate would repeat one answer N times and invite
# grouping by the wrong key. ``election`` is nullable so a snapshot missing the summary
# for a year still serves its fact rows instead of failing the whole response.
class ElectionResponse(BaseModel):
    """One election: its results by state and its national results.

    `data` carries the results by state, one row per state and candidate; `summary`
    carries the national results, one row per candidate; `election` carries the
    three-method comparison. `meta.count` is the number of rows in `data` only.

    `election` is null when this data version has no three-method comparison for the
    year; `data` and `summary` are still served.
    """

    data: list[EcPvRow]
    summary: list[NationalSummaryRow]
    election: ElectionSummary | None = None
    meta: Meta


# The class docstring publishes on /docs, so maintainer notes stay here (D132). The
# year-summary endpoint's envelope: roll-up rows + the per-election object. A dedicated
# model rather than :class:`Envelope`, because the generic envelope is ``{data, meta}``
# and has no home for a singleton — and widening ``Envelope`` itself would put an
# ``election`` key on the state and candidate responses, where there is no single
# election to summarize.
class ElectionSummaryResponse(BaseModel):
    """One election year's national results (`data`) and three-method comparison
    (`election`), as `/v1/elections/{year}/summary` returns them. `meta.count` is the
    number of rows in `data`. `election` is null when this data version has no
    three-method comparison for the year; `data` is still served."""

    data: list[NationalSummaryRow]
    election: ElectionSummary | None = None
    meta: Meta


# A dedicated model for /v1/elections/summary (#431, D094) rather than a widened
# ElectionSummaryResponse: that model's singular `election` is one object, and this
# route needs a list of them beside the rows. It reuses the two row models unchanged,
# so the public field names and their model↔column drift guard come with them. The class
# docstring and the two field descriptions publish on /docs (ba spec, #431), so design
# notes stay in this comment; the three state the same order and grain and change
# together.
class AllElectionsSummaryResponse(BaseModel):
    """Every election year's national results (`data`) and three-method comparison
    (`elections`), as `/v1/elections/summary` returns them."""

    data: list[NationalSummaryRow] = Field(
        description=(
            "One item per candidate per election year: that candidate's national "
            "results. Oldest year first, then by `electoral_rank` within a year, then "
            "by `candidate_slug` where candidates share a rank. `meta.count` is the "
            "number of these items."
        )
    )
    elections: list[ElectionSummary] = Field(
        description=(
            "One item per election year, oldest first: that year's three-method "
            "comparison, the same object `/v1/elections/{year}/summary` returns as "
            "`election`. `elections` has exactly one item for each year in `data`. Not "
            "included in `meta.count`."
        )
    )
    meta: Meta


class ErrorDetail(BaseModel):
    """What went wrong: `code` for programs, `message` for people."""

    code: str = Field(
        description=(
            "A code naming the kind of error, for a program to test: `year_not_found`, "
            "`state_not_found` or `candidate_not_found`."
        )
    )
    message: str = Field(
        description=(
            "An explanation for a person to read. Its wording can change, so test "
            "`code`, not the message."
        )
    )


# The class docstring publishes on /docs (D132). Maintainer note: the typed 404 body,
# never a stack trace; the 403 from origin_guard.py mirrors its shape but is not built
# from it. That 403 is meant for requests sent straight to the origin, but the public
# address gets it too when the Worker's secret does not match (deploy-cloud-run.md §4).
class ErrorBody(BaseModel):
    """The body of a 404 response when the path names a year, state or candidate that is
    not in this dataset: an `error` object with a `code` and a `message`. A 422
    response, for a path or query value that is not valid (such as a year that is not a
    number, or a `year_from` later than `year_to`), has a `detail` field instead, and so
    does a 404 response for a path the API does not serve, such as one ending in a
    slash."""

    model_config = ConfigDict(json_schema_extra={"examples": [_ERROR_EXAMPLE]})

    error: ErrorDetail
