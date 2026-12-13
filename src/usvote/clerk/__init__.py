"""The House Clerk's *Statistics* as a popular-vote source, 1920–2024 (E17, D137/D143).

A source subpackage under D015, a sibling of :mod:`usvote.mit` and :mod:`usvote.ucsb`.
Its source-name literal, :data:`usvote.pv.source.SOURCE_CLERK`, lives in
:mod:`usvote.pv.source`, not here, so the shared popular-vote layer can name it without
importing a source subpackage (the D006 ``source -> pv`` direction).

What is here today (E17-S7):

- :mod:`usvote.clerk.sources`: the Clerk edition catalog, the committed sha256 pin for
  each of the 27 editions (D138 (d)). Stdlib-only.
- :mod:`usvote.clerk.config`: ``USVOTE_CLERK_CORPUS_DIR``, the corpus directory outside
  the repository (D138 (b)).
- :mod:`usvote.clerk.scrape`: the fetch (``python -m usvote.clerk corpus``) and the
  offline check of a local corpus (``python -m usvote.clerk verify``), D138 (a).

Which story adds the rest: E17-S8 the transcription format and its validator; E17-S14
the load into ``dwh.pv_votes`` and precedence, and is expected to add the ``load``
command (recorded on #770); E17-S15 the overlap gates and coverage guard. Where their
modules live is theirs to decide.

**No figures load from here yet**, and the PDF corpus is a verification input, never a
build input (D138 (e)): the pipeline will read the committed transcriptions only
(E17-S8, S14).

**No code here names the EC votes fact.** EC facts reach a popular-vote source through
:mod:`usvote.spine`; ``tests/unit/test_layering.py`` scans this subpackage for it.
"""
