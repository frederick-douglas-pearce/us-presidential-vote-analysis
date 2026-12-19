"""``python -m usvote.clerk``: its subcommands and its lack of a bare default."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from usvote.clerk import __main__ as cli
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR
from usvote.clerk.rulings import PRINTS_NO_FIGURE, RulingsRun
from usvote.clerk.scrape import ClerkCorpusError, Verification
from usvote.db import DBConnectionError
from usvote.transcription import TRANSCRIBED_YEARS, edition_dir


def test_bare_prints_usage_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    """No bare default yet (see the module docstring; ``load`` is expected in S14)."""
    with pytest.raises(SystemExit) as caught:
        cli.main([])
    assert caught.value.code == 2
    assert "corpus" in capsys.readouterr().err


def test_corpus_accepts_a_directory_that_does_not_exist_yet(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``corpus`` creates its directory, so it must not require one to exist."""
    seen: list[Any] = []
    fresh = tmp_path / "new"
    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(fresh))
    monkeypatch.setattr(cli, "snapshot_clerk_corpus", seen.append)
    monkeypatch.setattr(cli, "describe_corpus", lambda _: "summary")
    assert cli.main(["corpus"]) == 0
    assert seen == [str(fresh)]


def test_verify_runs_the_offline_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[Any] = []
    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))

    def fake_verify(corpus_dir: str) -> Verification:
        seen.append(corpus_dir)
        return Verification(editions=27, records_checked=True)

    monkeypatch.setattr(cli, "verify_clerk_corpus", fake_verify)
    assert cli.main(["verify"]) == 0
    assert seen == [str(tmp_path)]
    out = capsys.readouterr().out
    assert "all 27 editions match" in out
    assert "Note:" not in out


def test_verify_says_when_only_the_files_were_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))
    monkeypatch.setattr(
        cli,
        "verify_clerk_corpus",
        lambda _: Verification(editions=27, records_checked=False),
    )
    assert cli.main(["verify"]) == 0
    assert "only the files were checked" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["corpus", "verify"])
def test_an_unset_directory_exits_2(
    command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(CLERK_CORPUS_DIR_VAR, raising=False)
    assert cli.main([command]) == 2
    assert CLERK_CORPUS_DIR_VAR in capsys.readouterr().err


@pytest.mark.parametrize(
    "error",
    [ClerkCorpusError("1920: differs from its pin"), PermissionError("denied")],
)
@pytest.mark.parametrize(
    ("command", "target"),
    [("corpus", "snapshot_clerk_corpus"), ("verify", "verify_clerk_corpus")],
)
def test_a_corpus_or_file_system_error_exits_1(
    command: str,
    target: str,
    error: Exception,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(_: object) -> None:
        raise error

    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))
    monkeypatch.setattr(cli, target, boom)
    assert cli.main([command]) == 1
    assert str(error) in capsys.readouterr().err


# --- rulings (#803) ----------------------------------------------------------


class FakeDBC:
    def __init__(self) -> None:
        self.closed = False

    def close_connection(self) -> None:
        self.closed = True


#: 2000 rows for two states, counted and cast agreeing; and a 2004 row.
STATE_VOTES = pd.DataFrame(
    {
        "year": [2000, 2000, 2000, 2004],
        "state": ["Alabama", "Alaska", "Alaska", "Alabama"],
        "candidate": ["George W. Bush", "George W. Bush", "Al Gore", "George W. Bush"],
        "president_electoral_votes": [9, 3, 0, 9],
        "president_electoral_votes_counted": [9, 3, 0, 9],
    }
)


@pytest.fixture
def warehouse(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Stub the connection, the reader and the per-edition run; record their calls."""
    seen: dict[str, Any] = {"dbc": FakeDBC(), "reads": [], "runs": []}
    monkeypatch.setattr(cli, "_connect", lambda: seen["dbc"])

    def read(dbc: Any, *, years: Any) -> pd.DataFrame:
        seen["reads"].append(list(years))
        return STATE_VOTES

    def run(path: Path, **kwargs: Any) -> RulingsRun:
        seen["runs"].append((path, kwargs))
        problems = seen.get("problems", {}).get(kwargs["year"], ())
        return RulingsRun(
            year=kwargs["year"],
            states=len(kwargs["counted"]),
            cast_agrees=kwargs["counted"] == kwargs["cast"],
            splits=(),
            problems=tuple(problems),
        )

    monkeypatch.setattr(cli, "read_ec_state_votes", read)
    monkeypatch.setattr(cli, "run_rulings", run)
    return seen


def test_rulings_runs_each_named_year_on_its_own_recipients(
    warehouse: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["rulings", "2004", "2000"]) == 0
    assert warehouse["reads"] == [[2000, 2004]]
    assert warehouse["dbc"].closed
    (path_2000, run_2000), (path_2004, run_2004) = warehouse["runs"]
    assert (path_2000, path_2004) == (edition_dir(2000), edition_dir(2004))
    assert run_2000["year"] == 2000
    assert run_2000["counted"] == {
        "Alabama": frozenset({"George W. Bush"}),
        "Alaska": frozenset({"George W. Bush"}),
    }
    assert run_2000["cast"] == run_2000["counted"]
    assert run_2004["counted"] == {"Alabama": frozenset({"George W. Bush"})}
    assert run_2000["skip"] is PRINTS_NO_FIGURE
    out = capsys.readouterr().out
    assert out.splitlines() == [
        "2000: 2 states; cast agrees with counted: yes; states with more than one "
        "recipient: []; problems: 0",
        "2004: 1 states; cast agrees with counted: yes; states with more than one "
        "recipient: []; problems: 0",
    ]


def test_rulings_with_no_year_runs_every_transcribed_year(
    warehouse: dict[str, Any],
) -> None:
    assert cli.main(["rulings"]) == 0
    assert warehouse["reads"] == [sorted(TRANSCRIBED_YEARS)]
    assert [kw["year"] for _, kw in warehouse["runs"]] == sorted(TRANSCRIBED_YEARS)


def test_rulings_exits_1_and_prints_each_problem(
    warehouse: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    warehouse["problems"] = {2004: ("a problem", "another")}
    assert cli.main(["rulings", "2000", "2004"]) == 1
    captured = capsys.readouterr()
    assert "2004: 1 states; cast agrees with counted: yes" in captured.out
    assert "problems: 2" in captured.out
    assert captured.err.splitlines() == ["- a problem", "- another"]


def test_rulings_refuses_an_untranscribed_year_before_connecting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_connect() -> Any:
        raise AssertionError("connected")

    monkeypatch.setattr(cli, "_connect", no_connect)
    assert cli.main(["rulings", "2000", "1964"]) == 2
    assert "no committed transcription for [1964]" in capsys.readouterr().err


def test_rulings_reports_a_connection_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refused() -> Any:
        raise DBConnectionError("Unable to connect to database")

    monkeypatch.setattr(cli, "_connect", refused)
    assert cli.main(["rulings", "2000"]) == 1
    assert "Unable to connect" in capsys.readouterr().err


def test_rulings_reports_a_failed_read_and_closes_the_connection(
    warehouse: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def broken(dbc: Any, *, years: Any) -> pd.DataFrame:
        raise pd.errors.DatabaseError('relation "dwh.votes" does not exist')

    monkeypatch.setattr(cli, "read_ec_state_votes", broken)
    assert cli.main(["rulings", "2000"]) == 1
    assert warehouse["dbc"].closed
    assert warehouse["runs"] == []
    assert "Reading the warehouse's EC state rows failed" in capsys.readouterr().err


def test_connect_prompts_for_a_missing_password(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("PGHOST", "PGPORT", "PGUSER", "PGDATABASE", "PGPASSWORD"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PGUSER", "owner")
    monkeypatch.setenv("PGHOST", "127.0.0.1")
    monkeypatch.setenv("PGDATABASE", "elections")
    configs: list[dict[str, Any]] = []
    sentinel: Any = object()

    def fake_dbc(config: dict[str, Any]) -> Any:
        configs.append(config)
        return sentinel

    monkeypatch.setattr(cli, "DBC", fake_dbc)
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: "typed")
    assert cli._connect() is sentinel
    (used,) = configs
    assert used["password"] == "typed"
    assert used["user"] == "owner"
