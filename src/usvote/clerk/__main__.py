"""Runnable entry point: ``python -m usvote.clerk``.

Three subcommands (D027):

- ``python -m usvote.clerk corpus``: bring ``USVOTE_CLERK_CORPUS_DIR`` to the pins in
  the Clerk edition catalog, downloading from clerk.house.gov each ``fetch`` edition
  that is absent or differs from its pin, and checking every file
  (:func:`usvote.clerk.scrape.snapshot_clerk_corpus`). The only command here that
  touches the network.
- ``python -m usvote.clerk verify``: check an existing corpus against the catalog,
  offline (:func:`usvote.clerk.scrape.verify_clerk_corpus`).
- ``python -m usvote.clerk check <year|path> ...``: run the transcription format's
  structural checks (#764) and its checksums and corrections (#786) on each named
  edition (:func:`usvote.transcription_checks.validate_edition`): a year reads
  ``data/clerk/<year>/``, a path reads that directory. It reads committed
  transcriptions, never the PDF corpus. It passes in the edition catalog's pins, since
  the top-level modules may not import :mod:`usvote.clerk`, and
  :data:`~usvote.transcription_checks.CLERK_CORRECTIONS`, a required argument
  (D146 (8)).

**There is no bare default yet.** D027 gives each package a named default subcommand;
MIT's is ``load`` (D027), and Census took the same (D059 (10)). The Clerk has no
``load`` until E17-S14, which is expected to add it as the bare default, a pure
addition (recorded on #770). Making ``verify`` the default now would change the bare
spelling's meaning then, and making ``corpus`` the default would make the bare spelling
a network fetch: the UCSB default D059 (10) records as backward compatibility rather
than principle. So bare prints usage and exits 2.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from usvote.clerk.config import clerk_corpus_dir_from_env
from usvote.clerk.scrape import (
    ClerkCorpusError,
    describe_corpus,
    snapshot_clerk_corpus,
    verify_clerk_corpus,
)
from usvote.clerk.sources import CLERK_EDITIONS
from usvote.config import ConfigError
from usvote.transcription import (
    TranscriptionError,
    edition_dir,
    pins_from_catalog,
)
from usvote.transcription_checks import CLERK_CORRECTIONS, validate_edition


def _run_corpus() -> int:
    try:
        corpus_dir = clerk_corpus_dir_from_env(os.environ, must_exist=False)
    except ConfigError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 2
    try:
        snapshot_clerk_corpus(corpus_dir)
        summary = describe_corpus(corpus_dir)
    except (ClerkCorpusError, OSError) as e:
        print(f"Corpus fetch stopped: {e}", file=sys.stderr)
        return 1
    print(f"Clerk corpus at {corpus_dir} matches the catalog: {summary}")
    return 0


def _run_verify() -> int:
    try:
        corpus_dir = clerk_corpus_dir_from_env(os.environ, must_exist=True)
    except ConfigError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 2
    try:
        result = verify_clerk_corpus(corpus_dir)
    except (ClerkCorpusError, OSError) as e:
        print(f"Verify failed: {e}", file=sys.stderr)
        return 1
    count = result.editions
    print(f"Clerk corpus at {corpus_dir}: all {count} editions match their pins")
    if not result.records_checked:
        print(
            "Note: its manifest.json was not written by this tool, so only the files "
            "were checked."
        )
    return 0


def _edition_path(target: str) -> Path:
    """A bare year names ``data/clerk/<year>/``; anything else is a directory."""
    return edition_dir(int(target)) if target.isdigit() else Path(target)


def _run_check(targets: Sequence[str]) -> int:
    pins = pins_from_catalog(CLERK_EDITIONS)
    failed = 0
    for target in targets:
        try:
            path = _edition_path(target)
        except TranscriptionError as e:
            print(f"Configuration error: {e}", file=sys.stderr)
            return 2
        problems = validate_edition(path, pins=pins, corrections=CLERK_CORRECTIONS)
        if problems:
            failed += 1
            print(f"{path}: {len(problems)} problems", file=sys.stderr)
            for problem in problems:
                print(f"- {problem}", file=sys.stderr)
        else:
            print(f"{path}: well formed, and every total adds up")
    return 1 if failed else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m usvote.clerk",
        description="The House Clerk's Statistics: fetch and verify the PDF corpus, "
        "and check committed transcriptions.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "corpus",
        help="fetch any edition missing or differing from its pin from "
        "clerk.house.gov, and check every file against its pin",
    )
    sub.add_parser(
        "verify", help="check a local corpus against the catalog's pins (offline)"
    )
    check = sub.add_parser(
        "check",
        help="run the transcription format's structural checks, checksums and "
        "corrections on each edition (a year reads data/clerk/<year>/; a path reads "
        "that directory)",
    )
    check.add_argument("editions", nargs="+", metavar="YEAR_OR_PATH")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and run the named subcommand; return the exit code."""
    args = _parser().parse_args(argv)
    if args.command == "corpus":
        return _run_corpus()
    if args.command == "check":
        return _run_check(args.editions)
    return _run_verify()


if __name__ == "__main__":
    sys.exit(main())
