# Synthetic Clerk cross-check fixtures (#733)

Invented figures for `tests/unit/test_clerk_crosscheck.py`: `classify.json` and
`lines.tsv` copy nothing from a House Clerk edition, MIT or UCSB. The 51-jurisdiction
editions the comparison tests need are generated in the test module. The `editions/`
directory is a different set, the transcription fixtures, and its `1932/` holds a House
Clerk edition's real figures (see `editions/README.md`).
