---
name: clerk-crosscheck
description: Cross-check one scanned House Clerk "Statistics" edition's presidential returns against MIT, from a hand transcription of the national table to the overlap tables for .claude/specs/research-pv-clerk-overlap.md. Use when a research issue asks to compare a scanned Clerk edition with MIT (e.g. #732's 1980/1984/1988/1996), to add a scanned sample year to the overlap file, or to rerun #730's 1976 and 1992 comparisons.
---

# Clerk vs. MIT cross-check

The procedure #730 used for its scanned editions (1976, 1992) and #732 used for 1980–1996, as a
committed tool plus the judgment steps between its commands. It reads the edition's **national
table** for all three figures. For the text editions (2000–2024) #730 took the nominees' figures
from the candidate lists instead; this tool does not reproduce those years. The tool is
`scripts/clerk_crosscheck.py`; its module docstring specifies the input formats. The rule it
applies is `.claude/specs/research-pv-source.md` §11.3, and the results go in
`.claude/specs/research-pv-clerk-overlap.md`, the **overlap file**.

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
   images, by eye. #730 and #727 found automated OCR of the scans unusable; crop the State and
   figure columns from the rotated table pages and read them. Write a TSV:
   - a `state` column with MIT's upper-case labels (`DISTRICT OF COLUMBIA`);
   - one column per transcribed figure, **headed with the edition's own column label**
     (`Democratic`, `Republican`, `Total`, or the candidate's name where the edition prints
     candidate columns), so the grid can be widened later rather than re-transcribed (E17-S10);
   - a `page` column (the national table's PDF page, not the printed folio) and a `list_page`
     column (the PDF page or pages of the state's candidate list, written `14` or `14, 15`),
     which the overlap file cites as `<list_page>; table <page>`;
   - figures as printed integers with no separators; the printed totals row kept as `TOTAL`.

   A partial grid (only the two nominees and the Total) is normal. Every row must have exactly the
   header's fields; a stray tab is an error.

3. **Check the transcription against the table's own totals:**

   ```sh
   uv run python scripts/clerk_crosscheck.py checksum <table.tsv>
   ```

   Every column must sum to the printed `TOTAL` row. Add `--complete` only when every figure column
   is transcribed; only then do row sums apply. A mismatch is first a transcription error: re-read
   the cell. If the **printed table itself** does not add up (D137(2); 1960 New York and Florida are
   the known cases), confirm it on the page, then name the cell **and the difference the page
   shows** (sum minus printed) with `--accept-mismatch STATE:COLUMN=±N` (`TOTAL:COLUMN=±N` for a
   column sum). It is recorded and disclosed as a Clerk-side finding, never silently resolved; a
   further transcription error in the same cell or column still fails. Repeat until
   `checksum: OK`. Exit status: 0 OK, 1 failed checksum, 2 an input or usage error.

4. **Compare with MIT:**

   ```sh
   uv run python scripts/clerk_crosscheck.py compare <table.tsv> <mit.csv> <year> cmp<year>.json \
       --columns total=Total,rep=Republican,dem=Democratic [--accept-mismatch ...]
   ```

   `compare` runs the checksum again and refuses a failing table. The MIT side goes through the
   package (`transform_mit` → `reconcile_mit`): each nominee's votes summed over every MIT row for
   the candidate, fusion lines and write-in-flagged rows included, and MIT's `totalvotes` as the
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
   tables land there. Accepted printed-table mismatches are disclosed under the year's table. Add
   the agreement rate and summary to `research-pv-source.md` beside §11.

## Regression check

Before relying on a change to the tool, rerun #730's 1976 and 1992 hand tables (on issue #733's
first comment; add a header and the `TOTAL` row of the column sums, which #730 recorded as tying to
the printed totals) through `compare`. It must report 48 of 51 for 1976 (Colorado, Indiana, Iowa)
and 47 of 51 for 1992 (Florida, New York, Virginia, Wisconsin), as §11.4 does.

## What replaces what (E17)

- E17-S8's in-package checksum validator replaces `checksum`; `compare` calls whichever is current.
- `edition_file` reads each edition's file name from the Clerk edition catalog (`usvote/clerk/sources.py`, E17-S7, D138), which replaced its file-name rule.
- #750 tracks the OCR and second-reading aids (`second_read`, `band`, `ocr_halves`) left out here.
