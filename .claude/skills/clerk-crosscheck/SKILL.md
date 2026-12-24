---
name: clerk-crosscheck
description: Cross-check one scanned House Clerk "Statistics" edition's presidential returns against MIT, from a transcription of the national table in the package's format to the overlap tables for .claude/specs/research-pv-clerk-overlap.md. Use when a transcription story (E17-S9 to S13) commits a Clerk edition and compares it with MIT, to add its year to the overlap file, or to rerun #730's 1976 and 1992 comparisons once E17-S10 commits those editions.
---

# Clerk vs. MIT cross-check

The procedure #730 used for its scanned editions (1976, 1992) and #732 used for 1980–1996, as a
committed tool plus the judgment steps between its commands. It reads the edition's **national
table** for all three figures. For the text editions (2000–2024) #730 took the nominees' figures
from the candidate lists instead; this tool does not reproduce those years. **§11.3's tie
through the candidate list differs from what is loaded** for them: E17-S9 (D148 (8)) transcribes the
national table's cells, which E17-S14 loads, so New York's lines the candidate list labels as a nominee's stay in
the state's total in 2004, 2012, 2016, 2020 and 2024 (they are inside the nominee's cell, and
noted, in 2000 and 2008), as do Maryland's two 2016 write-in lines, unless the owner credits
them. A comparison over those years reads the committed editions under `data/clerk/`, not the
overlap file's §11.3 figures. The tool is
`scripts/clerk_crosscheck.py`; its module docstring specifies the input formats. The rule it
applies is `.claude/specs/research-pv-source.md` §11.3, and the results go in
`.claude/specs/research-pv-clerk-overlap.md`, the **overlap file**.

**It runs on an edition being committed.** Since #786 the tool reads a whole national table in
the package's transcription format (D145) and checks it with the package's validator, whose
corrections are constants in `src/usvote/transcription_checks.py` (`CLERK_CORRECTIONS`), each
with a row in `docs/corrections.md`. A printed table that does not add up can be recorded only
there, and a constant is checked against its edition under `data/clerk/` (or the 1932 test
fixture until E17-S13). So the skill
belongs inside the transcription stories (E17-S9 to S13), on an edition being committed, not
on a partial grid for a research year.

**Ground rules**

- **The corpus stays outside the repo** (D138). Point the commands at the local copy; commit no
  PDF, no page image and no OCR output.
- **No UCSB input.** Nothing in this procedure reads the UCSB corpus or `USVOTE_UCSB_HTML_DIR`
  (D022/D030). A Clerk-vs-UCSB comparison is a separate, local-only task.
- **Nothing critical of a source is written.** A discrepancy is described, not blamed. Cause
  wording is checked by the `ba` agent before it lands.
- The MIT CSV is the one the warehouse uses (`USVOTE_MIT_CSV_PATH`).

## Steps

1. **Freeze the matching rule before reading any MIT figure.** Use §11.3 as written. It already
   settles a fusion line the candidate list names no candidate for: it is not added (1992 New York),
   and a national-table transcription reproduces that. **Stop for the owner's ruling, before step 4,
   if the national table prints party columns and the candidate list labels a fusion line as a
   nominee's** (e.g. "Conservative (Republican Party Candidate)"). §11.3 adds such a line, but this
   tool cannot (#752). Do not run step 4 until the owner rules. If the ruling is to go ahead without
   #752, keep the rule unchanged; that state will then show as ⚑ at step 4, and at step 6 its
   difference is classified "candidate grouped differently", citing the ruling. **This order is a
   human step:** the tool refuses to compare an unchecked table, and reads MIT only after the table
   passes, but it cannot stop anyone opening MIT early.

2. **Transcribe the national table** ("Popular Votes for Presidential Electors") from the page
   images, by eye. #730 and #727 found automated OCR of the scans unusable. For a scanned
   edition, the `clerk-scan-reading` skill renders the table pages upright and deskewed and
   tiles them (its steps 1 and 2), and the table is read on those tiles (its step 3). Write the
   edition directory in the package's format, every cell of the table, as `data/clerk/README.md`
   documents it: `edition.tsv`, `columns.tsv`, `table.tsv`, `notes.tsv` and `readings.tsv`. Each
   state's candidate-list page goes in `readings.tsv` as the `printing_page` of its
   `second_reading` rows; the overlap file cites those pages, then the national table's page.
   For a scanned edition, those second readings come from the same skill
   (`.claude/skills/clerk-scan-reading/`, #819) once the table's sums pass: blind readers of
   each state's section, matched to the table by `python -m usvote.clerk match` (#796, D150 (1),
   D151).

3. **Check the transcription against the table's own totals:**

   ```sh
   uv run python -m usvote.clerk check <edition_dir>
   ```

   It runs the format's structural checks, then adds up every column against the edition's
   printed totals, and, where the edition prints row totals, every state's row and the grand
   total. A mismatch is first a transcription error:
   re-read the cell. If the **printed table itself** does not add up (D137 (2); 1960 New York and
   Florida are the known cases), confirm it on the page, then add a constant to
   `CLERK_CORRECTIONS`, with its test and its `docs/corrections.md` row (D146): a
   `printed_mismatch` pins the difference the page shows, and a `set` takes a figure the table
   itself yields. It is disclosed, never silently resolved, and a further transcription error in
   the same sum still fails. Once the edition adds up, `check` also requires an entry in
   `CLERK_HEADING_MAP` for every popular-vote heading it prints (in a candidate-column
   edition, every party a heading prints), and one in `CLERK_RULED_CASES` for every noted
   popular-vote or total cell and noted state name (#787, D147; `data/clerk/README.md`).
   Those problems are the transcription story's work list: the entries are rulings under
   D141, taken from `research-pv-source.md` §16 (1920–1972) or, from 1976, D141 (7) and (11);
   stop for the owner on a case of a kind D141 does not cover. A line printed inside another
   cell that is tied to a nominee (by the candidate list's label, or by an owner exception
   with its citation) is an entry in `CLERK_CREDITED_LINES`, with a `figure_note` entry on the
   nominee's own cell (D149); a line MIT credits that the Clerk's figures leave out is put to
   the owner, and a drop the owner decides goes in `CLERK_MIT_DECIDED_DROPS`. The entries, the
   edition and its year in `TRANSCRIBED_YEARS` land in one change. Step 4 may run once no structural or
   checksum problem remains, before the rulings are written (D147 (6)). Repeat until the
   edition is reported well formed. Exit status: 0 every edition passes, 1 one has problems,
   2 a configuration error.

   **Then the full ruling check, against the warehouse (D147 (7)).** `check` cannot run the
   rulings that need each state's electoral-vote recipients. Once `check` passes, the owner runs
   them with the edition's year committed in `TRANSCRIBED_YEARS` (#803):

   ```sh
   uv run python -m usvote.clerk rulings <year>
   ```

   It reads the recipients from the local warehouse (`dwh`, EC spine loaded), so it needs the
   libpq `PG*` settings **with `PGPASSWORD` set**: the agent cannot load the credentials, and a
   password prompt under Claude Code's `!` prefix is unreliable, so the owner runs it. It prints
   one line per year (states, whether the cast measure gives the same recipients as the counted
   one, the states with more than one recipient, the problem count) and every problem. A state
   whose recipients differ between the cast and counted measures fails the run and needs an owner
   ruling, documented as the electoral-vote count-status differences are. Paste the output into
   the transcription story's PR: it is the record D147 (7) asks for. Exit status: 0 no problem,
   1 a problem or a failed connection or read, 2 a year with no committed transcription or
   no password (`PGPASSWORD` unset and no password can be read at the prompt: no terminal, or
   end of input).

4. **Compare with MIT:**

   ```sh
   uv run python scripts/clerk_crosscheck.py compare <edition_dir> <mit.csv> cmp<year>.json \
       --columns total=total,rep=<column_id>,dem=<column_id>
   ```

   `--columns` names the edition's own column ids. `compare` runs the structural checks,
   checksums and corrections (through `load_checked_edition`, with `CLERK_CORRECTIONS`), not the
   ruling checks, and refuses an edition with any such problem before it reads MIT; the year is
   the edition's own. A cell a `set` constant corrects is compared as corrected, and the
   edition's corrections are carried into the record. The MIT side goes through the package
   (`transform_mit` → `reconcile_mit`): each nominee's votes summed over every MIT row for the
   candidate, fusion lines and write-in-flagged rows included, and MIT's `totalvotes` as the
   state total. The nominees come from the D020 name map; the run prints them, so check they are
   the year's Republican and Democratic nominees.

5. **Locate each difference.** For each ⚑ state, read the edition's state page (the candidate
   list) into a lines TSV (`state, label, votes, page`; votes as integers with no separators; the
   list's own total, if typed, labeled `TOTAL`, which is never paired) and run:

   ```sh
   uv run python scripts/clerk_crosscheck.py linediff cmp<year>.json <mit.csv> <lines.tsv>
   ```

   It pairs Clerk lines with MIT rows by equal vote count and prints what is left on each side;
   that remainder is where the difference is. The state page is also the second reading for any
   national-table figure in doubt, and the recapitulation table a third.

6. **Classify each discrepancy by hand** into `classify.json`, keyed `"<year>|<STATE>"`, with a
   `cause` and its `evidence` (edition, page, the figures). **Classification stays manual:** it
   needs reading the edition and the FEC series, and its wording is a judgment the tool cannot
   make. Use #730's categories, as the overlap file uses them:
   - the candidate list and the national table differ;
   - candidate grouped differently;
   - candidate placed in a different state;
   - candidate printed by one source only;
   - includes write-ins;
   - includes blank and over votes;
   - figures differ, origin not settled.

   Where an edition of FEC's *Federal Elections* covers the year (the series begins in the 1980s,
   §11.6), give its figure as the third reading. Have `ba` check every cause and evidence sentence
   for neutral, plain wording.

7. **Record the year's other Electoral College recipients.** Read the year's Archives page (the
   local `USVOTE_EC_HTML_DIR` corpus) for anyone who received presidential electoral votes but has
   no popular-vote line, as §11.3 lists them for its compared years; for example, 1988: Lloyd
   Bentsen, the Democratic nominee for Vice President, who received one West Virginia elector's
   presidential vote. List them under `"no_popular_vote_line": {"<year>": [...]}` in
   `classify.json`, or `[]` for none. They are reported, not scored (§11.3).

8. **Render the overlap tables:**

   ```sh
   uv run python scripts/clerk_crosscheck.py render classify.json cmp<year>.json [...] > tables.md
   ```

   `render` prints; paste its output into the overlap file. No discrepancy may print
   `UNCLASSIFIED`, no year `not recorded`, and no row may lack its candidate-list page when the
   tables land there unless the overlap file explains why (below). A row whose figures have no
   second reading in the candidate list prints "no candidate-list reading" in its page column:
   explain it in the overlap file, or stop for the owner. The edition's corrections of all three kinds (`printed_mismatch`, `set`,
   `differs`) are disclosed under the year's table. Add
   the agreement rate and summary to `research-pv-source.md` beside §11.

## Regression check

#730's 1976 and 1992 hand tables (on issue #733's first comment) are partial grids, which the
tool no longer reads (#786). Once E17-S10 (#766) commits the 1976 and 1992 editions under
`data/clerk/`, rerun `compare` on them: it must report 48 of 51 for 1976 (Colorado, Indiana,
Iowa) and 47 of 51 for 1992 (Florida, New York, Virginia, Wisconsin), as §11.4 does. Until then
the tool's unit tests are the only regression check.

## What replaces what (E17)

- The package's validator (`python -m usvote.clerk check`, `usvote.transcription_checks`, #786)
  replaced the tool's `checksum` subcommand and its `--accept-mismatch` flag; `compare` calls its
  checksum half through `load_checked_edition`, and `check` also runs the offline ruling
  checks (#787, D147).
- `python -m usvote.clerk rulings` (#803) replaced the one-off script #765 used for D147 (7)'s
  warehouse run (posted on #803), which stopped running when `ruling_problems` gained its
  `credited` and `drops` arguments (D149).
- `edition_file` reads each edition's file name from the Clerk edition catalog (`usvote/clerk/sources.py`, E17-S7, D138), which replaced its file-name rule.
- #750 tracks the OCR and second-reading aids (`second_read`, `band`, `ocr_halves`) left out here.
  For scanned editions, the `clerk-scan-reading` skill (#819) and `python -m usvote.clerk match`
  (#796) supersede `second_read.py` and `band.py`: `scripts/clerk_scan_read.py`'s `tile`
  replaces `band.py`, and blind readers matched by `match` replace `second_read.py`.
