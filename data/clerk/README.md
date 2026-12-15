# House Clerk transcriptions

The national tables of the House Clerk's *Statistics of the Presidential and Congressional
Election*, one directory per edition, `data/clerk/<year>/`. From E17-S14 the pipeline
will read these transcriptions and never the PDFs (D138 (e)). The PDFs are fetched from clerk.house.gov
and kept outside the repository (`python -m usvote.clerk corpus`).

On what footing this material is here, see [`LICENSE`](../../LICENSE) ("On quoted
material") and D144.

No edition is committed here yet. Each transcription story (E17-S9 to S13) adds its
editions, and adds each year to `TRANSCRIBED_YEARS` in `src/usvote/transcription.py` in
the same change.
`tests/unit/test_transcription.py::test_the_transcribed_years_match_the_committed_editions`
checks that the two agree, and
`test_data_clerk_holds_only_year_directories_and_its_readme` checks that nothing else is
committed here. The format is D145's; the 1932 national
table in this format is in `tests/fixtures/clerk/editions/1932/` until E17-S13 moves it
here.

## Locating the directory

Code reads it through `usvote.transcription.clerk_data_dir()`, which finds `data/clerk/`
from the module's own path in a checkout. The directory is outside `src/`, so it is not
in the wheel or the API image. Every reader takes a `data_dir` argument, which tests use
to pass fixture directories.

## The five files

All are tab-separated, UTF-8, with a header row and no quoting. Figures are whole
numbers with no separators.

| File | One row per | Columns |
|---|---|---|
| `edition.tsv` | metadata key | `key`, `value` |
| `columns.tsv` | printed column | `column_id`, `heading`, `page`, `vote_kind`, `party_printed`, `candidate`, `ev_column_id` |
| `table.tsv` | state, then a `TOTAL` row | `state`, `state_printed`, `page`, one column per `column_id` in `columns.tsv`'s order, then `total` where the edition prints row totals |
| `notes.tsv` | printed note marker | `marker`, `state`, `locus`, `column_id`, `part`, `text`, `page` |
| `readings.tsv` | popular-vote figure in a state row | `state`, `column_id`, `part`, `status`, `printing`, `printing_page`, `lines`, `qualifier`, `reading_note` |

**`edition.tsv` keys.**
- `year`; `source_url` and `sha256`, which must equal the edition catalog's pin
  (`usvote/clerk/sources.py`).
- `citation`, which credits the Office of the Clerk, U.S. House of Representatives, and
  clerk.house.gov, and carries the edition's `source_url` (D138 (c)).
- `table_title`, `table_title_page` and `table_pages` (`42` or `42-43`).
- `column_type`, `candidate` or `party`.
- `measure_heading` and `measure_heading_page`: the edition's heading on what a figure
  is, quoted (D140 (1)).
- `denominator_wording`, `denominator_page` and `denominator_note`: the edition's own
  wording on what its totals count, quoted. Where the edition prints none,
  `denominator_none` says so instead.
- `denominator_kind`, `printed` or `derived` (D140 (2)), and `denominator_rule`: one
  sentence for `derived`, empty for `printed`.

**`table.tsv`.**
- `state` is the state's full name as the state dimension spells it, and every file keys
  on it. `state_printed` holds the printed label only where it differs (`Dist. of Col.`,
  `Grand total`).
- A cell holds its figure as printed. A cell that prints two figures holds both,
  separated by `;` in print order (1932 Pennsylvania's Scattering cell is `725;34`). An
  empty cell is one the edition leaves empty. No note marker is written in the grid.
- `state`, `state_printed`, `page` and `total` are reserved names.
- A cell's address is (year, state, `column_id`, part). A part names one figure of a cell
  that prints two, numbered from 1 in print order; a cell that prints one figure (or none)
  is addressed with no part, and `notes.tsv` gives it none (D146 (4)). `readings.tsv` keys
  every figure by part, so a one-figure cell's reading is part 1.

**`columns.tsv`.**
- `heading` is the printed heading on one line. A hyphen the printer added to break a word
  at a line end is dropped, and case and punctuation are as printed.
- `vote_kind` is `popular` or `electoral`. Electoral-vote cells are kept only as a
  record of what the table prints. The Archives spine supplies electoral votes (D006),
  and D024 §5 keeps elector counts out of structured warehouse columns (D145 (5)). So the
  reader keeps these cells apart, in `Row.electoral_cells`, and
  `tests/unit/test_layering.py::test_only_allowlisted_modules_read_electoral_cells`
  limits which modules may read them.
- `party_printed` is the party the heading prints, if any (D139 (4)).
- `candidate` is the spine candidate the column maps to under D141 (1), spelled as the
  Archives spell it, or empty where the column names no spine candidate. In a
  party-column edition, `ev_column_id` names the electoral-vote column whose heading pairs
  the party with its nominee, and a popular column that names a candidate must carry
  one: there the mapping runs only through the electoral-vote heading (D141 (1)).
- Popular-vote headings are unique within an edition.

**`notes.tsv`.** `locus` is `cell` (with `column_id`, and `part` when the note marks one
figure of a two-figure cell) or `state_name`. `text` is the note as printed, and `page`
is where its text is printed. A marker has one text on each page that prints it, so a
footnote printed on both pages of a table, or markers that restart on each page, are
transcribed as printed.

**`readings.tsv`.**
- Every popular-vote figure in a state row has exactly one reading row: each part of a
  two-figure cell, and the `total` cell. The `TOTAL` row and electoral-vote cells have
  none.
- `status` is `second_reading` (read again in another printing: `printing` is
  `candidate_list` or `recapitulation`, with `printing_page`), `eye_check` (re-read on
  the page where no second printing exists) or `single`.
- `eye_check` and `single` must say why in `reading_note`; the publication gate treats
  both as a named single reading.
- `lines` names the printed lines summed where the second reading is a sum.
- `qualifier` is `digit_unclear` where a digit is not fully legible, and `reading_note`
  names the digit.
- A disagreement between printings that the owner rules on is recorded by its correction
  constant (#786), not by a status.

## Checking a transcription

```
python -m usvote.clerk check 1932                               # data/clerk/1932/
python -m usvote.clerk check tests/fixtures/clerk/editions/1932 # any directory
```

`check` runs the structural checks in `usvote.transcription`, then the checksums and
corrections in `usvote.transcription_checks` (#786, D146). The heading map, ruled cases and
note detector belong to #787.

## Checksums and corrections

Every edition is added up against its own printed totals:

- each column (every popular-vote column, `total` where printed, and every electoral-vote
  column), its state rows against the `TOTAL` row's cell; a two-figure cell counts as the sum
  of its parts, and an empty cell as 0;
- where the edition prints row totals, each state's popular-vote figures against its `total`
  cell, and the `TOTAL` row's popular-vote cells against its `total` cell (the grand total).
  Electoral-vote cells are never in a row sum.

A sum that does not add up fails unless a constant in `CLERK_CORRECTIONS`
(`src/usvote/transcription_checks.py`) accounts for it: a valid `printed_mismatch` on a cell
in the sum (the figure stands, at the difference the page shows), or a `set` that replaces a
popular-vote figure with one the table itself yields. A `differs` (another printing
disagrees; no figure changes) clears no sum. Each constant has a test and a row in
`docs/corrections.md`. A sum whose printed cell is empty while a summed cell prints a figure
fails as printing no total, and no constant clears it; a sum with both sides empty ties.
Neither a `set` nor a `printed_mismatch` may name an empty cell. The sums run as soon as `columns.tsv` and `table.tsv` are well formed, so a
transcription can be added up before its readings are finished.

A reader that uses the figures goes through `load_checked_edition`, which validates the
edition and returns it with its `set` corrections applied.
