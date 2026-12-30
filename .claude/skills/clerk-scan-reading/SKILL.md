---
name: clerk-scan-reading
description: Read a scanned House Clerk "Statistics" edition (1920–1996, no text layer) twice, blind, as D150 (1) sets: render the pages upright and deskewed, tile the national table (which is transcribed from the tiles and must pass its sums), batch the state sections for blind reader subagents, match their readings with `python -m usvote.clerk match`, and resolve what is left before `clerk check`. Use in a scanned-edition transcription story (E17-S10b #807, S10c #808, S10d #833, S11–S13 #767–#769), from its first render.
---

# Reading a scanned Clerk edition

D150 (1) sets how a scanned edition's figures get their second reading: the national table is
read by eye from rendered, upright, deskewed pages; every figure is then read again, blind, in
its state's own section by reader subagents that are never given a transcribed figure; and
`python -m usvote.clerk match` (#796, D151) matches what they read to the table. This skill is
that procedure, with the judgment steps between the commands. The tool is
`scripts/clerk_scan_read.py` (`render`, `tile`, `batch`, `pad`, `reread`); its module
docstring says what each guard does and what it leaves to you. The two reader prompts are
templates beside this file (`section-reader.md`, `table-reader.md`), filled only by the script.

**Ground rules**

- **The corpus stays outside the repo** (D138; D151 (3)). Pass the edition's PDF by path; the
  script checks its sha256 against the catalog's pin before it renders anything. Every page
  image, tile, batch and readers directory the script writes is outside any git checkout (it
  refuses otherwise). The alias file is yours to write: keep it outside the repo too, since
  nothing checks it. Commit no PDF, no image and no reader output.
- **Blind means blind.** A reader is given its state names and page images, never a figure
  from the table, a transcription, an OCR output or another reader's file. Spawn every reader
  as the `clerk-scan-reader` agent (`.claude/agents/clerk-scan-reader.md`: tools `Read` and
  `Write` only, model `claude-sonnet-5-5`) with **exactly** the one line in its `spawn.txt`,
  and nothing added: you have seen the table, so anything you add is a channel for its
  figures. A reader never writes into a file that exists: every re-read is a fresh `batch` or
  `reread` run (steps 5 and 8).
- **What remains is yours to keep closed.** The script checks that a state name or heading
  carries no digit and that no prompt value carries a control character; it cannot see a
  figure spelled in words. So never write a figure, in words or digits, in a state name, a
  heading or an `--out` path. And a reader can still open a path it guesses,
  `data/clerk/<year>/table.tsv` included: the prompt and the agent's instructions forbid it,
  but nothing stops it, so never name a repo path, a figure or a state's result in anything a
  reader sees.
- **Describe what the page images hold, never a fault in the source.** A disagreement between
  two printings is recorded, not blamed (the editorial guardrails).
- **Anything this skill does not name stops for the owner.**

## Steps

1. **Render** the national-table pages and every state-section page:

   ```
   uv run python scripts/clerk_scan_read.py render --year <Y> --pdf <path/to/Yelection.pdf> \
       --pages <first>-<last> --out <work>/pages
   ```

   300 dpi, set upright and deskewed (D150 (3)); `render.json` records each page's quarter
   turns and skew. A blank page is refused as blank: leave it out. A page the script cannot
   set upright unaided (a page of figures alone, a table whose columns read as strongly as its
   rows, or a page whose letters and figures disagree about which way is up) is listed as
   refused, and the run exits 1. Expect this on a fair share of pages, from a fifth to a third
   of 1976's and 1980's. Look at the raw page, then render it again **into the same
   `<work>/pages`** with `--rotate <D>`, where `D` is the counter-clockwise turn in degrees
   (0, 90, 180 or 270) that sets the raw page upright: `render` adds it to the directory and
   to `render.json`. Nothing checks a turn you give, so open the written image and confirm it
   reads upright. A page refused for its skew (beyond ±1.5°, the range #766 searched) is
   rendered again with a wider `--max-skew` (at most 5) once you have seen on the image that
   it is tilted that far. **Stop for the owner** if a page is tilted beyond 5°, or if a page
   was set upright wrong (render it into a fresh `--out`, after the owner rules).

2. **Tile** each national-table page:

   ```
   uv run python scripts/clerk_scan_read.py tile --image <work>/pages/p-NN.png \
       --label X0:X1 --header Y0:Y1 --body Y0:Y1 --figures X0:X1 --out <work>/tiles-NN
   ```

   Measure the four spans on the page image (the state-name column, the heading rows, the
   state rows, the figure columns). Each tile, `p-NN-t-KK.png`, sets the state-name strip
   beside one band of figure columns, cut only at a gutter that is blank over the headings
   and the rows; `tiles.json` records each tile's effective dpi. The defaults size tiles to
   read at 200 dpi or better under the image limits of the reader's model,
   `claude-sonnet-5-5`, as #819 took them (a long edge of 2,576 px and 4,784 visual tokens);
   for a model with the standard limits, pass `--max-side 1568 --max-tokens 1568`. The same
   limits apply to you when you read the tiles. A gutter must be at least as wide as the
   page's digits are tall (`tiles.json` records both), so the lane the thousands commas
   leave is never cut at. A heading that spans the gutters leaves nowhere to cut, and
   `tile` refuses: narrow `--figures` to the columns under one heading group, and tile
   the rest in a second run into its own directory (`<work>/tiles-NN-2`): each run names
   its tiles from `t-01`. **Stop for the owner** if the table cannot be tiled without
   cutting a heading or a figure.

3. **Transcribe the national table from the tiles, and pass its sums.** Write the edition
   directory in the package's format, every cell of the table (`data/clerk/README.md`;
   `clerk-crosscheck` step 2). Every row and column must add up to its printed total
   (`python -m usvote.clerk check <edition_dir>`, sums part) before step 6, since `match`
   refuses an edition whose sums fail. Resolve a failing sum by re-reading the cell on its
   tile first. If the printed figures themselves do not tie, record it by a constant in
   `usvote/transcription_checks.py`, with its row in `docs/corrections.md` (D146): a
   `printed_mismatch`, which changes no figure and pins the difference the page shows, or a
   `set`, which replaces a figure with one the table's own cells, totals or note yield
   (D141 (1)). **Stop for the owner** before writing either.

4. **Batch** the state sections. Write the state-to-pages map by hand from the page images:
   one line per state, `<state><TAB><page>[,<page>...]`, the PDF pages its section's "For
   Presidential Electors" block and its recapitulation's presidential electors row are on, and
   nothing else (the script refuses any other field):

   ```
   uv run python scripts/clerk_scan_read.py batch --year <Y> --map <work>/map.tsv \
       --pages-dir <work>/pages --edition-tsv data/clerk/<Y>/edition.tsv --out <work>/batches
   ```

   About nine states to a batch (D150 (10)). Each `batch-KK/` holds copies of only its states'
   pages (each page whole and in two overlapping halves), its filled `prompt.md`, its
   `manifest.json` and its `spawn.txt`; the readers write into `<work>/batches/readers/`. The
   national-table pages come from `edition.tsv`'s `table_pages` (or `--table-pages`); a map
   that names one is refused. **Stop for the owner** if a state's section shares a page with
   the national table: it cannot be read blind this way.

5. **Spawn the readers**, one `clerk-scan-reader` agent per batch, each with its `spawn.txt`
   line and nothing else; batches may run in parallel. Each writes
   `<work>/batches/readers/batch-KK.tsv` in D151 (2)'s reader-file format, and returns, beside
   its rows, whether it found each state's block and recapitulation row, **which printing each
   note sits in** (D151 (4)), and anything else it noticed. Keep those answers: step 7 uses
   them.

   **Reading again.** A reader that wrote no file, or reports a state not found, is never
   re-spawned on its old batch. Write a map of just the states to read again and run `batch`
   into a fresh `--out` (`<work>/again-1`, then `again-2`), and spawn its readers as above. If
   a state is still not found after one fresh read, **stop for the owner**.

   Then assemble `match`'s input. A reader's file can come back with each line's trailing tabs
   stripped (both of #819's `clerk-scan-reader` runs did, even with the prompt asking for
   them), so a row with a blank `unclear` is short and `match` would refuse it. `pad` restores
   only those trailing blanks, into a copy, and takes the readers directories in order: a
   state read in a later one replaces its rows from the earlier ones.

   ```
   uv run python scripts/clerk_scan_read.py pad --readers <work>/batches/readers \
       [--readers <work>/again-1/readers ...] --out <work>/padded
   ```

   `pad` prints each state read again, and whether the new read gives the same labels,
   figures, lines and notes. A different figure reads differently, even where the first
   reader doubted it, and so does a line one read has and the other lacks; the same
   figures read the same, whatever either reader doubted. **Stop for the owner** where it
   prints `READS DIFFERENTLY`, with both readers' files: taking the later read without a
   ruling would be choosing between two readers.

6. **Match:**

   ```
   uv run python -m usvote.clerk match data/clerk/<Y> --readers <work>/padded \
       [--aliases <work>/aliases.tsv] [--fusion]
   ```

   An edition that prints both "Other Parties" and "Other (Scattering, Write-ins, etc.)"
   (1984, 1988, 2000–2012) needs no alias for its scattering lines: a heading "Other
   (<list>)" takes the catch-alls it lists and a bare "Other", and Other Parties stays the
   residual (D152). An alias file (D151 (4)) is needed where the readers' labels do not
   name a column the way `columns.tsv` does: a candidate-column edition whose headings
   print no party carries its whole party map there (1976), and a party-column edition
   may need none. A state-section line printed "<state's label> (<party> candidate)", as
   1996's are (its headnote: "the most commonly used name is listed in parentheses"), needs no
   alias where the name before " candidate" is a column's heading or printed party: where its whole parenthetical
   names no column, `match` looks up the parenthetical's text before " candidate", one trailing
   " party" removed, so "Liberal (Democratic candidate)" is matched to the Democratic column
   (D154). A name printed another way (1996's "U.S. Taxpayers" and "Taxpayers", for the
   heading "U.S. Taxpayers/Taxpayers") takes an edition alias. Where the table prints such a line
   under another column than its parenthetical names, the remedy is a state alias on the
   parenthetical's whole text ("Reform candidate" → the Independent column), which `match`
   reads first; step 6's stop applies to it. **Stop for the
   owner** before an alias row maps a label to a column the label does not itself name (a
   party to its candidate, a state's own label for a line) unless the owner has already ruled
   on it, and before `--fusion` where `research-pv-source.md` §11.3 records no fusion lines
   for the edition. `match` adds the `second_reading` rows `readings.tsv` lacks, changes no
   existing row, and prints its report (step 7).

7. **Resolve the report**, section by section. Never guess a figure, and never edit a reader's
   file or write a reading into one.
   - **review**, by reason:
     - *doubtful digit*: read the state again (step 5). Never settle a digit by your own
       eye: you have seen the table. If the re-read still doubts it, **stop for the owner**.
     - *ambiguous* (several supports), *two-part cell*, *line shared with* another column,
       *too many lines to search*: look at the images and **stop for the owner** with what
       they show.
     - *unresolved label*: an alias may resolve it (step 6's stop applies); re-run `match`.
       For a "(<party> candidate)" line, alias the parenthetical's whole text, not the whole
       label: an alias on the whole label still meets the parenthetical (step 6).
     - *no line*: the state section prints the figure nowhere, or a reader missed it. Look at
       the section's image. If a reader missed it, read the state again (step 5). If it is
       printed only in the national table (or only inside a lumped line), go to step 8.
     - *no reader file*: the state was never read: add it to a fresh `batch` run (step 5).
     - *label … disagrees with ruling literal*: **stop for the owner**.
   - **differs candidates**: step 9.
   - **lines against an empty cell**, **labels sent to the residual catch-all**, **unresolved
     lines**: check each against the images; where a line is not a grouping the table
     already prints (D150 (5)), **stop for the owner**.
   - **note figures**: a note whose printing `match` reports as ambiguous supports nothing.
     **Stop for the owner** with the note, its cell and the reader's step-5 answer on which
     printing it sits in; the owner rules whether a row is written for it.
   - **ruling literals carried by no reading**, **existing rows that differ**: **stop for the
     owner**.
   - **Stop for the owner** on anything that would change what a figure means: a line credited
     to a nominee it does not name (D149), a decided drop, a ruled case.

8. **Re-read before any `eye_check`.** A figure printed nowhere in the edition but the
   national table takes `eye_check` only after a second blind reader re-reads it on the table
   (D150 (1)). Write the cells, one `<state><TAB><heading>` per line, and pass the tiles of
   one tile run of the page that holds those rows (tiles of several pages may be passed
   together: their names differ by page). Where a page was tiled in two runs, cells under
   the second run's columns go in a separate `reread` with its own `--out`: the two runs'
   tiles share names, and `reread` refuses a name given twice.

   ```
   uv run python scripts/clerk_scan_read.py reread --year <Y> --cells <work>/cells.tsv \
       --images <work>/tiles-NN/p-NN-t-*.png --out <work>/reread-1
   ```

   Spawn one `clerk-scan-reader` per `cell-KK/` with its `spawn.txt` line. Where its answer
   equals the table, write the `eye_check` row by hand. **Stop for the owner** where it does
   not: re-read the cell yourself, and correct the transcription (its sums re-checked) or
   record the reading as the owner rules.

9. **Record each disagreement.** For every printing `match` listed as disagreeing with the
   table, decide by the images whether it is a real disagreement or a grouping (a
   recapitulation column that lumps several lines, D150 (5)). A real one takes a `differs`
   constant (D146 (5)) whose `other_figure` is the reader's reading of the other printing,
   with its row in `docs/corrections.md`. **Stop for the owner** with the list before writing
   the constants.

10. **Check:** `uv run python -m usvote.clerk check data/clerk/<Y>` must pass (structure,
    sums, corrections and the ruling checks that need no electoral vote, D146, D147); the
    rest of the ruling checks are `uv run python -m usvote.clerk rulings <Y>` (D147 (7)).
    Then the story's own steps take over (`clerk-crosscheck` from step 3 on, for an edition
    MIT also covers).

## Non-goals

- **Matching** readers' output to the table: #796 (`python -m usvote.clerk match`).
- **The 1944–1972 recapitulation layout** in the section-reader prompt: #767, and #768 if it
  differs again. Edit only `section-reader.md`'s layout wording; the script needs no change.
- **The 1920s–1930s layout:** #769.
- **Machine OCR of the national table:** D150 (1) keeps it as an unrecorded cross-check; its
  aids stay with #750.
- **Root `CLAUDE.md`:** #798 names this skill and its script.
