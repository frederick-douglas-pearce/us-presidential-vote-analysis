"""``python -m usvote.clerk``: its subcommands and its lack of a bare default."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg2
import pytest

from usvote.clerk import __main__ as cli
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR
from usvote.clerk.rulings import RulingsRun
from usvote.clerk.scrape import ClerkCorpusError, Verification
from usvote.db import DBConnectionError
from usvote.transcription import READINGS_HEADER, TRANSCRIBED_YEARS, Pin, edition_dir

SYNTHETIC_1960 = (
    Path(__file__).resolve().parents[2]
    / "tests"
    / "fixtures"
    / "clerk"
    / "editions"
    / "synthetic"
    / "1960"
)
_PIN_1960 = Pin("a" * 64, "https://clerk.house.gov/synthetic/1960.pdf", 10)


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


#: Hand-written rows, not history. 2000: two states, and a cast vote for "Test Elector"
#: in Alaska that was not counted, so the two measures differ there. 2004: one state whose
#: counted votes went to two candidates.
STATE_VOTES = pd.DataFrame(
    {
        "year": [2000, 2000, 2000, 2000, 2004, 2004],
        "state": ["Alabama", "Alaska", "Alaska", "Alaska", "Alabama", "Alabama"],
        "candidate": [
            "George W. Bush",
            "George W. Bush",
            "Al Gore",
            "Test Elector",
            "George W. Bush",
            "John Kerry",
        ],
        "president_electoral_votes": [9, 3, 0, 1, 8, 1],
        "president_electoral_votes_counted": [9, 3, 0, 0, 8, 1],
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
        counted = kwargs["counted"]
        return RulingsRun(
            year=kwargs["year"],
            states=len(counted),
            cast_agrees=counted == kwargs["cast"],
            splits=tuple(sorted(s for s, names in counted.items() if len(names) > 1)),
            problems=tuple(problems),
        )

    monkeypatch.setattr(cli, "read_ec_state_votes", read)
    monkeypatch.setattr(cli, "run_rulings", run)
    return seen


def test_rulings_runs_each_named_year_on_its_own_recipients(
    warehouse: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sentinel = ((1964, "District of Columbia"),)
    monkeypatch.setattr(cli, "PRINTS_NO_FIGURE", sentinel)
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
    assert run_2000["cast"] == {
        "Alabama": frozenset({"George W. Bush"}),
        "Alaska": frozenset({"George W. Bush", "Test Elector"}),
    }
    assert run_2004["counted"] == {
        "Alabama": frozenset({"George W. Bush", "John Kerry"}),
    }
    assert run_2004["cast"] == run_2004["counted"]
    assert run_2000["skip"] is sentinel
    assert run_2004["skip"] is sentinel
    out = capsys.readouterr().out
    assert out.splitlines() == [
        "2000: 2 states; cast agrees with counted: no; states with more than one "
        "recipient: []; problems: 0",
        "2004: 1 states; cast agrees with counted: yes; states with more than one "
        "recipient: ['Alabama']; problems: 0",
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
    """The problems are on the first year and the last is clean: a problem in any year
    fails the run, not only one in the last year run."""
    warehouse["problems"] = {2000: ("a problem", "another")}
    assert cli.main(["rulings", "2000", "2004"]) == 1
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        "2000: 2 states; cast agrees with counted: no; states with more than one "
        "recipient: []; problems: 2",
        "2004: 1 states; cast agrees with counted: yes; states with more than one "
        "recipient: ['Alabama']; problems: 0",
    ]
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


@pytest.mark.parametrize(
    "error",
    [
        pd.errors.DatabaseError('relation "dwh.votes" does not exist'),
        psycopg2.Error("server closed the connection unexpectedly"),
    ],
    ids=["pandas", "psycopg2"],
)
def test_rulings_reports_a_failed_read_and_closes_the_connection(
    warehouse: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: Exception,
) -> None:
    def broken(dbc: Any, *, years: Any) -> pd.DataFrame:
        raise error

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


def _no_pg_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("PGHOST", "PGPORT", "PGUSER", "PGDATABASE", "PGPASSWORD"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PGUSER", "owner")


def test_connect_uses_pgpassword_without_prompting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _no_pg_settings(monkeypatch)
    monkeypatch.setenv("PGPASSWORD", "from-env")
    configs: list[dict[str, Any]] = []

    def fake_dbc(config: dict[str, Any]) -> Any:
        configs.append(config)
        return object()

    def no_prompt(prompt: str) -> str:
        raise AssertionError("prompted although PGPASSWORD is set")

    monkeypatch.setattr(cli, "DBC", fake_dbc)
    monkeypatch.setattr(cli.getpass, "getpass", no_prompt)
    cli._connect()
    assert [c["password"] for c in configs] == ["from-env"]


def test_rulings_without_a_password_at_the_prompt_exits_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """No ``PGPASSWORD`` and the prompt reads end of input (no terminal, or Ctrl-D): a
    configuration error, not a traceback, and no connection is attempted (AC1; #803
    review, owner option (a))."""
    _no_pg_settings(monkeypatch)

    def no_terminal(prompt: str) -> str:
        raise EOFError

    def no_dbc(config: dict[str, Any]) -> Any:
        raise AssertionError("connected")

    monkeypatch.setattr(cli.getpass, "getpass", no_terminal)
    monkeypatch.setattr(cli, "DBC", no_dbc)
    assert cli.main(["rulings", "2000"]) == 2
    assert capsys.readouterr().err == (
        "Configuration error: PGPASSWORD is not set and no password could be read at "
        "the prompt\n"
    )


def _match_edition(tmp_path: Path, column_type: str = "party") -> Path:
    """A one-state synthetic edition (party columns), its readings empty."""
    path = tmp_path / "edition"
    shutil.copytree(SYNTHETIC_1960, path)
    (path / "readings.tsv").write_text(
        "\t".join(READINGS_HEADER) + "\n", encoding="utf-8"
    )
    edition = path / "edition.tsv"
    edition.write_text(
        edition.read_text().replace(
            "column_type\tparty", f"column_type\t{column_type}"
        ),
        encoding="utf-8",
    )
    return path


def test_match_writes_the_readings_and_exits_0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _match_edition(tmp_path)
    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "a.tsv").write_text(
        "state\tprinting\tpage\tlabel\tfigure\tunclear\n"
        "Alabama\tcandidate_list\t2\tDemocratic\t500\t\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(cli, "CLERK_EDITIONS", ())
    monkeypatch.setattr(cli, "pins_from_catalog", lambda _: {1960: _PIN_1960})
    assert cli.main(["match", str(path), "--readers", str(readers)]) == 0
    assert "Alabama\tdem\t1\tsecond_reading\tcandidate_list\t2" in (
        (path / "readings.tsv").read_text()
    )
    assert "review (" in capsys.readouterr().out


def test_match_refusing_its_inputs_writes_nothing_and_exits_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _match_edition(tmp_path)
    before = (path / "readings.tsv").read_bytes()
    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "a.tsv").write_text("state\tfigure\n", encoding="utf-8")
    monkeypatch.setattr(cli, "pins_from_catalog", lambda _: {1960: _PIN_1960})
    assert cli.main(["match", str(path), "--readers", str(readers)]) == 1
    assert (path / "readings.tsv").read_bytes() == before
    assert "refused" in capsys.readouterr().err


def test_match_with_fusion_on_a_party_column_edition_exits_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _match_edition(tmp_path)
    readers = tmp_path / "readers"
    readers.mkdir()
    monkeypatch.setattr(cli, "pins_from_catalog", lambda _: {1960: _PIN_1960})
    args = ["match", str(path), "--readers", str(readers), "--fusion"]
    assert cli.main(args) == 2


def _reader_dir(tmp_path: Path, body: str = "") -> Path:
    readers = tmp_path / "readers"
    readers.mkdir()
    (readers / "a.tsv").write_text(
        "state\tprinting\tpage\tlabel\tfigure\tunclear\n" + body, encoding="utf-8"
    )
    return readers


def test_match_with_no_reader_directory_exits_2(tmp_path: Path) -> None:
    path = _match_edition(tmp_path)
    assert cli.main(["match", str(path), "--readers", str(tmp_path / "none")]) == 2


def test_match_with_no_reader_file_exits_2(tmp_path: Path) -> None:
    """A reader directory holding no ``*.tsv`` (a typo for a sibling) is a usage
    error, not a run that sends every figure to review."""
    path = _match_edition(tmp_path)
    (tmp_path / "readers").mkdir()
    assert cli.main(["match", str(path), "--readers", str(tmp_path / "readers")]) == 2


def test_match_with_no_edition_directory_exits_2(tmp_path: Path) -> None:
    readers = _reader_dir(tmp_path)
    assert cli.main(["match", str(tmp_path / "none"), "--readers", str(readers)]) == 2


@pytest.mark.parametrize("fusion", [False, True], ids=["plain", "fusion"])
def test_match_on_an_edition_whose_sums_fail_exits_1_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fusion: bool
) -> None:
    """The edition refusal through the command (a failing sum is refused before
    ``--fusion`` is checked against the column type)."""
    path = _match_edition(tmp_path)
    table = path / "table.tsv"
    table.write_text(
        table.read_text().replace("\t500\t300\t20\t820", "\t501\t300\t20\t820"),
        encoding="utf-8",
    )
    before = (path / "readings.tsv").read_bytes()
    readers = _reader_dir(tmp_path)
    monkeypatch.setattr(cli, "pins_from_catalog", lambda _: {1960: _PIN_1960})
    args = ["match", str(path), "--readers", str(readers)] + (["--fusion"] if fusion else [])
    assert cli.main(args) == 1
    assert (path / "readings.tsv").read_bytes() == before


def test_match_that_adds_no_row_leaves_the_file_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _match_edition(tmp_path)
    target = path / "readings.tsv"
    os.utime(target, (1_000_000_000, 1_000_000_000))
    readers = _reader_dir(tmp_path, "Alabama\tcandidate_list\t2\tNothing\t1\t\n")
    monkeypatch.setattr(cli, "pins_from_catalog", lambda _: {1960: _PIN_1960})
    assert cli.main(["match", str(path), "--readers", str(readers)]) == 0
    assert target.stat().st_mtime == 1_000_000_000
