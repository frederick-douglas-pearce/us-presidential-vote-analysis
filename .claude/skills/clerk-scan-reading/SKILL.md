---
name: clerk-scan-reading
description: Read a scanned House Clerk "Statistics" edition (1920–1996, no text layer) twice, blind, as D150 (1) sets: render the pages upright and deskewed, tile the national table, batch the state sections for blind reader subagents, match their readings with `python -m usvote.clerk match`, and resolve what is left before `clerk check`. Use in a scanned-edition transcription story (E17-S10b #807, S10c #808, S11–S13 #767–#769) once the national table is transcribed and its sums pass.
---

# Reading a scanned Clerk edition

D150 (1) sets how a scanned edition's figures get their second reading: the national table is
read by eye from rendered, upright, deskewed pages; every figure is then read again, blind, in
its state's own section by reader subagents that are never given a transcribed figure; and
`python -m usvote.clerk match` (#796, D151) matches what they read to the table. This skill is
that procedure, with the judgment steps between the commands. The tool is
`scripts/clerk_scan_read.py` (`render`, `tile`, `batch`, `pad`, `reread`); its module docstring says
what each guard does. The two reader prompts are templates beside this file
(`section-reader.md`, `table-reader.md`), filled only by the script.

**Ground rules**

- **The corpus stays outside the repo** (D138; D151 (3)). Pass the edition's PDF by path; the
  script checks its sha256 against the catalog's pin before it renders anything. Every page
  image, tile, batch, reader file and alias file is written outside any git checkout (the
  script refuses otherwise). Commit no PDF, no image and no reader output.
- **Blind means blind.** A reader is given its state names and page images, never a figure
  from the table, a transcription, an OCR output or another reader's file. Spawn every reader
  as the `clerk-scan-reader` agent (`.claude/agents/clerk-scan-reader.md`, tools `Read` and
  `Write` only) with **exactly** the one line in its batch's `spawn.txt`, and nothing added:
  you have seen the table, so anything you add is a channel for its figures. **What remains:**
  a reader can still open a path it guesses, `data/clerk/<year>/table.tsv` included. The
  prompt and the agent's own instructions forbid it, but nothing stops it, so do not name a
  repo path, a figure or a state's result in anything a reader sees.
- **Describe what the page images hold, never a fault in the source.** A disagreement between
  two printings is recorded, not blamed (the editorial guardrails).

## Before you start

The national table is transcribed in the package's format (`data/clerk/README.md`;
`clerk-crosscheck` step 2) and **its sums pass**: every row and column adds up to its printed
total (`python -m usvote.clerk check <edition_dir>`, sums part). **Resolve a failing sum
before `match` runs**: re-read the cell on the table image first; if the printed figures
themselves do not tie, record it by a constant in `usvote/transcription_checks.py`, with its
row in `docs/corrections.md` (D146): a `printed_mismatch`, which changes no figure and pins the
difference the page shows, or a `set`, which replaces a figure with one the table's own cells,
totals or note yield (D141 (1)). **Stop for the owner** before writing either. `match` refuses
an edition whose sums fail.

## Steps

1. **Render** the national-table pages and every state-section page:

   ```
   uv run python scripts/clerk_scan_read.py render --year <Y> --pdf <path/to/Yelection.pdf> \
       --pages <first>-<last> --out <work>/pages
   ```

   300 dpi, set upright and deskewed (D150 (3)); `render.json` records each page's quarter
   turns and skew. A page the script cannot set upright unaided (a page of figures alone, a
   table whose columns read as strongly as its rows, or a page whose letters and figures
   disagree about which way is up) is listed as refused and exits 1: look at it and re-render
   that page alone with `--rotate <0|90|180|270>`, which `render.json` records. Expect this
   on a fair share of pages, from a fifth to a third of 1976's and 1980's. A page refused for
   its skew (beyond ±1.5°, the range #766 searched) is re-rendered with a wider `--max-skew`
   (at most 5) after you have seen on the image that it really is tilted that far; **stop for
   the owner** if it is tilted beyond 5°.

2. **Tile** each national-table page, so the table is read at about 200 dpi once a reader's
   image limits have scaled it:

   ```
   uv run python scripts/clerk_scan_read.py tile --image <work>/pages/p-NN.png \
       --label X0:X1 --header Y0:Y1 --body Y0:Y1 --figures X0:X1 --out <work>/tiles-NN
   ```

   Measure the four spans on the page image (the state-name column, the heading rows, the
   state rows, the figure columns). Each tile sets the state-name strip beside one band of
   figure columns, cut only at blank columns; `tiles.json` records each tile's effective dpi.
   The tiles are what you read the table on, and what `reread` gives a table re-reader.

3. **Batch** the state sections. Write the state-to-pages map by hand from the page images: one
   line per state, `<state><TAB><page>[,<page>...]`, the PDF pages its section's "For
   Presidential Electors" block and its recapitulation's presidential electors row are on, and
   nothing else (the script refuses any other field):

   ```
   uv run python scripts/clerk_scan_read.py batch --year <Y> --map <work>/map.tsv \
       --pages-dir <work>/pages --edition-tsv data/clerk/<Y>/edition.tsv --out <work>/batches
   ```

   About nine states to a batch (D150 (10)). Each `batch-KK/` holds copies of only its states'
   pages (each page whole and in two overlapping halves), its filled `prompt.md`, its
   `manifest.json` and its `spawn.txt`. The national-table pages come from `edition.tsv`'s
   `table_pages` (or `--table-pages`); a map that names one is refused. **Stop for the owner**
   if a state's section shares a page with the national table: it cannot be read blind this
   way.

4. **Spawn the readers**, one `clerk-scan-reader` agent per batch, each with its `spawn.txt`
   line and nothing else; batches may run in parallel. Each writes
   `<work>/batches/readers/batch-KK.tsv` in D151 (2)'s reader-file format, and returns, beside
   its rows, whether it found each state's block and recapitulation row, **which printing each
   note sits in** (D151 (4)), and anything else it noticed. Keep those answers: step 6 uses
   them. Re-spawn a batch whose file is missing or that reports a state not found, as a fresh
   agent, never with a hint. Then restore the reader files' trailing blank fields: a reader's
   file can come back with each line's trailing tabs stripped (both of #819's
   `clerk-scan-reader` runs did, even when the prompt asked for them), so a row with a blank
   `unclear` is short, and `match` refuses it. `pad` appends only the missing trailing blanks, into a copy:

   ```
   uv run python scripts/clerk_scan_read.py pad --readers <work>/batches/readers \
       --out <work>/batches/padded
   ```

5. **Match:**

   ```
   uv run python -m usvote.clerk match data/clerk/<Y> --readers <work>/batches/padded \
       --aliases <work>/aliases.tsv [--fusion]
   ```

   The alias file (D151 (4)) is kept outside the repo; a candidate-column edition whose
   headings print no party carries its whole party map there (1976). `--fusion` only where
   `research-pv-source.md` §11.3 records fusion lines for a candidate-column edition. `match`
   adds the `second_reading` rows `readings.tsv` lacks, changes no existing row, and prints a
   review list and the printings that disagree with the table.

6. **Resolve the review list**, item by item. Never guess a figure.
   - *A doubtful digit, an ambiguous support, a two-part cell:* look at the page image, and
     re-spawn a reader for that state if the image settles nothing.
   - *"Printing ambiguous" on a note figure:* the readers' step-4 answers say which printing
     each note sits in; add the line to the alias or reader file only as the image shows it.
   - *A label no alias resolves:* add it to the alias file (state-scoped where only one state
     prints it) and re-run `match`.
   - *A figure nothing supports ("no line"):* the state section prints it nowhere but the
     table, or a reader missed it. Re-read the section on the image; if it is printed only in
     the national table (or only inside a lumped line), go to step 7.
   - **Stop for the owner** on anything that would change what a figure means: a line credited
     to a nominee it does not name (D149), a decided drop, a ruled case.

7. **Re-read before any `eye_check`.** A figure printed nowhere in the edition but the
   national table takes `eye_check` only after a second blind reader re-reads it on the table
   (D150 (1)). Write the cells, one `<state><TAB><heading>` per line, and:

   ```
   uv run python scripts/clerk_scan_read.py reread --year <Y> --cells <work>/cells.tsv \
       --images <work>/tiles-NN/t-*.png --out <work>/reread
   ```

   Spawn one `clerk-scan-reader` per `cell-KK/` with its `spawn.txt` line. Where its answer
   equals the table, write the `eye_check` row by hand. **Stop for the owner** where it does
   not: re-read the cell yourself, and correct the transcription (its sums re-checked) or
   record the reading as the owner rules.

8. **Record each disagreement.** For every printing `match` listed as disagreeing with the
   table, decide by the images whether it is a real disagreement or a grouping (a
   recapitulation column that lumps several lines, D150 (5)). A real one takes a `differs`
   constant (D146 (5)) whose `other_figure` is the reader's reading of the other printing,
   with its row in `docs/corrections.md`. **Stop for the owner** with the list before writing
   the constants.

9. **Check:** `uv run python -m usvote.clerk check data/clerk/<Y>` must pass (structure, sums,
   corrections and the ruling checks, D146, D147). Then the story's own steps take over
   (`clerk-crosscheck` from step 3 on, for an edition MIT also covers).

## Non-goals

- **Matching** readers' output to the table: #796 (`python -m usvote.clerk match`).
- **The 1944–1972 recapitulation layout** in the section-reader prompt: #767, and #768 if it
  differs again. Edit only `section-reader.md`'s layout wording; the script needs no change.
- **The 1920s–1930s layout:** #769.
- **Machine OCR of the national table:** D150 (1) keeps it as an unrecorded cross-check; its
  aids stay with #750.
- **Root `CLAUDE.md`:** #798 names this skill and its script.
