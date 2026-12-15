# Clerk transcription fixtures (#764)

Editions in the transcription format described in `data/clerk/README.md` (D145), for
`tests/unit/test_transcription.py` and `tests/unit/test_transcription_checks.py`. Unlike the cross-check fixtures one level up, the
`1932/` directory holds a House Clerk edition's real figures.

- `synthetic/1960/` and `synthetic/1920/` hold invented figures and candidates under real
  state names, in directories named for the years they stand in for.
  - `1960` is a `printed` party-column edition. It has electoral-vote columns, a
    two-figure cell, cell, part and state-name notes, and every reading status.
  - `1920` is a `derived` candidate-column edition.
  - Their columns and rows add up, so #786's checksum tests can reuse them.
  - The tests validate them against invented pins. One test runs `check` on a copy to
    show that the catalog's pins reject it.
- `1932/` holds the 1932 edition's national table (pp. 42–43), as printed, and is
  validated against the catalog's pin.
  - The popular-vote figures are #727's transcription; its column and row totals are all
    exact.
  - The headings, the electoral-vote column, the row pages and the notes were read from
    the pinned PDF for #764.
  - The edition prints 34 in Pennsylvania's electoral-vote cell, and the column's cells
    sum to 529 against its printed total of 531. The cell is recorded as printed, and
    a `printed_mismatch` constant in `CLERK_CORRECTIONS` names it (#786, D146 (7)).
  - Page 1 also prints an "IMPORTANT" notice, dated February 3, 1933. It says the
    figures were reconciled with the governors' certificates and the grand totals
    corrected. The notice concerns where the figures came from, not what the totals
    count, so it is not in `denominator_none`. Whether the format needs a field for such
    a notice is for #769.

**The 1932 reading statuses are provisional until E17-S13 (#769) confirms them.** Each
status was recorded as follows:

- **48 state totals: `eye_check`.** #735 re-read each Total cell, because the 1932 state
  sections print no total.
- **13 figures: `second_reading`, read by eye in the state's candidate list (#735).**
  These are the figures #727's OCR match did not find.
- **223 figures: `second_reading`, found by an OCR match run for #764 over #727's OCR.**
  The match searched the pages from the previous state's heading page to the next
  state's, so a hit can fall in a neighboring state's race. Two first hits did:
  Delaware's Socialist figure and New Mexico's Communist figure matched congressional
  lines in the sections before them. Both were checked by eye on the state's own page (6
  and 22), and `printing_page` records that page.
- **12 figures under three digits: `single`.** They are too short to match.

When E17-S13 transcribes 1932, it moves `1932/` to `data/clerk/1932/` with `git mv` and
points the tests that read it at the new path (D145 (11)). It also checks every
`second_reading` against the presidential-elector line in the state's own section.

On what footing the Clerk material is here, see [`LICENSE`](../../../../LICENSE).
