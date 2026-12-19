"""Live-Postgres check of :func:`usvote.spine.read_ec_state_votes` (#803).

The unit tests (``tests/unit/test_spine.py``) pin the SQL as a string; this runs it.
It loads the committed 1872 and 2016 Archives pages (``fetch_from_dir``, no network) and
reads the per-state recipients :func:`usvote.spine.ev_recipients` builds from them: 1872
Georgia, where Greeley's electoral votes were cast and not counted (D044), and 2016's
faithless electors, whose recipients ``python -m usvote.clerk rulings`` needs by name.
Excluded by default; ``pytest -m integration`` runs it.
"""

from __future__ import annotations

from typing import Any

import pytest

from tests._helpers import FIXTURES_DIR, fake_state_geo
from usvote.db import DBC
from usvote.spine import EC_STATE_VOTES_COLUMNS, ev_recipients, read_ec_state_votes


@pytest.mark.integration
def test_the_reader_returns_state_rows_with_both_measures(
    integration_db_config: dict[str, Any],
) -> None:
    from usvote.pipeline import run_ec_pipeline
    from usvote.scrape import fetch_from_dir

    dbc = DBC(integration_db_config)
    try:
        run_ec_pipeline(
            dbc,
            "unused.shp",
            replace=True,
            years={1872, 2016},
            fetch=fetch_from_dir(FIXTURES_DIR),
            load_geo=lambda _p: fake_state_geo(),
        )
        frame = read_ec_state_votes(dbc, years={1872, 2016})
        only_2016 = read_ec_state_votes(dbc, years={2016})
    finally:
        dbc.close_connection()

    assert list(frame.columns) == list(EC_STATE_VOTES_COLUMNS)
    assert set(frame["year"]) == {1872, 2016}
    assert frame["state"].notna().all(), "a totals row was read"
    assert set(only_2016["year"]) == {2016}

    counted_1872 = ev_recipients(frame, year=1872, measure="counted")
    cast_1872 = ev_recipients(frame, year=1872, measure="cast")
    assert "Horace Greeley" in cast_1872["Georgia"]
    assert "Horace Greeley" not in counted_1872["Georgia"]

    counted_2016 = ev_recipients(frame, year=2016, measure="counted")
    assert len(counted_2016) == 51
    assert {"John Kasich", "Ron Paul"} <= counted_2016["Texas"]
    assert {"Colin Powell", "Faith Spotted Eagle"} <= counted_2016["Washington"]
    assert "Bernie Sanders" in counted_2016["Hawaii"]
    assert counted_2016 == ev_recipients(frame, year=2016, measure="cast")
