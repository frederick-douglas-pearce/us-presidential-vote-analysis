"""Unit tests for :mod:`usvote.spine` — the EC-spine DB readers (#37, #803).

Offline. The three readers are the DB seam a popular-vote stage uses to derive facts
from the loaded EC star schema; the real ``SELECT`` against Postgres runs in the ``#37``
integration test for the first two and in ``tests/integration/test_spine_state_votes.py``
for :func:`read_ec_state_votes`. Here ``select_query_to_df`` is stubbed to capture the
SQL each reader builds and to return a canned result, so the tests pin what the readers
exist for: the ``is_total`` bool cast the roster derivation requires, the
``WHERE is_total`` getter grain (one row per candidate, not per state), the per-state
grain of :func:`read_ec_state_votes`, and the year narrowing. :func:`ev_recipients`, the
pure shaping of the third reader's frame, is tested on hand-written frames.
"""

from __future__ import annotations

import pandas as pd
import pytest

from tests._helpers import RecordingConnection, make_dbc
from usvote.spine import (
    EC_GETTERS_COLUMNS,
    EC_PARTICIPATION_COLUMNS,
    EC_STATE_VOTES_COLUMNS,
    ev_recipients,
    read_ec_getters,
    read_ec_participation,
    read_ec_state_votes,
)


class StubDBC:
    """A ``DBC`` whose ``select_query_to_df`` records the SQL and returns a canned frame.

    ``select_query_to_df`` routes through ``pandas.read_sql``, which the recording fake
    connection cannot serve, so the spine readers are tested by stubbing that one method
    — the SQL string and the post-read reshaping are what these tests care about.
    """

    def __init__(self, result: pd.DataFrame) -> None:
        self._dbc = make_dbc(RecordingConnection())
        self._result = result
        self.queries: list[str] = []

    def select_query_to_df(self, query: str, close: bool = False) -> pd.DataFrame:
        self.queries.append(query)
        return self._result.copy()

    def __getattr__(self, name: str) -> object:
        return getattr(self._dbc, name)


# --- read_ec_participation --------------------------------------------------


def test_participation_returns_the_roster_columns() -> None:
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876, 1876],
            "state": ["Alabama", None],
            "is_total": [False, True],
            "total_electoral_votes": [10, 369],
        })
    )
    out = read_ec_participation(stub)  # type: ignore[arg-type]
    assert list(out.columns) == list(EC_PARTICIPATION_COLUMNS)


def test_participation_coerces_int_is_total_to_bool() -> None:
    # A 0/1-int is_total (which _assert_participation_shape rejects) is coerced to real
    # bool here, so a driver handing back ints still yields a valid participation frame.
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876, 1876],
            "state": ["Alabama", None],
            "is_total": [0, 1],
            "total_electoral_votes": [10, 369],
        })
    )
    out = read_ec_participation(stub)  # type: ignore[arg-type]
    assert out["is_total"].dtype == bool
    assert out["is_total"].tolist() == [False, True]


def test_participation_leaves_string_is_total_uncoerced_for_the_guard() -> None:
    # The footgun a blanket .astype(bool) would introduce: 't'/'f' strings are truthy,
    # so it would map every row to True (all rows treated as totals). The seam must
    # leave a non-integer is_total untouched so _assert_participation_shape rejects it
    # loudly instead — NOT silently coerce it to all-True.
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876, 1876],
            "state": ["Alabama", None],
            "is_total": ["f", "t"],
            "total_electoral_votes": [10, 369],
        })
    )
    out = read_ec_participation(stub)  # type: ignore[arg-type]
    assert out["is_total"].tolist() == ["f", "t"]


def test_participation_empty_years_emits_always_false_not_invalid_in() -> None:
    # An empty (non-None) year set means "no in-scope years": the query must be valid
    # SQL returning nothing (WHERE FALSE), never the invalid `year IN ()`.
    stub = StubDBC(
        pd.DataFrame({
            "year": [], "state": [], "is_total": [], "total_electoral_votes": [],
        })
    )
    read_ec_participation(stub, years=set())  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE FALSE" in query
    assert "IN ()" not in query


def test_participation_year_filter_is_inlined() -> None:
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876], "state": ["Alabama"],
            "is_total": [False], "total_electoral_votes": [10],
        })
    )
    read_ec_participation(stub, years={1876, 1824})  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE year IN (1824, 1876)" in query


def test_participation_no_year_filter_omits_where() -> None:
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876], "state": ["Alabama"],
            "is_total": [False], "total_electoral_votes": [10],
        })
    )
    read_ec_participation(stub)  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE" not in query


# --- read_ec_getters --------------------------------------------------------


def test_getters_returns_the_getter_columns() -> None:
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876, 1876],
            "candidate": ["Rutherford B. Hayes", "Samuel J. Tilden"],
            "president_electoral_votes": [185, 184],
        })
    )
    out = read_ec_getters(stub)  # type: ignore[arg-type]
    assert list(out.columns) == list(EC_GETTERS_COLUMNS)


def test_getters_filters_to_totals_rows_for_one_row_per_candidate() -> None:
    # The national EV total sits on each candidate's is_total row; filtering to it is
    # what makes the grain one row per (year, candidate) rather than one per state.
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876], "candidate": ["Rutherford B. Hayes"],
            "president_electoral_votes": [185],
        })
    )
    read_ec_getters(stub)  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE v.is_total" in query
    assert "JOIN dwh.candidate" in query


def test_getters_year_filter_uses_and_not_a_second_where() -> None:
    # The is_total predicate already occupies WHERE, so the year narrowing must be an
    # AND — a second WHERE would be invalid SQL.
    stub = StubDBC(
        pd.DataFrame({
            "year": [1876], "candidate": ["Rutherford B. Hayes"],
            "president_electoral_votes": [185],
        })
    )
    read_ec_getters(stub, years={1876})  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE v.is_total AND v.year IN (1876)" in query
    assert query.count("WHERE") == 1


def test_getters_empty_years_emits_always_false_not_invalid_in() -> None:
    # Same empty-scope guard on the getter side: an always-false AND, never `IN ()`.
    stub = StubDBC(
        pd.DataFrame({
            "year": [], "candidate": [], "president_electoral_votes": [],
        })
    )
    read_ec_getters(stub, years=set())  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE v.is_total AND FALSE" in query
    assert "IN ()" not in query


# --- read_ec_state_votes and ev_recipients (#803) ---------------------------


def _state_votes(**columns: list[object]) -> pd.DataFrame:
    """A frame in a scrambled column order, so the reader's reordering is tested."""
    base: dict[str, list[object]] = {
        "president_electoral_votes_counted": [10],
        "candidate": ["Rutherford B. Hayes"],
        "state": ["Alabama"],
        "president_electoral_votes": [10],
        "year": [1876],
    }
    return pd.DataFrame({**base, **columns})


def test_state_votes_returns_the_state_votes_columns_in_order() -> None:
    out = read_ec_state_votes(StubDBC(_state_votes()))  # type: ignore[arg-type]
    assert list(out.columns) == [
        "year",
        "state",
        "candidate",
        "president_electoral_votes",
        "president_electoral_votes_counted",
    ]
    assert list(out.columns) == list(EC_STATE_VOTES_COLUMNS)


def test_state_votes_reads_state_rows_joined_to_the_candidate_name() -> None:
    stub = StubDBC(_state_votes())
    read_ec_state_votes(stub)  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE NOT v.is_total" in query
    assert "JOIN dwh.candidate c ON v.candidate_id = c.candidate_id" in query
    assert "c.name AS candidate" in query
    assert "v.president_electoral_votes_counted" in query
    assert query.count("WHERE") == 1


def test_state_votes_year_filter_uses_and() -> None:
    stub = StubDBC(_state_votes())
    read_ec_state_votes(stub, years={2004, 2000})  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE NOT v.is_total AND v.year IN (2000, 2004)" in query


def test_state_votes_empty_years_emits_always_false() -> None:
    stub = StubDBC(_state_votes())
    read_ec_state_votes(stub, years=set())  # type: ignore[arg-type]
    (query,) = stub.queries
    assert "WHERE NOT v.is_total AND FALSE" in query
    assert "IN ()" not in query


#: 2000 District of Columbia: Gore 2 cast and counted, one elector abstained (a
#: zero-vote row for Bush). 1872 Georgia (D044): Greeley's 3 cast, not counted, beside
#: one of the candidates whose votes were counted (a hand-picked subset of the state).
STATE_VOTES = pd.DataFrame(
    {
        "year": [2000, 2000, 2000, 2000, 1872, 1872],
        "state": [
            "District of Columbia",
            "District of Columbia",
            "Florida",
            "Florida",
            "Georgia",
            "Georgia",
        ],
        "candidate": [
            "Al Gore",
            "George W. Bush",
            "George W. Bush",
            "Al Gore",
            "Horace Greeley",
            "B. Gratz Brown",
        ],
        "president_electoral_votes": [2, 0, 25, 0, 3, 6],
        "president_electoral_votes_counted": [2, 0, 25, 0, 0, 6],
    }
)


def test_recipients_are_the_candidates_with_votes_on_the_measure() -> None:
    assert ev_recipients(STATE_VOTES, year=1872, measure="counted") == {
        "Georgia": frozenset({"B. Gratz Brown"}),
    }
    assert ev_recipients(STATE_VOTES, year=1872, measure="cast") == {
        "Georgia": frozenset({"Horace Greeley", "B. Gratz Brown"}),
    }


def test_recipients_read_only_the_named_year() -> None:
    """A multi-year frame never unions recipients across elections."""
    assert ev_recipients(STATE_VOTES, year=2000, measure="counted") == {
        "District of Columbia": frozenset({"Al Gore"}),
        "Florida": frozenset({"George W. Bush"}),
    }
    assert ev_recipients(STATE_VOTES, year=1876, measure="counted") == {}


def test_recipients_refuse_a_null_count() -> None:
    frame = STATE_VOTES.astype({"president_electoral_votes_counted": "Int64"})
    frame.loc[0, "president_electoral_votes_counted"] = pd.NA
    with pytest.raises(ValueError, match="president_electoral_votes_counted is null"):
        ev_recipients(frame, year=2000, measure="counted")
    assert ev_recipients(frame, year=1872, measure="counted") == {
        "Georgia": frozenset({"B. Gratz Brown"}),
    }


def test_recipients_refuse_an_unknown_measure() -> None:
    with pytest.raises(ValueError, match="unknown electoral-vote measure"):
        ev_recipients(STATE_VOTES, year=2000, measure="appointed")  # type: ignore[arg-type]
