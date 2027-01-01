# US Presidential Vote Analysis — House Clerk Popular-Vote Ingestion Backlog (E17)

> **Status: Phase 0 DONE; D137 ACCEPTED (D143, 2026-12-11).** This file is the durable record
> of every story (E17-S8 was split four ways on 2026-12-13, see Phase 1; E17-S10 three ways on
> 2026-12-17, and E17-S10c two ways on 2026-12-27, see Phase 2). E17-S6 (#742) recorded
> D137's acceptance in D143 and updated the Phase 1–4 bodies below with the decisions Phase 0
> produced (D138–D143); they are filed from this file as written. Issue numbers for filed
> stories are in the Story map.
>
> **Original status: DRAFT (2026-12-06).** Scoped by the `pm` agent from D137 (proposed),
> `research-pv-source.md` §11–§12, and #727/#730/#732/#733/#735. **D137 is proposed, not
> accepted**, and its own text says its follow-on is filed only after acceptance. The owner
> asked for the breakdown now, so this file makes the acceptance gate **explicit stories (Phase
> 0) that block every build story (Phases 1–4)**. Phase 0 can be filed now; Phases 1–4 are
> ready-to-file bodies to be filed after E17-S6 records the acceptance (or discarded if it records
> a rejection). Decisions referenced as D0NN/D1NN live in [`decisions.md`](decisions.md). New
> decisions are written as "the next free D-slot", not a hard-coded number: slots drift.

## Why

The public path serves popular vote for 1976–2024 only (MIT, CC0; D016). MIT will not extend
before 1976 (#565). The Clerk of the House has published *Statistics of the Presidential and
Congressional Election* for every election since 1920; §11.1 and §12.1 find every edition a U.S.
Government work, redistributable. D137 proposes the Clerk as the public popular-vote source for
**1920–2024**: fourteen more elections with a public popular vote, and therefore fourteen more
elections with a public PV share, hybrid score and flips. That is the project's thesis reaching
back across the New Deal, 1948, 1960 and 1968.

## Product frame

1. **The acceptance gate is work, not a formality.** D137's preconditions are #732, #735 and
   five open questions (D-a..D-e). Each is a story here; a sixth story records acceptance.
2. **One addition to the preconditions** (E17-S5; owner ruling 2026-12-06): how mixed, unpledged and fused
   slates map to candidates. D137 (1) settles the *absent* figure (1948 Alabama) but not the
   *undivided* one: the 1960 Alabama Democratic slate (324,050, electors split 5 Kennedy / 6
   Byrd) decides how much popular vote Kennedy is credited with nationally, a long-disputed
   historical question. Mapping a party column to its nominee by default (§12.5) would publish
   an answer to it without anyone deciding to. The editorial guardrail (every historical claim
   checked) makes this an owner ruling before any figure ships.
3. **The transcription tool is not an OCR parser** (§12.3, D137 Follow-on). Each edition becomes
   a committed, checksummed transcription; the pipeline reads the transcription, not the PDF.
4. **Per-edition publication gate** (D137 Follow-on): no edition reaches the public path until it
   has column checksums, row checksums where printed, and a second reading of every figure
   where a second printing exists, with single readings named.
5. **One public cutover (ruled 2026-12-11, D143 (7); OQ1).** Snapshot, API and dashboard cut over together
   (D034) once all 27 editions pass the gate. A staged cutover is possible (1920–1972 first) but
   builds a mixed-source window D137 (6)/(7) only needs if precedence ever falls through.
6. **Wording through `ba`** (root CLAUDE.md "Who writes wording"): every API published string,
   dashboard label, glossary entry and disclosure sentence.
7. **Blog follow-up (note only, no story).** Fourteen newly public elections, and whatever the
   hybrid shows for them, are a natural "Counted, Not Assumed" post after the cutover, drafted by
   `marketer` under the two guardrails. Nothing critical of MIT, UCSB or the Clerk; the
   comparisons are agreement disclosures (§12.4).

### Carry-forward constraints

- **Layering (D015/D027).** `usvote/clerk/` is a sibling of `usvote/mit/` and `usvote/ucsb/`:
  `clerk -> pv`, `clerk -> spine/years`, never `clerk -> mit|ucsb`, and no top-level module
  except `warehouse.py`/`__main__.py` imports `usvote.clerk`. The layering tests gain `clerk`.
- **UCSB firewall (D022/D030).** The Clerk-vs-UCSB comparison is local-only and reported in
  aggregate (`research-pv-overlap.md` §2). Nothing UCSB-derived reaches the public path.
- **Append-only column contracts.** `EC_PV_COLUMNS`, `HYBRID_*_COLUMNS` take new columns at the
  end; `snapshot_schema.DATA_COLUMNS` stays an independent explicit list (D047 §3).
- **Hand-set boundaries (D048/D052).** Floors and coverage bounds are constants, never observed.
- **Decision log is append-only.** D137 is not edited; acceptance and each open question land as
  new entries.

## Label conventions

- Epic label: **`epic:clerk-ingestion`** (new). Description: *"E17: ingest the House Clerk's
  Statistics as the public popular-vote source, 1920–2024 (D137)"*. Suggested color `5319E7`
  (E3's, its research parent) or any free one. The GitHub MCP tool set has no label tool, so a
  label first created through `create_issue` arrives gray with no description; create it first:
  `gh label create "epic:clerk-ingestion" --color 5319E7 --description "E17: ingest the House Clerk's Statistics as the public popular-vote source, 1920–2024 (D137)"`
- Carried rows #732, #733, #735 **keep `epic:pv-source-research`** (they are D137's evidence, E3's
  output) and are listed in E17's checklist as carried rows.
- Type labels: `research`, `enhancement`, `infrastructure`, `documentation`, `testing`.
- Priority: Phase 0 and the critical path are `priority:high`; S18 (USGOV parties) is
  `priority:medium`.

## Open questions for the owner (not D137's D-a..D-e; those are stories)

| # | Question | Recommendation |
|---|---|---|
| OQ1 | One cutover after all 27 editions pass the gate, or two (1920–1972 first, 1976–2024 swap later)? | **Ruled 2026-12-11 (D143 (7)): one.** Two means a mixed window: a provenance pair per source in `snapshot_meta`, per-state-year source disclosure on every surface (D137 (7)), and two D034 cutovers. 9 of 27 editions are already wholly or partly transcribed. Revisit only if transcription runs long. |
| OQ2 | Who runs #735? | **Ruled 2026-12-06: split, as recommended.** Split: the loop records an eye-check pass from 300-dpi crops (a second reading, research route); the **owner** spot-checks a sample and signs off; the *Congressional District Data Book* item is owner-run (library access) or explicitly dropped. |
| OQ3 | Add E17-S5 (slate mapping) to D137's acceptance preconditions? | **Ruled 2026-12-06: yes.** |
| OQ4 | Bundle #606 and #495 (API additions) into E17-S19's schema bump, to avoid a second cutover? | **Ruled 2026-12-11 (D143 (7)): not bundled.** S19 stays single-concern; they ride a later bump. |
| OQ5 | Label name `epic:clerk-ingestion`? | **In use:** the label was created with #743. |

---

## Epic issue body

**Filed:** #743 (2026-12-06), label `epic:clerk-ingestion` created.

**Title:** Epic: ingest the House Clerk's Statistics as the public popular-vote source, 1920–2024 (E17)
**Labels:** `epic:clerk-ingestion`, `priority:high`

### Summary

Adopt the Clerk of the House's *Statistics of the Presidential and Congressional Election* as the
public popular-vote source for 1920–2024, as D137 proposes: a `usvote/clerk/` source subpackage
(D015) fed by checksummed transcriptions of the 27 editions, loaded through `usvote/pv/load.py`,
preferred per (year, state) over MIT and UCSB, gated against MIT (failing the build) and
reported against UCSB, and served through the snapshot, API and dashboard with the floor moved
from 1976 to 1920. See `.claude/specs/backlog-pv-clerk.md` for the full specification.

**D137 is accepted (D143, 2026-12-11).** Phase 0, the acceptance gate, is done; Phases 1–4 are
filed from the backlog.

### Success criteria

- The public API and dashboard serve popular vote, PV share, hybrid score and flips for every
  election 1920–2024, from the Clerk, with `pv_year_min` 1920 and the Clerk's source and license
  in `snapshot_meta`.
- Every edition on the public path passed the per-edition gate (checksums, second readings,
  single readings named).
- The Clerk-vs-MIT gates fail the build on an ingestion regression; the Clerk-vs-UCSB comparison
  is reported locally; the Clerk-vs-MIT differences, 1976–2024, are disclosed publicly
  (D143 (6)).
- No UCSB-derived value reaches the public path; every layering test is green with `clerk` added.

### Checklist

**Phase 0: acceptance gate (D137 preconditions)**
- [x] #733 (carried): cross-check skill, scoped to what #732 needs
- [x] #732 (carried): Clerk vs MIT, 1980/1984/1988/1996
- [x] #735 (carried): hand check of #727's single readings
- [x] #737 E17-S1: corpus acquisition and transcription storage (D-d)
- [x] #738 E17-S2: per-(year, state) precedence and the floor's encoding (D-a)
- [x] #739 E17-S3: the figure's measure, each edition's denominator, 1920's denominator (D-c)
- [x] #740 E17-S4: overlap-gate parameters for the Clerk pairs (D-b, D-e)
- [x] #741 E17-S5: slate-to-candidate mapping (precondition, owner ruling 2026-12-06)
- [x] #742 E17-S6: record D137's acceptance or rejection (D143)

**Phase 1: foundation** (filed 2026-12-12, after D143)
- [x] #763 E17-S7: scaffold `usvote/clerk/` + corpus manifest
- [x] #788 record the E17-S8 split in the backlog spec
- [x] #785 E17-S8d: LICENSE settlement for committed transcriptions (owner ruling)
- [x] #764 E17-S8a: transcription format, metadata, `data/clerk/` layout, column mapping
- [x] #786 E17-S8b: checksum validator + corrections + skill on the validator
- [x] #787 E17-S8c: heading map, ruled cases, note detector

**Phase 2: transcription**
- [x] #765 E17-S9: 2000–2024
- [x] #766 E17-S10a: 1976, 1980
- [x] #796 scanned-edition matcher (`python -m usvote.clerk match`) and the sums-only loader
- [x] #819 scanned-edition reading skill (imaging, batching, blind-reader prompts)
- [x] #807 E17-S10b: 1984, 1988
- [x] #808 E17-S10c: 1992
- [x] #833 E17-S10d: 1996
- [ ] #767 E17-S11: 1956–1972
- [ ] #768 E17-S12: 1944–1952
- [ ] #769 E17-S13: 1920–1940

**Phase 3: warehouse integration**
- [ ] #770 E17-S14: load + precedence
- [ ] #771 E17-S15: overlap gates + coverage guard
- [ ] #772 E17-S16: floor to 1920
- [ ] #773 E17-S17: publication gate
- [ ] #774 E17-S18: USGOV parties

**Phase 4: public surface and cutover**
- [ ] #777 E17-S21: Clerk-vs-MIT disclosure, 1976–2024
- [ ] #775 E17-S19: snapshot + API
- [ ] #776 E17-S20: dashboard + glossary
- [ ] #778 E17-S22: joint cutover (owner)

---

## Story map

| Order | Story | Title (short) | Pri | Route | Architect at plan? | Depends on |
|---|---|---|---|---|---|---|
| 0.1 | E17-S1 (#737) | Corpus acquisition + transcription storage (D-d) | high | research | consult | — |
| 0.2 | #733 | Cross-check skill (carried) | medium | code (skill) | no | — |
| 0.3 | #732 | Clerk vs MIT 1980–1996 (carried) | **high** | research | no | #733 (soft) |
| 0.4 | E17-S2 (#738) | Precedence per (year, state) + floor encoding (D-a) | high | research | **yes (author)** | — |
| 0.5 | E17-S3 (#739) | Measure, denominators, 1920 (D-c) | high | research | yes | — |
| 0.6 | E17-S5 (#741) | Slate-to-candidate mapping | high | research | consult | — |
| 0.7 | E17-S4 (#740) | Gate parameters (D-b, D-e) | high | research | **yes** | — |
| any | #735 | Hand check (carried) | **high** | owner + research | no | — |
| 0.8 | E17-S6 (#742) | Record D137 acceptance | high | docs | no | all of Phase 0 |
| 1 | E17-S7 (#763) | Scaffold `usvote/clerk/` + manifest | high | code | **yes** | S6, S1 |
| 2.1 | E17-S8d (#785) | License for committed U.S. Government transcriptions | high | docs | no (owner ruling) | — |
| 2.2 | E17-S8a (#764) | Transcription format, metadata, `data/clerk/` layout, column mapping | high | code | **yes** | S7, S3, S5, S8d |
| 2.3 | E17-S8b (#786) | Checksum validator + corrections + skill on the validator | high | code | yes | S8a |
| 2.4 | E17-S8c (#787) | Heading map, ruled cases, note detector | high | code | **yes** | S8a |
| 3 | E17-S9 (#765) | Transcribe 2000–2024 | high | code | yes (corrections) | S8a–S8d |
| 4.1 | E17-S10a (#766) | Transcribe 1976, 1980 | high | code | yes (corrections) | S8a–S8d, #730, #732, #806, #803 |
| 4.1a | #796 | Scanned-edition matcher + sums-only loader | high | code | yes (D151) | S10a, S8a, S8b |
| 4.1b | #819 | Scanned-edition reading skill | high | code | no | #796 |
| 4.2 | E17-S10b (#807) | Transcribe 1984, 1988 | high | code | yes (corrections) | S10a, S8a–S8d, #732, #806, #803, #796, #819 |
| 4.3 | E17-S10c (#808) | Transcribe 1992 | high | code | yes (corrections) | S10b, S8a–S8d, #730, #732, #806, #803, #796, #819 |
| 4.4 | E17-S10d (#833) | Transcribe 1996 | high | code | yes (corrections) | S10c, S10b, S8a–S8d, #730, #732, #806, #803, #796, #819 |
| 5 | E17-S14 (#770) | Load + pv_source + per-state-year views | high | code | **yes** | S2, S8a–S8c, S9, S10a–S10d, #804 |
| 6 | E17-S15 (#771) | Overlap gates + Clerk coverage guard | high | code | **yes** | S4, S14, S9, S10a–S10d |
| 7 | E17-S11 (#767) | Transcribe 1956–1972 | high | code | yes (corrections) | S8a–S8d, S5, S14 |
| 8 | E17-S12 (#768) | Transcribe 1944–1952 | high | code | yes (corrections) | S8a–S8d, S5, S14 |
| 9 | E17-S13 (#769) | Transcribe 1920–1940 | high | code | yes (corrections) | S8a–S8d, S3, S14 |
| 10 | E17-S17 (#773) | Per-edition publication gate in the snapshot build | high | code | **yes** | S8a, S8b, S14 |
| 11 | E17-S16 (#772) | Floor to 1920; split `assert_mit_year_floor` | high | code | **yes** | S2, S14, S15, S9, S10a–S10d, S11–S13 |
| 12 | E17-S18 (#774) | Clerk as a D077 `USGOV` party source | medium | code | yes | S14 |
| 13 | E17-S21 (#777) | Disclose Clerk-vs-MIT differences, 1976–2024 | high | docs (`ba`) | no | S15 |
| 14 | E17-S19 (#775) | Snapshot + API: Clerk window and provenance | high | code | **yes** | S15, S16, S17, S21 |
| 15 | E17-S20 (#776) | Dashboard + glossary wording for the 1920 window | high | code (`ba`) | no | S19, S21 |
| 16 | E17-S22 (#778) | Joint cutover (snapshot + API + dashboard) | high | owner | no | S19, S20, S21 |

**Ordering edges worth stating.**
- S8a–S8d all precede S9. S8d (#785) runs before any Clerk transcription is committed. Within
  Phase 1 the order is S8d → S8a → S8b → S8c: S8b and S8c depend on S8a only, and S8c follows
  S8b by the owner's order.
- S10a → S10b → S10c → S10d, in date order, all after #806 and #803. S10a, the first scanned
  piece, settles the reading procedure for scanned editions. S10c was allowed to split into 1992
  and 1996 at its plan without a further owner ruling, and did so on 2026-12-27: S10c (#808) is
  1992 and S10d (#833) is 1996.
- The Clerk-vs-MIT gate (S15) can only go live once 1976–2024 is transcribed (S9, S10a–S10d): a year the
  Clerk lacks below the spine frontier reads 0% and fails gate 1 (D051). So 1976–2024 is transcribed
  **first**, and the pre-1976 eras are transcribed alongside S14/S15 (S11, S12 and S13 merge after
  S14, which creates the set S11 adds to, the transform that sums S12's 1952 South Carolina cells,
  and the transform that derives S13's 1920 state totals).
- S19 needs S15: the overlap gates move to raw Clerk rows before S19 sets the Clerk's
  `redistributable` flag (D139 (8)). S16 needs S15, which adds the Clerk floor constant that S16's
  public floor aliases (D139 (6)). S19 and S20 need S21, whose page they link.
- The floor flip (S16) goes last in Phase 3: a hand-set 1920 floor with a coverage guard fails
  every build until all fourteen pre-1976 editions exist.
- **Must ship together:** S19 and S20 merge separately but deploy together in S22 (D034: a
  `SNAPSHOT_SCHEMA_VERSION` bump means snapshot, API image and dashboard cut over at once). S21's
  page must be live (merged to `main`, so its link resolves) before S22.
- **Keep `main` green between stories.** Until S14 wires it, the Clerk pipeline is not called by
  `run_warehouse`; until S16, the coverage guard's floor is the lowest transcribed year's era
  boundary or the guard is off by default (the architect picks at S14's/S15's plan).

---

## Phase 0 — acceptance gate

### Carried rows (already filed; do not re-file)

- **#733** (`epic:pv-source-research`): *Build a skill for cross-checking the House Clerk's
  returns against MIT.* Its comments add #727's scanned-edition scripts and a reusable
  `compare_ucsb.py` (design notes only, UCSB-touching). **Placement: before #732**, scoped to
  what #732 uses (hand-transcription column checks, `hand_compare`, `linediff`, the companion
  renderer), so #732 is its first user rather than another scratchpad run. **Note for E17-S8b (#786):**
  the in-package checksum validator supersedes the skill's checksum script; S8b updates the skill
  to call it. **Priority: low → medium.**
- **#732** (`epic:pv-source-research`): *Cross-check 1980, 1984, 1988, 1996 against MIT.* Now a
  D137 precondition: every difference attributed, no uncorrected transcription error.
  **Priority: low → high.** Its "why it is low priority" section is stale; add a comment saying so.
  Its D/R/Total columns seed E17-S10.
- **#735** (`epic:pv-source-research`): *Check by hand the Clerk figures #727 could not read twice.*
  75 single readings, 21 recapitulations, 3 other items. As filed it reads as **owner-run** (a
  person's eye on each figure). Recommendation (OQ2): the loop records an eye-check pass from the
  page images; the owner spot-checks and signs off; the Data Book item is owner-run or dropped
  with a recorded reason. **Owner ruling 2026-12-06: this split.** It can run **at any time in Phase 0**, in parallel with everything.
  **Priority: medium → high.**

---

### E17-S1: Settle how the ingestion acquires the Clerk corpus and where transcriptions live (D-d)

**Filed:** #737 (2026-12-06)

**Issue title:** Decide how the Clerk ingestion fetches its corpus and where its transcriptions are kept
**Labels:** `epic:clerk-ingestion`, `research`, `priority:high`

**Body:**

### Summary

D137's open question D-d: how the ingestion fetches the 27 editions (1920–2024).
clerk.house.gov serves the editions at `/member_info/electionInfo/<year>election.pdf` (confirmed for 1920 and 1972 only,
§12 "Corpus"; the other years are to be checked) and
`/member_info/electionInfo/<year>/statistics<year>.pdf` for 2016–2024 (§11.1), while §11.1 places
1976–2012 on history.house.gov;
history.house.gov's `robots.txt` disallows automated fetching, so #730 and #727 used owner browser
downloads. This story settles the fetch path and, because the pipeline reads transcriptions rather
than PDFs (D137 Follow-on), **where the transcriptions live**.

_Settled by D138 (#737). `research-pv-source.md` §13.2 found all 27 editions on clerk.house.gov,
byte-identical to the saved copies. The 2026-12-05 robots.txt 404 below is recorded in the owner's
corpus manifest. Option (b) is the owner-download path used for history.house.gov; D023 is an
automated fetch._

### Acceptance Criteria

- [ ] clerk.house.gov's `robots.txt` and any crawl-delay or terms are read on the day and quoted,
  with the access date. (#733's manifest notes `robots.txt` absent, 404, for the 2016–2024 path on
  2026-12-05; re-check, and check the 1920–2012 path.)
- [ ] Every edition URL on clerk.house.gov is checked to resolve (HEAD or one polite GET), and
  each edition's file is compared by sha256 with the owner's saved copy from #727/#730 where one
  exists. §11.6 notes no edition was compared across hosts; this closes that.
- [ ] A recommendation with options: (a) a `python -m usvote.clerk corpus` command fetching from
  clerk.house.gov with a truthful User-Agent and a delay (the #89 Archives pattern); (b) owner
  browser download plus a committed manifest (the D023 UCSB pattern); (c) committing the PDFs (U.S.
  Government works; state the repo-size cost).
- [ ] A recommendation on transcription storage: committed in-repo (they are public-domain
  facts, so CI can run every checksum on real data), the file format family (TSV/CSV/JSON), and
  the license path under D065 (code tree is MIT; transcriptions are data, not prose).
- [ ] The owner's ruling recorded as a new D-entry (next free slot).

### Implementation Notes

- No code. A short section appended to `research-pv-source.md` (§13) or a standalone note, plus
  the D-entry.
- The manifest shape in #733 (`clerk_manifest.py`: sha256, pages, creator, producer, source URL,
  how acquired, access date) is the starting point.

### Dependencies

- None. Precondition of D137 (D-d). Gates E17-S7.

_Story of epic E17 (House Clerk popular-vote ingestion). Phase 0._

---

### E17-S2: Design per-(year, state) precedence across three sources, and the floor's encoding (D-a)

**Filed:** #738 (2026-12-06)

**Issue title:** Design how popular-vote precedence resolves per (year, state) across the Clerk, MIT and UCSB
**Labels:** `epic:clerk-ingestion`, `research`, `priority:high`

**Body:**

### Summary

D137 (1): one source supplies a state-year's candidate figures and its total, so sources never mix
inside a state-year. Today `pv/views.py` resolves per `(year, state, candidate)` with `DISTINCT ON
... ORDER BY precedence_rank`, and `precedence_rank` is `UNIQUE` (`pv/source.py`). Two
redistributable sources (Clerk and MIT) also break an assumption that `pv_redistributable` is
"MIT's rows": the redistributable view needs its own resolution. And D137 (5) leaves open whether
the 1920 floor is a module constant or a per-source `year_min` column on `pv_source`. This is the
architect's design, recorded for the owner's ruling.

### Acceptance Criteria

- [ ] A design note covering: the resolution grain change (candidate → state-year) for
  `pv_preferred` **and** `pv_redistributable`; how a state-year is assigned to a source (the
  highest-ranked source with *any* row for that state-year, including the absent-candidate case,
  1948 Alabama); the rank encoding (Clerk 1, MIT 2, UCSB 3, or another scheme); and what happens to
  the D017 denominator rule.
- [ ] The floor encoding: a hand-set constant (D048) versus a per-source `year_min` column
  (`pv/source.py` names that as the upgrade path). Both are hand-set; pick one with reasons.
- [ ] The impact list: `views.py`, `source.py` (`PV_SOURCE_ROWS`, `assert_pv_source_shape`),
  `join.py` (`ec_pv_*` views), `hybrid.py` (`party` resolved by `min`: the Clerk's party
  spelling), `snapshot.py`, the integration test `test_hybrid_views.py` oracle, and every test
  that pins rank values.
- [ ] Whether the change is a `CREATE OR REPLACE VIEW` or needs a `DROP ... CASCADE` migration.
- [ ] The owner's ruling recorded as a new D-entry.

### Implementation Notes

- Architect authors; the owner rules. No code.
- D137 (7) applies only if precedence ever falls through to MIT; state whether the design makes
  fall-through possible at all once the coverage guard (E17-S15) requires every Clerk year.

### Dependencies

- None. Precondition of D137 (D-a). Gates E17-S14 and E17-S16.

_Story of epic E17. Phase 0._

---

### E17-S3: Settle what a Clerk figure means in the record: its measure, each edition's denominator, and 1920's (D-c)

**Filed:** #739 (2026-12-06)

**Issue title:** Decide how the Clerk's "highest elector" figure and each edition's state total are recorded, and 1920's denominator
**Labels:** `epic:clerk-ingestion`, `research`, `priority:high`

**Body:**

### Summary

D137 (3): every edition prints "the highest vote for presidential electors" of each party, not
D018's `candidate_votes`; the follow-on carries it as a qualified measure. Where an edition prints a
state total, that total is D017's denominator, with its definition (which ballots it counts)
recorded per edition. **1920 prints no state total anywhere** (§12.2), and
`dwh.pv_votes.state_total_votes` is `NOT NULL` (`pv/schema.py`). Also open: **1964 District of
Columbia**, which held a popular vote but whose edition prints no figure (§12.2).

### Acceptance Criteria

- [ ] Where the measure qualifier lives: a per-source attribute on `pv_source`, a per-edition
  attribute, or a per-row column on `pv_votes` (the `reliability` column exists but means something
  else). State the consequence for `EC_PV_COLUMNS` (append-only) and the snapshot.
- [ ] Where each edition's denominator definition lives (e.g. "excludes blank and void", 1952 and
  1960; "void and scattering counted", 1932 New York) and whether it is served.
- [ ] 1920's denominator, options at least: (a) the sum of the printed lines; (b) NULL with the
  `NOT NULL` relaxed for this source; (c) 1920 PV shares computed over a different base. For each,
  what `pv_share`, `hybrid_score` and `pv_coverage` become for 1920, and what a reader is told.
- [ ] 1964 DC: confirmed an honest gap (D005; `pv_status` `popular_vote`, no figure, like 1860 New
  York), and its effect on 1964's national PV denominator stated.
- [ ] The owner's ruling recorded as a new D-entry; any public sentence it implies is flagged for
  `ba` in E17-S19/S20.

### Implementation Notes

- Owner decision with architect consult (the schema options touch `usvote/pv/`). No code.

### Dependencies

- None. Precondition of D137 (D-c). Gates E17-S8 (the transcription format carries the
  qualifier and definition) and E17-S13 (1920).

_Story of epic E17. Phase 0._

---

### E17-S4: Set the overlap-gate parameters for the Clerk pairs (D-b, D-e)

**Filed:** #740 (2026-12-06)

**Issue title:** Decide gate 2's basis for Clerk vs MIT, and whether a ratchet guards the Clerk-vs-UCSB report
**Labels:** `epic:clerk-ingestion`, `research`, `priority:high`

**Body:**

### Summary

D137 (4) keeps D051's three gates for Clerk vs MIT (failing the build) and reports Clerk vs UCSB
(not gated). Two parameters are open. **D-e:** gate 2's relative difference is `|MIT − UCSB| ÷ UCSB`
today (`pv/CLAUDE.md`, asymmetric by decision); which side is the denominator for Clerk vs MIT?
**D-b:** should a non-regression ratchet guard the Clerk-vs-UCSB report, given its measured
agreement is already below D051's bars (§12.4)?

### Acceptance Criteria

- [ ] D-e: a basis chosen (Clerk, MIT or symmetric), with the reason, and a check that it keeps
  `OverlapKey`'s no-magnitude property (both sides are public now, so the D030 inversion argument
  changes; say how).
- [ ] D-b: ratchet or no ratchet. If yes: what it pins (per-year agreement rates from §12.4 as a
  floor?), where the pinned values live given the comparison is local-only, and how it skips in CI.
- [ ] Recorded as a new D-entry (one entry for both is fine).

### Implementation Notes

- Architect proposes; owner rules. Small.

### Dependencies

- None. Precondition of D137 (D-b, D-e). Gates E17-S15.

_Story of epic E17. Phase 0._

---

### E17-S5: Rule how mixed, unpledged and fused slates map to candidates

**Filed:** #741 (2026-12-06)

**Issue title:** Decide how the Clerk's slate and fusion lines map to candidates (1948, 1960 and 1968 Alabama and others)
**Labels:** `epic:clerk-ingestion`, `research`, `priority:high`

**Body:**

### Summary

**Added to D137's acceptance preconditions by the owner on 2026-12-06** (it is not one of D-a..D-e). §12.5 maps a party column to
its nominee. That default publishes a historical answer in the cases where the party line is not
one candidate's: **1960 Alabama** prints one undivided "Democratic" 324,050 for a slate whose
electors voted 5 Kennedy / 6 Byrd, and crediting all of it to Kennedy decides the 1960 national
popular-vote margin, a long-disputed question. The editorial guardrail (every historical claim is
checked before publishing) makes each such mapping an owner ruling, not an implementation default.

### Acceptance Criteria

- [ ] A closed list of the cases, from §12.2 and the seven unread editions' state sections:
  1948 Alabama (no Truman line), 1948 Louisiana/Mississippi/South Carolina (States' Rights on or
  beside the Democratic line), 1956 Alabama "Independent", 1960 Alabama (mixed slate), 1960
  Mississippi and Louisiana (unpledged, in Others), 1964 Alabama, 1968 Alabama (Democratic +
  National Democratic), 1968 Kansas/New York and 1972 New York/Pennsylvania (third party under
  another label), fusion folded vs separate (1948, 1952, 1968 New York), 1952 South Carolina
  (petition slate under Others), the 1920–1932 split Republican lines.
- [ ] For each: the proposed mapping (to a spine candidate, to no candidate and the total only,
  or absent), with the Clerk's own printing cited by edition and page.
- [ ] For 1960 Alabama specifically: the options (whole to Kennedy; 5/11 apportioned; none to any
  candidate, total only) and the resulting national 1960 PV leader and margin under each, for the
  owner's claim check.
- [ ] The owner's ruling recorded as a new D-entry, and each mapping later carried as a row note
  (D137 (8): candidate-level facts are notes, not statuses).
- [ ] The Clerk heading map's policy (D139 (4)): its (year, heading) key, its many-valued result
  (a set of `usvote/party.py` codes, never a joint code standing for two parties), the named
  (year, state, candidate) exception rule, and the entries for the national-table headings that
  the cases listed above put on a loaded row. Under D139 (4) no state-section heading is an entry,
  and in a candidate-column edition the entry is the party the column heading prints. Each
  transcription story adds its edition's other headings. The map is a hand-written literal pinned
  by a test (as `tests/unit/test_party.py:39` and `:168` pin `PARTY_COMPONENTS` and
  `TABLE1_PARTY_CORRECTIONS`), and an entry whose set has more than one code carries a cited
  note saying why.

### Implementation Notes

- Research route. The candidate-level notes may need a home like `nominating_party_note`'s closed
  catalog (the snapshot ships free text only from a closed in-repo catalog); flag that for E17-S8.

### Dependencies

- None. Gates E17-S8 (the transcription format records the mapping) and E17-S11/S12.

_Story of epic E17. Phase 0._

---

### E17-S6: Record D137's acceptance or rejection

**Filed:** #742 (2026-12-06)

**Issue title:** Record the owner's acceptance or rejection of D137 and release the E17 build stories
**Labels:** `epic:clerk-ingestion`, `documentation`, `priority:high`

**Body:**

### Summary

D137 is proposed; its acceptance is recorded in a later, separate entry (D137 is not edited). This
story checks every precondition and records the ruling.

### Acceptance Criteria

- [ ] Each precondition checked and linked: #732 (every difference attributed, no uncorrected
  transcription error), #735 (every listed figure has a recorded second reading or eye check, every
  recapitulation read, the 1920 p. 3 footnote resolved or disclosed), and the D-entries for D-a,
  D-b, D-c, D-d, D-e and the slate mapping (E17-S5, added by the owner on 2026-12-06).
- [ ] A new D-entry: accepted (with any amendment the preconditions forced) or rejected.
- [ ] If accepted: Phases 1–4 of `backlog-pv-clerk.md` are filed (with the owner's go-ahead),
  each body updated with the D-entry numbers it depends on, and the epic's checklist filled in.
  The loop config's `BACKLOG_SOURCE` row is an owner edit made between runs (it is `blocked:
  human-only` for the orchestrator).
- [ ] If rejected: Phases 1–4 are not filed, and the epic is closed with the reason.

### Dependencies

- #732, #735, E17-S1 to S5.

_Story of epic E17. Phase 0._

---

## Phase 1 — foundation (file after E17-S6)

### E17-S7: Scaffold `usvote/clerk/` with its corpus manifest and acquisition command

**Filed:** #763 (2026-12-12)

**Issue title:** Add the usvote/clerk source subpackage with its corpus manifest
**Labels:** `epic:clerk-ingestion`, `enhancement`, `infrastructure`, `priority:high`

**Body:**

### Summary

Create the Clerk source subpackage (D015), a sibling of `usvote/mit/` and `usvote/ucsb/`, with the
corpus manifest and the acquisition path E17-S1 settled. No figures load yet.

### Acceptance Criteria

- [ ] `src/usvote/clerk/` with the stages its design needs (expected: `corpus.py` or `scrape.py`,
  `transcription.py`, `transform.py`, `load.py`, `pipeline.py` with `run_clerk_pipeline`, and a
  `__main__.py` whose subcommands follow D027, including the fetch command `python -m usvote.clerk
  corpus` (D138 (a))).
- [ ] `SOURCE_CLERK` is defined in `usvote/pv/source.py` beside `SOURCE_MIT`/`SOURCE_UCSB`, not in
  the subpackage (the D006 `source -> pv` direction).
- [ ] A committed manifest of all 27 editions (year, URL, sha256, pages, acquisition mode `fetch` or
  `owner`, access date), one catalog under `usvote/clerk/` (D138 (a), (d)), and a check that a
  local corpus matches it.
- [ ] The fetch command does what D138 (a) adds to the Archives corpus pattern (#89): robots.txt
  re-read before fetching, no redirect followed to another host, a response accepted only if it is
  `application/pdf` and begins `%PDF-`, every file verified against its pin; any non-200 response,
  and any pin mismatch on a `fetch` edition, stops the run for a human ruling (which may flip the
  edition to `owner`).
- [ ] The PDFs are never committed; the corpus directory is named by an environment variable this
  story names (D138 (b)). The corpus is a verification input, not a build input: no warehouse-build
  step, CI job or `python -m usvote all` requires it (D138 (e)).
- [ ] The layering tests cover `clerk`: no top-level module except `warehouse.py`/`__main__.py`
  imports `usvote.clerk`; nothing under `usvote/clerk/` imports `usvote.warehouse`,
  `usvote.hybrid`, `usvote.mit` or `usvote.ucsb`. Each guard has a non-vacuity twin.
- [ ] Root `CLAUDE.md` names the subpackage in the source-namespacing paragraph and the entry
  points; README "Configuration" names any new environment variable.

### Implementation Notes

- Architect at plan (new PV source subpackage, ARCHITECT_TRIGGERS §2).
- The fetch command builds on the `usvote corpus` precedent (#89): a truthful User-Agent and a delay
  between requests (D138 (a)). The live scrape's missing crawl-delay (root CLAUDE.md) is not to be
  copied.

### Dependencies

- D143 (D137 accepted, E17-S6); D138 (E17-S1).

_Story of epic E17. Phase 1._

---

**E17-S8 was split four ways on 2026-12-13** (owner ruling on the dev loop's size guard).
E17-S8, wherever D138–D143, this spec or an issue body names it, means E17-S8a–S8d together, so
no append-only decision entry needs editing and no new D-entry is owed. #764 now tracks S8a only;
an earlier reference to #764 means all of E17-S8. The four run S8d → S8a → S8b → S8c, and all
four precede E17-S9. The original E17-S8 body is kept, collapsed, at the end of #764's body.

---

### E17-S8a: Define the transcription format, its per-edition metadata and the `data/clerk/` layout

**Filed:** #764 (2026-12-12; narrowed to E17-S8a 2026-12-13)

**Issue title:** Define the Clerk transcription format, its per-edition metadata and the data/clerk/ layout
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

**Split 2026-12-13** (owner ruling on the dev loop's size guard). This issue is now **E17-S8a**. The rest of the original E17-S8 moved to #785 (E17-S8d, the LICENSE settlement), #786 (E17-S8b, the checksum validator and corrections) and #787 (E17-S8c, the heading map, ruled cases and detector). Wherever D138–D143, `.claude/specs/backlog-pv-clerk.md` or an issue body names E17-S8, it means E17-S8a–S8d together. Order: #785 → #764 → #786 → #787 → #765.

The "parser" is a transcription-and-checksum tool, not OCR (§12.3). This story defines the committed per-edition transcription file, its per-edition metadata, where it lives, and the validator's entry point with its structural checks (the arithmetic checks are #786's).

### Acceptance Criteria

- [ ] A transcription format per edition holding: every national-table cell as printed (columns as
  the edition labels them, candidate or party), the printed column totals, row totals where
  printed, PDF page per row, the column-to-candidate mapping (E17-S5), the party printed in each
  column heading, if any (D139 (4)), and per figure its reading status: `second_reading` (with
  the printing: candidate list or recapitulation), `eye_check`, or `single` (named).
- [ ] Per-edition metadata in the same format (D140 (1), (2)): the edition's heading on what the
  figure is, quoted with its page; the edition's own wording on what its totals count, quoted with
  page and note, or a statement that it prints none; a closed kind, `printed` or `derived`, and for
  `derived` the rule in one sentence (the validator requires a rule sentence for `derived` and none
  for `printed`); and state-year printed notes quoted against their state-year
  (1932 New York, "Void and scattering"). No per-row measure field, and nothing in `reliability`.
- [ ] Tests on a synthetic edition and on one real edition already transcribed (the Clerk is a
  U.S. Government work, so a real excerpt may be a fixture, §11.1). (Scoped here to the format, the metadata checks, the layout and the mapping; this story commits the real-edition fixture, which #786 reuses.)
- [ ] The layout D138(f) assigns: transcriptions as plain-text, delimited (TSV) grids, grouped by
  edition, under a top-level `data/clerk/`, with `data/` added to `.dockerignore`, and a stated way
  for code to locate the directory; any README there may point to `LICENSE` but states no license
  of its own.
- [ ] The column-to-candidate mapping follows D141 (1): the format records, per column, the
  candidate its heading names or, in a party-column edition, the nominee the edition's
  electoral-vote heading pairs with the party (§12.5), or none; and per cell, and per state name,
  its note marker and the note's text as printed.

### Implementation Notes

- Architect at plan: the format is effectively a new source contract.
- Seed from #733's scripts and #727's working set (comment 2 on #733).
- Open questions from #735 for this story's plan (`research-pv-source.md` §18.6; D143 (1)): how
  the format keeps a two-figure cell's figures apart (1932 Pennsylvania's Scattering cell prints
  Jobless 725 and Scattering 34; its Reynolds cell prints the Industrialist line's 659); whether the
  reading-status set needs a value for "printings disagree, owner ruled" (1972 Florida's Democratic
  figure, which also gets a correction constant under the shared ACs, so a status recording the
  ruling would be a second record of the same fact); a qualifier for a figure read on a digit not
  fully legible (1952 Colorado's, 1968 New York's and 1972 Idaho's totals); how a second
  reading that is a sum of printed lines is recorded (`research-pv-source.md` §18.1: 15 of #735's
  75 figures); and what `eye_check` means against D137's Follow-on gate: a figure eye-checked
  only from its own cell, with no second printing, is a named single reading, so `eye_check` lets
  nothing past the gate unnamed.
- #786 depends on this story's ruling on a "printings disagree, owner ruled" status, so its correction constants are not a second record of the same fact.

### Dependencies

- E17-S7 (#763); D138 (f); D139 (4); D140 (E17-S3); D141 (1) (E17-S5); D143 (1).
- #785 (E17-S8d): this story commits the first Clerk transcription (the real-edition fixture),
  so the license is settled first (D138 (g)).

_Story of epic E17. Phase 1 (E17-S8a)._

---

### E17-S8b: Check every edition against its printed totals, with provenance-carrying corrections

**Filed:** #786 (2026-12-13, split from E17-S8)

**Issue title:** Check every Clerk edition against its printed totals, with provenance-carrying corrections
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

Split from #764 (E17-S8) on 2026-12-13, by owner ruling on the dev loop's size guard. Wherever D138–D143, `.claude/specs/backlog-pv-clerk.md` or an issue body names E17-S8, it means E17-S8a–S8d together (#764 is S8a).

The checksum half of the transcription tool: a validator that fails when a column, row or national total does not add up, the provenance-carrying correction mechanism that is the only way past it, and #733's skill moved onto the validator. Builds on the format and validator entry point #764 (E17-S8a) defines.

### Acceptance Criteria

- [ ] A validator that fails on any column, row or national total that does not add up, unless a
  correction constant names the cell (D137 (2), as D141 (1) and D143 (3) narrow it).
- [ ] The correction mechanism: a provenance-carrying constant per edition inconsistency (the repo
  convention: constant + test + `docs/corrections.md` row). A correction sets a national-table cell
  or total only from that table's own cells, totals or notes (D141 (1)); its constant names the cell
  and what it disagreed with: another printing (candidate list, recapitulation or state section), or
  the national table's own cells, total or note (D143 (3)). No silent resolution.
- [ ] Tests on a synthetic edition and on one real edition already transcribed (the Clerk is a
  U.S. Government work, so a real excerpt may be a fixture, §11.1). (Scoped here to the validator and the correction mechanism; the real-edition fixture is #764's.)
- [ ] #733's skill is updated to call this validator instead of its scratch checksum script.

### Implementation Notes

- Seed from #733's scripts and #727's working set (comment 2 on #733).
- Open question for this story's plan: how a correction constant that changes no national-table
  figure (1972 Florida; any 1964 District section, D143 (4)) is tied to the second reading it
  records, so its test is not self-referential; and how the validator shows a correction drew only
  on the national table's own cells, totals or notes (D141 (1)).
- Must stay consistent with #764's ruling on whether the reading-status set gets a "printings disagree, owner ruled" value (1972 Florida).
- From #764's code review (D145):
  - The 1932 real-edition fixture prints 34 in Pennsylvania's electoral-vote cell, and its
    electoral-vote column sums to 529 against the printed 531. This story rules whether its
    checksums cover electoral-vote columns. If they do, its module reads `Row.electoral_cells`
    and adds itself to `_ELECTORAL_CELL_READERS` in `tests/unit/test_layering.py`, with that
    ruling; if not, the electoral columns are left unchecked by design.
  - 1932's p. 1 "IMPORTANT" notice says the grand totals were "corrected accordingly" after the
    figures were reconciled with the governors' certificates. That may bear on what the
    `TOTAL` row's checksums should expect.

### Dependencies

- #764 (E17-S8a); D137 (2); D141 (1); D143 (3), (4).

_Story of epic E17. Phase 1 (E17-S8b)._

---

### E17-S8c: Add the heading map, the ruled-cases literal and the note detector

**Filed:** #787 (2026-12-13, split from E17-S8)

**Issue title:** Add the Clerk heading map, the ruled-cases literal and the note detector
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

Split from #764 (E17-S8) on 2026-12-13, by owner ruling on the dev loop's size guard. Wherever D138–D143, `.claude/specs/backlog-pv-clerk.md` or an issue body names E17-S8, it means E17-S8a–S8d together (#764 is S8a).

The stdlib module family that carries the Clerk heading map and the closed literal of ruled cases, both created empty, plus the detector that flags every locus needing a ruled case and the two-way check of the heading map against the transcriptions (D141 (9), (10)).

### Acceptance Criteria

- [ ] D141 (9), (10): a stdlib-only top-level module family (not under `usvote/clerk/`) holds the
  Clerk heading map and the closed literal of ruled cases, both created **empty**, with tests on
  synthetic editions; each transcription story (S9–S13) adds its year's entries from
  `research-pv-source.md` §16.2 and §16.4, so no check fails on an edition not yet transcribed. The
  ruled-cases key is (year, state, locus), the locus one of a cell (by heading), a note on the state's
  name, or a candidate with electoral votes in the state and no figure there. Outcomes are a closed
  set (a candidate, the state's total only, no figure) and note grains a closed set (popular-vote
  figure note, state-total note, none). Synthetic tests: a third-kind locus with an outcome other
  than no figure fails; a no-figure outcome on another locus kind fails; a no-figure entry whose note
  grain is not none fails; a no-figure entry whose (year, state) has no other entry carrying a note
  fails. This story (E17-S8c) also creates the pinned no-figure literal, empty: a hand-written test literal asserted
  equal to the ruled-cases literal's no-figure set.
- [ ] The detector (D141 (10)): a stdlib function, given each state's electoral-vote recipients as an
  argument, flags every cell or state name carrying a note marker, every candidate who received
  electoral votes in the state and has no non-empty cell mapped to him (an empty cell is no cell;
  D140 (4)'s pairs skipped), and every state whose electoral votes went to more than one candidate.
  The validator fails on a flagged locus with no entry and on an entry that resolves to no
  transcribed locus; entries the detector does not require are allowed. Synthetic tests: removing a
  one-elector entry (C3's shape) fails; a noted cell with no entry fails; an entry for a cell that
  does not exist fails.
- [ ] The heading map is checked both ways against the transcriptions' column headings: a printed
  heading with no entry fails, and an entry for a heading never printed fails; an entry with more
  than one code and no cited note fails. A test removes one entry and adds one unprinted entry and
  sees each fail.

### Implementation Notes

- Architect at plan: this story fixes how candidate notes (E17-S5, D141 (10)) reach the closed
  in-repo catalog the snapshot may ship, the ruled-cases literal. Note text is
  `ba`'s (§16.5). No electoral votes are committed with the module (D024 §5); the detector's
  real-data run is in each transcription story and in E17-S14's pipeline.

### Dependencies

- #764 (E17-S8a) for the format's columns and note markers; D141 (9), (10); D024 §5. Its validator checks hook into #764's entry point; run after #786 (E17-S8b) by the owner's order.

_Story of epic E17. Phase 1 (E17-S8c)._

---

### E17-S8d: Settle the license for committed U.S. Government transcriptions and credit the Clerk

**Filed:** #785 (2026-12-13, split from E17-S8)

**Issue title:** Settle the license for committed U.S. Government transcriptions and credit the Clerk
**Labels:** `epic:clerk-ingestion`, `documentation`, `priority:high`

**Body:**

### Summary

Split from #764 (E17-S8) on 2026-12-13, by owner ruling on the dev loop's size guard. Wherever D138–D143, `.claude/specs/backlog-pv-clerk.md` or an issue body names E17-S8, it means E17-S8a–S8d together (#764 is S8a).

Settle the license that applies to committed wholesale transcriptions of U.S. Government tables, before #764 commits the first Clerk transcription (its real-edition fixture) to this public repo, and credit the House Clerk's *Statistics* (D138 (c), (g)).

### Acceptance Criteria

- [ ] The LICENSE edit D138(g) assigns: settle whether the Scope block's exception (b), which
  reaches "quoted" third-party material, covers wholesale transcriptions of U.S. Government tables
  and the Archives HTML already committed in `tests/fixtures/`; make the matching edit to
  LICENSE-prose.md, so no file falls under both grants or under neither; and name the House Clerk's
  *Statistics* in LICENSE's "On quoted material" paragraph, crediting the Office of the Clerk, U.S.
  House of Representatives, and clerk.house.gov (D138(c)).

### Implementation Notes

- The plan says whether the LICENSE edit amends D065 (D138 (g)).
- Needs an owner ruling on exception (b) at the plan gate.

### Dependencies

- D065; D138 (c), (g). No issue dependency.
- Blocks #764 (its real-edition fixture is the first committed Clerk transcription), and so
  every transcription story: run before any Clerk transcription is committed.

_Story of epic E17. Phase 1 (E17-S8d)._

---

## Phase 2 — transcription (one PR per slice)

**Shared acceptance criteria for E17-S9 to S13** (each body repeats them):
- [ ] Every edition in the slice has a committed transcription that passes the validator (E17-S8).
- [ ] Every figure has a recorded reading status; single readings are listed in the PR body.
- [ ] Each inconsistency inside an edition has a correction constant, a test and a
  `docs/corrections.md` row; a correction sets a national-table cell or total only from that table's
  own cells, totals or notes (D141 (1)); its constant names the cell and what it disagreed with:
  another printing (candidate list, recapitulation or state section), or the national table's own
  cells, total or note (D143 (3)).
- [ ] Spine reconciliation: every Electoral College recipient in the slice maps to a spine
  candidate (surname and year, D006), and every mapping follows D141: the slice's heading-map and
  ruled-case entries are added in this PR (from `research-pv-source.md` §16.2 and §16.4 for
  1920–1972), the detector runs over the slice with the spine's electoral votes and every flagged
  locus has an entry (D141 (10)); a case of a kind D141 does not cover stops for the owner, and an
  owner exception (D141 (3), (5)) carries its citation in the ruling literals in
  `src/usvote/transcription_rulings.py`: a line credited out of another cell is a
  `CLERK_CREDITED_LINES` entry with its tie (D149 (3)), and a whole cell is a `CLERK_RULED_CASES`
  entry (D147). It takes no `docs/corrections.md` row: its House Clerk section lists
  `CLERK_CORRECTIONS` only, which `test_docs_corrections_lists_every_constant_and_no_other`
  (`tests/unit/test_transcription_checks.py`) checks in both directions.
- [ ] Lines printed apart (D141 (5), (11); D143 (5)): in E17-S9 and S10, for every line §11.3 ties
  to a nominee through the candidate list that the national table prints apart, and every line the
  national table prints apart that MIT credits to a nominee (found so far: New York 1980–1992,
  Maryland 2016; MIT read only after the slice's checksums pass), the PR seeks an official,
  public-domain tie and puts each line to the owner with the tie found, or none, before merge. In
  E17-S11 to S13 the lines D141 (5) lists stay in the state's total; a tie found later is an owner
  exception under D141 (5). None is credited by default.
- [ ] No UCSB figure is opened in the course of the transcription (the order-of-work rule of §12.7).
- [ ] Headings mapped: every party heading on a loaded row in the slice has an entry in the Clerk
  heading map (D139 (4)), keyed (year, heading) to a set of vocabulary codes and citing edition
  and page; a disagreement with `nominating_party` is a named (year, state, candidate) exception
  with a note.
- [ ] Per-edition metadata (E17-S8; D140 (1), (2)) for every edition in the slice: heading quoted
  with page, denominator wording quoted or a statement that it prints none, kind, and state-year
  notes; a heading that reads differently from D137 (3)'s wording is reported to the owner before
  merge.

Architect fires on each (ARCHITECT_TRIGGERS: "a new historical data correction").

### E17-S9: Transcribe the 2000–2024 editions (text layer)

**Filed:** #765 (2026-12-12)

**Issue title:** Transcribe the Clerk's 2000–2024 national tables from their text layers
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: the seven text-layer editions, extracted from `pdftotext -layout` into the S8
format (the #730 `clerk_national.py` approach), from the **national table** (D137 (2)), not the
candidate lists #730 compared. Known printing differences that become corrections or recorded
findings: Nebraska 2000 (no Republican line in the candidate list), Indiana, New York and North
Carolina 2008 (§11.5). Shared ACs above. Also (D141 (11)): the PR lists every line §11.3 tied to a
nominee through the candidate list in its slice, says for each whether the national table prints it
inside the nominee's cell, and puts each line printed apart to the owner as a question before merge;
it does the same for each line the national table prints apart that MIT credits to a nominee (D143
(5); expected: Maryland 2016's "Write-in (Republican)" 259 and "Write-in (Democratic)" 78, which MIT
gives Trump and Clinton), with a search for an official, public-domain tie and the tie found, or none;
it adds its years' no-figure entries, as the detector flags them (expected from
`EC_GETTERS_WITHOUT_POPULAR_VOTE`: 2004 Edwards; 2016 Powell, Spotted Eagle, Sanders, Paul, Kasich,
each in the state that gave him electoral votes), to the pinned no-figure literal (E17-S8) and the
ruled-cases literal, with each state's companion popular-vote figure-note entry on the nominee
(2004 Minnesota Kerry; 2016 Hawaii Clinton, Washington Clinton, Texas Trump; D141 (7)), and notes in
`.claude/skills/clerk-crosscheck/` that §11.3's candidate-list tie differs from what is loaded.
A cell of the New York shape (a line printed apart from the nominee's cell, which MIT includes)
may cross D051 gate 2's fail line; this PR lists any it finds, and E17-S15's plan says what follows
(D142, Limits). Dependencies: E17-S8; D139, D140, D141, D142, D143.

---

**E17-S10 was split three ways on 2026-12-17** (owner ruling on the dev loop's size guard: none
of the six editions has a text layer, so every figure is read by eye from page images).
A reference to E17-S10, wherever it appears, means E17-S10a–S10d together, so no append-only
decision entry or other file needs editing and no new D-entry is owed. #766 now tracks S10a only;
an earlier reference to #766 means all of E17-S10. On 2026-12-27 S10c was split two ways at its
plan, under the owner's 2026-12-17 ruling that it could split without a further one: S10c (#808)
is 1992 and S10d (#833) is 1996, and an earlier reference to S10c or #808 for 1996 means S10d.
The four run S10a → S10b → S10c → S10d, each after
#806 and #803, and each carries every shared acceptance criterion above, scoped to its own
editions. The original E17-S10 body is kept, collapsed, at the end of #766's body. By an owner
ruling the same day, the hand readings of the D, R and Total columns from #730 (1976, 1992) and #732 (1980,
1984, 1988, 1996), kept outside the repo, count as one of a figure's two readings; the architect
sets out at each piece's plan how such a reading is recorded.

---

### E17-S10a: Transcribe the 1976 and 1980 editions (scanned)

**Filed:** #766 (2026-12-12; narrowed to E17-S10a 2026-12-17)

**Issue title:** Transcribe the Clerk's 1976 and 1980 national tables in full
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: two scanned editions; #730 (1976) and #732 (1980) hand-transcribed the D, R and
Total columns, so this completes every column (row checksums need all of them) and adds the
row-wise check §11.6 says was never done. The first scanned piece: its plan settles the reading
procedure for scanned editions and counts the slice's non-blank cells, which calibrates S10b and
S10c. 1976's national table has candidate columns, not party columns (D139 (4); §11.3), and its
columns already include fusion lines; Colorado, Indiana and Iowa 1976 printings differ (§11.5).
Its no-figure entry, as the detector flags it (D141 (7)): 1976 Washington Reagan, added to the
pinned no-figure literal and the ruled-cases literal, with the companion figure-note entry on
Ford. New York 1980 (D149 (4)): the Conservative (256,131), Liberal (467,801) and Right-to-Life
(24,159) lines stay in the state's total, because no official record found names a candidate on
any of them; the Conservative line, which MIT credits to Reagan, becomes a
`CLERK_MIT_DECIDED_DROPS` entry, which needs a second reading of New York's 1980 row listing
the line (D149 (4), (8)), pinned in the rulings tests. Also (D141 (11)): §11.3's
candidate-list-tied lines for 1976 and 1980, put to the owner before merge, as E17-S9; and the
D147 (7) rulings run on both editions, recorded in the PR (#803's command). Shared ACs above.
Dependencies: E17-S8, #730, #732, #806, #803; D139, D140, D141, D143, D149.

### E17-S10b: Transcribe the 1984 and 1988 editions (scanned)

**Filed:** #807 (2026-12-17, split from E17-S10)

**Issue title:** Transcribe the Clerk's 1984 and 1988 national tables in full
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: two scanned editions with party columns (§11.3); #732 hand-transcribed the D,
R and Total columns, so this completes every column and adds the row-wise check. Follows S10a,
which settles the reading procedure, and #796 and #819, which build it. Its no-figure entry (D141 (7)): 1988 West Virginia Bentsen,
added to the pinned no-figure literal and the ruled-cases literal, with the companion figure-note
entry on Dukakis. New York's lines printed apart, credited as owner exceptions (D149 (4)), citing
FEC *Federal Elections*: 1984 Conservative 288,244 (Reagan) and Liberal 118,324 (Mondale),
*Federal Elections 84* p. 15; 1988 Conservative 243,457 (Bush) and Liberal 92,395 (Dukakis),
*Federal Elections 88* p. 17. Inside another national-table cell (1984 and 1988 count them in
Other Parties, D143 (1), (5)) each is a `CLERK_CREDITED_LINES` entry with tie `cited`, on a cell
read as a second reading that lists the line; in a column of its own, a `CLERK_RULED_CASES`
entry. On the `CreditedLine` path the nominee takes a `figure_note` entry on the nominee's own
cell (D149 (3)); how the own-column path records its figure note is settled at the plan of the
piece that first meets one (none expected in 1984 or 1988, D143 (1)). Each credited line is
pinned in the rulings tests. 1988 Right-to-Life (20,497) is Marra's (FEC), not a spine candidate:
it stays in the state's total. Also (D141 (11)) the candidate-list-tied lines for 1984 and 1988,
put to the owner before merge; and the D147 (7) rulings run on both editions. Shared ACs above.
Dependencies: S10a (#766), E17-S8, #732, #806, #803, #796, #819; D139, D140, D141, D143, D149.

### E17-S10c: Transcribe the 1992 edition (scanned)

**Filed:** #808 (2026-12-17, split from E17-S10; narrowed to 1992 2026-12-27)

**Issue title:** Transcribe the Clerk's 1992 national table in full
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: a scanned edition with party columns (§11.3); #730 hand-transcribed its D, R and
Total columns, so this completes every column and adds the row-wise check. As filed it covered 1992
and 1996 and could split at plan without a further owner ruling; it split on 2026-12-27, and 1996 is
E17-S10d (#833). New York 1992, credited as owner exceptions (D149 (4)), citing FEC *Federal
Elections 92* p. 29: Conservative 177,000 and Right-To-Life 127,959 (Bush), Liberal 97,556
(Clinton), recorded as in S10b. No no-figure entry is expected in 1992; any the detector flags gets
one, with its companion figure note (D141 (7)). Also (D141 (11)) the candidate-list-tied lines for
1992, put to the owner before merge; and the D147 (7) rulings run on the edition. Shared ACs above.
Dependencies: S10b (#807), E17-S8, #730, #732, #806, #803, #796, #819; D139, D140, D141, D143, D149.

### E17-S10d: Transcribe the 1996 edition (scanned)

**Filed:** #833 (2026-12-27, split from E17-S10c)

**Issue title:** Transcribe the Clerk's 1996 national table in full
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: the 1996 half of E17-S10c, a scanned edition with party columns (§11.3); #732
hand-transcribed its D, R and Total columns, so this completes every column and adds the
row-wise check. Its party columns already include New York's Liberal, Conservative and Freedom
lines (its footnotes 17 and 18, p. 80), inside the nominees' own Democratic and Republican cells.
No no-figure entry is expected; any the detector flags gets one, with its companion figure note
(D141 (7)). Also (D141 (11)) the candidate-list-tied lines for 1996, put to the owner before
merge; and the D147 (7) rulings run on the edition. It carried the own-column question deferred
from #806 (D-b); 1996's New York cells do not meet that path, and the owner kept D-b open (D154
(9)). Shared ACs above. #833's body holds the full text. Dependencies: S10c (#808), S10b (#807),
E17-S8, #730, #732, #806, #803, #796, #819; D139, D140, D141, D143, D149, D152, D153.

### E17-S11: Transcribe the 1956–1972 editions (party columns)

**Filed:** #767 (2026-12-12)

**Issue title:** Transcribe the Clerk's 1956–1972 national tables
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: party-column era. Port 1960, 1968 and 1972 from #727; transcribe 1956 and 1964.
Party columns map to nominees through the electoral-vote headings (D141 (1)); a line printed apart
under another label stays in the state's total (D141 (5)). Known: 1960 New York (row total includes blank-and-void 88,996 despite the note) and
Florida (row total 4 over its figures), corrections; 1972 Florida's Democratic figure, 718,117 in
the national table and recapitulation and 2,718,117 in the candidate list, a correction constant
following the national table (owner ruling, #735; D143 (1)). 1964 District of Columbia prints no
figure: the PR adds (1964, District of Columbia) to the Clerk's "edition prints no figure" set
(D140 (4)) with edition and page, a test and a `docs/corrections.md` row, whatever the owner's eye
check of the 1964 edition finds (D140 (7) as amended by D143 (4)). The owner still checks the
edition by eye for a District section first, for the citation and disclosure: if one prints
figures, they are recorded as a Clerk-side finding (a correction constant following the national
table, a test, a `docs/corrections.md` row) and disclosed in `research-pv-source.md` §12.4's
"Inside the Clerk's editions" note, never served. 1968 New York's and 1972 Idaho's totals were
read on a digit not fully legible (#735); their reading status records it as E17-S8's format
provides. The 1968 and 1972
editions' metadata records whether their row totals count the Blank-and-void column (§15.2). Also
known (D141, §16.2): 1960 Alabama whole to Kennedy with a note, Mississippi and Louisiana in the
state's total only (Louisiana's 169,572 prints under National States Rights though the column
totals place it in Others: a correction), New York's Liberal line inside Kennedy's cell; 1956
Alabama (Stevenson, with a note for Walter B. Jones's one vote); 1960 Oklahoma, 1968 North
Carolina, 1972 Virginia (one elector, D141 (7)); 1964 Alabama's Democratic 210,732 in the state's
total with a note, an owner exception cited to secondary sources (D141 (3)); 1968 Alabama's
Democratic cell (the Democratic and National Democratic lines as printed, A10) to Humphrey with a
note; 1968 Alabama Others, Kansas Conservative and New York Courage and Liberal, 1972 Alabama
National Democrat, New York Liberal and Conservative and Pennsylvania Constitutional in the state's
total, each with a note (D141 (5)); 1972's Libertarian figures to Hospers (D141 (8)). This PR also
redefines `EC_GETTERS_WITHOUT_POPULAR_VOTE` as D141 (8) states, changing `getters.py`'s docstring
(`:3–5`) and comment (`:25–27`), `assert_winners_have_pv`'s docstring in `join.py`, and UCSB's
stale-exemption predicate (`ucsb/reconcile.py:477–483`) to match, with a test that a UCSB row for a
member in a state where he received no electoral vote does not fire it. Shared ACs above.
Real-row pins for D141, hand-written literals not computed through the transform: (1960, Alabama,
Kennedy) `candidate_votes` = 324,050; no (1964, Alabama, Johnson) row; `assert_winners_have_pv`
over the loaded rows raises when (1960, Harry F. Byrd) is removed from its exemptions and when
Kennedy's 1960 Alabama row is dropped; and this PR adds the five 1956–1972 no-figure entries (1956
Alabama Walter B. Jones; 1960 Alabama, Mississippi and Oklahoma Byrd; 1972 Virginia Hospers) to the
pinned no-figure literal and the ruled-cases literal together.
Dependencies: E17-S8, E17-S14 (which creates the set S11 adds to); D139, D140, D141 (E17-S5), D143.

### Added by #764's code review (D145)

- Decide, with this slice's party-column tables in hand, whether the validator should refuse two
  popular-vote columns whose `ev_column_id` names the same electoral-vote column. #764 deferred
  it: an edition that prints one nominee's votes under two party headings would pair both with
  his one electoral-vote heading. #764 already requires every party column that names a
  candidate to carry an `ev_column_id` (D141 (1)).

### E17-S12: Transcribe the 1944–1952 editions

**Filed:** #768 (2026-12-12)

**Issue title:** Transcribe the Clerk's 1944–1952 national tables
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: port 1948 and 1952 from #727; transcribe 1944. Recapitulations exist from
1944 and are the second reading for totals. Known: 1944 Texas Regulars; 1948 Alabama (no Truman
figure: absent, D137 (1)); 1948 Louisiana, Mississippi and South Carolina print Thurmond in his own
column (not cases, `research-pv-source.md` §16.2 E); 1948 Tennessee (one elector,
D141 (7)); New York's Liberal line inside Truman's (1948) and Stevenson's (1952) cells, and the
American Labor and Liberal lines inside Roosevelt's (1944); 1944 Minnesota; 1952 Mississippi
(Eisenhower, note 10); 1952 South Carolina's petition slate (Others 158,289) summed with
Eisenhower's own cell (9,793) to 168,082, storing the "Republican" heading (D141 (6), (9)), with a
`docs/corrections.md` row; a test pins (1952, South Carolina, Eisenhower) `candidate_votes` = 168,082
and `party` = "Republican" as hand-written literals. 1952 Colorado's total was read on a digit not
fully legible (#735); its reading status records it as E17-S8's format provides. Shared ACs above.
Dependencies: E17-S8, E17-S14 (the transform that sums the two cells); D139, D140, D141 (E17-S5),
D143.

### E17-S13: Transcribe the 1920–1940 editions

**Filed:** #769 (2026-12-12)

**Issue title:** Transcribe the Clerk's 1920–1940 national tables
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:** Summary: port 1920 and 1932 from #727; transcribe 1924, 1928, 1936 and 1940. No
recapitulations before 1944, so second readings come from the state sections only; 1932's 48 state
totals have no second printing, so they are named single readings (status `eye_check`, which E17-S17 treats as a named single reading,
D145 (7); D137 Follow-on, §12.6), with #735's re-read of each from the same cell (§18.0) recorded beside it as
E17-S8's format settles. Known: 1920 Florida (national
table omits Socialist 5,189 and Prohibitionist 5,124 the state section prints); the 1920 p. 3
footnote, "Statistics not furnished by State authorities", printed on Georgia's heading without
saying which of Georgia's lines it covers (#735, `research-pv-source.md` §18.2), which the
transcription records in the edition metadata's state-year printed notes (E17-S8) against 1920
Georgia and the public path discloses (D143 (6); wording in
E17-S19 and S20); 1932 Pennsylvania's two-figure cells (Scattering: Jobless 725 and Scattering 34;
Reynolds: the Industrialist line's 659), transcribed as E17-S8's format settles; split and "White"
Republican lines 1920–1932 (state-section lines only, so not mapping cases, D141 (1)); 1924's combined La Follette cells; 1928 Mississippi (Hoover's cell, note
13: "Includes 809 votes for electors headed by Ligon and Rogers."); 1928 Georgia and South Carolina
(notes on the state's name, "Anti-Smith votes", ruled-case entries of the state-name kind); 1936 New
York's American Labor line in Other, the state's total only, and 1940's inside Roosevelt's cell
(D141). 1920 prints no state total: the
edition's metadata records kind `derived`, with D140 (3)'s rule (each state's total is the sum of
every popular-vote cell its national-table row prints; state-section lines are not added). A test
pins 1920 Florida's total as a literal that excludes 5,189 and 5,124, and a test pins the set of
editions whose transcriptions are kind `derived` to the literal {1920}, equal to E17-S14's declared
set. Shared ACs above. Dependencies: E17-S8, E17-S14 (the transform that derives 1920's totals);
D140 (E17-S3), D141, D143.

#764 (E17-S8a; D145 (11)) committed the 1932 national table in the transcription format as the real-edition fixture `tests/fixtures/clerk/editions/1932/`. This story moves it to `data/clerk/1932/` with `git mv` rather than transcribing 1932 again, confirms its reading statuses (its 48 state totals are `eye_check`, which E17-S17 treats as a named single reading, D145 (7)), adds 1932 to `TRANSCRIBED_YEARS`, and points the tests that read the fixture at the new path.

### Added by #764's code review (D145, owner-approved 2026-12-14)

- [ ] 1932's reading statuses are confirmed, not carried over. Every `second_reading` in the
  fixture is checked against its figure on the presidential-elector line in the state's own
  section, because #764's OCR match searched a window starting on the previous state's heading
  page and two of its first hits fell in a neighboring state's race (fixed in #764: Delaware's
  Socialist and New Mexico's Communist figures). Each figure under three digits is checked by
  eye, and promoted to `second_reading` where the state section prints it.
- [ ] Decide whether an edition-level printed notice needs a home in the format: 1932's p. 1
  "IMPORTANT" notice (February 3, 1933: figures reconciled with the governors' certificates, the
  grand totals corrected) concerns provenance, not what the totals count, so #764 left it out of
  `denominator_none` (D145 (11)). Record the ruling in D145's successor or a new entry.
- [ ] If 1920's `derived` rule needs it, widen `usvote.transcription._is_one_sentence` to accept an
  abbreviation such as "U.S." and a rule ending in a closing quote (#764 review, deferred).

---

## Phase 3 — warehouse integration

### E17-S14: Load the Clerk through `pv/load.py` and resolve precedence per (year, state)

**Filed:** #770 (2026-12-12)

**Issue title:** Load the Clerk's figures into dwh.pv_votes and prefer them per state-year
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

Transform the validated transcriptions to the D018 shape (spine candidates only; non-candidate
columns contribute to the state total), load them through `load_pv_records`, register the Clerk in
`pv_source`, and change the resolution views to E17-S2's per-(year, state) design.

### Acceptance Criteria

- [ ] `run_clerk_pipeline` loads every transcribed edition through `usvote/pv/load.py`, with the
  D024 roster for the Clerk (`pv/status.py`), and `run_warehouse` calls it (composition root only).
- [ ] The Clerk transform carries each `printed` edition's state total as printed and computes a
  `derived` edition's by its stated rule (1920: the sum of every popular-vote cell the
  national-table row prints, before the spine-candidate filter; D140 (3)); it refuses to derive a
  total in a `printed` edition and refuses a blank total cell in a `printed` row that prints any
  popular-vote figure; a row that prints none yields no rows, with a test for each. Corrections
  (D137 (2)) apply to the transcribed cells before the kind dispatch: a corrected cell counts as
  printed, and a corrected total is the constant's stated figure, not a derivation.
- [ ] For every `derived` edition the transform asserts that the sum of its derived state totals
  equals the sum of its printed popular-vote column totals, and a test that alters one derived total
  sees it fail.
- [ ] A synthetic `derived` edition with a non-spine popular-vote cell and an electoral-vote cell:
  the total equals a hand-written literal of every popular-vote cell, exceeds the sum of the loaded
  rows, and excludes the electoral-vote cell; expected values are literals, never computed through
  the transform.
- [ ] Dispatch is on kind: a `printed` row with a figure and a blank total raises; a `derived`
  edition whose grid has a total column raises; the declared set of `derived` editions, a hand-set
  constant, is pinned to the literal {1920} (E17-S13 pins the real transcriptions' kinds equal to it,
  since 1920 is transcribed after this story merges).
- [ ] The Clerk's "edition prints no figure" set (D140 (4)) lives in `usvote/clerk/`, empty until
  E17-S11, and refuses any pair from `MIT_PV_YEAR_MIN` on (read from `pv/source.py`, no second
  literal). `assert_roster_covers_facts` takes the set as a source-neutral parameter: check 1 skips
  listed pairs, and a listed pair with rows raises. Tests on a synthetic set: (1976, X) refused and
  (1972, X) accepted; with (1964, X) listed, check 1 still raises for another 1964 `popular_vote`
  state with no rows and for (1968, X) with no rows. `pv/status.py` imports no `usvote` module (an
  AST test).
- [ ] (#803; owner, 2026-12-19) D140 (4)'s set is the one `python -m usvote.clerk rulings` passes
  as `skip`: it is `usvote.clerk.rulings.PRINTS_NO_FIGURE` (empty today), filled in place or
  replaced under one name that `rulings` imports, never a second (year, state) set in
  `usvote/clerk/`. A test pins that `rulings` passes it.
- [ ] If any build step or test runs `assert_winners_have_pv` over a view carrying the Clerk, it
  takes a (year, state) exemption from D140 (4)'s set; a synthetic test exempts (1964, X), removes
  the winner's popular vote in another 1964 state, and the guard still raises.
- [ ] D141 (10): the note keys in the ruled-cases literal are checked both ways against the loaded
  Clerk rows (every popular-vote figure note names a loaded (year, state, candidate) row, every
  state-total note a loaded state-year, and every such loaded row the literal rules has its note).
- [ ] D141 (10): the pinned no-figure literal (created empty by E17-S8c, asserted equal to the
  ruled-cases literal's no-figure set) grows with each transcription story, which adds its entries
  to both in the same PR (E17-S9/S10 the 1976–2016 recipients, E17-S11 the five 1956–1972 ones). Each is covered by
  `EC_GETTERS_WITHOUT_POPULAR_VOTE` or D140 (4)'s set, so `assert_winners_have_pv` needs no new
  grain. The pipeline runs `assert_winners_have_pv` over the loaded Clerk frame with those
  exemptions; synthetic tests: removing a listed (year, candidate) from the exemptions raises, and
  dropping a recipient's row raises.
- [ ] D141 (10): the pipeline runs the detector over every loaded Clerk edition with the spine's
  electoral votes and fails the build on any flagged locus with no entry; a test removes one ruled
  entry from a loaded synthetic edition and sees the build fail.
- [ ] D141's outcomes are pinned on synthetic editions with hand-written literals, not computed
  through the transform: a ruled entry that sums two cells into one candidate, and a ruled override
  of the column default (an owner exception to the state's total). A transform that applies only the
  column default fails both. The real-row pins are E17-S11's and S12's.
- [ ] `PV_SOURCE_ROWS` gains the Clerk at rank 1 (MIT 2, UCSB 3) with `redistributable=false`
  until E17-S19 sets it (D139 (3), (8); U.S. public domain, its license string chosen with `ba`);
  `assert_pv_source_shape` still refuses a duplicate rank.
- [ ] `pv_preferred` and `pv_redistributable` resolve per (year, state): no state-year mixes
  sources (a test builds a state-year where the Clerk lacks one candidate MIT has: in
  `pv_preferred` the resolved state-year carries the Clerk's rows only, with that candidate absent;
  in `pv_redistributable`, until E17-S19, it carries MIT's), and a state-year
  assert checks one `source` and one `state_total_votes` per (year, state) on the oracle and on
  both live views (D139 (1), (5)).
- [ ] A fixture state-year where a rank-1 non-redistributable source and a rank-2 redistributable
  source both have rows: `pv_preferred` returns only the rank-1 rows, and `pv_redistributable`
  returns only the rank-2 rows, on the oracle and on both live views. A filter-over-`pv_preferred`
  build fails it (D139 (1), (8)).
- [ ] `pv_redistributable` has a pandas oracle, and the live view matches it.
- [ ] `assert_db_pv_matches_ec` passes over both `pv_preferred` and `pv_redistributable`: no Clerk
  row matches no EC row (D139 (8)).
- [ ] The Clerk heading check (D139 (4), as amended by D141 (9)) runs at build time in a top-level
  module beside `party_check.py`: every Clerk row with a non-NULL `party` has its (year, heading) in
  the map, or the build fails; and the mapped set contains `nominating_party` or one of its
  components, or the row is a named (year, state, candidate) exception with a note, or the build
  fails. Exceptions are checked both ways: a synthetic exception whose stored heading's set already
  contains the nominating party fails as stale, and a synthetic disagreement with no exception
  fails. The stored `party` for a candidate summed over several cells is the heading of the largest
  cell whose set is non-empty, or NULL if none is (D141 (9)): synthetic tests pin a summed figure
  whose largest cell maps to the empty set storing the next cell's heading, and one whose cells all
  map to the empty set storing NULL (E17-S12 pins 1952 South Carolina's "Republican"). The check reads `dwh.pv_votes` filtered on `SOURCE_CLERK` (from `pv/source.py`) and
  imports nothing from `usvote.clerk` (`test_no_top_level_module_imports_a_source_subpackage`). The
  hybrid's `party` resolution skips the Clerk's rows, in the pandas oracle and the SQL, so a
  candidate-year the Clerk alone serves has a NULL national `party`; a test includes a
  candidate-year with Clerk rows in some states and non-Clerk rows in others, whose national
  `party` comes from the non-Clerk rows only.
- [ ] `tests/integration/test_hybrid_views.py`'s live-view-vs-pandas-oracle test passes against a
  warehouse with all three sources.
- [ ] `src/usvote/pv/CLAUDE.md` and `src/usvote/CLAUDE.md` (`warehouse.py`, `join.py` sections)
  describe the new resolution.
- [ ] Roster completeness for the Clerk's tables: every state in the Electoral College roster for a
  loaded edition's year is a row of that edition's national table, except the (year, state) pairs
  in D140 (4)'s set. #764's tests check only that a committed edition's states are roster states
  (containment), because the set lives in `usvote/clerk/` and lands here.
- [ ] D149 (2), (3): each entry in `CLERK_CREDITED_LINES` (`src/usvote/transcription_rulings.py`)
  is loaded into its candidate's figure for the state (the cell's own candidate figures plus
  each credited line), and the state's total is unchanged. A synthetic edition with a line
  credited out of an Other cell, pinned by hand-written literals, gives the nominee cell plus
  line, and a transform that ignores the literal fails. For D141 (9)'s stored party, a credited
  line counts with the cell that holds it (an empty heading set), so the stored party stays
  the nominee's.
- [ ] D149 (8) (#804's AC4): the build checks a key set that is the union of every (year,
  state, nominee) MIT shows as several lines (more than one MIT row, or a row whose party
  label combines several parties, as 2024 New York's do), every one with an entry in
  `CLERK_CREDITED_LINES` (which covers 2020 New York, whose single plain-labeled MIT rows
  already include the lines), and every one named in `CLERK_MIT_DECIDED_DROPS`. A key passes
  if the Clerk's figure (cell plus credited lines) equals MIT's, or if MIT's figure less the
  Clerk's equals the sum of the key's drop figures; otherwise the build fails, and a drop
  entry that matches no key fails as stale. The MIT-row part of the key set is taken from
  MIT's rows before `_aggregate_fusion_lines` sums them, by the composition root
  (`warehouse.py`), and passed as data to a top-level guard beside `party_check.py`, so no
  source imports another; E17-S15's (#771) Clerk-vs-MIT comparison shares it. Each
  direction is pinned on synthetic inputs (an uncredited multi-line key fails; a credited
  one passes; a key present only through a credited line passes and fails as its figures
  do; drops summing to the exact difference pass; a stale drop fails). D149 (8) records the
  blind spot: a single plain-labeled MIT row that already includes lines, with no credited
  line and no drop, is in no part of the key set.

### Implementation Notes

- Architect at plan (`usvote/pv/`, the join seam, the composition root). If a view must be
  dropped and recreated, `rebuild_views` owns it.
- `assert_winners_have_pv`'s exemptions are keyed (year, candidate), so exempting 1964's District
  winner that way would exempt them in every state (§15.4); hence the (year, state) AC above.
- Until E17-S16, the Clerk's lowest loaded year may be 1976 (S9, S10 done; pre-1976 eras in
  flight); the build must stay green on a partial transcription set.
- D142's rationale suggests a check that the loaded rows reproduce each edition's printed column
  totals; the plan decides whether to add it (owner ruling, D143 (8): an Implementation Note, not an
  acceptance criterion).
- **From #833 (D154 (9)):** a candidate may hold two mapped cells in one state if #767 grants an
  own-column exception; the load must not rule that out.

### Dependencies

- D139 (E17-S2), D140, D141, D143, D149; E17-S8a–S8c, E17-S9, E17-S10a–S10d; #804.

_Story of epic E17. Phase 3._

---

### E17-S15: Re-point the overlap gates to the Clerk and add its coverage guard

**Filed:** #771 (2026-12-12)

**Issue title:** Gate the Clerk against MIT, report it against UCSB, and guard the Clerk's year coverage
**Labels:** `epic:clerk-ingestion`, `enhancement`, `testing`, `priority:high`

**Body:**

### Summary

D137 (4): Clerk vs MIT (1976–2024) keeps D051's three gates at D051's thresholds and **fails the
build**, comparing the **Clerk's own rows** with MIT's, never the resolved view. Clerk vs UCSB is
**reported** over 1920–2024, locally. The MIT-vs-UCSB gating comparison is retired. The Clerk gets
a D052-like coverage guard.

### Acceptance Criteria

- [ ] `pv/overlap.py` gates 1 and 2 compare Clerk raw rows with MIT raw rows over 1976–2024 with
  gate 2's relative difference as `|Clerk − MIT| ÷ max(MIT, 1) × 100` (D142 (1)); gate 3
  (`hybrid.assert_margin_agreement`) compares the two national margins over the same Clerk–MIT
  overlap years. The gate-2 failure message and the error header name the Clerk and MIT, not UCSB.
- [ ] A test pins gate 2's reference side in both directions with hand-written literals, driven from
  the read seam the warehouse calls, so that exchanging the Clerk's and MIT's frames fails it:
  Clerk 850 against MIT 1,000 does not fail; Clerk 1,160 against MIT 1,000 fails (D142 (1)). Both
  literals are needed: 850 alone passes a `/ max` divisor (15.0%) and 1,160 alone passes a `/ min`
  divisor (16.0%).
- [ ] The Clerk-vs-MIT result carries a difference list over 1976–2024: every (year, state,
  candidate) cell whose two figures are unequal and every (year, state) whose two state totals are
  unequal, each with both figures, and every cell or state total only one side carries, with the
  absent side's figure empty, in a type only this pair builds; reported, never raised on
  (D142 (2)). A test pins the list's membership with hand-written literals: a cell one vote apart, a
  state-year differing on the state total only, and a cell only one side carries are listed; a cell
  and a state total that agree are not. `OverlapKey` keeps no numeric field, its field-set test
  stays, and every site that states the no-magnitude reason (`research-pv-source.md` §17.4) is
  restated per pair.
- [ ] A test proves the gates read raw Clerk rows: a warehouse missing one Clerk year below the
  frontier fails gate 1, rather than scoring full agreement through MIT fall-through.
- [ ] The Clerk-vs-UCSB comparison runs over 1920–2024, computes `research-pv-source.md` §12.7's
  rule on the loaded rows (its bars are rules 13–14; no D051 gate 2), prints rates, counts, kind
  codes and keys only (`research-pv-overlap.md` §2), and skips when UCSB is absent (D142 (3), (4):
  no ratchet). Its output type is distinct from the Clerk–MIT result's and reaches no type that
  carries a figure; a test pins the name and type of every field reachable from it, nested ones
  included, to a hand-written literal, and a test feeds it distinctive figures and asserts none
  appears in its printed output. The plan decides whether `grouping_differs` reads the
  transcriptions through a seam or is dropped.
- [ ] The MIT-vs-UCSB gate is removed, with its tests, and `--no-validate-overlap` still names the
  right gate in its message.
- [ ] A Clerk coverage guard at the Clerk read seam: hand-set lowest (1920) and newest (2024)
  years, every election year between present. The pair is a Clerk constant pair in `pv/source.py`
  beside `MIT_PV_YEAR_MIN`/`MAX`, named by this story (D139 (6)); with the D024 roster check, the
  guard fails the build on a missing Clerk year rather than letting it fall through to MIT
  (D139 (7)). It carries #189's lessons (a plausibility ceiling
  on a garbage year; a recovery message whose flag spelling works on the documented invocation).
- [ ] Because the Clerk transcriptions are committed public-domain data, the guard is pinned
  against the real set in CI (the gap #187 names for MIT does not recur here).

### Implementation Notes

- Architect at plan (`usvote/pv/`). The `OverlapKey` no-magnitude property: D142 (2) rules it does
  not bind on Clerk vs MIT (both public) and binds on the Clerk-vs-UCSB report as it did on MIT vs
  UCSB.
- Measure D051 gate 1's 2020 and 2024 margin above its per-year floor at the loaded grain once S9
  and S10 land (`research-pv-source.md` §17.6 estimates 95 and 98 of 102 cells exact, 93.1% and
  96.1%: 13 and 16 cells above the 80% floor), and say what follows if a cell of the New York shape
  (a line printed apart from the nominee's cell, which MIT includes) crosses gate 2's fail line.
- Deferred here by D142's round-1 review: how the reference-side test is driven (e.g. keyword-only
  `clerk_df`/`mit_df`, refusing a frame of the wrong source, a stub routed on the source rather than
  the relation name); the UCSB report type's layout and the sentinel figures (which must not collide
  with the counts it prints); whether the 1% flag line gets its own reference-side pair (Clerk
  10,050 / MIT 9,950 flags at 1.005%; Clerk 9,950 / MIT 10,050 does not, at 0.995%); and a test that
  the gate-2 message and header contain "Clerk" and "MIT" and not "UCSB".
- D149 (8): this story's Clerk-vs-MIT comparison shares E17-S14's D149 (8) key set (#770's D149 (8)
  criterion).

### Dependencies

- D142 (E17-S4), D139, D143; E17-S14. Its 1976–2024 gates need S9 and S10a–S10d; the coverage guard's
  1920 floor needs S11–S13 (wire it last, or default it off until E17-S16, at the architect's
  choice). It merges before E17-S19, which sets the Clerk's `redistributable` flag only once the
  gates read raw rows (D139 (8)).

_Story of epic E17. Phase 3._

---

### E17-S16: Move the popular-vote floor to a hand-set 1920 and split `assert_mit_year_floor`

**Filed:** #772 (2026-12-12)

**Issue title:** Move the public popular-vote floor from 1976 to 1920
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

D137 (5): the floor becomes a hand-set 1920, encoded as constants, not a column: the public floor
is a named alias of the Clerk floor E17-S15 adds to `pv/source.py` (D139 (6)). Some readers follow the new
floor; others stay on `MIT_PV_YEAR_MIN` (1976) as MIT-scoped. `assert_mit_year_floor` splits.

### Acceptance Criteria

- [ ] Follow the new floor: the snapshot's pre-window guards and era split (`snapshot.py`),
  `assert_modern_years_are_popular_vote` (`snapshot.py`), the Clerk-vs-UCSB report window.
- [ ] Stay on `MIT_PV_YEAR_MIN`: `party_check.py`, the Clerk-vs-MIT window in `pv/overlap.py` and
  `hybrid.assert_margin_agreement`.
- [ ] `assert_mit_year_floor` splits into (a) no MIT row predates 1976, called on MIT's own rows,
  and (b) no non-redistributable source leaked into the redistributable years, at the new floor.
- [ ] The test pinning `MIT_PV_YEAR_MIN == 1976` (`tests/unit/test_snapshot.py`) is re-pointed to
  the new floor where it guards the window; a new literal pin for the 1920 floor.
- [ ] This PR leaves the Clerk coverage guard on at the hand-set 1920 floor, whether E17-S15 left
  it off by default or on an interim floor; a test that removes one Clerk year from the real set
  fails the build (D139 (7)).
- [ ] The `hybrid_redistributable` view's pre-1976 NULL `pv_coverage` divergence from the snapshot
  (D053) is re-stated at the new floor in `src/usvote/CLAUDE.md`.
- [ ] `docs/pv-coverage.md` and `docs/api-snapshot.md` state the new window.

### Implementation Notes

- Architect at plan. A reader missed here is a silent 1976 guard left in the public path; the
  plan lists every reader with a grep of `MIT_PV_YEAR_MIN` and `1976` across `src/` and `tests/`.

### Dependencies

- D139 (E17-S2), D143; E17-S14, E17-S15 (the Clerk floor constant), E17-S9, E17-S10a–S10d and
  E17-S11 to S13 (every edition transcribed).

_Story of epic E17. Phase 3._

---

### E17-S17: Enforce the per-edition publication gate in the snapshot build

**Filed:** #773 (2026-12-12)

**Issue title:** Refuse to publish any Clerk edition that has not passed its checksums and second readings
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

D137 Follow-on: no edition's figures reach the public path until that edition has column
checksums, row checksums where it prints row totals, and a second reading of every figure from
another printing where one exists, with any single reading named. The snapshot build enforces it.

### Acceptance Criteria

- [ ] `python -m usvote.snapshot` refuses (non-zero exit, named edition and cells) when any served
  Clerk edition fails its validator or has a figure with no reading status.
- [ ] Named single readings pass, and are listed in the build's output (derived, not frozen).
- [ ] A doctored transcription (one cell off; one figure with no status) is refused in a test; the
  real set passes.
- [ ] The gate reads the transcriptions by the contract S8a defines, without `usvote/api/`
  importing anything new (D028).

### Implementation Notes

- Architect at plan (snapshot contract). The gate belongs to the build, not the API.
- How the gate treats any reading status or qualifier E17-S8a's plan adds for #735's open questions
  (a disagreement the owner ruled; a digit not fully legible) is this story's plan's to decide.

### Dependencies

- E17-S8a, E17-S8b, E17-S14; D137 (Follow-on), D143.

_Story of epic E17. Phase 3._

---

### E17-S18: Register the Clerk as a D077 `USGOV` source for nominating parties

**Filed:** #774 (2026-12-12)

**Issue title:** Cite the Clerk's editions as a USGOV source for nominating parties
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:medium`

**Body:**

### Summary

D137 (9): the editions print each candidate's party and are a cited U.S. Government work, so they
can serve as a D077 `USGOV` source, cited to edition and page. This may also settle some of #394's
open Table 1 rows for 1920 onward.

### Acceptance Criteria

- [ ] The Clerk is registered in `party_catalog.py`'s source registry with its public-domain basis.
- [ ] Each curated row it backs cites edition and page and passes `check_curated_catalog`.
- [ ] Rows Table 1 already covers are not duplicated (Archives takes precedence).
- [ ] #394 and #401 are updated with what this settles.

### Implementation Notes

- Where a curated row cites the Clerk, the Clerk heading check (D139 (4), as amended by D141 (9)) on that candidate-year
  confirms consistency only; it is not an independent check.

### Dependencies

- D077, D137 (9), D139 (4) as amended by D141 (9), D143; E17-S14. Not on the cutover's critical
  path.

_Story of epic E17. Phase 3._

---

## Phase 4 — public surface and cutover

### E17-S19: Serve the Clerk window and provenance from the snapshot and API

**Filed:** #775 (2026-12-12)

**Issue title:** Serve the 1920–2024 popular-vote window and the Clerk's provenance from the snapshot and API
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

D137 (6): `snapshot_meta`'s popular-vote source and license pair change from MIT / CC0 to the Clerk /
U.S. public domain; `pv_year_min` becomes 1920; the API's hard-coded fallback window and `/docs`
examples move with it; `redistributable_note` and the API text change through `ba`;
`SNAPSHOT_SCHEMA_VERSION` is bumped.

### Acceptance Criteria

- [ ] `snapshot_meta` carries the Clerk's source code and license (code chosen with `ba`); one pair,
  since the window is not mixed (OQ1). `assert_redistributable_only` (snapshot) and
  `assert_redistributable_only_source` (hybrid) refuse any source other than the Clerk (D139 (7)),
  and a test that serves a non-Clerk row in a public state-year is refused.
- [ ] This PR sets the Clerk's `redistributable` to true. In the same PR, the popular-vote license
  read and `meta.source` in `snapshot.py` move to the Clerk, and `assert_pv_source_shape` adds the
  invariant that every redistributable source outranks every non-redistributable one, with a test
  refusing a seed that breaks it (D139 (8)).
- [ ] Whether the per-row and roll-up `party` fields stay, and where they come from, is decided
  with `ba` (D139 (4)).
- [ ] `pv_year_min` = 1920; `_FALLBACK_PV_WINDOW` (`api/app.py`) moved; `_COVERAGE_EXAMPLE`,
  `_ERROR_EXAMPLE` (pinned in `test_api_published_text.py`) and `_PROVENANCE_EXAMPLE` in
  `api/models.py` updated as example data.
- [ ] Every published API string that names MIT or 1976 rewritten on an owner-approved `ba` spec
  (loop config §6), and the published-text guard is green.
- [ ] No column is added for the measure qualifier or the denominator definition (D140 (1), (2)).
  The field text of `popular_votes`, `national_pv_votes`, `state_popular_total` and
  `national_pv_denominator` states the measure and links the published table of each edition's
  denominator definition (edition, wording quoted, page, kind), on an owner-approved `ba` spec
  (§15.6). `EcPvRow.reliability`, `NationalSummaryRow.pv_share` and `pv_coverage`,
  `ElectionSummary.pv_coverage` and `ElectionStateRow.state_popular_total` are reworded on the same
  `ba` spec where §15.6 flags them; `docs/pv-coverage.md` gains the 1964 District sentence; the
  published definitions table is on a docs page this story names, generated from the per-edition
  metadata or tested row-for-row against it.
- [ ] `SNAPSHOT_SCHEMA_VERSION` bumped; `docs/api-snapshot.md` updated.
- [ ] Wherever the API names the source, it credits the Office of the Clerk, U.S. House of
  Representatives, and clerk.house.gov (D138 (c)), on an owner-approved `ba` spec; the API's
  provenance text links E17-S21's disclosure page.
- [ ] 1920 Georgia (D143 (6)): the API discloses that the 1920 edition's footnote "Statistics not
  furnished by State authorities" is printed on Georgia's heading and does not say which lines it
  covers, on an owner-approved `ba` spec.
- [ ] The API serves D140's rulings, and a test pins each: 1920's state totals are the derived
  national-table row sums (D140 (3)); 1964 District of Columbia's rows carry `pv_status`
  `popular_vote` with no popular vote and no state total, and 1964's `national_pv_denominator`
  does not include the District (D140 (4)). The 1964 test is non-vacuous: every other 1964
  `popular_vote` state has a non-null total, 1964's `national_pv_denominator` equals their sum
  (computed in the test from the served rows), and 1964's `pv_coverage` reads 1.0.
- [ ] D141 (10): both note grains (popular-vote figure note, state-total note) are served, derived
  in process from the ruled-cases literal and pinned by key both ways, as
  `assert_nominating_party_matches_catalog` pins its catalog one way and the other way too: every
  literal note key in a served year is served. Tests: deleting the (1960, Alabama, Kennedy) note
  from the served frame fails, and a hand-written set of every served note key, written from
  `research-pv-source.md` §16.2 and §16.5, the E17-S9/S10 ACs (their companion figure notes) and
  each owner-approved exception (D141 (3), (5)) rather than read from the literal, is pinned equal to the
  served note keys, so an entry the detector does not require (E17-S14's run covers flagged loci
  only) cannot go missing silently. The
  field, its grain on the API and the wording are on an owner-approved `ba` spec, and neither is
  `nominating_party_note`.
- [ ] D141's rulings are served, and a test pins each with hand-written literals: 1960 Alabama
  Kennedy's popular votes 324,050; 1960 national Kennedy 34,227,096 and Nixon 34,107,646;
  `pv_winner` Kennedy; `pv_flip` false; no 1964 Alabama Johnson figure. (The 1960 margin is pinned
  once E17-S11 has decided the New York and Florida corrections, `research-pv-source.md` §16.3.)
- [ ] D141 (12): before a year's popular vote is served, the owner checks, under the editorial
  guardrail, each served result on D141 (12)'s list (the 1960 result and the 1960 Alabama note; 1964
  Alabama in the state's total; Wallace's 1968 national figure without the Kansas and New York lines;
  Humphrey's 1968 Alabama figure; Nixon's and McGovern's 1972 New York figures without the
  Conservative and Liberal lines; every served note); the check is recorded in the PR.

### Implementation Notes

- Architect at plan (API serving boundary). `/security-review` runs (touches `src/usvote/api/`).
- Merges ahead of E17-S20 but deploys with it (E17-S22), one cutover (D143 (7)). #606 and #495 are
  not bundled into this schema bump (D143 (7)).

### Dependencies

- D138, D139, D140, D141, D143; E17-S15 (gates on raw rows before the flag flips, D139 (8)),
  E17-S16, E17-S17, E17-S21 (its page is linked).

_Story of epic E17. Phase 4._

---

### E17-S20: Update the dashboard and glossary for the 1920 window and the Clerk source

**Filed:** #776 (2026-12-12)

**Issue title:** Bring the dashboard and glossary in line with the Clerk source and the 1920 popular-vote window
**Labels:** `epic:clerk-ingestion`, `enhancement`, `priority:high`

**Body:**

### Summary

The dashboard reads its window from the API, so most pages follow it without code. What doesn't:
anything that names MIT or 1976 in wording, layouts tuned for PV marks only after 1976 (C2's strip
in `elections_majority.py`, D109), and the glossary entries that name MIT or a 1976 floor (D137
(6)).

### Acceptance Criteria

- [ ] Every dashboard string and glossary entry that names MIT, CC0 or 1976 rewritten on an
  owner-approved `ba` spec; the source note names the Clerk and links E17-S21's disclosure page;
  the glossary's *Sources* entry credits the Office of the Clerk, U.S. House of Representatives,
  and clerk.house.gov (D138 (c)).
- [ ] 1920 Georgia (D143 (6)): the dashboard and glossary disclose the 1920 edition's footnote on
  Georgia's heading, on an owner-approved `ba` spec.
- [ ] The glossary entries and dashboard strings §15.6 flags (D140) rewritten on an owner-approved `ba`
  spec: *Popular votes* (the measure), *State's total popular vote* (1920's derived total; which
  ballots a total counts, by edition), *Total popular vote (nation)* (1920; 1964 without the
  District), *Popular-vote share*, *Share of electors from popular-vote states* (1964 reads 100%),
  the *Popular-vote reliability tag*, *No popular-vote figure in this dataset (inside the window)*
  (the 1964 District), `NO_FIGURE`/`NO_STATE_TOTAL` for 1964's District, and #704's
  `C5_BASIS` (the editions' own definitions).
- [ ] The glossary entries and dashboard strings `research-pv-source.md` §16.7 flags (D141) rewritten
  on an owner-approved `ba` spec: *Popular votes* for a figure that includes a slate's or another
  party's line; *Total popular vote (nation)* and *State's total popular vote* including figures
  credited to no candidate; *No popular-vote figure in this dataset*'s example; *Unpledged
  electors*; the fusion disclosure; a basis note for each served result on D141 (12)'s list.
- [ ] C2 (`/elections/majority`) and every chart that draws PV marks checked at the new density
  (14 more elections with PV); retuned if needed, with the e2e tests green in both themes.
- [ ] Fold #611 (one shared PV-window check across the three metric wording functions) and #603
  (refuse a PV winner outside the window in C2's validation): the window move exercises both.
- [ ] Recorded API fixtures under `tests/fixtures/dashboard/` regenerated against the new snapshot.
- [ ] No runtime module under `dashboard/` imports `usvote` (D070(b)).

### Dependencies

- D138, D140, D141, D143; E17-S19, E17-S21 (its page is linked). Deploys with E17-S19 (E17-S22).

_Story of epic E17. Phase 4._

---

### E17-S21: Disclose where the Clerk and MIT differ, 1976–2024

**Filed:** #777 (2026-12-12)

**Issue title:** Publish where the Clerk's figures differ from MIT's, 1976–2024
**Labels:** `epic:clerk-ingestion`, `documentation`, `priority:high`

**Body:**

### Summary

D137 (1) and D143 (6): the public path serves the Clerk's figures for every year, and every place
where the Clerk and MIT differ from 1976 to 2024 is disclosed, with both figures. D142 (2)'s
difference list, built by E17-S15 from the loaded rows, is the instrument. In 2020 MIT took its
returns from state canvasses, and for 2024 it states no source; for 1976–2016 MIT compiled from
these same editions. `research-pv-source.md` §11.4 and §11.5 summarize, and
`research-pv-clerk-overlap.md` records per difference, what is known of each difference's origin
(New Mexico 1988's Libertarian line, which FEC prints as the Clerk does, is
one; D143 (1)). Both sources are public (CC0 and U.S. public domain), so the figures themselves
may be shown.

### Acceptance Criteria

- [ ] A page under `docs/` (CC-BY-4.0, D065) listing every entry in D142 (2)'s difference list for
  1976–2024, from the loaded rows, with both figures; the count of differing state-years per year
  is derived from the list, not written as a frozen number. Open question for this story's plan:
  how the page is kept equal to the list (generated, or tested row-for-row and skipped without
  MIT's CSV, which is not in CI).
- [ ] Each listed difference carries a category: the one `research-pv-clerk-overlap.md` gives it
  (§11.4's categories), and one assigned here where it has none (the list comes from the national
  table, so it may hold differences the research never categorized). No category says which source
  is right.
- [ ] Wording by `ba`, checked against the glossary; nothing critical of either source.
- [ ] The page names its linkers: the dashboard's source note (E17-S20) and the API's provenance
  text (E17-S19) link it; this story does not edit either.

### Dependencies

- D142, D143; E17-S15 (the gate's output is the instrument that lists them). Live on `main` before
  E17-S19 and S20, which link it, and before E17-S22.

_Story of epic E17. Phase 4._

---

### E17-S22: Cut over the snapshot, API and dashboard together

**Filed:** #778 (2026-12-12)

**Issue title:** Deploy the Clerk snapshot, API image and dashboard as one cutover
**Labels:** `epic:clerk-ingestion`, `infrastructure`, `priority:high`

**Body:**

### Summary

**Owner-run.** D034: a schema-version bump means the snapshot and the image serving it cut over
together, and the dashboard with them. One cutover for the whole 1920–2024 window (D143 (7)). The loop prepares the runbook and the post-deploy checks.

### Acceptance Criteria

- [ ] A runbook entry: build order (warehouse → snapshot → API image → dashboard), the edge purge,
  and the rollback.
- [ ] Post-deploy: `/v1` coverage reports 1920; a 1948 and a 1960 election serve PV; the canary is
  green; `/docs` shows the Clerk provenance; the dashboard's source note links the disclosure page.
- [ ] Pre-cutover: #318 (deploy-ref restriction) is in place, so only `main` can deploy.

### Dependencies

- D034, D143 (7); E17-S19, E17-S20, E17-S21.

_Story of epic E17. Phase 4._

---

## Out of scope / later

- **Pre-1920 public popular vote.** UCSB stays analysis-only (D014/D030); nothing in E17 changes that.
- **Clerk congressional returns.** The editions also print House and Senate results; not used.
- **Automated OCR of the scans.** Tried and rejected (§12.3; #733's `ocr_parse.py`).
- **Third figures for 1952–1956** (#735 item 3): dropped by the owner on 2026-12-11
  (`research-pv-source.md` §18.3).
- **A staged cutover** (OQ1), unless transcription runs long.

---

## Queue recommendation across the backlog (Task 2)

**Premise.** The Clerk extension is the highest priority. Phase 0 is mostly research and owner
rulings, so the loop will spend real time blocked on the owner; small, finished-able E15/E16 rows
fill those gaps rather than being abandoned.

### (a) What to finish before pivoting, and what to park

| Issue | Decision | Why (value / size) |
|---|---|---|
| #683 `lang="en"` | **Finish first** | WCAG Level A failure on every page; one attribute. |
| #685 slider handle names | **Finish** | Level A (2.5.3); small, one `ba` naming spec. |
| #379 `/docs` rewrite tracker | **Finish (close-out only)** | All parts (#692–#699) are closed. Verify its three ACs and close. Its text reaches `/docs` only on an API redeploy: an owner redeploy now puts it live months before E17's cutover. |
| #519 accessibility statement | **Filler during Phase 0** | E16's public payoff; medium; needs owner approval of `ba` wording, which competes with Phase 0 owner time. Better after #683/#685, so it lists fewer Level A gaps. |
| #318 restrict deploy refs | **Filler during Phase 0** | Small; protects E17-S22's high-stakes cutover. Owner applies the environment setting. |
| #511 API usage report | **Filler during Phase 0** | Medium; tells whether third parties call the API before E17 changes its window. |
| #677 Orca pass | **Owner, any time** | Owner-run; runs in parallel with Phase 0 and needs no loop time. |
| #510 apex redirect | **Owner, any time** | Owner step, unchanged. |
| #238 transposed census table | **Park** | Tech debt unrelated to E17; low urgency (no live failure). |
| #676 audit tool figures | **Park** (filler if idle) | Tool improvement; helps the next audit, not readers now. |
| #520 axe gate in CI | **Park** | Low; worth more after #684 lands, when the baseline is cleaner. |
| #684 replace Dash dropdown | **Park** | Large; schedule after E17 as its own iteration (or split per defect). |
| #681, #682, #686, #687, #688 | **Park** | `priority:low`; small polish. |

### (b) The pivot's queue order

1. #683 → #685 → #379 close-out (pre-pivot; a day or so of loop time).
2. **E17-S1** (D-d: corpus and transcription storage). Small research; unblocks S7 and settles
   §11.6's unchecked host comparison.
3. **#733**, scoped to #732's needs → **#732** (research; the precondition with the most hand work).
4. **E17-S2** (D-a), architect-authored. Then **E17-S3** (D-c) and **E17-S5** (slate mapping), both
   owner rulings with claim checks. Then **E17-S4** (D-b, D-e), small.
5. **#735** at any point in Phase 0 (owner sign-off portion runs in parallel).
6. **E17-S6**: record acceptance; on acceptance, file Phases 1–4 and update `BACKLOG_SOURCE`.
7. Phase 1–4 in the story-map order above.

**Running E15/E16 items alongside Phase 0: yes.** Phase 0's research rows (S1, #733, #732) keep
the loop busy; its decision rows (S2–S5, S6) and #735/#677 block on the owner. When the head row
is blocked on an owner ruling, the loop takes the next filler in this order: #519, #318, #511, then
#676. The fillers touch no file Phase 0 touches. Exception: once E17-S19/S20 are in flight, no
dashboard or API wording fillers (E14/E9 rows) run, to keep the cutover's `ba` review single-threaded.

### (c) Priority label changes

| Issue | Change | Reason |
|---|---|---|
| #732 | `priority:low` → `priority:high` | D137 precondition; its "why low" section is stale. |
| #735 | `priority:medium` → `priority:high` | D137 precondition. |
| #733 | `priority:low` → `priority:medium` | Runs before #732 and serves E17's UCSB report. |
| #603, #611 | none; note "folded into E17-S20" | The window move exercises both. |
| #187, #189 | none (parked E12 members) | Still valid (below). |

### Stale, done, superseded or affected issues

- **#379: probably done.** Every split part (#692–#699) is closed. Close after checking its ACs.
- **#732: body stale** ("Why it is low priority"); D137 makes it a precondition. Comment, don't rewrite.
- **#187, #189: not superseded.** MIT stays loaded as a warehouse cross-check (D137 (1)), and
  `assert_mit_year_coverage`/D052 keeps guarding it. Their value drops (MIT leaves the public
  path), so they stay parked. #189's two lessons (plausibility ceiling, flag spelling) and #187's
  real-data pin carry into E17-S15's Clerk coverage guard.
- **#603, #611: affected, fold into E17-S20.** Both are PV-window checks on dashboard pages whose
  window moves from 1976 to 1920.
- **#337: affected, unchanged in substance.** The state page's window check is shape hardening;
  the window's shape doesn't change, only its floor. Optional pre-cutover hardening; leave low.
- **#394, #401: affected by E17-S18.** The Clerk as a `USGOV` source may settle some open 1920+
  party rows.
- **#606, #495: interact with E17-S19's schema bump** (OQ4: not bundled, D143 (7)).
- **D051's MIT-vs-UCSB gate** (not an issue): retired by E17-S15; `--no-validate-overlap` and
  `pv/CLAUDE.md`'s overlap section change with it.
- **`elections_majority.py` layout comments (D109, "marks after 1976")**: C2's spacing was tuned for
  PV from 1976; E17-S20 re-checks it.
- No open issue is superseded outright by D137.
