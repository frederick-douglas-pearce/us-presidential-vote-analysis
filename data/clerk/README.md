# House Clerk transcriptions

The national tables of the House Clerk's *Statistics of the Presidential and Congressional
Election*, one directory per edition, `data/clerk/<year>/`. From E17-S14 the pipeline
will read these transcriptions and never the PDFs (D138 (e)). The PDFs are fetched from clerk.house.gov
and kept outside the repository (`python -m usvote.clerk corpus`).

On what footing this material is here, see [`LICENSE`](../../LICENSE) ("On quoted
material") and D144.

The editions committed here are 1976 and 1980 (E17-S10a, D150), 1984 and 1988
(E17-S10b, D152), 1992 (E17-S10c, D153) and 1996 (E17-S10d, D154), read by eye from the
scans by D150 (1)'s procedure, and 2000, 2004, 2008, 2012, 2016, 2020 and 2024 (E17-S9, D148), from their text
layers. Each transcription story (E17-S9 to S13) adds its editions, and adds each year to
`TRANSCRIBED_YEARS` in `src/usvote/transcription.py` in the same change.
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
figure of a two-figure cell), `state_name`, or `heading` (a note on a popular-vote column's
heading: `column_id` names the column, `state` and `part` are empty, and the column must name
no candidate; D148). `text` is the note as printed, and `page`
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
- `lines` names the printed lines summed where the second reading is a sum. Where every
  ` + `-separated term ends in a figure, the terms must add up to the cell, after its `set`
  corrections (D150 (1); `usvote.transcription_checks.lines_problems`, run by `check`). A
  free-text `lines` ("all 7 presidential-elector lines") is not summed.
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
corrections in `usvote.transcription_checks` (#786, D146), then, on an edition that passes,
the ruling checks that need no electoral vote (#787, D147; below).

```
python -m usvote.clerk rulings 2000 2004   # named years
python -m usvote.clerk rulings             # every year in TRANSCRIBED_YEARS
```

`rulings` runs the full ruling check, `ruling_problems`, on each committed edition, with each
state's electoral-vote recipients read from the local warehouse (#803, D147 (7)). It needs the
libpq `PG*` settings with `PGPASSWORD` set. The recipients are on the counted measure, and a
state whose recipients differ on the cast measure fails the run until the owner rules on it.

## The heading map and the ruled cases

Two hand-written literals say what a printed heading and a noted figure mean (D141 (9), (10);
D147). A transcription story adds its year's entries in the change that commits the edition
(E17-S9's are 2000–2024, D148; E17-S10a's are 1976 and 1980, D150; E17-S10b's are 1984
and 1988, D152; E17-S10c's are 1992, D153; E17-S10d's are 1996, D154), and
`tests/unit/test_transcription.py::test_every_ruling_literal_year_is_a_transcribed_year`
refuses an entry for a year not committed here. On an edition whose rulings are not yet
written (the 1932 test fixture until E17-S13), `check` lists the headings and noted figures
to rule.

- `CLERK_HEADING_MAP` (`src/usvote/transcription_headings.py`): (year, heading) to a set of
  party codes, citing edition and page. In a party-column edition the key is each popular-vote
  column's heading; in a candidate-column edition, the party the candidate's heading prints (a
  column printing no party, such as Scattering, takes none). Checked both ways: a printed
  heading with no entry fails, and so does an entry for a heading the edition does not print.
- `CLERK_RULED_CASES` (`src/usvote/transcription_rulings.py`): one entry per (year, state,
  locus), the locus a cell (by heading, or `total`), a note on the state's name, or a
  candidate with electoral votes in the state and no figure there; with its outcome (a
  candidate, the state's total, or no figure), its citation and the grain of the note it
  serves. `check` fails on any noted popular-vote or total cell, or noted state name, with no
  entry, and on any cell or state-name entry of the edition's year that names no transcribed
  locus (a cell entry needs a non-empty cell); a no-figure entry resolves only in
  `ruling_problems`. The checks that need each state's
  electoral-vote recipients (a split state, a recipient with no figure) take them from the
  spine: each transcription story runs `ruling_problems` against the warehouse with
  `python -m usvote.clerk rulings` and records the run in its PR, and E17-S14's load runs it
  on every edition.
- `CLERK_CREDITED_LINES` (same module): each line printed inside another popular-vote cell
  and credited to a candidate whole (D149): the year, state, the cell's heading, the line's
  label as the cell's reading lists it, its figure, the candidate, the tie
  (`candidate_list`, the edition's candidate list labels it as that party's candidate, or
  `cited`, an owner exception citing an official record) and the citation. The cell's
  printed figure and the state's total stay as printed: the cell's figure still includes
  its credited lines, so a sum that counts the cell never also counts them. `check` fails on
  a line whose cell prints more than one figure or maps to a candidate, whose cell's reading
  is not a `second_reading` listing `<label> <figure>` among its ` + `-separated `lines`
  (which, where every line carries a figure, must add up to the cell), whose cell's note
  does not print the figure (as a whole number) and the line's party, or whose candidate
  heads no popular-vote column (for a `candidate_list` tie, none printing the party whose
  candidate the label names); on lines exceeding their cell; on a credited candidate with no
  `figure_note` entry; and on a `figure_note` entry on a cell with no note of its own that
  no credited line (or D141 (7)'s pair) explains.
- `CLERK_MIT_DECIDED_DROPS` (same module): each line the Election Lab's 1976–2024 figures
  credit to a candidate that the Clerk's figures leave out, with the line's figure and the
  decision (D149 (5), (8)). `check` fails on a drop whose `<line> <figure>` no second
  reading in its state's row lists, whose listing reading's lines do not all carry a figure,
  or whose cell's note does not print the figure and the line's party (D150 (1)). E17-S14 (#770) will check each nominee figure in D149
  (8)'s key set against the credited lines and this literal.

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
