"""Runnable entry point: ``python -m usvote.clerk``.

Its subcommands (D027):

- ``python -m usvote.clerk corpus``: bring ``USVOTE_CLERK_CORPUS_DIR`` to the pins in
  the Clerk edition catalog, downloading from clerk.house.gov each ``fetch`` edition
  that is absent or differs from its pin, and checking every file
  (:func:`usvote.clerk.scrape.snapshot_clerk_corpus`). The only command here that
  touches the network.
- ``python -m usvote.clerk verify``: check an existing corpus against the catalog,
  offline (:func:`usvote.clerk.scrape.verify_clerk_corpus`).
- ``python -m usvote.clerk check <year|path> ...``: run the transcription format's
  structural checks (#764) and its checksums and corrections (#786) on each named
  edition (:func:`usvote.transcription_checks.validate_edition`), then, on an edition
  that passes, the ruling checks that need no electoral vote (#787,
  :func:`usvote.transcription_rulings.offline_ruling_problems`: the heading map both
  ways, every noted cell and state name ruled, and every credited line and decided
  drop borne out, D149). A year reads
  ``data/clerk/<year>/``, a path reads that directory. It reads committed
  transcriptions, never the PDF corpus. It passes in the edition catalog's pins, since
  the top-level modules may not import :mod:`usvote.clerk`, and
  :data:`~usvote.transcription_checks.CLERK_CORRECTIONS`, a required argument
  (D146 (8)). The ruling checks that need each state's electoral-vote recipients
  (:func:`usvote.transcription_rulings.ruling_problems`) are not run here: they need
  the spine (D147), and ``rulings`` runs them.
- ``python -m usvote.clerk rulings [YEAR ...]``: the full ruling check D147 (7) has each
  transcription story run and record in its PR (#803,
  :func:`usvote.clerk.rulings.run_rulings`), on each named committed edition (no year:
  every year in ``TRANSCRIBED_YEARS``), with each state's electoral-vote recipients read
  from the local warehouse (:func:`usvote.spine.read_ec_state_votes`) on the counted
  measure, and the cast measure compared. It needs the libpq ``PG*`` settings, with
  ``PGPASSWORD`` set (it prompts otherwise, and exits 2 when no password can be read at
  the prompt: no terminal, or end of input). Exit 1 on any problem or a failed
  connection or read, 2 on a year with no committed transcription or no password.

- ``python -m usvote.clerk match <edition_dir> --readers <dir> [--aliases FILE]
  [--fusion]``: match blind readers' state-section readings (every ``*.tsv`` in
  ``--readers``) to a scanned edition's national table and add the ``second_reading``
  rows its ``readings.tsv`` lacks (#796, D151;
  :func:`usvote.clerk.match.match_edition`).
  It reads the edition through the sums-only entry point
  (:func:`usvote.transcription_checks.load_summed_edition`), changes no existing row,
  and prints for human judgment every figure it could not match and every printing
  that disagrees with the table. ``--aliases`` names a per-edition alias file kept
  outside the repository; ``--fusion`` declares that ``research-pv-source.md`` §11.3
  records fusion lines for a candidate-column edition. It writes ``readings.tsv``
  only when it adds a row. Exit 0 on a completed run (review items are not
  failures); 1 when it refuses its inputs (it writes nothing), a failing sum
  included; 2 on a missing edition or reader directory, a reader directory with no
  ``*.tsv`` file, a missing alias file, or ``--fusion`` on a party-column edition
  that loads (an edition whose sums fail is refused first, with 1).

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
import getpass
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import psycopg2
from pandas.errors import DatabaseError

from usvote import config
from usvote.clerk.config import clerk_corpus_dir_from_env
from usvote.clerk.match import format_report, match_edition, write_readings
from usvote.clerk.rulings import PRINTS_NO_FIGURE, RulingsRun, load_edition, run_rulings
from usvote.clerk.scrape import (
    ClerkCorpusError,
    describe_corpus,
    snapshot_clerk_corpus,
    verify_clerk_corpus,
)
from usvote.clerk.sources import CLERK_EDITIONS
from usvote.config import ConfigError
from usvote.db import DBC, DBConnectionError
from usvote.spine import ev_recipients, read_ec_state_votes
from usvote.transcription import (
    TRANSCRIBED_YEARS,
    TranscriptionError,
    edition_dir,
    pins_from_catalog,
)
from usvote.transcription_checks import CLERK_CORRECTIONS
from usvote.transcription_headings import CLERK_HEADING_MAP
from usvote.transcription_rulings import (
    CLERK_CREDITED_LINES,
    CLERK_MIT_DECIDED_DROPS,
    CLERK_RULED_CASES,
    offline_ruling_problems,
)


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
        t, problems = load_edition(path, pins=pins)
        if t is not None:
            problems = offline_ruling_problems(
                t,
                heading_map=CLERK_HEADING_MAP,
                cases=CLERK_RULED_CASES,
                credited=CLERK_CREDITED_LINES,
                drops=CLERK_MIT_DECIDED_DROPS,
            )
        if problems:
            failed += 1
            print(f"{path}: {len(problems)} problems", file=sys.stderr)
            for problem in problems:
                print(f"- {problem}", file=sys.stderr)
        else:
            print(
                f"{path}: well formed, every total adds up, and every heading and "
                "noted figure is ruled (the electoral-vote rulings need the spine "
                "and were not checked: run rulings)"
            )
    return 1 if failed else 0


def _run_match(edition: str, readers: str, aliases: str | None, fusion: bool) -> int:
    edition_path = Path(edition)
    reader_dir = Path(readers)
    alias_path = Path(aliases) if aliases else None
    reader_files = (
        sorted(p for p in reader_dir.glob("*.tsv") if p.is_file())
        if reader_dir.is_dir()
        else []
    )
    usage = [
        problem
        for problem, bad in (
            (f"no edition directory at {edition_path}", not edition_path.is_dir()),
            (f"no reader directory at {reader_dir}", not reader_dir.is_dir()),
            (
                f"no reader file (*.tsv) in {reader_dir}",
                reader_dir.is_dir() and not reader_files,
            ),
            (
                f"no alias file at {alias_path}",
                alias_path is not None and not alias_path.is_file(),
            ),
        )
        if bad
    ]
    if usage:
        print(f"Configuration error: {usage[0]}", file=sys.stderr)
        return 2
    result = match_edition(
        edition_path,
        reader_files,
        pins=pins_from_catalog(CLERK_EDITIONS),
        corrections=CLERK_CORRECTIONS,
        credited=CLERK_CREDITED_LINES,
        drops=CLERK_MIT_DECIDED_DROPS,
        aliases=alias_path,
        fusion=fusion,
    )
    report = format_report(result)
    if result.refusal:
        print("\n".join(report), file=sys.stderr)
        return 2 if result.usage else 1
    if result.new_rows:
        write_readings(edition_path, result.output)
    print("\n".join(report))
    return 0


def _connect() -> DBC:
    """Connect to the warehouse from the libpq ``PG*`` settings (each defaulted by
    :func:`usvote.config.db_config_from_env` but the password), prompting for the
    password when ``PGPASSWORD`` is unset. Raises :class:`ConfigError` when the prompt
    reads end of input (no terminal and nothing on stdin, or Ctrl-D at the prompt), and
    :class:`DBConnectionError` when the connection fails."""
    db_config: dict[str, Any] = config.db_config_from_env(os.environ)
    if "password" not in db_config:
        try:
            db_config["password"] = getpass.getpass(
                f"Password for {db_config['user']}@{db_config['host']}: "
            )
        except EOFError as e:
            raise ConfigError(
                "PGPASSWORD is not set and no password could be read at the prompt"
            ) from e
    return DBC(db_config)


def _report(run: RulingsRun) -> None:
    print(
        f"{run.year}: {run.states} states; cast agrees with counted: "
        f"{'yes' if run.cast_agrees else 'no'}; states with more than one recipient: "
        f"{list(run.splits)}; problems: {len(run.problems)}"
    )
    for problem in run.problems:
        print(f"- {problem}", file=sys.stderr)


def _run_rulings(years: Sequence[int]) -> int:
    chosen = sorted(set(years)) if years else sorted(TRANSCRIBED_YEARS)
    untranscribed = [y for y in chosen if y not in TRANSCRIBED_YEARS]
    if untranscribed:
        print(
            f"Configuration error: no committed transcription for {untranscribed}; "
            f"the transcribed years are {sorted(TRANSCRIBED_YEARS)}",
            file=sys.stderr,
        )
        return 2
    try:
        dbc = _connect()
    except ConfigError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 2
    except DBConnectionError as e:
        print(e, file=sys.stderr)
        return 1
    try:
        frame = read_ec_state_votes(dbc, years=chosen)
    except (DatabaseError, psycopg2.Error) as e:
        # read_sql wraps a driver error (e.g. no dwh schema) in DatabaseError
        print(f"Reading the warehouse's EC state rows failed: {e}", file=sys.stderr)
        return 1
    finally:
        dbc.close_connection()
    pins = pins_from_catalog(CLERK_EDITIONS)
    failed = False
    for year in chosen:
        run = run_rulings(
            edition_dir(year),
            year=year,
            pins=pins,
            counted=ev_recipients(frame, year=year, measure="counted"),
            cast=ev_recipients(frame, year=year, measure="cast"),
            skip=PRINTS_NO_FIGURE,
        )
        _report(run)
        failed = failed or bool(run.problems)
    return 1 if failed else 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m usvote.clerk",
        description="The House Clerk's Statistics: fetch and verify the PDF corpus, "
        "check committed transcriptions, and match blind readers' readings to a "
        "scanned edition.",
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
        "corrections, the heading map and the ruled cases of noted figures on each "
        "edition (a year reads data/clerk/<year>/; a path reads that directory)",
    )
    check.add_argument("editions", nargs="+", metavar="YEAR_OR_PATH")
    match = sub.add_parser(
        "match",
        help="match blind readers' state-section readings to a scanned edition and "
        "add the second readings its readings.tsv lacks; prints what it could not "
        "match for human judgment",
    )
    match.add_argument("edition", metavar="EDITION_DIR")
    match.add_argument(
        "--readers", required=True, metavar="DIR", help="every *.tsv in DIR is read"
    )
    match.add_argument("--aliases", metavar="FILE", help="the edition's alias file")
    match.add_argument(
        "--fusion",
        action="store_true",
        help="research-pv-source.md section 11.3 records fusion lines for this "
        "candidate-column edition",
    )
    rulings = sub.add_parser(
        "rulings",
        help="run the full ruling check on each committed edition with each state's "
        "electoral-vote recipients read from the local warehouse (no year: every "
        "transcribed year); needs the PG* settings",
    )
    rulings.add_argument("years", nargs="*", type=int, metavar="YEAR")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and run the named subcommand; return the exit code."""
    args = _parser().parse_args(argv)
    if args.command == "corpus":
        return _run_corpus()
    if args.command == "check":
        return _run_check(args.editions)
    if args.command == "rulings":
        return _run_rulings(args.years)
    if args.command == "match":
        return _run_match(args.edition, args.readers, args.aliases, args.fusion)
    return _run_verify()


if __name__ == "__main__":
    sys.exit(main())
