# Clerk transcription fixtures (#764)

Editions in the transcription format `data/clerk/README.md` describes (D145), for
`tests/unit/test_transcription.py`. Unlike the cross-check fixtures one level up, the
`1932/` directory holds a House Clerk edition's real figures.

- `synthetic/1960/` and `synthetic/1920/`: invented figures, states and candidates, in
  directories named for the years they stand in for. `1960` is a `printed` party-column
  edition with electoral-vote columns, a two-figure cell, cell, part and state-name notes,
  and every reading status. `1920` is a `derived` candidate-column edition. Their columns
  and rows add up, so #786's checksum tests can reuse them. Tests validate them against
  invented pins, never the catalog.
- `1932/`: the national table of the 1932 edition (pp. 42–43), as printed. It is
  validated against the catalog's pin. The popular-vote figures are #727's transcription,
  whose column and row totals are all exact. The headings, the electoral-vote column, the
  row pages and the notes were read from the pinned PDF for #764. The edition prints 34 in
  Pennsylvania's electoral-vote cell, and the column's cells sum to 529 against its printed
  total of 531. That is recorded as printed and left to #786. Reading statuses:
  - 48 state totals: `eye_check`. #735 re-read each Total cell, since the 1932 state
    sections print no total.
  - 13 figures: `second_reading`, read by eye in the state's candidate list (#735). These
    are the figures #727's OCR match did not find.
  - 223 figures: `second_reading`. Each was found in the OCR of the state's own section
    pages, from the previous state's heading page to the next state's.
  - 12 figures under three digits: `single`, too short to match.

When E17-S13 transcribes 1932, it moves `1932/` to `data/clerk/1932/` with `git mv`,
confirms its reading statuses, and points the tests that read it there (D145).

On what footing the Clerk material is here, see [`LICENSE`](../../../../LICENSE).
