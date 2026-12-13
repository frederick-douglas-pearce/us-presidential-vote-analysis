"""``python -m usvote.clerk``: its two subcommands and its lack of a bare default."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from usvote.clerk import __main__ as cli
from usvote.clerk.config import CLERK_CORPUS_DIR_VAR
from usvote.clerk.scrape import ClerkCorpusError


def test_bare_prints_usage_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    """No bare default until E17-S14 adds ``load`` (see the module docstring)."""
    with pytest.raises(SystemExit) as caught:
        cli.main([])
    assert caught.value.code == 2
    assert "corpus" in capsys.readouterr().err


def test_corpus_runs_the_fetch_into_the_named_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))
    monkeypatch.setattr(cli, "snapshot_clerk_corpus", seen.append)
    monkeypatch.setattr(cli, "describe_corpus", lambda _: "summary")
    assert cli.main(["corpus"]) == 0
    assert seen == [str(tmp_path)]


def test_verify_runs_the_offline_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []
    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))

    def fake_verify(corpus_dir: str) -> int:
        seen.append(corpus_dir)
        return 27

    monkeypatch.setattr(cli, "verify_clerk_corpus", fake_verify)
    assert cli.main(["verify"]) == 0
    assert seen == [str(tmp_path)]


@pytest.mark.parametrize("command", ["corpus", "verify"])
def test_an_unset_directory_exits_2(
    command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(CLERK_CORPUS_DIR_VAR, raising=False)
    assert cli.main([command]) == 2
    assert CLERK_CORPUS_DIR_VAR in capsys.readouterr().err


@pytest.mark.parametrize(
    ("command", "target"),
    [("corpus", "snapshot_clerk_corpus"), ("verify", "verify_clerk_corpus")],
)
def test_a_corpus_error_exits_1(
    command: str,
    target: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def boom(_: object) -> None:
        raise ClerkCorpusError("1920: differs from its pin")

    monkeypatch.setenv(CLERK_CORPUS_DIR_VAR, str(tmp_path))
    monkeypatch.setattr(cli, target, boom)
    assert cli.main([command]) == 1
    assert "differs from its pin" in capsys.readouterr().err
