"""``python -m usvote.clerk``: its two subcommands and its lack of a bare default."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from usvote.clerk import __main__ as cli
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR
from usvote.clerk.scrape import ClerkCorpusError, Verification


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
