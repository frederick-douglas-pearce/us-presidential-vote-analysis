# Decision Log

Append-only log of significant trade-off decisions made during US Presidential Vote
Analysis development. Format mirrors the sibling agentfluent project: each entry is
`## D0NN: <title>` with **Date**, **Context**, **Decision**, **Rationale**, and an
optional **Action required**.

---

## D001: Analytical guiding star — the EC-vs-PV-vs-hybrid what-if explorer

**Date:** 2026-07-05
**Context:** The project could aim first at a polished presentation surface (a Looker
prototype already exists) or at the analytical capability underneath it. We need a
single near-term star to sequence everything else against.
**Decision:** The first milestone to aim toward is an interactive "what-if" explorer
answering *"would this election have flipped under PV or the hybrid, and by how much?"*
with maps and narrative. The presentation platform / frontend host is **deferred** —
we do not design the frontend now, and the existing Looker prototype is not the
intended host.
**Rationale:**
- The differentiated value is the analysis and the cleanly joined dataset, not the
  chart-rendering layer, which is commodity and swappable.
- Committing to a frontend now would force premature hosting and UX decisions before
  the data model that feeds them is trustworthy.
- A crisp analytical question ("flip and by how much") gives every upstream epic a
  concrete target to conform to.

---

## D002: Public API is a first-class standalone deliverable

**Date:** 2026-07-05
**Context:** The joined EC+PV dataset is valuable in its own right — no equivalent
appears to exist publicly. The API could be treated as mere plumbing for our app, or
as a deliverable in its own right.
**Decision:** A public API over the joined dataset is a first-class standalone
deliverable. The **MVP bar is "the API powers our app."** A fully public /
third-party-developer API is a **stretch goal, gated on PV-data licensing** permitting
redistribution.
**Rationale:**
- The scarcity of a cleanly joined EC+PV dataset means exposing it has independent
  value to third-party developers and researchers.
- Setting the MVP bar at "powers our app" keeps the near-term scope bounded while
  building the API surface in a way that can graduate to public later.
- Third-party exposure hinges on redistribution rights we do not yet have (see D008),
  so it cannot be an MVP commitment.

---

## D003: Adopt a tested `src/` package + reproducible pipeline (retire the monolith)

**Date:** 2026-07-05
**Context:** The pipeline today is a single monolithic Jupyter notebook plus a thin
psycopg2 wrapper. That is fine for a seed but insufficient for numbers that must be
trustworthy and re-runnable every four years.
**Decision:** Adopt an `src/` Python package with a reproducible, tested pipeline,
mirroring the sibling agentfluent project's layout and conventions (uv, pytest, CI).
Replace the monolithic notebook **incrementally**. Target a 4-year ingestion cadence
(new data each presidential cycle).
**Rationale:**
- The thesis is only as credible as the pipeline underneath it; tests and
  reproducibility are the credibility.
- Mirroring agentfluent reuses proven conventions and lowers the cost of context-switching
  between the two repos.
- Incremental replacement preserves the notebook's dense inline validations and
  hardcoded historical corrections rather than discarding hard-won correctness.

**Action required:** M1 must decide the fate of the existing notebook (keep as research
artifact vs. fully migrate) as part of E1/E2 design — recorded as an open question, not
settled here.

---

## D004: Popular-vote ingestion is the critical-path linchpin

**Date:** 2026-07-05
**Context:** EC data is already loaded; PV data is not. The entire comparative thesis
(flips and margins under PV and the hybrid) is impossible without PV.
**Decision:** Treat PV ingestion as the critical-path linchpin. It is sequenced ahead
of the explorer and API, immediately after the `src/` backbone is in place.
**Rationale:**
- Nothing downstream — hybrid computation, flip detection, the explorer, the API — can
  begin producing thesis output until PV data exists and reconciles against EC.
- Naming it the linchpin makes the sequencing non-negotiable: backbone first, PV
  second, analysis third.

---

## D005: EC coverage expands to 1789–2024; PV gaps handled honestly

**Date:** 2026-07-05
**Context:** CLAUDE.md/README describe a 1892 EC floor. The National Archives now
publishes results back to 1789, and Fred has confirmed the Archives data is unrestricted.
PV, by contrast, is patchy or absent in the early republic.
**Decision:** Expand EC coverage to **1789–2024** — the old 1892 cutoff is obsolete.
Where PV is **unavailable**, handle it gracefully (no fabricated values); where PV is
**available-but-unreliable**, flag it explicitly with provenance. Authentic historical
representation is treated as a **product feature**, not an edge case.
**Rationale:**
- The Archives data being unrestricted removes the reason for the old floor.
- Surfacing PV gaps and reliability honestly is exactly the kind of provenance
  serious users (the NPVIC audience, researchers) need; hiding it would undermine trust.
- Provenance flags turn "missing data" from a defect into documented historical fact.

---

## D006: EC (National Archives) is the source of truth; canonical keys are the shared spine

**Date:** 2026-07-05
**Context:** Two datasets from two sources (Archives EC, TBD PV) must be joined.
Without a governing key and a designated authority, reconciliation conflicts have no
tiebreaker.
**Decision:** EC data from the National Archives is the **source of truth** for
reconciliation. A **canonical candidate key** and a **canonical state key** are the
shared spine that both datasets conform to.
**Rationale:**
- The Archives is the authoritative, unrestricted EC record; anchoring reconciliation
  to it gives every join a deterministic tiebreaker.
- Canonical keys absorb the messy real-world variance already seen in the EC data
  (name mismatches, split names, multi-party/multi-state candidates) into one spine
  the PV data must match, rather than reconciling ad hoc per join.
**Implemented by:** issue #30 — the EC-side keys are established, documented, and tested;
see [`docs/canonical-keys.md`](../../docs/canonical-keys.md) for the two-tier definition
(display PK vs. match target) and the `candidate_id`-is-not-canonical rule. The
cross-source join that consumes them is deferred to E6.

---

## D007: MVP candidate scope = candidates who received electoral votes

**Date:** 2026-07-05
**Context:** PV records include many minor candidates who never received an electoral
vote. Including all of them expands the candidate dimension and the reconciliation
burden substantially.
**Decision:** MVP candidate scope is **any candidate who received electoral votes**.
Minor PV-only candidates are tracked as **non-blocking nice-to-haves**. PV is provided
as **totals first**, with more granular detail added later by priority.
**Rationale:**
- Candidates with electoral votes are the ones that can change an EC/PV/hybrid outcome —
  the thesis-relevant set.
- Anchoring the candidate dimension to the EC-bearing set keeps it aligned with the
  source of truth (D006) and bounds reconciliation.
- PV totals are sufficient for flip-and-margin analysis; granularity is enrichment.

---

## D008: PV data source — pursue MIT Election Lab over UCSB / APP

**Date:** 2026-07-05
**Context:** Candidate PV sources include the MIT Election Data + Science Lab
(open-licensed state-level returns) and UCSB's American Presidency Project. Licensing
terms determine whether we can redistribute PV via a public API (see D002).
**Decision:** Pursue **MIT Election Lab** (open-licensed, state-level returns; Fred is
an MIT alum with a potential line to the lab director) over UCSB / American Presidency
Project, which has not replied on licensing and is deprioritized. The **final source
determination is its own research task** (epic E3), not settled by this decision.
**Rationale:**
- MIT's open licensing is the most promising path to the public-redistribution rights
  the stretch public API needs (D002).
- The alumni contact is a potential accelerant for licensing clarity.
- UCSB's licensing silence makes it a redistribution risk; deprioritize rather than block on it.

**Action required:** E3 (PV-source research) resolves the final source and confirms
whether its license permits public API redistribution. Open until then.

**Refined by:** D014 — the either/or framing here is superseded by a **dual-source** PV
strategy (MIT for the redistributable modern core + UCSB for historical breadth). D008
stands as the record of why MIT is the preferred *redistributable* source; see D014.

---

## D009: MVP comparison window starts at ~1824 (retained, mutually-agreed pending)

**Date:** 2026-07-05
**Context:** EC data extends to 1789 (D005), but the national popular vote is patchy in
the early republic. The choice was between anchoring the MVP comparison at ~1824 —
messy, but the first cycle with broad popular participation — versus starting at 1828,
which is cleaner (the first modern-style two-party popular election). 1824 itself is a
contingent election decided in the House, and six states still chose electors by
legislature that year.
**Decision:** **Retain ~1824 as the MVP comparison start** — do not push to 1828. EC
coverage still extends back to 1789 per D005; the *comparison* (flips/margins vs. PV
and hybrid) is what begins at ~1824. This is a **mutually-agreed pending** call — the
direction is set, but it is explicitly open to revisiting before implementation, since
serious data work (E3/E4) precedes any analysis and may surface reasons to adjust.
**Rationale:**
- 1824's messiness is a **narrative opportunity, not a defect.** The House contingent
  outcome and the legislature-chosen electors are exactly the phenomena the project
  exists to illuminate; starting at 1828 would silently bypass the very conditions that
  *made* 1828 cleaner and conformant to modern norms — dishonest, and a missed teaching
  moment.
- The provenance-first stance (D005) already commits us to representing unreliable or
  structurally-unusual data with flags rather than hiding it; 1824 is the flagship case
  for that stance, not an exception to it.
- Marking it pending keeps the decision cheap to revisit: the exact floor year is a
  one-parameter change to the comparison window, and the real data work in E3/E4 is the
  right point to confirm or adjust it.

---

## D010: Pre-12th-Amendment and contingent elections — structural nuances, mostly deferred

**Date:** 2026-07-05
**Context:** Elections of 1789–1800 predate the 12th Amendment: each elector cast two
votes for President and the runner-up became VP — structurally different from modern
tables. Separately, contingent elections decided in the House (1800, 1824) or Senate
(1836 VP) mean the EC plurality winner is not always who took office. The hybrid method
also raises a "no candidate reaches 270" legal ambiguity.
**Decision:**
- Pre-12th-Amendment elections (1789–1800) become their **own later epic**; the MVP
  leans on the structurally-uniform **post-1804** era.
- Contingent elections (1800/1824 House, 1836 Senate VP) are a **known data-modeling
  nuance to represent** — where the EC plurality winner differs from who took office.
- The hybrid "no candidate reaches 270" legal ambiguity is **parked for a later decision**.
**Rationale:**
- The two-votes-per-elector structure would distort the candidate/votes model if forced
  into the modern schema; isolating it protects MVP simplicity.
- Contingent elections are real historical outcomes the dataset must represent faithfully,
  but they are a modeling detail, not an MVP blocker.
- The no-270 hybrid question is a design question best answered alongside the detailed
  hybrid spec (D011), not now.

---

## D011: The hybrid method is settled in principle; its written spec is a future workstream

**Date:** 2026-07-05
**Context:** The hybrid (average of EC and PV) is Fred's original contribution and is
largely settled in his head, but no detailed written specification exists yet.
**Decision:** Treat the hybrid method as **largely settled in principle**. Its detailed
written spec — including the no-270 contingent-election treatment (D010) — is a **named
future workstream, not an MVP blocker**. MVP hybrid computation (E7) implements the
average / flip / margin logic; the formal spec follows.
**Rationale:**
- The core computation (average EC and PV, detect flips, compare margins) is clear
  enough to build the MVP explorer against.
- The edge cases requiring a formal spec (no-270, contingent elections) are rare and
  do not block the common-case analysis that delivers the MVP's value.

---

## D012: Process/tooling mirrors agentfluent conventions

**Date:** 2026-07-05
**Context:** Fred runs this project like the sibling agentfluent repo and wants
consistent PM and engineering conventions across both.
**Decision:** Mirror agentfluent's conventions: `.claude/specs/` for `prd-*`,
`backlog-*`, and `decisions.md`; `docs/ROADMAP.md`; GitHub-issue-driven epics/stories
with `epic:<slug>` and type/priority labels. The **pm agent owns PM artifacts**. Adopt
a `social/` placeholder folder *concept* for future blog/Medium content (not created now).
**Rationale:**
- Shared conventions lower the cost of context-switching between the two repos and let
  agentfluent's proven templates be reused directly.
- Naming the `social/` concept now reserves a home for future content marketing without
  incurring the cost of building it prematurely.

---

## D013: Package name — `usvote`

**Date:** 2026-07-05
**Context:** E1-S1 in the MVP backlog flagged the Python package name as an open
decision, defaulting to `usvote` with alternatives `uspv` and `elections`. The name is
referenced mechanically throughout the E1/E2 backlog as `src/usvote/`.
**Decision:** The package name is **`usvote`**. `src/usvote/` is the canonical package
root. Resolves the E1-S1 open decision.
**Rationale:**
- Fred approved `usvote`.
- Short and unambiguous; "pv" (popular vote) in the name signals the project's
  distinguishing analytical thesis, and it avoids the over-generic `elections` namespace
  that would collide conceptually with the existing `elections` Postgres database.
- Locking the name now removes the one blocker on E1-S1 and stabilizes every module path
  the rest of the backlog references.

---

## D014: Dual-source PV strategy — MIT (modern, API-eligible) + UCSB (historical, analysis-only)

**Date:** 2026-07-06
**Context:** Examination of the MIT Election Lab file Fred downloaded
(`1976-2024-president.csv`: 4,822 rows, **13 elections 1976→2024 only**, 51 jurisdictions,
one row per (year, state, candidate), with `candidatevotes` + state `totalvotes` and rich
columns — `state_po`, `state_fips`, `party_detailed`, `party_simplified`, `writein`,
`notes`) confirmed it is a clean, well-structured, state-level PV source that covers the
modern EC/PV splits (2000, 2016). But it only reaches **1976**, so it cannot satisfy the
~1824 MVP comparison window (D009) on its own. UCSB / American Presidency Project remains
the only source reaching ~1824 and is, per Fred, the most complete PV dataset available.
Its name format also differs from the Archives (`"BIDEN, JOSEPH R. JR"` vs `"Donald Trump"`),
so both sources reconcile via the canonical keys (D006 / issue #30).
**Decision:** Adopt **both** PV sources with distinct, non-overlapping roles:
- **MIT Election Lab (1976–2024)** — the clean, structured, **API-eligible modern core**;
  covers the 2000 & 2016 splits.
- **UCSB / American Presidency Project (~1824–1972)** — the **historical-breadth layer**,
  ingested for analysis and flagged **non-redistributable** pending a license answer.
- **Provenance and redistributability become first-class per-source data attributes**
  (every PV record carries `source` and a redistributable flag), extending D005.
**Refines D008.** D008 framed source selection as either/or (MIT over UCSB). D014
supersedes that framing: the two sources have non-overlapping jobs, so dual-source is a
**necessity, not redundancy**. D008 stands as the record of why MIT is the preferred
*redistributable* source; D014 adds UCSB as the required *historical-analysis* source.
**Rationale:**
- MIT's 1976 floor makes it insufficient for the historical thesis (the project needs
  ~1824 per D009); UCSB is the only path to that breadth.
- UCSB is needed for analysis even if it is never redistributable — analysis use and API
  redistribution are separable, which is exactly why redistributability must be a
  per-source attribute rather than an all-or-nothing project property.
- Splitting ingestion by source (clean MIT CSV vs. messy, era-drifting UCSB HTML) lets
  each be built at its own difficulty level instead of one over-general PV loader — hence
  UCSB gets its own epic, mirroring the EC ingestion architecture.
**Outreach path (deferred).** Two MIT-side contacts are the route to resolve MIT's license
terms and a possible pre-1976 coverage extension: **Zayne Sember**
(https://www.linkedin.com/in/zaynesember/ — published the 1976–2024 president file; lead
contact) and **Sean Greene** (https://www.linkedin.com/in/sean-greene-a467097/ —
additional contact). Outreach is **deferred until analysis back to 1976 is in hand**; its
exact mechanics remain open.
**Action required:** Backlog splits the former "E4 PV ingestion" into a scoped **UCSB
historical scrape + ingest** epic (E4, filed now, un-deferred) and a named-but-unscoped
**MIT PV ingestion** epic (E5). Roadmap epic numbering updated accordingly (join → E6,
hybrid → E7, internal API → E8, data mart → E9).

---

## D015: Source-namespacing convention — EC flat at the top level, each PV source its own subpackage

**Date:** 2026-07-06
**Context:** Defining the `src/usvote/` module skeleton (E1-S2 / issue #17, landed as
PR #40) created the Electoral College / National Archives pipeline modules flat at the
top level: `usvote/scrape.py`, `usvote/parse.py`, `usvote/transform.py`,
`usvote/load.py`, `usvote/db.py`, `usvote/pipeline.py`. The architect review of #17
flagged that D014 commits the project to two additional ingestion sources — UCSB (E4,
un-deferred) and MIT (E5) — each with its own full scrape→parse→transform→load pipeline.
E4-S1 already anticipates paths like `usvote/ucsb/scrape.py`. Without a stated
convention, those source modules would either collide with the flat EC module names (two
`scrape.py` files doing different jobs) or force an awkward retroactive move of the EC
modules into an `usvote/ec/` subpackage once E4 lands.
**Decision:** Adopt a **source-namespacing convention** for `src/usvote/` (D003):
- The **EC / National Archives pipeline stays flat** at the top level (`usvote/scrape.py`,
  `usvote/parse.py`, `usvote/transform.py`, `usvote/load.py`, `usvote/db.py`,
  `usvote/pipeline.py`).
- **Each popular-vote source lands as its own sibling subpackage** — `usvote/ucsb/` (E4)
  and `usvote/mit/` (E5) — each with its own scrape/parse/transform/load stages.
- The **EC-flat / PV-nested asymmetry is deliberate**, not an oversight. A future reader
  should not "fix" it by nesting EC under `usvote/ec/`.

This resolves the architecture point raised by issue #17 / the E1-S2 skeleton. The
convention is also carried as a working note ("Source-namespacing convention") in
CLAUDE.md, added in PR #40; **this entry is the authoritative decision record** that the
CLAUDE.md note reflects.
**Rationale:**
- EC (National Archives) is the source-of-truth spine that both PV sources reconcile
  against (D006); keeping it flat at the top level reflects its primary/anchor status.
- The two PV sources have materially different ingestion shapes (clean MIT CSV vs. messy,
  era-drifting UCSB HTML, per D014), so each warrants its own namespaced subpackage rather
  than being flattened into one shared PV loader or colliding with EC module names.
- Recording the convention now prevents a retroactive restructuring of the EC modules once
  E4 lands, and gives E4/E5 an unambiguous home.

---

## D016: PV source determination finalized — MIT is CC0 (public-API-eligible); UCSB analysis-only

**Date:** 2026-07-13
**Context:** E3 (PV-source research, epic #13) was the task D008 named to resolve the final
PV source and confirm whether its license permits public-API redistribution — the gate
D002 leaves open. E3-S1 (#15) characterized MIT, E3-S2 (#16) UCSB / American Presidency
Project, and E3-S3 (#20) consolidated them into
[`research-pv-source.md`](research-pv-source.md). During consolidation the MIT license was
verified against the upstream Harvard Dataverse record (dataset `doi:10.7910/DVN/42MVDX`,
the source of Fred's `1976-2024-president.csv`): its license object is **CC0 1.0**
(`http://creativecommons.org/publicdomain/zero/1.0`) with **no custom terms of use
attached**. D008 had described MIT only as "open-licensed" and D014 still carried the
license question as an open, outreach-gated item.
**Decision:** Treat the PV source determination as **settled**:
- **MIT Election Lab (1976–2024) is licensed CC0 1.0** — a public-domain dedication.
  Redistribution, commercial use, and derivatives are permitted with no attribution or
  permission required, so the modern core is **cleared for public-API redistribution**.
  MIT rows carry `source=MIT`, `redistributable=true`.
- **UCSB / American Presidency Project remains analysis-only** — no data-specific reuse
  grant (UCSB Terms of Use prohibit redistribution without explicit permission via
  `policy@ucsb.edu`). UCSB rows carry `source=UCSB`, `redistributable=false` and are
  excluded from any public API surface.
- The **D002 public-API stretch goal is un-gated for 1976–2024** on the licensing axis; no
  outreach is required to ship the modern core publicly.
**Resolves D008's open action and closes the licensing question D014 deferred.** D014's
dual-source split stands unchanged; this entry records that the split's licensing basis is
now confirmed rather than pending. D008 remains the record of *why* MIT was preferred; D016
records that the preference is now backed by a verified CC0 license.
**Rationale:**
- CC0 is unambiguous and verified at the authoritative upstream (Dataverse license object),
  so the redistribution gate is settled on evidence, not on a hoped-for outreach reply.
- Keeping UCSB analysis-only is the safe, defensible default (its Terms of Use grant no
  reuse), and per-source `redistributable` flags (D014) already let the public surface
  filter cleanly to CC0 MIT rows.
**Action required:** None to unblock the API. MIT outreach is now **optional**, narrowed to
a single nice-to-have question — a possible **pre-1976 coverage extension** (which would let
more of the historical window ride on the redistributable source). Per epic #13 this stays
deferred until analysis back to at least 1976 is in hand.

---

## D017: PV source-overlap policy — MIT-preferred canonical series, UCSB the consistency control, both stored

**Date:** 2026-07-13
**Context:** MIT (1976–2024, CC0, redistributable — D016) and UCSB (physically 1789–2024,
analysis-only) both cover **1976–2024**, so the warehouse holds two PV values for the same
(year, state, candidate) across that overlap. D014 settled that both sources are stored and
tagged, but not which is authoritative where both exist — a question parked as an acceptance
criterion on the E6 union story (#68). The thesis is a **per-election** what-if (would this
election have flipped under PV/hybrid, and by how much), computed from each election's own
PV+EC; its headline outputs are normalized (flip booleans, margin percentages). The human's
steer: MIT is the definitive reference *where available* (it is the only API-exposed source,
for licensing reasons), but a **single-source UCSB series across all elections** should stay
available so a longitudinal comparison can be internally consistent. Reviewed with the
architect (see #68 comment) before recording.
**Decision:** Adopt a layered source-overlap policy. **This is subordinate to D006** — "MIT-
preferred" is a preference *among PV sources only*; the EC/National-Archives spine remains
the source of truth, and PV is joined onto it (EC on the left; missing PV surfaces as an
explicit gap, never a fabricated value — D005).

1. **Storage (unchanged from D014):** both sources' PV rows are stored and tagged `source`
   + `redistributable`; **the union keeps both rows always** (no dedup at load/union time —
   precedence is a read-time view concern, resolved in #68).
2. **Canonical/default analysis series — `pv_preferred`:** MIT wins wherever it exists
   (1976–2024); UCSB supplies everything earlier. Exactly one preferred PV value per
   (year, state, candidate), resolved by a documented precedence rank (`DISTINCT ON key
   ORDER BY precedence_rank`).
3. **Overlap (1976–2024) is a validation gate, not dual-truth:** where both sources exist,
   compare them. Close agreement is the **empirical justification that the pre-1976 UCSB
   methodology is comparable to MIT** — i.e. that the source seam at 1976 does not introduce
   a step. Disagreements beyond a tolerance are flagged with provenance (D005 reliability),
   not silently resolved. The magnitude of these discrepancies is measured by a dedicated
   research task (filed as #70) whose finding calibrates the tolerance and confirms or
   challenges the benign-seam assumption below.
4. **Public API surface — `pv_redistributable`:** exposes only `redistributable=true` rows →
   MIT → 1976–2024; pre-1976 PV is honestly absent from the public surface. This series is
   defined **independently** (`WHERE redistributable`), not as a filter over `pv_preferred`,
   so no future change to canonical resolution can leak a non-redistributable UCSB row onto
   the public API. It coincides with `pv_preferred` across the overlap by construction.
5. **UCSB single-source control — `pv_ucsb`:** the whole-span UCSB-only series stays fully
   queryable as the internally-consistent longitudinal lens. It is the **control** that lets
   us measure whether the 1976 seam matters — so the human's two desires (MIT-definitive
   *and* a consistent all-elections series) are served by one mechanism, not traded off.

**Benign-seam scope boundary (a load-bearing caveat, per the architect):** MIT-precedence is
safe for the analysis because a source change at 1976 does not bias the **normalized
per-election metrics** (flip booleans and margin %, where ratios cancel the source). It is
**not** automatically safe for (a) a raw national-PV-*count* series read across the seam, or
(b) a margin *trend* line, if the two sources differ in "other/write-in" handling or in the
total-votes denominator. Two mitigations are part of this decision: state the caveat
wherever a cross-seam longitudinal view is presented, and **pin the margin denominator to
each source's own provided state-total column** rather than re-summing candidate rows (which
would make margins sensitive to each source's minor-candidate coverage — D007 scopes
candidates to EC-getters, so re-summing would systematically differ between sources).

**Encoding (how this is materialized):** a small **`pv_source` reference table** carries
`source`, `precedence_rank`, `redistributable`, and license as the single source of truth for
these attributes (data, not code). Three **thin views** — `pv_preferred`, `pv_redistributable`,
`pv_ucsb` — express the three series over one union of the raw per-source rows. **No
materialized canonical table**; at this scale (low thousands of rows) plain views resolve in
milliseconds, and `CREATE MATERIALIZED VIEW` remains a one-line escape hatch if ever needed.
**Consequence for E6:** #68 (union) stacks-and-tags and keeps both rows; #69 joins the EC
spine to the **resolved single-row `pv_preferred`** (or `pv_redistributable` for the API path),
**not** the raw union — joining the raw union would fan the 1976–2024 overlap out 2× and
double-count downstream sums/margins. "Unified PV" is therefore two distinct objects (raw
tagged union vs. resolved preferred series); they are named apart to prevent that mistake.
**Rationale:**
- Precedence-as-data + a resolve-once view (options a+b combined) keeps the pick in exactly
  one place and avoids the drift of maintaining two materialized artifacts.
- A materialized "canonical PV" table was **rejected**: the API cannot read a canonical that
  mixes in pre-1976 UCSB rows, so it would force two materialized artifacts with duplicated,
  drift-prone resolution logic — all cost, no benefit at this scale.
- Defining `pv_redistributable` independently (not as a filter of `pv_preferred`) is the
  guardrail that keeps the D002/D016 licensing boundary structural rather than incidental.
- **Forward-compatible:** a UCSB redistribution grant becomes a one-row edit
  (`redistributable=true`) that auto-widens the public series; the ICPSR fallback (or any
  future source) drops in as one additional ranked row in `pv_source` without touching any
  view or join.
**Action required:**
- E6 #68 — resolve its parked AC to "keep both rows; add the `pv_source` reference table and
  the three views"; E6 #69 — join EC to `pv_preferred`/`pv_redistributable`, not the raw union.
- File the MIT-vs-UCSB overlap discrepancy research task (**#70**) that empirically tests the
  benign-seam assumption and calibrates the overlap tolerance (layer 3). It depends on E4
  (UCSB parsed to the overlap years) and E5 (MIT read) landing.

**Answered by:** #70 / PR #168 (2026-08-23) —
[`research-pv-overlap.md`](research-pv-overlap.md). **Both forward-pointers above are now
historical**: §3's research task is complete, and the *Action required* bullet that filed it is
discharged. Its verdict on the **benign-seam assumption is CONFIRMED**, against a bar stated before
the numbers were read — across the 13 overlap years the two sources pick the **same national
popular-vote winner 13 times out of 13**; the largest cross-source difference in the national margin
is **0.0337 pp**, against a smallest actual margin of **0.5113 pp** (2000), so the source effect is
**~15× smaller** than the closest real election in the window; **93.44%** of the 1326 overlap cells
are **exactly** equal; and **no row is missing on either side** (a FULL OUTER join, so a drop would
have surfaced). The tolerance §3 left uncalibrated is settled in **D051**.

**What a confirming result does *not* discharge** (research §7): the **stationarity** assumption
underneath it. The study measures MIT-vs-UCSB agreement *inside* 1976–2024 and uses it to license
reading UCSB *before* 1976 — an inference no in-overlap measurement can establish, since MIT does
not reach back to test it against. State it wherever a cross-1976 trend is published.

*This trailer annotates D017 in the manner of D008's `Refined by` note; the body above is unedited
and accurate as of its own date.*

---

## D018: Shared PV record shape — the one schema both MIT and UCSB conform to

**Date:** 2026-07-15
**Context:** E5-S2 (#65) transforms MIT PV into "the shared PV record shape" — but that
shape is nominally owned by E4-S3 (#36, UCSB), and UCSB is unstarted (`src/usvote/ucsb/`
does not exist). The backlog anticipated this race (E4-S4 note, backlog-mvp.md:1025): whichever
PV source lands first **defines a minimal shared PV schema the other conforms to, flagged as a
shared-schema decision**. MIT is landing first, and MIT is the canonical/preferred PV source
(D016/D017) at the (year, state, candidate) fact grain already — so MIT is the right source to
*establish* the shape rather than retrofit onto a UCSB-first design. This decision fixes that
shape so #65 has a concrete target and #36/#38 (UCSB) later conform to it, not the reverse.

**Decision:** Adopt one **state-level, long-format PV record shape** — one row per
`(source, year, state, candidate)` — as the shared output contract of every PV source's
transform stage and the column contract of the shared PV target table. MIT (#65) and UCSB
(#36) both emit exactly these logical columns; sources differ only in *how* they populate
them, never in the shape.

**Logical columns (transform output):**

| Column | Type | MIT mapping | Notes |
|---|---|---|---|
| `year` | int | `year` | |
| `state` | str (canonical) | `state` (full name) | Canonical **state key** (full name, → EC `state` dim, D006). Populated MIT-native at #65; reconciled onto the canonical key at #67 (UCSB: #38). See FK-ordering note below. |
| `candidate` | str (canonical) | `candidate` | Canonical **candidate key**. Same reconcile-later contract as `state` (#67/#38). |
| `party` | str | `party_simplified` (main line) | **Descriptive-only, not the key.** For an aggregated fusion candidate (see grain note) the party is the **plurality line** — the `party_simplified` of the constituent row with the most `candidatevotes`. Party *authority* lives in the EC candidate dim (D006); this column is for validation/display and must not become a second source of party truth. `party_detailed` is MIT-only and **not** carried into the shape. |
| `candidate_votes` | int | `candidatevotes` | Popular votes for this candidate in this state, **summed across fusion lines** (see grain note). |
| `state_total_votes` | int | `totalvotes` | The **source's own** state-total denominator, carried verbatim. Pinning to the provided total (not re-summing candidate rows) is required by D017's benign-seam caveat — re-summing would make margins sensitive to each source's minor-candidate coverage, which D007 scopes differently. |
| `source` | str | literal `"MIT"` | Provenance (D014). `"MIT"` / `"UCSB"`. **The only provenance column stored in the fact** — `redistributable`/`precedence_rank`/license are derived by join to the `pv_source` reference table (D017), never stored per-row. |
| `reliability` | enum \| null | literal `"exact"` | D005/D014 reliability flag, constrained to `{exact, estimated, unreliable}` (CHECK / lookup, not a free string). Genuinely **per-row** — UCSB varies it by year/state — so it stays in the fact (unlike `redistributable`, which is per-source). MIT is a clean modern release → `"exact"`. Column exists in the shape **now** so UCSB needs no ALTER later. |

**Grain & natural key:** exactly one row per `(source, year, state, candidate)`. `source` is
part of the key because the union deliberately keeps both sources' rows (D017 — no dedup at
load); precedence between sources is a read-time view concern (`pv_preferred` etc., D017), never
a transform/load-time drop. Grain uniqueness is a tested validation (mirroring the EC transform
intent, E2-S3).

**Fusion-line aggregation (load-bearing — the raw MIT CSV is *not* at this grain).** MIT lists a
candidate on multiple party lines in fusion-voting states as **separate rows** (e.g. 2016 NY:
three `CLINTON, HILLARY` rows across Democratic / Working Families / Women's Equality; two
`TRUMP, DONALD J.` rows), while other year/states are pre-aggregated (2020 NY Biden is one row).
D007's EC-getter filter does **not** collapse these — the fusion cases *are* the major
candidates. Transform therefore **sums `candidatevotes` to one row per (year, state, candidate)
before** the grain assertion, taking `party` from the plurality line and `state_total_votes`
verbatim (it is already the all-lines state total). Skipping this makes the grain assertion fail
and, worse, silently corrupts D017's `pv_preferred` `DISTINCT ON (year,state,candidate)` —
which would keep one fusion line and **undercount a major candidate**. This is a tested
validation, not a comment.

**What is deliberately *not* in the shape:**
- **No stored `redistributable` column.** It is per-*source* (license), so it lives once in the
  `pv_source` reference table (D017) and is surfaced by join — never duplicated per fact row. This
  is what keeps "a UCSB redistribution grant is a one-row edit" true (D017). The transform frame
  *may* carry a literal `redistributable` for self-documentation, but the persistent target table
  does not store it.
- **No surrogate `pv_id` and no FK enforcement at transform** — those are added at the load seam
  (#66/#37), not by transform, exactly as EC assigns `votes_id` at load. Transform emits a logical
  frame. **FK ordering:** because #65 emits MIT-native `state`/`candidate` strings that do not yet
  match the EC dims, FK enforcement to `state`/`candidate` must **follow** reconciliation (#67) —
  or the first load lands FK-deferred. Adding FKs before #67 would reject or silently drop every
  unreconciled row (the inner-join silent-drop hazard).
- **No aggregate/total rows.** Unlike the EC `votes` table's `is_total` rows, PV state totals ride
  as the `state_total_votes` *column*; national totals are derived downstream, not stored.
- **No `writein` column.** D007 scopes candidates to EC-getters, which drops MIT's write-in long
  tail (up to 167 names in 2024) at transform; the survivors are non-write-in, so the flag is
  vacuous. (The filter itself is applied and tested in #65 via `writein` + `party_simplified`.)
- **No fabricated gap rows.** Where a source lacks a (year, state, candidate) value it is an
  **absent row**, never a zero-filled placeholder (D005).

**Rationale:**
- **Long format, not wide** mirrors the EC `votes` fact (melted, one row per candidate/state) so
  PV joins onto the EC spine at a matching grain (D006) with no reshape at join time.
- **`source` in the key** is what makes D017's "keep both rows, resolve at read-time" policy
  expressible — a shape keyed only on (year, state, candidate) could not hold the 1976–2024
  MIT/UCSB overlap without a lossy dedup the union explicitly forbids.
- **`reliability` present from day one** avoids an ALTER/backfill when UCSB lands; MIT simply
  pins it to `"exact"`. Same forward-compat logic as the source-derived `redistributable`.
- **Canonical keys are the target, reconciliation is a later story** — #65 legitimately emits
  MIT-native `state`/`candidate` strings and #67 maps them, so this decision names the *columns*
  as canonical without forcing #65 to also own reconciliation (keeps the stories separable, as
  the backlog sequences them).
- **Transform emits a logical frame; load owns keys/FKs/NaN→None** keeps the single write
  chokepoint (`usvote.db.insert_df_into_table`) authoritative and matches how EC is layered.

**Action required:**
- #65 (MIT transform) targets this exact column set; **fusion-line aggregation runs before** the
  grain assertion; grain + totals-reconciliation validations become tested functions; 2000 & 2016
  covered.
- **Totals reconciliation is `<=`, not `==`, post-filter.** After the D007 EC-getter filter,
  `sum(candidate_votes) <= state_total_votes` is expected (the dropped minor candidates are the
  residual); equality would spuriously fail. Best practice: assert *full* reconciliation on the
  **pre-filter** frame (catches read/parse regressions), then `<=` on the filtered frame.
- #36/#38 (UCSB) **conform** to this shape when E4 is scoped — populating `source="UCSB"` and real
  `reliability` values — rather than defining a rival shape. `redistributable=false` for UCSB is a
  `pv_source` row, not a fact column.
- The shared PV **target table** (#66/#37) is these columns (`source` + `reliability`, **not**
  `redistributable`) + a surrogate PK; FKs to the EC `state`/`candidate` dims are added only once
  reconciliation (#67) lands (or the load is FK-deferred until then). `redistributable`,
  `precedence_rank`, and license come from the `pv_source` reference table by join (D017). DDL is
  finalized at the first load story, consistent with this shape. **Finalized in #66 — see D021.**

---

## D019: MIT D007 candidate-scope proxy — `party_simplified ∈ {DEMOCRAT, REPUBLICAN}`

**Date:** 2026-07-15
**Context:** D007 scopes the MVP to "candidates who received electoral votes," and D018 fixed the
*mechanism* of the MIT filter (`writein` + `party_simplified`) but left the *value set* open. MIT
carries **no electoral-vote data**, so the true EC-getter set is not computable inside the pure
MIT transform (#65). A value set must be chosen without coupling MIT transform to the EC spine.
**Context surfaced by architect review of the #65 implementation plan.**
**Decision:** The MIT transform (#65) keeps rows where `writein == False` **and** the candidate's
(fusion-aggregated) `party_simplified` is in **`{DEMOCRAT, REPUBLICAN}`**. This is a deliberate
*proxy* for D007's "received electoral votes," valid because across 1976–2024 **every electoral
vote went to a Democratic or Republican nominee**, so the two-value party filter is effectively
exact for this window — offline, with zero maintenance. Two known, deliberate deviations:
- **Libertarian/Green PV candidates are excluded.** None received an electoral vote in 1976–2024,
  so including them would both violate D007 and manufacture PV rows with no EC counterpart that
  #67/E6's inner-join would drop silently (the inner-join silent-drop hazard).
- **Faithless-elector EC recipients are deferred to #67** (e.g. 2016 Powell / Faith Spotted Eagle
  / Kasich / Paul / Sanders; 1988 Bentsen; 2004 Edwards). They are immaterial to state
  sums/margins, and the *exact* EC-getter set becomes joinable at reconciliation (#67 / D006)
  where canonical keys exist.
**Rationale:**
- `{DEMOCRAT, REPUBLICAN}` dominates a hand-curated per-year allow-list (exact but maintained for
  no MVP gain) and injecting the EC-getter set from the spine (correct, but that coupling is the
  #67 answer, not #65's). D018 already defers candidate *identity* to #67; this keeps #65's scope
  to "select + type + filter + validate."
- The filter runs on the **fusion-aggregated** frame (party = the plurality line), so a fusion
  candidate is judged by their main party, never a secondary `OTHER`-coded line — see D018's
  fusion-aggregation note.
- Encoded as a named, provenance-carrying constant in `usvote/mit/transform.py`, mirroring the EC
  correction-constant pattern, and locked by a test.
**Action required:**
- #65 implements the `{DEMOCRAT, REPUBLICAN}` constant + filter; #67 supersedes the proxy with the
  exact EC-getter set once canonical keys land, at which point the faithless-elector deferral is
  revisited.

---

## D020: MIT name reconciliation — curated maps producing canonical *values*, in a separate offline stage

**Date:** 2026-07-15
**Context:** E5-S4 (#67) reconciles MIT's native `state`/`candidate` strings (left MIT-native by
#65, D018) onto the canonical keys the EC spine defines (D006, #30) — the MIT analogue of the
UCSB reconciliation (#38). Three mechanism choices were open and settled with the user +
architect review before coding: (a) how candidate names map, (b) what the reconciliation targets,
(c) where the stage runs. MIT prints `"LAST, FIRST M. SUFFIX"`; the EC canonical `name` is not a
mechanical transform of it — across 1976–2024 the reconciliation *drops* MIT's middle initial for
some nominees (`OBAMA, BARACK H.` → `Barack Obama`; `BUSH, GEORGE H.W.` → `George Bush`) and
*adds* one for others (`FORD, GERALD` → `Gerald R. Ford`; `MONDALE, WALTER` → `Walter F. Mondale`),
plus given-name substitutions (`CLINTON, BILL` → `William J. Clinton`; `GORE, AL` →
`Albert Gore Jr.`). RHS names were derived from the National Archives Table 1 per year (+ the
`Bob Dole` → `Robert Dole` EC correction), LHS from the distinct `candidate` values `transform_mit`
emits on the real file — both enumerated, not guessed.

**Decision:** Reconcile via **curated, provenance-carrying lookup maps** in a **separate offline
reconcile stage** (`src/usvote/mit/reconcile.py`, `reconcile_mit`) that produces the canonical
**values** directly:
1. **Curated maps, not a parser.** `MIT_STATE_RECONCILIATIONS` (51 jurisdictions) and
   `MIT_CANDIDATE_RECONCILIATIONS` (18 D/R nominees, bounded by D019). Each value is the whole
   canonical string — no token-level nickname/middle-initial logic — mirroring the EC
   `CANDIDATE_NAME_FIXES` catalog. The map is keyed on the MIT string and is **many-to-one safe**
   (multiple MIT spellings of one person → the same canonical name); the inverse (one MIT string →
   two people) does not occur and is assumed not to (per D006 each EC candidate has a single
   canonical name across all years; a violation would be an upstream EC-transform bug).
2. **Static canonical values, not a live join.** Reconcile emits only the **display keys**
   (`name`, full `state` name) deterministically; it does **not** join against the live EC dims,
   so the stage is pure/offline (no DB, shapefile, network). The EC "match target" columns
   (name-parts, `state_usps`) exist to absorb *format* variance the maps have already removed, so
   E6/#69 joins on the display key directly. **#69 owns the reciprocal guard** — that every
   reconciled MIT name/state is present in the EC dims (the offline map only pins RHS in a test).
3. **State map on the ALLCAPS name, not `state_po`.** D018's shape drops `state_po`, and the full
   state name is documented stable/unambiguous, so the map keys the ALLCAPS name (the AC also
   names `state_po`; we deviate deliberately, documented in `reconcile.py`). `.title()` is *not*
   used — DC's lowercase "of" needs the explicit entry.
4. **Separate stage, not folded into `transform_mit`.** `transform_mit` validates MIT-internal
   correctness (totals, scope); reconcile validates cross-source conformance to the EC spine — a
   different concern with a different authority (SRP; matches the per-source read/transform seams,
   D015).

**Validation (each raises `MITReconcileError`):** full state + candidate coverage (unmapped value
→ raise, the inner-join silent-drop guard); unique `(year, state, candidate)` grain re-asserted
*after* the rewrite (catches two MIT strings collapsing onto one canonical name); D018 shape +
row-count preserved. The two-Bushes non-collision (`George Bush` ≠ `George W. Bush`) and the pinned
RHS values are locked by tests in `tests/unit/test_mit_reconcile.py`.

**Rationale:**
- The reconciliation is genuinely non-mechanical (middles dropped *and* added, given-name
  substitutions), so a parser would need per-name overrides for most nominees anyway — a curated
  map is simpler and fully auditable at this scale (18 nominees, 51 states).
- Emitting canonical *values* offline keeps #67 free of the DB/shapefile/network that a live join
  would drag in, and keeps the D002/D016 licensing boundary and the join itself as #69's concern.
- **Supersedes D019's proxy question narrowly:** the D019 `{DEMOCRAT, REPUBLICAN}` scope already
  yields exactly the 18 EC-getter nominees for 1976–2024, so #67 confirms rather than replaces the
  proxy; no faithless-elector recipient appears in MIT's D/R-scoped PV rows, so that D019 deferral
  is discharged as "out of scope for MIT PV" rather than acted on.

**Action required:**
- #69 (E6 join) must carry the reciprocal guard: assert every reconciled MIT `name`/`state` is
  present in the EC candidate/state dims (fail loud, not an inner-join silent drop).
- The EC transform has no *general* guard against a future un-`FIXED` cross-year name split (one
  person printed two ways in different years → two silent candidate rows); the known case (Trump)
  is handled by `CANDIDATE_NAME_FIXES` and tested. A general invariant check belongs with the EC
  coverage-extension work (#32), not #67 — flagged here so it is not lost.

---

## D021: Shared PV target table DDL finalized — `dwh.pv_votes` (state-FK-only, no candidate FK)

**Date:** 2026-07-16
**Context:** D018 fixed the shared PV *record shape* and left one action open: "DDL is finalized
at the first load story." MIT is the first PV source to load (it is the canonical/preferred source
per D016/D017), so **#66 (E5-S3, PR #75)** is that story — it created the shared, source-neutral
PV fact table and loaded MIT into it. This entry records the DDL that shipped, so a future reader
knows the concrete table — its name, exact column order, types, and constraints — without
reverse-engineering it from the loader. Architect-reviewed before merge.

**Decision:** The shared, source-neutral PV fact table is **`dwh.pv_votes`** — named to parallel
the EC `votes` fact, and kept deliberately distinct from D017's resolved-series **view** names
(`pv_preferred` / `pv_redistributable` / `pv_ucsb`) and the `pv_source` reference table. Columns,
in DDL order:

| # | Column | Type | Constraint |
|---|---|---|---|
| 1 | `pv_id` | integer | surrogate **PK**, assigned at load |
| 2 | `source` | varchar | NOT NULL |
| 3 | `year` | smallint | NOT NULL |
| 4 | `state` | varchar | `REFERENCES dwh.state` (state-FK) |
| 5 | `candidate` | varchar | **no FK** |
| 6 | `party` | varchar | nullable |
| 7 | `candidate_votes` | integer | NOT NULL |
| 8 | `state_total_votes` | integer | NOT NULL |
| 9 | `reliability` | varchar | `CHECK (reliability IN ('exact','estimated','unreliable'))`, nullable |

Table constraint: **`UNIQUE (source, year, state, candidate)`** — the D018 natural key.

**Key design calls (architect-reviewed):**
- **State-FK-only, no candidate FK.** The EC `candidate` PK is `candidate_id`, not the `name`
  string this shape carries — so a PV→EC candidate FK cannot target this column, and a PV FK onto
  the EC candidate dim would **invert the D006 spine dependency** (EC is the source of truth PV
  joins *onto*, not the reverse). Candidate referential integrity is instead guarded **offline at
  reconcile (#67)** and **at the EC↔PV join seam (#69)** — not by a DDL constraint.
- **`state`/`candidate`/`party`/`reliability` left nullable in the DDL** for UCSB forward-compat;
  the shared loader's `assert_pv_shape` enforces NON-NULL on the natural-key + vote columns for the
  frame actually being loaded. Nullable-in-DDL + asserted-at-load lets one physical table serve
  both MIT's strict rows and UCSB's looser rows without an ALTER later.
- **No `redistributable` column** — it is per-*source* (license), so it lives once in the
  `pv_source` reference table (D017) and is surfaced by join, never duplicated per fact row. #66
  deferred `pv_source` itself to **E6 / #68** (per D017); `dwh.pv_votes` carries `source` only.

**Rationale:**
- Recording the concrete DDL closes D018's "finalized at the first load story" action and gives
  #37 (UCSB) an exact conformance target rather than a shape description.
- The nullable-DDL + `assert_pv_shape` split is what lets a single table serve both sources; the
  no-candidate-FK call is what keeps D006's spine direction structural rather than incidental.

**Action required:**
- **#37 (UCSB load) conforms to `dwh.pv_votes` as-shipped** — same columns/types/constraints,
  populating `source="UCSB"` and real `reliability` values; it does **not** redefine the table.
- **#68 (E6)** adds the `pv_source` reference table + the three D017 views over `dwh.pv_votes`;
  `redistributable` (incl. MIT's `redistributable=true`) is surfaced there by join, not on the fact.

---

## D022: UCSB parser fixtures are synthetic, not real snapshots — amends E4-S1 (#34) AC3

**Date:** 2026-07-17
**Context:** E4-S1 (#34) carries an acceptance criterion — written 2026-07-06, before the
D014/D016 licensing posture hardened — requiring that "at least a few representative year
snapshots (spanning different eras) are saved into `tests/fixtures/`" to seed the UCSB parser
tests (E4-S2 / #35). That AC is now in **direct conflict with D014/D016**: this repository is
**public**, and UCSB / American Presidency Project content is `redistributable=false` (UCSB Terms
of Use grant no reuse; redistribution requires explicit permission via `policy@ucsb.edu` —
research-pv-source.md §3). **Committing UCSB HTML to a public repo *is* redistribution**, and the
act is effectively **irreversible** — once pushed, the bytes persist in forks, clones, git
history, and third-party caches beyond our control. The AC and the licensing decision cannot both
be honored as written.

The raw snapshot itself already exists in full — **all 60 elections 1789–2024, every one HTTP
200**, fetched 2026-07-06 — at `~/Documents/Projects/data/presidential_vote_analysis/ucsb_raw/`,
**outside the repo and untracked by git** (research-pv-source.md §5). So the question at issue is
only **what ships into `tests/fixtures/`**, never whether the parser has real data to be
developed against.

**Decision:** UCSB parser fixtures are **hand-written synthetic HTML** that mimics the real UCSB
table structure with **fabricated vote numbers**. **No UCSB-sourced bytes are committed to this
repository.** The real snapshot stays where it is — external, untracked, analysis-only — and
remains the artifact each fixture is *derived from* by close reading, never by copy.

Each synthetic fixture is **annotated with the real source year it mimics** (e.g. "structure
mimics 1824; vote values are fabricated") so the derivation stays auditable. Between them the
fixtures must pin every structural case #35 must handle (research-pv-source.md §5):
- **Wide-not-long layout** — candidates in columns; the melt to per-(year, state, candidate) records.
- **`colspan`/`rowspan` multi-row headers**, with the **candidate-group count drifting by era**
  (2 groups in 1876, 4 in 1824) — forcing generic header parsing, never fixed column indices.
- **Legislature-chosen-elector states with no PV** (1824: Delaware, Georgia, Louisiana, New York,
  South Carolina, Vermont) — which must be **flagged with provenance, never coerced to zero** (D005).
- **Footnote/annotation rows at table bottom** (e.g. 1824's "elected by the House of
  Representatives") — which must not be mistaken for data rows.

**This decision amends E4-S1's AC3** (issue #34 and its `backlog-mvp.md` entry): "representative
year snapshots saved into `tests/fixtures/`" is **replaced by** "synthetic era-spanning fixtures
saved into `tests/fixtures/`." The original AC is recorded as **amended, not silently dropped** —
as written it would have required shipping non-redistributable content.

**Options weighed:**
1. **Commit small excerpts of the real HTML** — reduces the *volume* redistributed but not the
   *fact* of it; the licensing question is unchanged by size. **Rejected.**
2. **Hand-written synthetic fixtures** — no UCSB content ships; parser tests still pin every
   structural case; runs in CI. **Chosen.**
3. **Keep fixtures external + env-var-gate the parser tests** — uses real data, but the parser
   tests cannot then run in CI, which is most of the point of having them. **Rejected.**

**Rationale:**
- **The parser cares about structural shape, not vote values.** #35's job is to survive
  `colspan`/`rowspan` header drift, melt a wide table, and distinguish footnote rows and no-PV
  states from data. Every one of those cases is expressible with fabricated numbers, so real UCSB
  values buy the tests nothing they cannot get synthetically.
- **Keeps the parser tests in CI** — unlike option 3, which would leave CI blind to exactly the
  era-drift regressions that make #35 the highest-risk story in the epic.
- **Keeps the public repo free of non-redistributable content** — unlike options 1 and 3, which
  either ship UCSB bytes or accept a blind CI. Since pushing is irreversible, the conservative
  option is the only reversible one.
- Consistent with D014/D016 treating redistributability as a **first-class per-source attribute**:
  UCSB is usable for analysis *and* undistributable, and those are separable — the fixtures are
  where that separation becomes structural rather than incidental.

**Known tradeoff (and its mitigation):** synthetic fixtures can **drift from real UCSB quirks** —
a structure we invent may be subtly cleaner than the one the site actually serves, so a green test
suite could coexist with a parser that fails on the real snapshot. Mitigations: (a) derive each
fixture from **close reading of the real snapshot**, not from imagination; (b) **annotate the real
source year** each fixture mimics, so the derivation is re-checkable; (c) treat a parse run over
the **full external 60-year snapshot** as an acceptance check for #35 that the fixtures alone
cannot provide.

**Action required:**
- **#34** — AC3 amended per this entry; the remaining fixture work is *synthetic* era-spanning
  fixtures, not real snapshots. The `backlog-mvp.md` E4-S1 entry is updated to match.
- **#35 (UCSB parse)** — its "one page per distinct era format, against saved fixtures" AC reads
  as *synthetic* fixtures; the real 60-year external snapshot remains the development corpus and
  acceptance check.
- **No UCSB HTML is ever committed** to this repository while `redistributable=false` stands.
  Should UCSB ever grant permission (D017 notes this is a one-row `pv_source` edit for *data*),
  this fixture decision may be revisited — though the synthetic fixtures would remain adequate
  regardless.

---

## D023: Port the UCSB snapshot script into the package — code comes in, data stays out

**Date:** 2026-07-17
**Context:** The UCSB HTML snapshot E4-S1 (#34) asks for **already exists in full** — all 60
elections 1789–2024, every one HTTP 200, fetched 2026-07-06 — produced by a self-contained,
stdlib-only script, `_snapshot_ucsb.py`, whose own docstring names "backlog #34 (E4-S1)". Both
the snapshot **and the script** live at
`~/Documents/Projects/data/presidential_vote_analysis/ucsb_raw/` — **outside the repo and
untracked by git**. D022 settled what ships into `tests/fixtures/` (synthetic HTML, no UCSB
bytes) but not what happens to the **scrape code**: `src/usvote/ucsb/` does not exist, and the
script is neither importable as `usvote.*` nor under version control. The port rationale existed
only in #34's Implementation Notes; this entry promotes it to a decision of record.

**Decision:** **Port `_snapshot_ucsb.py` into the package** at `src/usvote/ucsb/scrape.py`, per
D015's sibling-subpackage namespacing (each PV source is its own subpackage; EC stays flat).

**Port, don't rewrite.** The script's robots-compliant behavior is preserved **exactly**, not
reimplemented:
- honors the site's **`Crawl-delay: 10`**
- identifies truthfully as **`us-presidential-vote-analysis-research/0.1 (personal academic
  research)`** — matching `User-agent: *`, explicitly **not** ClaudeBot
- enumerates year URLs by **regexing the already-saved index** (no extra network hit)
- **skip-if-already-have**
- **halts immediately on 403/429**
- writes the per-year **sha256 `manifest.json`**

These politeness behaviors are precisely what a from-scratch reimplementation would lose, and
their loss is **invisible until the site blocks us** — by which point the damage (to the
project's access and to a public archive's goodwill) is already done. A rewrite would be judged
green by any test that only checks "did we get the HTML."

**The snapshot DATA stays outside the repo.** Only the *code* comes in. UCSB is
`redistributable=false` (D014/D016) and this repo is public, so committing the HTML is
redistribution (D022's reasoning applies unchanged to the snapshot itself, not just to fixtures).
The resulting **asymmetry is deliberate and worth naming**: the data is knowingly left
**un-backed-up by git**, and it is safely re-fetchable **precisely because the script is in git**.
The script in version control is what makes the data's absence from version control an acceptable
risk rather than a single point of failure.

**The snapshot directory path is resolved from the env var `USVOTE_UCSB_HTML_DIR`** rather than
the script's hard-coded `os.path.expanduser(...)`. The name follows the established sibling
config convention — `USVOTE_MIT_CSV_PATH` and `USVOTE_SHAPEFILE_PATH` both name **format + role**,
so `USVOTE_UCSB_HTML_DIR` is exactly parallel; a `..._SNAPSHOT_DIR` variant would name role only
and break the pattern. Unset / empty / nonexistent raises the typed `ConfigError`, as the sibling
config modules do.

**Rationale:**
- **Reproducibility is the D003 star.** The 2028 refresh must regenerate the snapshot by running
  a versioned, tested module — not by hunting for a loose script on one machine. A pipeline whose
  ingestion step exists only as untracked local code is not reproducible in any meaningful sense.
- **The means to re-fetch was as fragile as the data.** The snapshot has no backup and exists on
  exactly one disk; before this port, so did the *only* copy of the fetch logic. Porting the code
  removes the worse half of that risk — losing the data costs a polite re-scrape, whereas losing
  the script costs re-deriving the URL enumeration, the politeness rules, and the manifest format
  from scratch.
- **It creates the `usvote/ucsb/` namespace that #35–#38 all need**, so it is the natural first
  story of the epic regardless of the snapshot's existence.

**Counter-argument (recorded honestly):** the snapshot is **one-and-done for historical data** —
1789–2024 does not change — so a re-scraper earns its keep only about **every four years**. That
is a real argument against porting. It loses anyway because the cost is **~70 lines of
already-written code** (a port, not a build), while the downside case — losing the only copy of
the fetch logic — is **silent until it matters**, and matters at exactly the moment (a refresh
deadline) when re-deriving it is most expensive.

**Related:** **D022** (its sibling — that entry governs *fixtures*, this one governs *code*; both
land on "no UCSB bytes in the repo"); **D015** (the `usvote/ucsb/` namespacing this port obeys);
**D003** (the reproducibility star it serves); **D014**/**D016** (why the data stays out).

**Action required:**
- **#34** — the port is scoped as remaining-work item (a), with the robots-compliant behaviors
  enumerated as ACs so a reviewer can check each one survived the port; env var is
  `USVOTE_UCSB_HTML_DIR`; unit tests cover URL enumeration, manifest shape + sha256,
  skip-if-already-have, the 403/429 halt, and config resolution — **against injected fakes, no
  live network in CI** (a test run must never re-fetch the snapshot).
- **No UCSB HTML is committed** by this port (D022) — only the code that can re-fetch it.

---

## D024: PV absence is modeled at its own grain — a `pv_state_status` roster, never a null vote

**Date:** 2026-07-18
**Context:** A survey of all 60 real UCSB year pages (see
[`docs/ucsb-html-formats.md`](../../docs/ucsb-html-formats.md)) established that **no year fails
to parse**. E4-S2's acceptance criterion "era-specific format variations are handled (or
explicitly flagged where a year cannot be parsed cleanly)" was written expecting year-level parse
failures; there are none. What actually needs flagging is **popular-vote absence at the record
level**, in four structurally distinct cases:

1. **State chose electors by legislature** — no popular vote was ever held. 18 rows across 12
   years (1824 DE/GA/LA/NY/SC/VT; 1828 DE/SC; 1832–1860 SC each cycle; 1868 FL; 1876 CO). Markup
   is a 2-cell row whose second cell has `colspan = width-1`, carrying verbatim prose such as
   *"3 electors chosen by state legislature and awarded to Rutherford B. Hayes"* or, for 1824
   New York, *"…: 2 for Crawford; 1 for Adams"* — i.e. the prose sometimes records a **split
   elector allocation**.
2. **State did not participate at all** — the row is simply **absent, with no markup whatsoever**.
   1864 (11 Confederate states), 1868 (3 states). Only a prose footnote elsewhere on the page
   attests to it.
3. **Candidate not on that state's ballot, pre-1852** — the Votes cell is a lone `U+00A0`.
4. **Candidate not on that state's ballot, 1852+** — the Votes cell is `--`.

Crucially: **a literal `0` never appears in a state-row vote column anywhere in the corpus.**
"Zero popular votes" is never encoded, so absence must never be modeled as zero.

Two prior decisions constrain the answer. **D021** shipped `dwh.pv_votes` with
`candidate_votes`/`state_total_votes` **NOT NULL**, enforced for *every* source by
`usvote.pv.schema.REQUIRED_NON_NULL`; and its action item states that UCSB (#37) **conforms to the
table as-shipped and does not redefine it**. **D018** already settled that a source lacking a
(year, state, candidate) value yields an **absent row, never a zero-filled placeholder**.

**Decision:** Model PV absence **at the grain at which each case actually occurs**, adding a
sibling table rather than amending the shared PV fact.

1. **`dwh.pv_votes` is untouched.** No `ALTER`, no nullable `candidate_votes`, no weakened
   `assert_pv_shape`. The "null vote + reason enum" design is **rejected**: it would relax a
   shipped constraint for both sources to describe a UCSB-only phenomenon, and it denormalizes a
   (year, state) fact onto N candidate rows with nothing keeping the copies consistent.
2. **Cases 3–4 produce no row**, per D018's existing absent-row policy. Both the pre-1852 `U+00A0`
   and the 1852+ `--` normalize to one internal parser sentinel — the era difference is a parsing
   detail, not a data attribute.
3. **Cases 1–2 land in a new sibling table `dwh.pv_state_status`**, grain `(source, year, state)`,
   with columns `pv_status` (CHECK-constrained), `note` (nullable text), and `source`. It is a
   **complete roster — one row per state in that year's election, including ordinary ones** — not
   an exceptions table. This is what makes absence detectable at all: an exceptions-only table
   cannot distinguish "no exception" from "we never looked."
4. **`pv_status` has exactly three values:** **`popular_vote`** (held and recorded in `pv_votes`),
   **`legislature_chosen`** (case 1), **`not_participating`** (case 2). Deliberately absent: any
   value for cases 3–4 (they are one fact, not two); a secession/unreconstructed split (the enum
   encodes the data-modeling consequence, not the historical cause — cause goes in `note`); and
   any `unknown`/`unparsed` bucket — **anything the parser cannot classify raises**, because an
   `unknown` slot is where parse failures go to die quietly.
5. **The verbatim legislature prose is preserved unparsed** in `note`. Elector counts and the 1824
   NY split allocation are **not** extracted into structured columns: doing so would create a
   **second source of electoral-vote truth**, contrary to D006 — the same ruling D018 made for
   `party` ("must not become a second source of party truth"). Nothing is lost, because the EC
   `votes` fact already carries per-state per-candidate electoral votes from the authoritative
   source. Only the **structural** cross-check is automated (every `legislature_chosen`
   (year, state) has ≥1 EC `votes` row); textual name-matching against the prose is a one-time
   manual audit recorded in `docs/`, not a test.
6. **The roster is assembled from the EC spine plus a named constant — never from UCSB markup.**
   The participating-state roster for year Y is the distinct states in the EC `votes` fact (D006
   makes EC authoritative on participation; costs no new reference data). Case 2 comes from
   `UCSB_NONPARTICIPATING_STATES` in `usvote/ucsb/transform.py` — 14 entries, each with its cause
   — following the established anomaly pattern (constant + test + `docs/corrections.md` row). A
   general statehood-admission roster is **rejected**: it needs reference data the repo lacks (the
   `state` dim is TIGER geography, no admission dates) for a set that is **historically closed**
   and can never grow.
   - *Clarified 2026-07-18 during the #36 architect review (scope refinement; no part of this
     decision reverses).* §6 assumed the EC spine covers every year UCSB publishes PV for. It does
     not: `UNSUPPORTED_EC_YEARS` (`pipeline.py:53`) gates 1868 and 1872, for which UCSB *does*
     publish PV. **UCSB ingestion is therefore scoped to the EC spine** — `ec_ingest_years()` minus
     `NO_POPULAR_VOTE_YEARS` — **derived at runtime, never duplicated as a literal year set in
     `usvote/ucsb/`**, so #57 lifting the gate admits both years to E4 with no change in
     `usvote/ucsb/`. A roster that comes back empty for an in-scope year **raises**. Rationale:
     `pv_coverage` (§8) is EV-weighted and therefore uncomputable without an EC spine for the year,
     so ingesting 1868/1872 would create exactly the partial-coverage years D009 mandates a caveat
     for, with no means to quantify one. This **defers, not hides**: the gating is expected to be
     temporary (#57 is tracked, deprioritized behind bulk-ingest and the API, and non-trivial),
     `UCSB_NONPARTICIPATING_STATES` retains all 14 entries including 1868's three, and
     `docs/corrections.md` records that the 1868 rows are catalogued but not yet ingested.
   - *Also clarified:* the participating-state roster derives from `dwh.votes` **with totals rows
     excluded** (`is_total = false` / `state IS NOT NULL`) — `votes.state` is NULL on totals rows,
     so a naive `SELECT DISTINCT year, state` yields a NULL roster entry per year. The same filter
     applies to E6's MIT roster backfill, which §Rationale describes as a mechanical
     `INSERT … SELECT DISTINCT`.
   - *Clarified 2026-07-19 during #36 implementation (the design is unchanged; its stated
     justification was wrong).* §6 above says the roster is the EC spine "**plus**"
     `UCSB_NONPARTICIPATING_STATES`, implying a non-participating state is *missing* from the spine
     and the constant supplies its row. Measured against the real spine, it is not: the Archives
     Table 2 carries rows for non-participating states with **`total_electoral_votes = 0`**, so
     `dwh.votes` already yields the *complete* roster (1864: 36 states, against UCSB's 25 popular-
     vote rows). **The constant therefore supplies the `pv_status`, not the roster row**, and the
     union is retained as belt-and-braces rather than as the mechanism. This matters because a
     future reader who measures the same thing has a live incentive to delete the constant from
     roster assembly as dead code — which would silently lose the status assignment, leaving 1864's
     eleven states classified `popular_vote` with zero facts.
   - *Consequently, a structural cross-check is available and is now enforced* (§7-adjacent, the
     generalization of §5's "every `legislature_chosen` (year, state) has ≥1 EC `votes` row"):
     **(a)** every in-scope `UCSB_NONPARTICIPATING_STATES` entry must have
     `total_electoral_votes = 0` in the spine, validating the constant against the authority; and
     **(b)** no zero-EV roster state may be classified `popular_vote`. Verified exact corpus-wide —
     the zero-EV roster states are precisely 1864's eleven, in every in-scope year, with no false
     positives. (b) deliberately couples E4 to the Archives' rendering: a silent change in how
     non-participating states are rendered would corrupt the roster invisibly, and surfacing that is
     the roster's entire purpose, so its error message says plainly that the cause is an EC-spine
     change rather than a UCSB one. **Do not "optimize" the roster by filtering to
     `total_electoral_votes > 0`** — that drops exactly the states this design exists to represent.
     For **#57**: whatever spine it builds for 1868 must render that year's three non-participating
     states as zero-EV rows, or check (a) will fire.
   - *Clarified 2026-08-07 during #140 (no part of this decision reverses; §6's wording is now
     out of date in two ways).* §6 says the roster is "the EC spine plus a named constant",
     singular and UCSB-scoped. Both halves of that have moved:
     **(i) There are now two absence constants, not one.** `usvote/pv/absences.py` holds
     `PV_ABSENCE_CATALOG` — the same 28 in-scope `(year, state)` pairs, classified from
     **public-domain** sources with a citation per row — alongside UCSB's existing
     `UCSB_NONPARTICIPATING_STATES`, which stays because UCSB's own transform still needs it.
     The reason for a second constant is licensing, not disagreement: the pre-1976 classifications
     had exactly one machine origin (parsing UCSB markup), UCSB grants no reuse rights (D022), and
     the snapshot is redistributable-only *at the source* (D030) — so #139's public `pv_status`
     back to 1824 cannot be built on UCSB-derived rows. The `pv_status` enum being "a bare
     historical fact" (see the Licensing consequence below) is what makes an independent
     compilation possible at all; what is *not* redistributable is UCSB's expression of it,
     including their selection.
     **(ii) UCSB's role changes from source to control.** `TestRealCorpus` now asserts the two
     rosters agree exactly on `(year, state, pv_status)` over all 49 in-scope years, with the
     dependency **inverted**, the same posture D016 takes for the PV facts. State precisely what
     that corroborates: the two rosters take their `(year, state)` **membership** from the same EC
     spine because §6 requires both to, so the shared 2,130-row count is the *design* and asserting
     it would assert a tautology. What is independent is the `pv_status` on each row — UCSB's
     parsed from their markup, ours curated with its own citations — so the test checks the 28
     absences first and on their own, that being the entire claim, with full triple-equality
     following as "nothing else diverges either". Anything downstream that cites "2,130 rows" as
     agreement must carry the same qualifier. That
     inversion is only meaningful if the two cannot touch, so `tests/unit/test_layering.py`
     enforces both directions: the catalog imports and reads nothing UCSB (proved in a subprocess
     with `usvote.ucsb` made unimportable, not grepped), and **nothing under `usvote/ucsb/` may
     import the catalog** — a back-import would let UCSB inherit the classifications it is meant to
     corroborate, and the control test would pass by construction.
     Three consequences worth recording, because each was a live design choice:
     **(a) The derivation is single-sourced, in the direction that keeps the contract clean.**
     `usvote/pv/status.py` gained `build_roster(..., absences=...)` with `popular_vote` as the
     **residual**; `build_popular_vote_roster` is the empty-map call and `build_curated_roster` is
     the catalog-bound one. The dependency runs `absences -> status`, so `status.py` keeps
     importing nothing from `usvote` and stays underneath every source *and* the catalog.
     **(b) Scope is explicit — `CURATED_YEARS`, with a count pin.** An exceptions catalog's
     *silence* about an un-reviewed year is indistinguishable from a reviewed "no absences here":
     §3's own failure mode, one level up. `build_curated_roster` therefore **raises** outside
     `frozenset(ec_ingest_years())` rather than returning an all-`popular_vote` roster. 1868's four
     rows are catalogued but never consumed, mirroring how `UCSB_NONPARTICIPATING_STATES` retains
     its 1868 trio. (Note for #57: 1868 Florida has **no** in-repo constant behind it today — it is
     parser-derived from UCSB markup — so it needed its own independent citation here.)
     **(c) `note` stays null on curated rows, and that is structural rather than tidy.** The moment
     the catalog's own prose could reach `note`, "no `note` reaches the public snapshot" stops being
     a property of the column's provenance and becomes a reviewed invariant. An absence's cause
     lives in its citation, in code.
     Scope: #140 ships the derivation and its proof only. **No DB write, no new `source` value in
     `dwh.pv_state_status`, no warehouse change** — wiring it into the snapshot build is #139's,
     and the recommendation there is to call the derivation **in-process** at build time rather than
     load a `CURATED` source (a vote-less source never appears in the join view's PV rows, so
     loading it would not have bought a live cross-check anyway).
     **On provenance, stated precisely, because the honest version is narrower than the tempting
     one:** the firewall is over *machine* provenance. The curator did cross-check against UCSB's
     count while scoping the work. Every row is independently attested and independently cited, and
     the exact coincidence with UCSB's set is **corroboration** — nothing here should be read, or
     restated downstream, as "we never looked."
     **CI proves 11 of the 28, and the docs say so.** The `not_participating` rows are verifiable
     both directions against the committed public-domain EC roster fixture (they must be exactly
     1864's zero-EV set). The 17 `legislature_chosen` rows are not — a legislature-appointed state
     cast electoral votes like any other, so the spine cannot distinguish it from a popular-vote
     state — and `TestRealCorpus` **skips in CI** (D022). They are pinned as an explicit expected
     set with non-empty citations, and running that class locally with `USVOTE_UCSB_HTML_DIR` set is
     a **merge precondition** for anything touching the catalog. A UCSB-derived roster fixture must
     **never** be committed to close that gap: committing UCSB's *selection* of absence pairs is
     precisely the compilation question #140 exists to answer.
     One check was attempted and **failed**: the public-domain Archives year pages would have been a
     committable, CI-runnable witness for the 17, but neither the 1824 nor the 1876 page's Notes
     attests how electors were appointed (fetched 2026-08-07). Recorded so it is not re-attempted.
7. **The silent-drop guard is a two-way tested assert**, and is the roster's primary purpose:
   every `popular_vote` roster state has **≥1** `pv_votes` row; every absence-status state has
   **exactly 0**; and every `pv_votes` (year, state) is **in** the roster. The third check is what
   catches a phantom or dropped state that a sum validator cannot see. A **within-page** guard
   complements it: per (year, state), `numeric_cells + not_on_ballot_cells ==
   candidate_column_count` with **no residual**.
8. **`pv_coverage`** — the share of a year's **electoral votes** cast by `popular_vote` states —
   is the honest qualifier on partial-coverage years (see the D009 note below). Weighted by
   electoral votes, not state count, because EV is the analytically relevant weight and is already
   loaded.

**Licensing consequence (extends D022/D016):** the `note` column holds **verbatim UCSB text** and
is therefore `redistributable=false` content — it must be excluded from any public API surface and
must never appear in a committed fixture. The `pv_status` enum is a bare historical fact and
carries no such restriction. Same distinction D022 drew for fixtures, surfacing in a new place.

**Consequence for D009 (strengthens, does not change):** the ~1824 comparison start **stands**. For
a legislature-chosen state the national PV is **not an incomplete measurement of the national
electorate — it is a complete measurement of a smaller one**; those voters never voted, so there
is no missing value to impute and any "adjusted" national PV would be fabrication (D005).
Partial-coverage years therefore remain usable in an EC-vs-PV comparison, reported as *"PV among
states that held one"*, with `pv_coverage` surfaced and a **mandatory caveat wherever a year with
`pv_coverage < 100%` is displayed**. **No exclusion threshold** is set — an arbitrary cutoff would
hide exactly the years the project exists to illuminate. This is grounds to move D009 from
"mutually-agreed pending" toward settled: D009 named E3/E4's data work as the confirmation point,
and that work has now confirmed it *with a mechanism attached*.

**Rationale:**
- **Grain drives structure.** Cases 1–2 assert "this election had no popular-vote event in this
  state" — true independent of any candidate. Expressing it as a candidate-level null is a
  category error that happens to fit in the column.
- **Absence never enters the fact table**, so the corpus finding that `0` is never encoded is
  honored structurally: there is no cell that could be mistakenly zero-filled.
- **A complete roster is the only shape that makes case 2 representable at all** (it has no
  markup) and simultaneously supplies the expected-state roster the silent-drop guard needs — one
  mechanism, two jobs.
- **MIT is not taxed.** Cases 1–2 cannot occur in 1976–2024, and the design imposes no
  shared-shape change; MIT's roster rows are a mechanical `INSERT … SELECT DISTINCT` over
  already-loaded rows.

**Known trade-off (recorded):** modeling cases 3–4 as no-row loses the distinction between
"attested not on ballot" and "absent from our data." Accepted because D007 scopes candidates to
EC-getters, for whom "no row" and "zero votes" are arithmetically identical in every flip and
margin computation. **Revisit trigger:** if the explorer wants "appeared on the ballot in N
states" as a narrative statistic, cases 3–4 need their own table.

**Related:** **D021** (the shipped `dwh.pv_votes` DDL this conforms to rather than amends);
**D018** (absent-row-not-zero-fill, and the "no second source of truth" ruling reapplied here);
**D006** (EC as the source of truth for electoral votes and participation); **D005** (no
fabricated values); **D009** (the ~1824 window, strengthened via `pv_coverage`); **D022**/**D016**
(the redistributability line the `note` column falls on).

**Action required:**
- **#35 (E4-S2)** — parser emits, per (year, state), a classified status + the verbatim note, and
  **raises** on any unclassifiable cell; the no-residual cell-count assert is a tested function.
  - *Clarified 2026-07-18 during the #35 architect review (story boundary only — no part of this
    decision changes).* The parser emits **only `legislature_chosen`**, the sole status readable
    from markup (§4 case 1). `not_participating` has no markup at all (§4 case 2) and
    `popular_vote` is the roster's residual, so **both are assigned in #36**, which per §6 owns the
    only legitimate roster inputs — the EC spine and `UCSB_NONPARTICIPATING_STATES`. §6 forbids
    deriving participation from UCSB markup, so #35's original three-status AC was unsatisfiable as
    written. The parser retains the §7 **within-page** no-residual guard and §4's raise-on-
    unclassifiable rule; the cross-page two-way roster assert stays in #36 per §7.
- **#36 (E4-S3)** — builds the roster from the EC spine + `UCSB_NONPARTICIPATING_STATES`; the
  two-way roster/fact assert is a tested function, scoped by source and in-scope year set;
  `docs/corrections.md` gains the case-2 rows. Per the §6 clarification, UCSB's year scope is
  derived from `ec_ingest_years()`, and **state-name** canonicalization moves here from #38 (the
  roster is keyed on `dwh.state`'s canonical PK, so it must precede the assert); #38 keeps
  **candidate**-name reconciliation.
- **#57** — lifting 1868/1872 from `UNSUPPORTED_EC_YEARS` also admits them to UCSB ingestion; its
  test updates must cover the UCSB roster path (18-vs-17 legislature-chosen count, and
  `UCSB_NONPARTICIPATING_STATES` going from 11 consumed entries to 14).
- **#37 (E4-S4)** — creates `dwh.pv_state_status` and loads UCSB rows; `dwh.pv_votes` is used
  as-shipped (D021).
- **E6** — a small MIT roster-backfill story (derived, not a reopening of #65/#66); `pv_coverage`
  is defined alongside the D017 views; the `note` column is excluded from the public surface.
- **ROADMAP Open Question 6 ("Shared PV record schema") is closed** — resolved by D018/D021, which
  reversed its premise: MIT landed first and defined the shape; UCSB conforms.

---

## D025: UCSB candidate reconciliation scopes to EC-getters via a reciprocal completeness guard

**Date:** 2026-07-20
**Context:** E4-S4 (#38) reconciles UCSB **candidate** names onto the canonical EC candidate
key (D006) *and* applies the D007 candidate scope (MVP = candidates who received electoral
votes). MIT (#67) could require **full coverage** — every native name mapped, else raise —
because D019 had already pre-scoped it to `party_simplified ∈ {DEMOCRAT, REPUBLICAN}`. UCSB
has no party proxy: it prints the top 2–4 candidates each year (majors *and* notable minors
like Debs 1912, Perot 1992/1996, Nader 2000), so scoping to EC-getters *is* a name match, and
telling a legitimately dropped minor from a **forgotten major** needs the EC-getter authority.
The #38 architect review weighed two designs: **Fork 1** — enumerate every UCSB column,
minors included, with an explicit DROP sentinel (full coverage like MIT); **Fork 2** — map
EC-getters only and guard completeness reciprocally.

**Decision:** **Fork 2.** In `usvote/ucsb/reconcile.py`:

1. `UCSB_CANDIDATE_RECONCILIATIONS` maps only EC-getter columns, keyed `(year,
   ucsb_native_name)` → canonical `name` (111 entries; keyed by year because 49 elections reuse
   surnames across different people and drift one person's spelling across years). The 8
   popular-vote-only minors are enumerated in `UCSB_NON_GETTER_COLUMNS` and dropped under D007.
   `_assert_native_coverage` requires **every** UCSB column to be in one bucket or the other —
   an unclassified column raises rather than being silently dropped.
2. Dropping-by-omission is made safe not by enumerating minors (Fork 1's open-ended,
   burden-heavy catalog that D007 exists to avoid) but by a **reciprocal completeness guard**:
   every EC-getter that held a popular vote must survive into the reconciled facts. The getter
   set arrives as an injected `ec_getters` frame (dependency injection, the pattern
   `transform_ucsb` already uses for `ec_participation`), so reconcile stays pure/offline.
3. `EC_GETTERS_WITHOUT_POPULAR_VOTE` (13 entries) exempts EC-getters who by design have no
   popular-vote row — faithless/unpledged electors (1960 Byrd, the 2016 faithless five, 2004
   Edwards, …) and legislature-chosen awards (1832 Floyd, 1836 Mangum). It is historically
   closed. Without it the guard would false-positive on exactly these.
4. This guard is **distinct from and additional to** E6/#69's join-side guard. The #36 two-way
   roster assert operates at `(year, state)` grain and *cannot* catch a forgotten major (its
   states stay non-empty via the other majors), and #69 only ever sees surviving rows — so an
   **ingest-side, candidate-grain** guard here is the only thing that can catch it. #69 still
   owns the reciprocal join-side check that every reconciled name is present in the EC dim.
5. A prerequisite **EC-side** correction strips the 1944 footnote asterisk from the canonical
   name (`Franklin D. Roosevelt*` → `Franklin D. Roosevelt`, via
   `usvote.transform.strip_name_footnote_markers`), so FDR is one cross-year-consistent
   canonical key and UCSB maps 1944 to the clean name.

**Rationale:**
- D007 exists to *bound* the reconciliation burden to the thesis-relevant (EC-getter) set;
  Fork 1's minor catalog is exactly the open-ended list it rejects, and drop-by-omission already
  has precedent (D019 drops non-{D,R} without cataloguing minors).
- The completeness guard, injected offline, gives the anti-silent-drop guarantee that full
  enumeration would — without the catalog — and catches the one failure (a forgotten major in a
  multi-major state) that no later stage can.
- Keying on `(year, name)` resolves recurring surnames and *is* the per-year D007 decision
  (Van Buren won EVs in 1836, ran Free-Soil with none in 1848).

**Action items:**
- **#38 (E4-S4)** — `reconcile_ucsb(pv_votes, roster, ec_getters, *, years)`; the three curated
  constants; `docs/corrections.md` gains the candidate-reconciliation and 1944-asterisk rows;
  `docs/canonical-keys.md`'s UCSB line describes the shipped map. Committed test-input-only
  witness `ec_getters_by_year.json` (names only, D024 §5) drives the offline 49-year guard run.
- **#37 (E4-S5)** — resolves `ec_getters` from `dwh.votes` joined to `dwh.candidate`
  (`president_electoral_votes > 0`, totals rows excluded) and runs reconcile before the load.
- **#69 (E6)** — carries the reciprocal join-side guard that every reconciled UCSB/MIT name is
  present in the EC `candidate` dim.

---

## D026: The EC↔PV join is an EC-left join over the *dense* EC votes fact (year, state, candidate)

**Date:** 2026-07-21 (corrected 2026-07-22 — see "Correction")
**Context:** E6-S2 (#69) joins the resolved PV series onto the EC spine — `pv_preferred` for the
analysis path (E7), `pv_redistributable` for the API path (E8) — reading a **resolved view, never
the raw `dwh.pv_votes` union** (D017; joining the union fans the 1976–2024 overlap out 2× and
double-counts every downstream sum/margin). D017 framed the join as "EC on the left, PV attaches,
missing PV surfaces as an explicit gap," a natural reading of D006 (EC is the source of truth PV
joins *onto*). The project's primary thesis (D001) is a per-state and national **margin** question
— "where does a candidate lose the EC but win the PV, and by how much" — which needs *both* majors'
per-state popular votes, i.e. a losing candidate's per-state row must survive the join.

**Correction (2026-07-22): the premise that drove the first design was empirically false.** The
first draft of #69 adopted a **FULL OUTER "participant" view** on the belief that the EC `votes`
fact is **sparse** — that `build_votes_fact`'s `.dropna(subset=["president_electoral_votes"])`
drops any candidate/state cell with no electoral votes, so a loser (Biden in Texas 2020) has *no EC
row* and an EC-left join would drop them. **That is wrong.** The Archives Table 2 prints `-` for
"won no electoral votes here", and `parse_t2_votes_by_state` reads `-` as **0** (`parse.py:385`),
so `.dropna()` (which only removes the ragged cross-year NaNs of the multi-year `json_normalize`)
drops **no** losers. The CI integration test caught it — `(2016, Texas, Clinton)` came back as a
real EC row with `president_electoral_votes = 0`, not a missing one. Verified across the **entire**
dataset by rebuilding the fact for all years: **49/49 years are rectangular** (`rows == states ×
getters`), and **~59% of state rows (3,162 / 5,327) are explicit 0-EV loser rows**. The EC fact is
**dense**, not sparse.

Consequences: an **EC-left** join already keeps every loser's per-state row (they are 0-EV rows,
with the national rank/`took_office` already broadcast onto them by the transform), so it satisfies
the thesis directly. And because PV is scoped to EC-getters (D007) in participating states (D024),
**every PV key matches a dense EC row** — so the full-outer's PV-only arm was *provably dead*
(`has_ec_state_row` always true, its fill CASE never fired). The full-outer was correct-but-over-
justified machinery resting on a false premise; EC-left is simpler and honest.

**Decision:** Join the EC state-level `votes` rows to the resolved PV view with an **EC-LEFT JOIN**
on `(year, state, candidate)` — `dwh.votes v (WHERE state IS NOT NULL) JOIN dwh.candidate c LEFT
JOIN <pv_view> p ON (v.year, v.state, c.name) LEFT JOIN dwh.pv_source s`. Subordinate to D006 (EC
governs the candidate universe and is the join's left/authoritative side) and D017 (resolved view,
not the union).

1. **Two views, one parameterized builder.** `ec_pv_preferred` (over `pv_preferred`, for E7) and
   `ec_pv_redistributable` (over `pv_redistributable`, for E8) are the same join over a different
   resolved PV view. **Views, not materialized tables** (D017's default).
2. **Three row types the grain expresses:**
   - **winner+PV** — EC actual (electoral votes > 0), PV actual.
   - **loser+PV** — a real EC **0-EV row** (dense fact — *not* a filled/fabricated value), PV
     actual. The rows the thesis is *about*; an EC-left join keeps them because they exist.
   - **getter-without-PV** — EC actual, PV **NULL**. Pre-1976 getters, or faithless getters with no
     popular vote — an honest D005 gap, never a fabricated PV.
3. **Scope is per-year EC-getters, for free.** `pv_preferred` is already D007/D019-scoped to per-year
   EC-getters (D025), and `dwh.votes` only holds getters, so no popular-vote-only minor leaks in.
4. **The dense fact is guarded, not assumed.** Density is what makes EC-left preserve losers, so it
   is asserted rather than left emergent: `assert_rectangular_state_grain` in `build_votes_fact`
   fails loud if any year's state fact is not rectangular (`rows == states × getters`). This closes
   a real seam — `assert_state_count_by_year` only checks the rank-1 winner per state, and
   `assert_totals_equal_state_sum` is blind to a dropped 0-row — before coverage extends below 1892
   (#32) and some early table breaks it silently. **No EC-0 is ever fabricated:** every electoral
   value comes straight from `dwh.votes`; a getter with no PV keeps NULL PV (D005).
5. **National context via a window SUM.** `national_electoral_votes` is
   `SUM(president_electoral_votes) OVER (PARTITION BY year, candidate_id)` — exact because the fact
   is dense and the state-sum equals the published national total (`assert_totals_equal_state_sum`),
   so it needs no join to the `is_total` rows; `president_electoral_rank`/`took_office` are already
   broadcast onto the state rows by the transform. Flip detection reads off this one view.
6. **This module is EC-domain.** `src/usvote/join.py`, a **sibling to `usvote/spine.py`** (not under
   `usvote/pv/`), because it names `dwh.votes`/`dwh.candidate` — the greppable invariant "**nothing
   under `usvote/pv/` names `dwh.votes`**" forbids a `pv/` home.
7. **The reciprocal guard is a fact-level anti-join, and load-bearing.** Under an EC-left join a PV
   row matching **no** EC votes row is *silently dropped* (the project's documented inner-join
   footgun). So the guard #69 owns (`docs/canonical-keys.md`) is stronger than dim-membership: a
   `NOT EXISTS` anti-join asserts every resolved PV `(year, state, candidate)` matches an EC state
   row `(year, state, name)`, failing loud with the offending keys as a **view-creation
   precondition**. It also catches a D007 getter-scope violation, or a name/state that exists in the
   dims but not for that election. Supporting the `c.name` join, **`UNIQUE(name)` is added to
   `dwh.candidate`** (D021's table carried `candidate_id` PK, `name` unconstrained).
8. **Winner-has-PV coverage guard (EC→PV direction).** Complementing the anti-join, an EC **winner**
   (`president_electoral_votes > 0`) inside the PV window with no PV is a reconciliation miss and
   fails loud — keyed on `> 0`, **not** every EC row, because a *loser*'s 0-EV row may legitimately
   lack PV (a regional candidate like Thurmond 1948 on the ballot in only some states). Exemptions
   are the getters that legitimately held no popular vote (`EC_GETTERS_WITHOUT_POPULAR_VOTE`,
   promoted to the dependency-free `usvote/getters.py`). It returns its inspected-winner count so a
   caller asserts a vacuity floor. Wired live in the gated real-corpus integration test over
   `ec_pv_preferred`.
9. **Honest consumer split.** E7 reads `ec_pv_preferred`; E8 reads `ec_pv_redistributable`, which
   **never surfaces a `redistributable=false` (UCSB) row** — inherited from `pv_redistributable`'s
   independent `WHERE redistributable` (D017/D002/D014/D016), not re-derived at the join.

**Rationale:**
- **Match the data, not an assumption.** EC-left is the simplest join that satisfies the thesis
  *given the dense fact*; the full-outer's PV-only arm and 0-fill were solving a non-problem. When a
  premise turns out false, the honest fix is to remove the machinery it justified, not keep it.
- **Density is now guarded, not lucky.** The rectangularity assert makes the property the whole
  simplification rests on a checked invariant — so a future ragged early table (below 1892, #32)
  fails at the transform, not as a silently-dropped loser downstream.
- **Fail-loud over silent surfacing.** EC-left's one risk (a dropped unmatched PV row) is caught by
  the anti-join precondition — a loud failure with keys beats a full-outer's silently-visible row.
- **Forward-compatible.** A third PV source drops in via #68's data-driven precedence with no change
  to the join, which reads whatever `pv_preferred`/`pv_redistributable` resolve to.

**Related:** **D017** (resolved views not the raw union); **D006** (EC as source of truth — the
join's left/authoritative side); **D005** (no fabricated PV — NULL-not-zero on the PV side);
**D007**/**D024** (getter + participating-state scope that makes PV ⊆ the dense EC rows);
**D021** (the `dwh.candidate` DDL this adds `UNIQUE(name)` to); **D002**/**D014**/**D016** (the
`redistributable=false` boundary `ec_pv_redistributable` must not cross); **D020**/**D025** (#69
carries the reciprocal name-in-dim guard those defer to it, now fact-level); **#89** (the missing EC
HTML snapshot that made verifying density require a full live re-scrape).

**Action required:**
- **#69 (E6-S2)** — implement `usvote/join.py`: the parameterized EC-left builder, the two views
  (`ec_pv_preferred`, `ec_pv_redistributable`), the national-EV window sum, the fact-level anti-join
  precondition, and the winner-has-PV coverage guard.
- Add **`assert_rectangular_state_grain` to `build_votes_fact`** (guards the dense-fact premise).
- Add **`UNIQUE(name)` to the `dwh.candidate` DDL** (supports the `c.name` join).
- Promote **`EC_GETTERS_WITHOUT_POPULAR_VOTE` to `usvote/getters.py`** (a second cross-boundary
  consumer — the winner-has-PV guard — makes it an EC-domain fact, not a UCSB one).
- **Automated tests:** no-fan-out; the anti-join guard (a PV row matching no EC row fails loud);
  rectangularity (a dropped loser row fails at the transform); a **split-vote state** (ME/NE — each
  getter keeps its real EC count); winner-has-PV over the real corpus with the exemption set + a
  vacuity floor; and the `ec_pv_redistributable` leak-guard.

## D027: Package entry points are subcommand-based, with a top-level `warehouse.py` composition root

**Date:** 2026-07-22
**Context:** #84b, split out of #84 (84a landed the `DBC.transaction()` primitive + the uniform
per-pipeline ownership rule). Before this, the three ingest entry points disagreed on what
`python -m X` meant: `python -m usvote` ran the whole EC pipeline, `python -m usvote.ucsb`
*snapshotted* raw HTML (not a pipeline run), and `usvote.mit` had no `__main__` at all. The same
spelling meant "run the pipeline" for EC and "fetch raw data" for UCSB. E6 also needs a single
one-command build of the entire warehouse (EC spine + both PV sources + the E6-S2 join views), which
no entry point provided.

**Decision (five parts):**

1. **All package `__main__`s are subcommand-based, but every bare invocation keeps its historical
   meaning as a *named default subcommand*.** `python -m usvote` → EC (subcommands `ec`, `all`);
   `python -m usvote.ucsb` → snapshot (subcommands `snapshot`, `load`); `python -m usvote.mit` → load
   (single `load` subcommand). The issue framed the wart as "same spelling, different meaning"; this
   **reduces it to a documented default, not eliminates it** — `python -m usvote` loads and
   `python -m usvote.ucsb` snapshots still differ, but each is now a discoverable default, and the
   asymmetry is principled (only UCSB has a network stage to snapshot; MIT reads a local CSV).

2. **Bare `python -m usvote` stays EC — it is *not* re-pointed at `all`.** `all` additionally requires
   `USVOTE_MIT_CSV_PATH` (and the UCSB snapshot for the full set), so making bare mean `all` would
   *raise* the config bar on the single most common command and break a CLAUDE.md-documented
   invocation. Backward compatibility (including bare `--replace`) is preserved; the whole-warehouse
   build is the explicit `all` subcommand.

3. **The whole-warehouse orchestrator lives in a new top-level `usvote/warehouse.py`
   (`run_warehouse`), a composition root — NOT inside `usvote/pipeline.py`.** `warehouse.py` imports
   *from* every source (EC + `usvote/mit` + `usvote/ucsb`). Putting that wiring in `pipeline.py` (an
   EC-spine module) would make the EC spine import the PV sources — the exact D015 source-to-source
   inversion. A composition root sits **above** both EC and PV, like `usvote/__main__`, so it is
   exempt from the prohibition for the same reason `__main__` is. The exemption is kept honest by the
   reverse invariant — **nothing under `usvote/{mit,ucsb,pv}/` imports `usvote.warehouse`** — enforced
   by a test mirroring the greppable `dwh.votes` guard (a back-import would invert D015 into a cycle).

4. **The build is per-source atomic, not globally atomic; recovery is `--replace`, not a bare
   re-run.** `run_warehouse` opens **no** transaction of its own — each pipeline already owns its
   DB-write transaction (84a's uniform rule), and `DBC.transaction()` raises on a nested open, so the
   orchestrator sequences them and never wraps them. Consequence: a mid-build failure leaves the
   already-committed sources in place and later ones absent. Because the PV/EC loaders are
   create-if-absent/append, a bare re-run raises a unique/PK violation on the first already-loaded
   source before it reaches the missing one, so the honest recovery path is
   `run_warehouse(..., replace=True)` (a clean full rebuild). Network/scrape stays outside every
   transaction, so no build holds one open across HTTP.

5. **`--replace` maps EC-destructive + PV-additive, and the join views are always rebuilt.** For `all`,
   `--replace` forwards to `run_ec_pipeline(replace=True)` (which does `DROP SCHEMA dwh CASCADE`,
   taking the PV tables *and* the E6-S2 views with it) while the PV sources load `replace=False` onto
   the fresh schema — the only sane mapping, and exactly the integration-test order. The resolved-PV +
   EC↔PV join views are therefore **always rebuilt as the final step** (`build_pv_union` +
   `create_ec_pv_views`, both idempotent, both transaction-free): without that rebuild a `--replace`
   build would leave the warehouse with fact tables but no `ec_pv_preferred`/`ec_pv_redistributable`
   for E7/E8 to read. For a single-source subcommand (`usvote.mit load --replace`,
   `usvote.ucsb load --replace`) `--replace` is instead *table-level* (rebuild that source's PV
   table(s), never the schema) — one flag, two scopes, spelled out in `--help`.

**Alternatives rejected:** bare `python -m usvote` → `all` (raises the config bar, breaks a documented
command — part 2); orchestrator inside `pipeline.py` (D015 inversion — part 3); a global transaction
across the whole build (would hold one open across HTTP scrapes, and 84a's raise-on-nest forbids it —
part 4); a per-source `--replace` matrix (overkill — part 5); env-magic UCSB gating inside
`run_warehouse` (the programmatic seam takes an explicit `ucsb_html_dir=None` to skip; only the CLI
auto-detects `USVOTE_UCSB_HTML_DIR`, and only *loudly* with a printed notice + `--require-ucsb`, so a
warehouse silently missing the UCSB analysis-only control can never happen — D024/D017).

**Related:** **#84a** (the `DBC.transaction()` primitive + uniform per-pipeline ownership this builds
on); **D015** (source-namespacing / no source-to-source imports — the composition-root carve-out
here); **D023** (the UCSB snapshot, why `python -m usvote.ucsb` defaults to `snapshot`); **D024**/
**D017** (missing data modeled explicitly, never silent — the loud UCSB gating and the structured
`WarehouseResult`); **D016** (EC + MIT = the redistributable public core, UCSB = the analysis-only
control — why a fresh public clone builds EC + MIT and skips UCSB); **D026** (the join views
`run_warehouse` rebuilds); **E7/E8** (the `ec_pv_preferred`/`ec_pv_redistributable` consumers the
always-rebuild step and the `WarehouseResult` receipt are designed for).

**Action required:**
- Add `usvote/warehouse.py` (`run_warehouse`, `rebuild_views`, `WarehouseResult`) — done.
- Rewrite `usvote/__main__.py` (subcommands `ec`/`all`, bare = EC), add `usvote/mit/__main__.py`
  (`load`), rewrite `usvote/ucsb/__main__.py` (subcommands `snapshot`/`load`, bare = snapshot) — done.
- Add the reverse-import guard test (nothing under `usvote/{mit,ucsb,pv}/` imports `usvote.warehouse`)
  and CLI/orchestrator unit tests; point the live-DB integration test at `run_warehouse` (the shipped
  path) — done.
- A future `views` subcommand (rebuild views without re-scraping) is a thin wrapper over
  `rebuild_views`; the dispatch is left open for it (#84 follow-up).

---

## D028: The E8 API serves a read-only embedded snapshot, not a live database

**Date:** 2026-07-23
**Context:** E8 (#94) exposes `ec_pv_redistributable` over HTTP. The obvious design points the
API at the warehouse Postgres, but that makes Postgres a production runtime dependency — the one
component that will not scale to zero (a managed instance carries a monthly floor even at zero
traffic) and the one most likely to fail a request. The redistributable dataset is tiny and
read-mostly (~a dozen elections × ~51 jurisdictions × the D/R nominees, refreshed on a ~4-year
cadence + occasional corrections), so a live query engine is disproportionate to the workload.

**Decision:** The API reads a **read-only embedded snapshot** materialized from
`ec_pv_redistributable`, with **no live DB at serve time**. Postgres stays the *local* warehouse /
source of truth. Refined per the E8 architect review (three parts):

1. **The snapshot store is SQLite** (stdlib `sqlite3` driver — zero runtime deps, indexed
   by-year/by-state/by-candidate filtering, a `meta` table for provenance), not static JSON. The CDN
   caches API *responses*, not the store, so JSON buys no caching edge; SQLite ages better as
   coverage widens (S8 hybrid columns, a possible pre-1976 extension).
2. **"No live DB at serve time" is a structural import-graph invariant, not a runtime property.**
   The snapshot *build* reads Postgres, so it lives in a new top-level `usvote/snapshot.py` (an
   EC-domain consumer of `ec_pv_redistributable`, in the `spine.py`/`join.py`/`warehouse.py` family,
   composition-root-exempt from D015 per D027) — **not** inside `usvote/api/`. `usvote/api/` imports
   only the snapshot artifact + a thin `SnapshotRepository`, and a unit test asserts nothing under
   `usvote/api/` imports `usvote.db` or psycopg2 — mirroring the project's existing greppable layering
   guards (`dwh.votes` not named under `pv/`; `usvote.warehouse` not imported under the sources).
3. **The snapshot version is a content hash, not a build timestamp.** `snapshot_version` = a hash of
   the data rows extracted with a deterministic `ORDER BY (year, state, candidate)` (+ a schema
   version); the build timestamp is informational metadata only, excluded from the version and the
   ETag. A timestamp would break both the byte-reproducibility AC and cache correctness (identical
   data must yield an identical ETag).

**Rationale:**
- Cost/reliability/ease all point the same way: a scale-to-zero container serving an immutable
  SQLite file has no DB to provision, connection to drop, or floor to pay, and runs standalone in
  local dev with Postgres stopped.
- Making the DB-free property *structural* means a future change can't quietly reintroduce a live
  query path without failing a test — the same discipline the rest of the package already relies on.
- A content-derived version is the single value that reconciles reproducibility with the freshness
  contract (D-below) and lets a second consumer cache honestly.

**Related:** **#94/#95/#96** (E8 epic + the snapshot-build and app-skeleton stories); **D026**
(`ec_pv_redistributable`, the view the snapshot reads); **D027** (composition-root exemption reused by
`usvote/snapshot.py`); **D017** (redistributable surface); **[[nan-none-db-boundary]]**-style single
write chokepoint, applied here to the single *read/materialize* chokepoint.

**Action required:**
- Add `usvote/snapshot.py` (materialize `ec_pv_redistributable` → SQLite; content-hash version;
  national roll-up table; drop `candidate_id`, mint the public slug — see D-slug below) and its build
  entry point.
- Add the `usvote/api/`-imports-no-DB guard test.

---

## D029: E8's API MVP is decoupled from E7 — it depends only on E6's join view

**Date:** 2026-07-23
**Context:** The ROADMAP's original critical path read `E7 (hybrid) + E9 (mart) → E8 (API)`. But E6
landed `ec_pv_redistributable`, and the API MVP (redistributable EC+PV at the canonical grain) needs
nothing from the hybrid computation to be useful and to power our app.

**Decision:** The **E8 API MVP depends only on E6** (`ec_pv_redistributable`), not on E7 or E9. Hybrid
/ flip / margin fields are added to the API as a **later story (E8-S8, #102), gated on E7** — arriving
as new *optional* response fields under the same `/v1` (additive, non-breaking) and flowing through
the same snapshot materialization seam (no second extract path). The ROADMAP critical-path note is
updated to match; E9 (mart) may later become an additional read source behind the same
`SnapshotRepository` seam but is not an MVP dependency.

**Rationale:**
- Shipping the foundation now (a robust, public-graduation-ready surface over data that already
  exists) beats waiting on hybrid work for a first release, and matches the "running quickly on a
  robust foundation" goal.
- Because hybrid is only defined on the redistributable window, S8 stays automatically D030-consistent
  and additive — so decoupling costs no rework, it only reorders.

**Related:** **#94/#102** (epic + the E7-gated hybrid story); **D011** (hybrid computation, E7);
**D026** (the E6 view); ROADMAP "First-cut epic outline" critical path (edited alongside this entry).

**Action required:** Edit `docs/ROADMAP.md` so the critical path reflects E6 → E8 (MVP) directly,
with E7 + E9 → the explorer and E8's later hybrid fields — done alongside this entry.

---

## D030: The API surface is redistributable-only from day one

**Date:** 2026-07-23
**Context:** E8 will eventually graduate to a public/third-party API (D002), gated on PV licensing
(D008/D014). UCSB PV is `redistributable=false`; MIT is the redistributable modern core (D016). The
question was whether the *internal* MVP could serve everything and filter later, or exclude
non-redistributable rows from the start.

**Decision:** The API serves **only redistributable rows from the first release** — it reads
`ec_pv_redistributable`, which wraps `pv_redistributable`, defined *independently* as
`WHERE redistributable` (D017). No preference-resolution or later feature change can leak a UCSB row
onto the API surface. Defense-in-depth: the redistributable-only guarantee is re-asserted at the
snapshot source (E8-S1), the endpoints (E8-S3), and a regression test (E8-S5).

**Rationale:**
- Building the internal MVP on exactly the surface the public API will use means **zero rework at
  graduation** — the licensing boundary is structural (an invalid state is unrepresentable), not a
  filter someone must remember to apply.
- The CC0/UCSB stakes justify the triple guard as proportionate, not gold-plating.

**Related:** **#94** (epic); **D002** (public-API deliverable + gate); **D008/D014** (PV licensing);
**D016** (EC + MIT = redistributable core, UCSB = analysis-only); **D017** (`pv_redistributable`
defined independently as `WHERE redistributable`); **[[inner-join-silent-drop]]** (why the guard is
tested, not assumed).

---

## D031: The API is FastAPI/REST with `/v1` and OpenAPI-as-a-deliverable, not GraphQL

**Date:** 2026-07-23
**Context:** The stack choice was FastAPI/REST vs. GraphQL (both viable in Python). The dataset is
small and tabular with a few obvious query patterns (by year / state / candidate + a national
summary), and a near-term goal is advertising the API to the MIT Election Lab.

**Decision:** **FastAPI (REST)**, versioned `/v1` from day one, with the **auto-generated
OpenAPI/Swagger docs treated as a first-class deliverable** (its own story, E8-S4) — the
self-documenting surface *is* half the pitch to external consumers. No pagination for the MVP (every
endpoint is already scoped by year/state/candidate; the whole corpus is low-thousands of rows), but
`meta.count` is retained and a server-side cap prevents any unbounded path, so pagination stays an
additive change. Freshness contract: a **content-hash ETag** (per D028) plus
`Cache-Control: public, max-age=3600, stale-while-revalidate=...`, emitted from the app locally so the
CDN step (E8-S7) is config, not code. CORS via a `USVOTE_API_CORS_ORIGINS` env allow-list (localhost
default, never a silent `*`).

**Rationale:**
- GraphQL's flexibility buys little for a handful of fixed query shapes and costs a learning curve,
  harder CDN caching (POST queries don't cache as cleanly as REST GETs), and more surface area.
- REST GETs + OpenAPI are the more discoverable, cacheable, standard choice for a public reference-data
  API; a GraphQL layer can be added later if a real consumer demands it.
- `/v1` and cache headers on day one are near-free hedges that make the public/Cloud-Run graduation a
  config step rather than a rewrite.

**Related:** **#94/#96/#97/#98** (epic + skeleton/endpoints/docs stories); **D002** (public-API
graduation the OpenAPI asset serves).

---

## D032: The API ships as a cloud-agnostic container with the snapshot baked in; Cloud Run is the post-MVP target

**Date:** 2026-07-23
**Context:** Hosting was Open Question #3 (undecided infra). Priorities: cost > reliability > ease,
with initial traffic tiny (our own dashboard) and a likely later pivot to a cloud provider once the
API is advertised. Candidates considered: Cloud Run, Fly.io, Render/Railway, Vercel.

**Decision:** The MVP **runs locally** and ships as a **cloud-agnostic container** (no
provider-specific coupling), with the **snapshot baked into the image** (snapshot-version ==
image-version, so no runtime mount and no artifact/code version skew). The **eventual cloud target is
Google Cloud Run** — scale-to-zero, pay-per-request, portable container, generous free tier — but the
actual deploy (+ CDN, custom domain, auth/rate-limiting posture) is a **later/stretch story
(E8-S7, #101)**, not an MVP commitment. Vercel is rejected as a Python-second-class frontend platform;
Fly.io/Render remain fallbacks if Cloud Run's cost profile changes.

**Rationale:**
- A baked-in immutable snapshot on a scale-to-zero container is the cheapest and most reliable option
  at our volume, and the refresh path (rebuild-and-redeploy) is fine precisely because data changes
  every ~4 years.
- Keeping the container provider-agnostic means the hosting decision can be deferred/changed without
  touching application code — cost is the top priority and the market moves.

**Related:** **#94/#100/#101** (epic + Dockerfile + Cloud-Run-deploy stories); **D028** (the baked-in
snapshot); ROADMAP Open Question #3 (this decision resolves the API-hosting half).

## D033: The API container installs a slim serve-only dependency closure, not the full package deps

**Date:** 2026-07-24
**Context:** E8-S6 (#100) containerizes the API (D032: cloud-agnostic image, snapshot
baked in). A full package install drags the warehouse/analysis stack — pandas, geopandas,
GDAL, psycopg2, matplotlib — into the image (hundreds of MB, slow cold start), failing the
AC that the image be "reasonably small and starts fast (scale-to-zero friendly)." But the
API serve path never uses that stack: `usvote/api/` imports only fastapi/starlette/pydantic
+ `usvote.snapshot_schema`/`usvote.config` (both stdlib-only) + stdlib — the D028
import-graph invariant.

**Decision:** The container installs the `usvote` package with `--no-deps` and adds only the
serve-time closure (fastapi, uvicorn, pydantic), whose versions are resolved from `uv.lock`
via a dedicated `serve` dependency-group (never hand-pinned literals in the Dockerfile, which
would fork the version truth from the lock). The container's runtime dependency closure thus
**intentionally diverges** from the package's declared base dependencies — the D028
import-graph invariant is what makes that divergence safe, and this decision elevates that
invariant from a code-layering guard to a load-bearing deployment guarantee. An `api` *extra*
is explicitly **not** the mechanism: extras are additive and cannot subtract the heavy base
deps; the size lever comes from `--no-deps` + the lock-derived serve group.

**Rationale:**
- Slim is required to meet the scale-to-zero AC; the import graph is already test-enforced,
  so the closure divergence rests on an existing invariant, not a new hope.
- Sourcing serve versions from `uv.lock` keeps a single version source of truth; CI and the
  container resolve the same fastapi/uvicorn/pydantic.
- The divergence introduces a silent-drift failure mode (an allowed-but-unpackaged import
  added to `usvote/api/` — e.g. httpx — passes the denylist import-graph test but breaks the
  slim image at `docker run`). This is guarded by the CI docker job running the built image
  and hitting `/health` (a container smoke test), not by a bespoke positive-allowlist test.

**Related:** **D028** (import-graph invariant this exploits), **D032** (the container/hosting
decision this refines), **#100** (E8-S6), `tests/unit/test_api_import_graph.py`.

## D034: Deploy the API to Cloud Run behind Cloudflare (free), keyless via WIF, with a GCS-sourced CI-built image and version-based edge caching

**Date:** 2026-07-24
**Context:** E8-S7 (#101) graduates the D032 cloud-agnostic container to a public host. Roadmap Open Question #3's hosting half. Priorities (owner, 2026-07-24): cost first (scale-to-zero, single instance), then request throttling/anti-bot, then reliability. Locked human decisions: Cloudflare **free** plan in front (not a GCP HTTPS LB, whose ~$18–25/mo fixed cost fights scale-to-zero); deploy via **GitHub Actions + Workload Identity Federation** (keyless). Provisioning is owner-run (owner's GCP + Cloudflare creds); the repo ships deploy glue + runbooks + the app changes.

**Decision:**
1. **Host:** Cloud Run, `--min-instances=0 --max-instances=1`, request-based CPU, single region, `--allow-unauthenticated --ingress=all`, fronted by Cloudflare (proxied DNS on an owner-supplied custom domain) for CDN + rate limiting + Bot Fight Mode. A GCP Billing Budget → Pub/Sub kill-switch sets `max-instances=0` on spend threshold (Cloud Run has no native hard cost cap).
2. **Snapshot → image:** the snapshot is a **data input** to a **CI-built** image, not a locally-built image. It lives in a private, object-versioned **GCS bucket**; the deploy workflow pulls it into the build context, builds in Actions, pushes to **Artifact Registry**, deploys. The image is tagged with the `snapshot_version` content hash. Refresh (AC4): rebuild snapshot locally from the warehouse → upload to the bucket → run the deploy workflow. Rejected: local build+push (laptop-tied, fails AC3); Actions/release artifacts (expiry / support-commitment overhead).
3. **Origin lock-down:** a stdlib-only app middleware requires a shared-secret header (injected by a Cloudflare Transform Rule) on `/v1` — **only when `USVOTE_API_ORIGIN_SECRET` is set** (fail-open for local dev/tests/smoke), `/health` always exempt (Cloud Run probes and the D033 smoke test don't traverse Cloudflare). Chosen over Cloud Run ingress/IAM/mTLS, all of which the no-LB decision or Cloud Run's TLS model rule out. Fail-open is made safe by (a) surfacing enforcement state in `/health` + a startup log line and (b) a post-deploy workflow assertion that raw `run.app` `/v1` returns 403 and the Cloudflare hostname returns 200.
4. **Caching:** version-based, not TTL. The response header stays moderate and honest to all caches — `public, max-age=3600, stale-while-revalidate=86400, stale-if-error=86400` + the strong `snapshot_version` ETag. The *long* hold lives in a Cloudflare **Cache Rule Edge Cache TTL** (purge-reachable), and the deploy workflow **purges the Cloudflare cache after the new revision is serving traffic**. This keeps true scale-to-zero (edge absorbs reads; browser revalidations terminate at the warm edge and never wake the origin) while a bug-fix deploy reflects promptly (new ETag + moderate browser max-age + edge purge).
5. **Deploy auth/secrets:** WIF provider attribute-locked to this repo; two least-privilege service accounts (deploy vs runtime); Cloudflare purge token (cache-purge, single zone) in GitHub Actions secrets; `USVOTE_API_ORIGIN_SECRET` in GCP Secret Manager bound to the service. Deploy trigger is `workflow_dispatch` (+ optional tag), never `pull_request`.

**Rationale:**
- Cloudflare-free + scale-to-zero + single instance is the cheapest posture that still gets CDN + rate limiting; a GCP LB's fixed floor contradicts the top priority.
- A CI-built image over a GCS-sourced snapshot satisfies "reproducible, not laptop-tied" while respecting that the snapshot itself can only be produced from the local warehouse.
- The version-based cache model exploits the ~4-yearly data cadence: reads never wake the origin between versions, and invalidation is an explicit purge keyed to the content hash rather than a TTL guess.
- The origin secret is the only lock-down layer available once a GCP LB is off the table; making its enforcement observable + post-deploy-asserted converts a fail-open footgun into a verified control.

**Related:** **#101** (this story); **D028** (DB-free snapshot + content-hash ETag the cache/purge model rests on); **D030** (redistributable-only, reconfirmed in the hosted context); **D031** (`/v1` + the `Cache-Control`/ETag contract emitted locally so the CDN step is config); **D032** (cloud-agnostic image + Cloud Run target this realizes); **D033** (slim image + import-graph invariant the middleware must not break); ROADMAP Open Question #3 (hosting half).

## D035: The Cloudflare front is a Worker, not Origin/Transform/Cache Rules (free-plan reality)

**Date:** 2026-07-25
**Context:** D034 specified the Cloudflare front as zone Rules — an **Origin Rule "Host Header Override"** (so Cloud Run's Host-routed `run.app` front end accepts the request), a **Transform Rule** to inject the origin secret, and a **Cache Rule** for the edge TTL. During provisioning (#101) the free Cloudflare plan turned out to **paywall Origin Rules "Host Header Override"** — and without it a proxied `CNAME api → run.app` returns a **Google 404**, because Cloud Run's front end routes by the HTTP `Host` header, which Cloudflare forwards as `api.<domain>` (unknown to Cloud Run).

**Decision:** Front Cloud Run with a **Cloudflare Worker** (`usvote-api-proxy`, bound as a Custom Domain on `api.<domain>`) instead of zone Rules. The Worker: (1) rebuilds the request against the `run.app` URL so the outbound Host is `run.app` (fixes the 404); (2) injects the `X-Usvote-Origin-Secret` header from a Worker **secret binding** (replaces the Transform Rule); (3) caches `GET /v1` 200s via the **Cache API** with a long `s-maxage` edge hold + moderate browser `max-age` (replaces the Cache Rule). Rate limiting + Bot Fight Mode stay zone-level WAF features (the Worker does not rate-limit). This **supersedes D034's Cloudflare *mechanism* only** — D034's *intent* is unchanged and fully preserved: origin-locked (`run.app/v1` → 403, Cloudflare → 200), version-based edge caching, purge-on-deploy (`purge_everything` clears the Worker's `caches.default`), scale-to-zero. The deploy workflow (`deploy.yml`) is unaffected — its post-deploy 403/200 smoke and cache purge work identically against the Worker.

**Also recorded here:** the origin secret must be stored **without a trailing newline**. `openssl rand -hex 32 | gcloud secrets versions add` stores the `\n`, which Cloud Run injects, so the lock 403s (the Worker's clean header value ≠ stored `value + \n`). Use `printf '%s' "$(openssl rand -hex 32)"`.

**Related:** **D034** (the deploy decision whose Cloudflare mechanism this revises), **#101**, `docs/deploy-cloud-run.md` (§4 + §7 updated), `.github/workflows/deploy.yml` (unchanged). Live at `https://api.us-presidential-election-center.org`.

---

## D036: The Archives HTML corpus lives outside the tree, mirrors the UCSB corpus, and is guarded for completeness

**Date:** 2026-07-26 (#89)

**Context:** Refreshing the SQLite snapshot that serves the public API (D034) meant rebuilding the
warehouse, and rebuilding the warehouse re-scraped ~49 archives.gov pages every time. The
capability to avoid that already existed but was unreachable: `run_ec_pipeline` and
`run_warehouse` both accept a `fetch` seam, and `__main__` never passed one. Unlike UCSB, Archives
data is **public domain**, so D022's licensing prohibition does not apply and committing the
corpus into the repo was genuinely available.

**Decision:**

1. **Stored outside the tree** (owner's call, 2026-07-26), at `USVOTE_EC_HTML_DIR`, alongside
   `ucsb_raw/` — *not* committed. The reason differs from UCSB's: UCSB is **forced** out of the
   tree by D022 licensing; EC is a **deliberate choice** for public-domain data. The benefit is a
   uniform rule ("raw source HTML lives outside the tree, full stop") with no per-source exception
   to remember. The accepted cost is that the network-free-CI benefit #89 originally claimed is
   **unreachable, not deferred** — CI has no corpus, so the all-years parser regression is a
   local-only test that skips when the variable is unset, exactly like UCSB's `TestRealCorpus`.
2. **Layout mirrors the UCSB corpus exactly** — `<year>.html`, `_index_results.html`, and a
   `manifest.json` whose per-entry keys are `bytes`/`file`/`http_status`/`sha256`/`timestamp`/`url`.
   This required a **second reader**: `fetch_from_dir` resolves URLs through `_snapshot_filename`
   to `www_archives_gov_electoral_college_1824.html`, the naming the committed `tests/fixtures/`
   pages use and must keep. The two readers coexist as they already do on the UCSB side.
3. **The corpus is optional and auto-detected, but verified before use.** Skipping UCSB merely
   builds without an optional control; swapping the EC fetch source changes where the *spine's*
   data comes from, so a detected corpus is checked complete first. A **set-but-broken**
   `USVOTE_EC_HTML_DIR` is an error, never a silent fallback to live scraping — the whole point is
   that an operator who asked for an offline rebuild does not silently get 50 live requests.
4. **The index is re-fetched every run.** Year URLs are enumerated *from* the saved index, so
   skipping it made a stale corpus permanently unrepairable: it could never discover a
   newly-published election, and the completeness guard failed forever while prescribing the very
   command that did nothing. Skipping a *year page* additionally requires a matching 200 manifest
   entry, so a corpus copied without its manifest repairs itself instead of bricking.
5. **Two completeness guards, because a frozen corpus makes an existing silent-drop hazard
   likelier.** `scrape_raw_election_tables` iterates the links found in the index and only warns
   about years it does not *recognize* — so a year that is requested but absent from a stale index
   was never fetched and never reported, the build exited 0 one year short, and
   `assert_state_count_by_year` could not see it (it iterates the years that *are* present). That
   partial warehouse feeds the public API snapshot. `scrape.assert_corpus_covers_years` is the
   corpus-side precondition; `pipeline._assert_years_scraped` is the backstop covering the **live**
   path too. Neither intersects with `ec_ingest_years()`, so an explicitly requested out-of-scope
   year still fails loudly (the `usvote.years` contract).

**Rationale:** The corpus is a *cache of immutable historical fact*, not a source of truth — the
warehouse remains that. What makes it safe to build on is that every way it can be wrong (stale,
partial, manifest-less, redirected, corrupt JSON) fails loudly at a named boundary rather than
silently producing a short warehouse.

**Action required:** The **live** scrape path (`fetch_url`) still sends no User-Agent and no crawl
delay, while `archives.gov/robots.txt` asks for `Crawl-delay: 10` and the new snapshot driver
honors both. Bringing the live path up to the same posture would make a cold `--replace` ~8.5
minutes for anyone without a corpus — a real behavior change, so it is tracked as its own issue
rather than smuggled into #89.

**Acknowledged residual (added after the post-implementation architect pass, 2026-07-26):**
The guards close **presence** divergence — a year missing from the corpus, the index, or the
manifest fails loudly. They do **not** close **content** divergence:

- an Archives **in-place correction** to a page that is present and 200 is never noticed, because
  a year page on disk is not re-fetched; the old bytes are replayed forever, and
- a year file corrupted **after** it was saved passes the presence guard, because the `sha256` the
  manifest records is written but never read back.

Both are low-likelihood and cheap to close (a `--refresh` flag that re-fetches all and diffs the
recorded hashes; verify-on-read in `fetch_from_corpus`), and both are filed as follow-ups rather
than fixed here. Until then, "a corpus-backed rebuild equals a live-scraped one, or fails loudly"
holds for *presence* only — which is the property the silent-partial-warehouse hazard needed, but
it is not the whole claim, and this paragraph exists so the gap is not mistaken for coverage.

---

## D037: The hybrid is the average of a candidate's EC-vote share and PV share; highest average wins

**Date:** 2026-07-28

**Context:** E7 (Milestone 3) must compute the project's third method of determining a winner — the
**hybrid**, Fred's original contribution — but the roadmap named it in one line and never scoped the
formula, the computation's home, or how one computation serves both the analysis surface and the
public (redistributable) surface. E6's EC↔PV join views (`ec_pv_preferred`, `ec_pv_redistributable`,
D026) have shipped and are the substrate E7 reads.

**Decision:** `hybrid_score = (ec_share_hybrid + pv_share) / 2` — for each candidate in an election,
average their share of the electoral votes with their share of the national popular vote; the highest
average wins. The EC share is deliberately **split in two**: `ec_share_full` (policy-invariant, the
**only** input to `ec_determinative`) and `ec_share_hybrid` (policy-selected, feeds `hybrid_score`
only) — so no coverage policy can ever manufacture or destroy an EC majority. The computation lands as
**`src/usvote/hybrid.py`**, a top-level EC-domain module (sibling of `join.py`, D015/D027), a **pure
computation parameterized by which resolved join view it reads** ("two views, one builder", D026): over
`ec_pv_preferred` it emits `hybrid_preferred` (analysis, full history); over `ec_pv_redistributable`
it emits `hybrid_redistributable` (API, MIT-only). Margins are **percentage-point** top-2 gaps only.
The deliverable is computed data + validated logic, not charts (D001/D011). **Roll-up ownership (OQ4,
resolved by the architect):** the shared national-aggregation derivation is single-sourced **now** —
the primitive is extracted into `usvote/hybrid.py` and `snapshot.build_national_rollup`
(`snapshot.py:203`) calls it, touching neither the snapshot's source view, public columns, nor
`SNAPSHOT_SCHEMA_VERSION`; the two roll-up **tables** stay separate for MVP (D029).

**Rationale:**
- Splitting the EC share is the load-bearing safety property: a coverage-restricted share must never
  be able to push a candidate over 0.5 and assert a constitutional majority that never existed (the
  1824 hazard). Keeping `ec_share_full` policy-invariant makes that structurally impossible.
- Parameterizing one builder by view reuses the exact shape `join.py` already proves, and guarantees
  the public surface is computed by the same code as the analysis surface — no divergence.
- Single-sourcing the national roll-up now (not "reconcile later") prevents two hand-written copies of
  a subtle dedup (per-state max-then-sum, `min_count=1`) from drifting once #102 puts both under one
  public artifact.

**Intent (Fred — drives the design, not over-formalized per D011):** the hybrid exists to circumvent
the House choosing the President when no candidate wins an EC majority — "let the people decide when
the EC is very close." So "no EC majority" is a first-class expected outcome (`ec_determinative =
false`), not an error; and a hybrid is computed for **every** in-scope year (D038), never withheld on
partial PV coverage.

---

## D038: The hybrid is computed for every in-scope year and flagged with `pv_coverage`; denominator policy (b) is settled

**Date:** 2026-07-28

**Context:** The hybrid needs a *national* PV total, which is only strictly apples-to-apples where
every state that cast electoral votes also held a popular vote. For partial-PV years — those with a
`legislature_chosen` state that cast EC votes but never held a popular vote (D024) — the EC and PV
shares are computed over different-sized electorates. Three treatments were on the table: **(a)**
withhold the hybrid for such years; **(b)** compute with the mismatched denominators and flag via
`pv_coverage`; **(c)** restrict both shares to the popular-vote-holding states so the denominators
match.

**Decision:** Rule (a) is **rejected** — it would suppress the House-contingent, no-EC-majority
elections (including 1824) the hybrid exists to speak to. E7 **always computes a hybrid** and flags
coverage via `pv_coverage` (D024 §8, the EV-weighted share of the year's electoral votes cast by
`popular_vote` states). The denominator policy is **settled: (b)** (Fred, 2026-07-28) — compute with
the mismatched denominators (EC over all EC-casting states, PV over the PV states), flagged by
`pv_coverage < 1.0`. Rule (c) is **not shipped**; the `apply_coverage_policy` seam keeps it a
swappable one-line policy at zero cost, but (b) is the only configured rule and applies globally to
every affected year. An explanatory note (E7-S6) ships with any surface exposing a partial-coverage
hybrid.

**Rationale:**
- Fred's words: *"I vote for b. Simpler and sticks more closely to the historical record for ec, so
  as not to cause as much confusion, just needs an explanatory footnote or similar."* (b) reports the
  national picture as it existed with an honest coverage caveat, rather than silently re-scoping the
  EC electorate.
- Keeping the policy factored (even though only (b) ships) costs nothing and leaves (c) available if
  the future explorer wants a same-electorate view.
- **1824 rationale (verified):** Jackson led both the EC (99 of 261 cast, 131 needed) and the PV
  (~151k vs ~113k) with a majority of neither; the House elected Adams (`took_office = Adams`,
  `president_electoral_rank == 1 = Jackson`). The hybrid returns **Jackson** under both (b) and (c),
  so the pick moves the **margin, not the winner** — a calibration question, not a correctness one
  (1824 → Jackson is pinned as a test fixture). `ec_determinative` and `pv_coverage` are **orthogonal**
  (both populated for 1824).

Extends D005/D024.

---

## D039: The #102 read seam is `hybrid_redistributable` (+ `hybrid_summary`), materialized by `usvote/snapshot.py`

**Date:** 2026-07-28

**Context:** #102 (E8-S8) adds the hybrid/flip/margin fields to the public API but was filed before E7
was scoped; its implementation note said only "reads E7's output wherever E7 materializes it;
coordinate the read seam." E7 must decide that seam.

**Decision:** E7 exposes **`hybrid_redistributable`** (+ its per-election `hybrid_summary`) — resolved
warehouse views alongside the join views, rebuilt by `warehouse.rebuild_views`. #102 materializes them
into the SQLite snapshot in `usvote/snapshot.py` (the same module that already materializes
`ec_pv_redistributable`), minting the public `candidate_slug` and dropping `candidate_id` there (D006),
exactly as it does for `ec_pv` today. The redistributable hybrid views wrap the **independently
defined** redistributable join view (`WHERE redistributable`, D017), so **no UCSB-derived number can
structurally reach the public surface** (extends D030). Because that surface is MIT-only 1976–2024
where every state holds a popular vote, `apply_coverage_policy` **degrades to identity** on it
(`ec_share_hybrid == ec_share_full`, `pv_coverage == 1.0`), so `hybrid_redistributable` is **provably
policy-invariant** and #102 is unblocked regardless of the D038 machinery. **#102 must bump
`SNAPSHOT_SCHEMA_VERSION`** (`snapshot_schema.py:21`): the content hash covers only the `ec_pv` data
rows, so a roll-up/shape change is invisible to it and the version must be moved manually or consumers
will not see the new shape. Per the resolved OQ4, #102's `build_national_rollup` becomes a **reader**
of E7's single-sourced national derivation (D037), not a parallel one.

**Rationale:**
- Reusing the existing snapshot materialization path keeps E7's views warehouse-internal (carrying the
  internal `candidate_id`, no public-id leak) and makes the hybrid fields a straight materialization
  onto the existing `national_rollup` table (or a sibling `hybrid_rollup` — architect's call).
- The structural redistributable-only property (independent view definition) is stronger than a data
  filter and matches D030's day-one guarantee.
- The schema-version bump is easy to miss precisely because the hash does not cover roll-up shape;
  recording it here makes the obligation explicit.

The E9 mart may later slot in behind the same seam but is not a dependency.

---

## D040: #70 is folded into E7 and re-labeled in place (`epic:hybrid`), not re-filed

**Date:** 2026-07-28

**Context:** #70 ("Quantify MIT vs. UCSB PV discrepancies across the 1976–2024 overlap") was filed
2026-07-13 under `epic:pv-join` (#63), before the E6 join views existed; its body refers to them
speculatively. It is E7's empirical trust prerequisite (the benign-seam evidence behind cross-1976
margin/flip trends). It is referenced by number in D017's action items and calibrates D017 layer 3.

**Decision:** **Re-label #70 in place** — retitle unchanged, swap `epic:pv-join` → `epic:hybrid`, keep
`research` + `priority:medium`, keep the issue number and its existing AC, repoint the body's
`**Epic:** #63` line to the E7 epic (#120). **Do not close-and-refile.** Amend its AC to reflect that
E6 has shipped: compute the MIT−UCSB delta directly off the shipped `dwh.pv_votes` union / `pv_ucsb` /
`pv_redistributable` views (not a throwaway re-extract), and flow the finding into **D017 layer 3 +
E7's margin/flip benign-seam caveat** (not "the E6 join design", now shipped). It is distinct from
E7-S6 (the coverage/denominator explanatory artifact) and must not be merged with it.

**Rationale:** A relabel preserves the reference graph (D017's action items, the issue's history) at
zero cost; a fresh number would orphan those references. The AC amendments only update stale
forward-references now that the relations #70 measures have shipped — the **finding** remains the
deliverable.

---

## D041: The EC is determinative only on a strict majority of the appointed electoral allotment (`ec_share_full > 0.5`)

**Date:** 2026-07-28

**Context:** The hybrid's flip logic needs a precise rule for when the EC "determines" an election.
Fred's principle: use the most historically accurate vote that actually elected the president, "not a
simplification on our part," and the EC is determinative only if the leader has "50% or more" of the
electoral votes. A prior architect pass raised a "cast vs appointed" concern — claiming the formula's
denominator was cast-basis while the 12th Amendment's bar is "appointed" — and proposed treating the
divergence as a documented simplification.

**Decision:** Implement a **strict majority: `ec_determinative = true` iff `ec_share_full(ec_winner) >
0.5`**; otherwise `false` (no EC majority — the hybrid's motivating case). An exact 50/50 tie is
treated as the **same branch** as no-majority (not a tie to break), because "≥ 50%" names two winners
at the boundary and is ill-defined there. `ec_determinative` reads **only** `ec_share_full`
(policy-invariant, D037). **The majority basis is the appointed allotment — settled and
constitutionally correct.** `ec_denominator` = Σ `total_electoral_votes` (each state counted once) is
the **appointed** electoral total, exactly the 12th Amendment's "majority of the whole number of
Electors **appointed**," while the numerator (`president_electoral_votes`) is the electoral votes
actually **cast**. The earlier "cast vs appointed" concern was a **misreading** of
`total_electoral_votes` and is resolved, not carried as open.

**Rationale:**
- Verified in code: `total_electoral_votes` is each state's **allotment**, not votes cast.
  `docs/corrections.md` is explicit for the 2000 DC abstention — the allotment
  (`total_electoral_votes=3`) is preserved, with the 1-vote gap tracked separately in
  `ELECTORAL_VOTE_SHORTFALLS` / `_expected_shortfall`, and `assert_row_votes_sum_to_total` checking
  candidate votes == total − shortfall. So `ec_denominator` is an **appointed** denominator and the
  numerator is **cast** — precisely the 12th Amendment's formulation. 2000 is Bush **271 of 538
  appointed**, clearing an appointed-basis threshold of **270** — not the **269** a cast-basis
  threshold (537 ÷ 2, rounded up) would have set. The contrast is between the two *thresholds*, not
  between two tallies of Bush's votes: Bush cast 271 either way (271 + Gore's 266 = 537 cast, of 538
  appointed). Matches the historical record Fred asked for.
- **Derived requirement:** because shortfalls are real, Σ `president_electoral_votes` can be **less**
  than `ec_denominator`, so candidate EC shares in such a year sum to slightly **under** 1.0. That is
  correct, not a bug — validation must assert shares sum to **≤ 1.0**, never == 1.0, with 2000 (537
  cast of 538 appointed) pinned as the fixture.
- A strict `> 0.5` resolves the boundary cleanly; treating an exact tie as "the EC did not settle it"
  is exactly the condition the hybrid exists to address.

`ec_determinative` is a first-class, populated output; contingent / no-majority elections (1824) are
**flagged and computed**, with the who-takes-office legal treatment left to the D010/D011 future
workstream.

---

## D042: D039's "policy-invariant redistributable surface" premise is false; #102 is unblocked by configuration, not by invariance

**Date:** 2026-07-31

**Context:** D039 (2026-07-28) settled #102's read seam and justified it, in part, with this claim:

> Because that surface is MIT-only 1976–2024 where every state holds a popular vote,
> `apply_coverage_policy` **degrades to identity** on it (`ec_share_hybrid == ec_share_full`,
> `pv_coverage == 1.0`), so `hybrid_redistributable` is **provably policy-invariant** and #102 is
> unblocked regardless of the D038 machinery.

#122 (E7-S3) built the (c) branch that premise was about, and found it does not hold. Raised by the
`/code-review` gate on PR #128: the correction had landed only in a module docstring and a test
docstring, so a reader planning #102/#124 off the decision record would still get the falsified claim.

**Decision:** The **conclusion stands — #102 is unblocked — but the mechanism is different**, and the
D039 sentence above is superseded by this entry (the log is append-only; D039 is not edited).

1. **The premise is false in two independent ways.** (i) `dwh.pv_state_status` carries **no MIT rows
   at all** — only UCSB calls `load_pv_status` — so `build_hybrid_from_db`, which correctly scopes the
   roster read to the sources present in the chosen view (#126), scopes `ec_pv_redistributable` to
   `{"MIT"}` and matches nothing. `pv_coverage` is therefore **NULL for every year** on that surface,
   1976–2024 included, not `1.0`. That gap is now **#127**. (ii) Even setting the roster aside, "the
   two policies agree" would not follow from an empty restricted set: (b) keeps the full EC share
   while (c) restricts to nothing and returns NULL, so today the two policies **diverge** on the
   public surface rather than coincide.
2. **What actually unblocks #102** is that **(b) is the only configured rule**. `policy` defaults to
   (b) everywhere, and no production call site passes one — enforced by an AST-matching test
   (`test_nothing_configures_a_policy_other_than_b`) that flags a `COVERAGE_POLICY_*` reference, an
   aliased import of one, or a `policy=` keyword on any of the three functions that take one. The
   guarantee is *configuration*, checkable and enforced, rather than a *numerical identity* that
   happened not to be true.
3. **The invariance claim is still true where it was really about the policy function**: (b) and (c)
   coincide **exactly on any full-coverage year**, on any surface. That is surface-independent and is
   pinned by `test_a_full_coverage_year_makes_the_two_policies_identical`. Once #127 lands, 1976+ on
   the redistributable surface becomes fully covered and D039's original sentence becomes true for
   the reason it stated — at which point it is a fact about the data, not a structural guarantee.
4. **Consequence for #124:** materialize `hybrid_redistributable` from the default policy and do not
   thread a policy argument into `warehouse.py`. **#127 blocks #124's public surface** — without it
   the materialized `pv_coverage` column ships all-NULL.

**Rationale:**
- A decision record whose stated justification is known-false is worse than one that is silent: the
  next reader plans against it. Recording the correction as its own entry keeps the append-only
  guarantee (C1) while making the superseding relationship explicit at both ends.
- Preferring an enforced configuration invariant over a numerical coincidence is the more durable
  guarantee anyway — it survives #127 changing the data underneath it, and it fails loud in CI.
- The general lesson is the one #121's `took_office` fixture and this story's fabricated `source="mit"`
  roster row both taught: a claim about live warehouse shape needs checking **against the warehouse**,
  not against a fixture that models what we assumed it contains.

---

## D043: 1868/1872 counting anomalies are a per-`(year, state, candidate)` `count_status` on `dwh.votes`, not a choice between totals rows

**Date:** 2026-08-06

**Context:** #57 (ingest the gated Reconstruction years) named its own blocker as a modeling
question: *"decide how the model represents the contested/uncounted Georgia votes and the dual
'excluding/including' totals — likely a small modeling decision (which total is authoritative for
the votes fact)."* Drafting blog post 3 forced it, because the post cannot describe how the record
handles 1868 without the record having decided.

The source shapes, from the committed fixtures:

- **1868** (`www_archives_gov_electoral_college_1868.html`) ends with **two totals rows** —
  `Totals (excluding Georgia's votes) 285` and `Totals (including Georgia's votes) 294` — and marks
  neither authoritative. The note: *"The electoral votes of Georgia were contested and the Senate and
  the House of Representatives could not agree whether to accept – and count – them or not."*
  Georgia's 9 appear parenthesized, `(9)`, in Seymour's column. Mississippi, Texas, and Virginia
  carry a dash in the allotment column itself — not readmitted, no electors appointed.
- **1872** (`..._1872.html`) totals **352**, with Grant 286 + Others 63 = **349** counted for
  president. Note 1: Greeley's 3 votes *"were not counted"* by House resolution. Note 3: *"Arkansas
  and Louisiana were unable to certify their election results and did not submit any electoral votes
  to be counted"* — 6 and 8 respectively, so 352 + 14 = the 366 electors the states were entitled to.

**Decision:** Model the *count* as a status carried by the vote rows. Do **not** resolve 1868 by
picking a totals row.

1. **The appointed denominator is never an editorial choice.** The 12th Amendment's denominator is
   "the whole number of Electors **appointed**" (D041/D037/A). 1868 Georgia's nine electors *were*
   appointed — undisputed; the open question was only whether their **votes counted**. So 1868's
   `ec_denominator` is **294**, and that follows from the existing rule rather than from taking a
   side in the congressional dispute. The 285-vs-294 question is not a denominator question at all.
2. **1872's denominator is 366, not the Archives' printed 352.** Arkansas and Louisiana appointed
   electors; their returns were never accepted into the count. That is materially different from
   1868's Mississippi/Texas/Virginia, which appointed **none** (no readmitted government to do it)
   and therefore genuinely contribute 0. Keeping those two situations distinct requires AR/LA in the
   appointed total, flagged at the count. This **diverges from the Archives' own totals row** and so
   ships as a documented correction (constant + test + `docs/corrections.md` row), like every other
   spine anomaly.
3. **`count_status` is a three-value enum on `dwh.votes`, plus a free-text reason** in the source's
   own words: `counted` (default) / `not_counted` (settled — Congress decided *no*) / `disputed`
   (unresolved — Congress decided *nothing*). This mirrors `pv_status` + `note` and its
   CHECK-built-from-a-value-tuple pattern (`usvote/pv/status.py`, D024 §4) so the enum has one
   definition. Assignments: 1868 Georgia → `disputed`; 1872 Georgia's 3 Greeley votes,
   1872 Arkansas, 1872 Louisiana → `not_counted`.
4. **The grain is `(year, state, candidate)` — a column on the fact, not a sibling roster.** 1872
   Georgia is the proof: of its 11 votes, Greeley's 3 were rejected while B. Gratz Brown's 6 and
   Jenkins's 2 were counted. Status varies *within* a state, so the `pv_state_status` shape (a
   `(year, state)` roster) cannot express it. Because `dwh.votes` is already dense and rectangular
   (`assert_rectangular_state_grain`), "complete rather than exceptions-only" (D024 §3) comes free —
   every row carries a status and there is no second table to keep in sync.
5. **`disputed` is not the `unknown` bucket D024 §4 forbids.** `unknown` means *we do not know what
   happened*; `disputed` means *we know exactly what happened — the Senate and House deadlocked and
   never resolved it*. That is a recorded fact about the world, not a gap in our knowledge, and every
   such row carries the Archives' sentence saying so. The no-`unknown` prohibition stands unamended.
6. **Two mechanisms stay separate because they encode two different failures.**
   `ELECTORAL_VOTE_SHORTFALLS` means *votes never cast* (appointed > cast: 1832 Maryland's two
   electors in ill health, 2000 DC's protest abstention). `count_status` means *cast, then not
   counted* (cast > counted: 1868, 1872). Consequently `assert_row_votes_sum_to_total` is
   **unchanged** and passes for 1872 Georgia — 6 + 2 + 3 = 11 = the allotment — because rejected
   votes remain *rows*, merely flagged. No Reconstruction entries leak into the shortfall constant.
7. **Nothing downstream flips.** Grant is 214/294 = 0.728 in 1868 and 286/366 = 0.781 in 1872, so
   `ec_determinative` is `true` under every reading of either year; no outcome depends on this
   choice. Both years are pre-1976, so the D028 snapshot and the public API are unaffected.
   Surfacing `count_status` through `EC_PV_COLUMNS`/the snapshot is **deferred** until a public
   surface actually covers these years.

**Rationale:**
- The series' thesis (post 2, D024) is that a record must hold *why* a number is absent, and that the
  failure mode is a structure forced to answer a question its source left open. 1868 is that case in
  its purest form: the official record prints two totals and declines to choose. A schema that
  collapses them answers Congress's question by accident, in whichever direction the parser leaned.
- Splitting "appointed" from "counted" costs nothing here and is the same two-numbers-kept-apart move
  that already earned its keep in D041 (appointed denominator vs cast numerator). 1872 simply shows
  the ladder has a third rung: **366 appointed → 352 submitted → 349 counted**.
- A boolean `contested` was the first proposal and is not enough: it cannot distinguish *Congress
  decided no* (1872) from *Congress never decided* (1868), which is precisely the distinction the
  years exist to teach.
- Choosing 366 over the Archives' 352 accepts a documented divergence from the source in exchange for
  keeping "appointed no electors" and "appointed electors whose votes were not counted" as separate
  facts. Collapsing them would reintroduce the missing-vs-zero conflation at the state level.

**Action required:**
- #57: implement `count_status` + reason, the 366/294 denominators, and the four flagged rows; add
  the 1872 AR/LA denominator divergence to `docs/corrections.md`; drop 1868/1872 from
  `UNSUPPORTED_EC_YEARS` and update the gate test. Downstream UCSB roster effects are already
  enumerated in #57 and unchanged by this entry.
- Blog post 3 states this handling as shipped-by-decision; if #57 lands differently, the post is the
  thing that has to change.

## D044: 1868's two totals rows are resolved by the source's own allotment sum, not a curated literal

**Date:** 2026-08-09

**Context:** #143 (the first of #57's two per-year slices) ingests 1868 and carries the shared
`count_status` DDL. D043 settled the *modeling* — a three-value status on the fact — but left three
implementation questions the code had to answer, and one of them is a place where a parser can
silently take a side in a constitutional dispute.

The 1868 Archives page (`tests/fixtures/www_archives_gov_electoral_college_1868.html`) ends with
**two** totals rows — `Totals (excluding Georgia's votes) 285 / 214 / 71` and `Totals (including
Georgia's votes) 294 / 214 / 80` — and marks neither authoritative. Everything downstream of the
parser treats `state == "Totals"` as one row per year (`_add_electoral_rank` ranks off it,
`assert_totals_equal_state_sum` compares against it, `assert_state_count_by_year` counts it), so
both cannot survive. The parser's exact `{"Total", "Totals"}` match recognised *neither*, which
would have loaded the year with no totals row at all.

**Decision:**

1. **The surviving totals row is the one whose `total_electoral_votes` equals the sum of that
   page's own per-state allotments** — a rule *derived from the source*, not a curated per-year
   literal, and not an editorial choice between two readings. Verified against the fixture's own
   tokens: its 37 state rows sum to **294 / Grant 214 / Seymour 80**, matching the *including*
   row exactly, while the *excluding* row disagrees with the very state rows printed above it and
   would fail `assert_totals_equal_state_sum`. This re-derives D043 §1's 294 from the data rather
   than inheriting it from D043's prose, which is what AC 4 of #143 demanded (D043 §6 had already
   been found wrong once). The rule compares **allotments** on both sides, never the per-candidate
   vote columns: 1832's totals row carries 288 *appointed* while only 286 were *cast*, and the
   allotment comparison is what keeps `ELECTORAL_VOTE_SHORTFALLS` years unaffected. Zero or several
   reconciling rows **raise** — the parser never guesses, because guessing wrong answers Congress's
   question by accident. Totals-label matching becomes a **prefix** match to recognise qualified
   labels; no US state name begins with "Total".
2. **The enum lives in a new stdlib-only top-level module, `usvote/count_status.py`.** It has two
   callers that must not depend on each other — `usvote/transform.py` *assigns* the values,
   `usvote/load.py` builds the `CHECK` from them. Putting the tuple in `transform` would point the
   DDL builder at the pandas transform module; putting it in `load` would drag psycopg2 into the
   transform import chain. This is the shape `usvote/years.py` and `usvote/pv/status.py` already
   have, so `count_status.py` joins the `years.py` family of pure EC-domain top-level modules
   (D027's taxonomy) rather than being an ad-hoc placement.
3. **The columns are `count_status` + `count_status_reason`**, not `pv_status`'s `note` spelling.
   A deliberate, minor divergence from D043 §3's phrasing-by-analogy: `note` on a wide fact table
   does not say what it is a note *about*. Unlike `pv_state_status.note` (verbatim UCSB prose,
   `redistributable=false`), this column holds the **Archives' own sentence** — a US Government
   work, so it carries no redistribution restriction. `count_status` is `NOT NULL` with **no
   `DEFAULT`**: the transform supplies a value on every row, so the column is complete rather than
   exceptions-only (D024 §3 applied to the fact) and a null can never stand in for "presumably
   fine". A biconditional assert (`assert_count_status_reasons`) requires a reason on every flagged
   row and forbids one on a `counted` row.
4. **Aggregate (`is_total`) rows are never flagged.** 1868 Seymour's national 80 includes Georgia's
   disputed 9, and one enum value cannot say "80, of which 9 disputed". D043 §4 fixes the grain at
   `(year, state, candidate)`; the state rows carry the truth and the aggregate's disputed-ness is
   derivable from them. Asserted by a test rather than left emergent, because propagating `disputed`
   upward is a defensible-looking change that would quietly over-claim.
5. **No migration story.** The `dwh` schema is only ever created fresh (`create_table` /
   `--replace`), so adding two columns needs a rebuild, not an `ALTER`.
6. **The `(N)` relaxation carries a reciprocal guard.** Reading a parenthesized cell as a
   number is a *global* loosening — before this, every `(N)` raised `ParseError` — so the
   parser now **reports** each parenthesized cell (`ParsedTable2.contested_cells`) and
   `transform.assert_contested_cells_catalogued` requires every one to have a
   `COUNT_STATUS_OVERRIDES` entry. Without it, a parenthesized cell in a year with no
   catalog entry would load as an ordinary `counted` vote with every sum validator
   passing, and 41 of the 50 in-scope years have no committed fixture, so a re-scrape or
   an Archives edit is a live path. `_add_count_status`'s own guard runs catalog → data;
   this is data → catalog, and it is modelled on `apply_other_candidates`, which raises
   the same way for an unregistered "Other(s)" column. (Found by the `/code-review` gate,
   not by the plan.)

**Rationale:**
- D043's own argument is that a structure must not answer a question its source left open. A parser
  that picked a totals row by position — or by a literal someone typed once — would do exactly that,
  in whichever direction it leaned. Deriving the choice from the allotment sum means the source
  answers it, and means the rule degrades to a **loud error** rather than to a stale constant when a
  future page does something new.
- The allotment basis is not a new principle: it is D041's "whole number of Electors **appointed**",
  already load-bearing for `ec_denominator`. 1868's nine Georgia electors were appointed beyond
  dispute — only whether their votes *counted* was open — so 294 follows from the existing rule and
  the 285-vs-294 question was never a denominator question at all (D043 §1).
- Catalogue-early paid off. The four 1868 `PV_ABSENCE_CATALOG` rows were curated in #140 while the
  year was still gated, with public-domain citations; admitting them here required **no new
  research**, only lifting `UNSUPPORTED_EC_YEARS` and bumping `CURATED_YEAR_COUNT` 49 → 50. The
  import-time scope pin is what forced that to be a deliberate act instead of an accident.
- Nothing under `usvote/ucsb/` changed. Its scope derives from `ec_ingest_years()` (D024 §6), so
  lifting the gate moved its consumed `UCSB_NONPARTICIPATING_STATES` from 11 to 14 and its roster's
  `legislature_chosen` from 17 to 18 with no edit in that package — the self-healing property the
  derivation was built for, now observed rather than promised.

**Action required:**
- **#144 (1872)** rebases on this. It ships the second and third `count_status` values in anger
  (`not_counted` for Georgia's 3 Greeley votes and for Arkansas/Louisiana), the 366 denominator, and
  the correction to D043 §6's worked arithmetic — which is wrong against the 1872 fixture: the
  rejected Greeley votes are **not rows in the table at all** (Greeley's column reads `-`, the
  president-side Others cell reads 8), so they must be *synthesized* before they can be flagged.
  That correction is #144's to append, not this entry's.
- **#139** should note a coupling the plan initially mis-stated: the API snapshot is unaffected by
  1868 because `snapshot._covered_years` is the MIT window, **not** because the year is excluded —
  1868 rows *do* enter `ec_pv_redistributable`. #139 is the story that widens the covered window, so
  it is the one that must decide what `count_status` does on a public surface (D043 §7 defers the
  surfacing until then, and that deferral now expires in #139).

## D045: 1872's 17 rejected electoral votes are synthesized from prose; the denominator is 366, not the Archives' 352

**Date:** 2026-08-10
**Issue:** #144 (split from #57) · **Corrects:** D043 §6 · **Builds on:** D043, D044

**Context:**

D043 §6 asserted that `assert_row_votes_sum_to_total` was "**unchanged** and passes for 1872 Georgia
— 6 + 2 + 3 = 11 = the allotment — because rejected votes remain *rows*, merely flagged."

Verified against `tests/fixtures/www_archives_gov_electoral_college_1872.html` at plan time, **that
is wrong**. Georgia's row reads `['Georgia 4', '11', '-', '-', '8', '-', '5', '6']`: Greeley's
president column is `-` and the president-side Others cell is 8 (Brown 6 + Jenkins 2). The three
rejected Greeley votes **are not in the table at all** — they exist only in Table 2's note 4. The
president side therefore sums to 8 against an allotment of 11, and D043 §6's arithmetic holds only
*after* a synthesis step D043 did not anticipate.

Re-verifying the rest of D043's prose, as that issue instructed, found the same pattern twice more:

- **The 366 denominator is right, and its basis was under-stated.** The Archives totals row prints
  352, which is the sum of the *submitting* states' allotments. Arkansas (6) and Louisiana (8)
  appointed their full complement and print `-` only because their returns were refused.
- **D043 §3's "Arkansas and Louisiana get `not_counted`" is right for a reason D043 did not give.**
  The Archives note says only that the two states "did not submit any electoral votes to be
  counted", which reads as an allotment-only gap with no recipient — and modelling it that way would
  have kept Grant's national row at the familiar 286. The primary record says otherwise: both
  states' electors met and cast **for Grant**, and the *returns* were rejected.

**Decision:**

1. **Three new correction mechanisms in `usvote/transform.py`**, each provenance-carrying, applied
   inside `_votes_matrix` before `assert_row_votes_sum_to_total` so the source's own arithmetic is
   what checks them:
   - `UNPRINTED_ELECTORAL_VOTES` — votes the source documents in prose but omits from its table.
     Keyed `(year, state, canonical candidate name)`, the **`COUNT_STATUS_OVERRIDES` grain (D043
     §4)**, deliberately *not* the parsed `col_ind`: the Others pass renumbers those columns, so a
     positional key would drift while its twin count_status entry — addressing the same cell — stayed
     correct, and the two would disagree with the row still reading as ordinary. The column index is
     resolved from the name at application time, so a name matching no column raises.
   - `APPOINTED_ELECTORS_NOT_IN_TABLE` — allotments the source prints as `-` for a state that did
     appoint electors. It moves the **denominator**, not a candidate's votes, which is why it is a
     separate constant.
   - `OTHER_CANDIDATES_1872` / `OTHER_VOTES_1872` — no new mechanism, the existing aggregate-column
     split, but the widest instance in the corpus: four recipients (Brown 18, Hendricks 42, Jenkins
     2, Davis 1).
2. **The totals row is recomputed from its state rows** for every column and for the allotment, so
   366 is derived rather than entered — D044 §2's discipline, extended to the denominator.
3. **`UNSUPPORTED_EC_YEARS` becomes empty.** The EC spine is complete, 1824–2024. The constant is
   **retained, not deleted**: it is the single gate on both sources (D024 §6) and the documented seam
   for the deferred pre-12th-Amendment era (D010).
4. **1872 is reviewed for popular-vote absences and has none**, which is a finding rather than a
   silence. `CURATED_YEAR_COUNT` 50 → 51. **What corroborates that is the UCSB cross-source control
   test, not the EC spine** (corrected at code review, before merge): `assert_catalog_matches_spine`
   only forces an entry for a state that appointed *no* electors, and restoring AR/LA's allotments
   leaves 1872 with no such state — so that check inspects nothing there and passes trivially. It is
   blind to `legislature_chosen` absences in any case, since those states appointed electors (18 of
   the catalog's 32 entries). The real check skips in CI (D022) and is a local merge precondition.

**Sources (all public domain; the citation discipline `usvote/pv/absences.py` established):**
- **CRS Report RL30769**, *Electoral Vote Counts in Congress: Survey of Certain Congressional
  Practices* (Maskell, Halstead, Welborn & Burkes, 2000-12-13) — a US Government work. Records the
  announced **whole number of 366** electors with **349 counted**, and 17 rejected: Georgia 3
  (Greeley, who had died), Arkansas 6 (the certified persons "were not the persons elected as
  electors"; returns "not certified according to law"), Louisiana 8 (no lawful canvass).
- **H. Misc. Doc. No. 13, 44th Cong., 2d Sess. (1877)**, *Counting Electoral Votes: Proceedings and
  Debates of Congress Relating to Counting the Electoral Votes for President and Vice-President of
  the United States*, printed by order of the House — for the AR/LA **recipient**, which the
  Archives page does not name: "the votes of Arkansas, 6, and Louisiana, 8, cast for U. S. Grant".
- **Apportionment Act of 1872**, 17 Stat. 28 — the independent structural check: 37 states × 2
  senators + 292 representatives = 366; Arkansas 4 + 2 = 6; Louisiana 6 + 2 = 8.
- The per-state Others split and Georgia's recipients come from the **Archives page's own** Table 2
  notes 1 and 4–10; every figure reproduces the parsed Others column per state and each recipient's
  national total. No external source is needed for that half.

**Rationale:**
- The issue instructed that D043's worked numbers be treated as claims to re-verify rather than
  settled inputs, because one of them had already proved wrong. Doing so found a second loose clause
  (§3's AR/LA reasoning) that a narrower reading would have missed — and reversed a design that was
  about to record a defensible-but-false model of what happened in those two states.
- Keeping `APPOINTED_ELECTORS_NOT_IN_TABLE` separate from `UNPRINTED_ELECTORAL_VOTES` despite their
  numbers coinciding (6 and 8 in both) avoids baking a **coincidence** into the schema: the identity
  holds only because every appointed elector in those states cast for one candidate and all were
  rejected. It is also cross-checked for free — `assert_row_votes_sum_to_total` requires each row's
  cast votes to equal its allotment, so an appointed 6 against an unprinted 5 raises.
- `ELECTORAL_VOTE_SHORTFALLS` is **untouched**. Its meaning is votes *never cast*; 1872's were cast
  and then refused. The two mechanisms stay disjoint exactly as `usvote/count_status.py` claims, and
  1872 acquires no shortfall entry.
- 1868 and 1872 must not be conflated even though both print `-` allotments. 1868's
  Mississippi/Texas/Virginia had no readmitted government and appointed nobody — genuine zeros
  (D043 §2). A test asserts the two behave differently.

**Action required:**
- Nothing outstanding for this entry. The `count_status` **public surfacing** decision is D046/D047.

## D046: `dwh.votes` carries both a cast and a counted electoral-vote measure, and counted decides who won

**Date:** 2026-08-10
**Issue:** #144 · **Builds on:** D041, D043, D044, D045 · **Decided by:** Fred, at the #144 plan gate

**Context:**

Synthesizing 1872's 17 rejected votes (D045) forced a question #143 had left implicit. With the
rejected votes present as rows, Grant's national `president_electoral_votes` reads **300**, not the
familiar 286 — because the fact records what electors *cast*, and `assert_totals_equal_state_sum`
requires the totals row to equal the sum of the state rows.

Checking rather than assuming showed the warehouse had **no counted-only total anywhere**:
`national_electoral_votes` is an unfiltered window `SUM` (`join.py`), and `count_status` is absent
from `EC_PV_COLUMNS`, so the join views, `usvote/hybrid.py` and the API could not express "counted
only" at all. #143 had therefore already shipped 1868 with Seymour at **80**, nine of which were
never counted, and nothing downstream could say so.

1872 makes three different totals all true at once, and one measure cannot carry them:

| | appointed | cast | counted |
|---|---|---|---|
| **1872 national** | 366 | 366 | 349 |
| Grant | — | 300 | 286 |
| Greeley | — | 3 | 0 |
| **1868 national** | 294 | 294 | 285 |
| Seymour | — | 80 | **71** |

**Decision:**

1. **`dwh.votes` carries both measures.** `president_electoral_votes` is unchanged and means **cast**;
   `president_electoral_votes_counted` is new and means **entered the final national count**. The
   column name lives in the stdlib-only `usvote/count_status.py` for the same reason the enum does
   (D044): `transform` derives it, `load` builds its DDL, `join` sums it, and none may depend on the
   others.
2. **The counted rule is strict:** `disputed` is excluded alongside `not_counted`, because Georgia's
   nine votes in 1868 were never counted by anyone — the two chambers deadlocked. A pleasing
   consequence: **both** of the Archives' printed 1868 totals rows are now reproducible, 294 as cast
   and 285 as counted, where D044 could only select one.
3. **The measure is derived by two rules, and that is deliberate.** State rows take the row rule
   (cast when `counted`, else 0). `is_total` rows take the **sum over their year's state rows** — the
   row rule is *wrong* for them, since aggregates are never flagged (D044) and would hand back the
   cast value. This is exactly the fact D044 recorded that one enum value could not express.
4. **Counted decides who won.** `president_electoral_rank` (and the `took_office` derived from it)
   and `hybrid.ec_share_full` / `ec_determinative` all move to the counted basis. The denominator
   stays the **appointed** allotment (D041), so `ec_share_full` is now literally the 12th Amendment's
   test — votes *counted* over electors *appointed*. 1872 reads Grant at 286/366 = 0.781 against the
   184-of-366 threshold Congress actually announced.
5. **Three measures, one ladder: appointed ≥ cast ≥ counted**, with a documented gap at each step —
   `ELECTORAL_VOTE_SHORTFALLS` opens the first (appointed, never cast) and `count_status` the second
   (cast, never counted).

**Rationale:**
- The alternative — keep the fact at what Congress counted and correct only the denominator — would
  have kept Grant at the familiar 286 but left the 17 cast votes and their recipients out of the
  warehouse entirely, needing a new 17-vote row-sum exemption and leaving `not_counted` with **zero
  instances** in the corpus. That is the mechanism D043 built, unexercised.
- Storing rather than deriving-at-the-view is what the two-rule derivation buys: on a state row the
  value is redundant, but on an `is_total` row it is the only place the counted total exists.
- **Rank and `ec_share_full` had to switch together.** `assert_ec_winner_matches_rank` compares
  `argmax(ec_share_full)` against `president_electoral_rank == 1`; had only one moved, 1872 alone
  would have fired it. The co-switch is mandatory, not incidental.
- **No outcome changes, and that is provable without running anything** (architect, #144): only 1868
  and 1872 have `counted ≠ cast`, and in both the EC winner is Grant, **whose votes were entirely
  counted** — so the winner's `ec_share_full` is identical on either basis and the argmax cannot
  reorder. What *does* change is 1868 Seymour's `ec_share_full` (80/294 = 0.272 → 71/294 = 0.241).
  His `hybrid_score` does **not** move: 1868 is pre-1976, so `pv_share` and the hybrid are NULL.
- Because `counted ≤ cast ≤ appointed`, `assert_ec_shares_le_one` is **strictly safer** under the new
  basis: a smaller numerator can only shrink a share, never manufacture a majority. D041's safety
  property is strengthened rather than threatened.
- Policy (c)'s `_restricted_ec_numerator` moved to the counted measure too. A coverage policy chooses
  which *states* count toward a share, never which *basis*; leaving it on cast would have made (b)
  and (c) disagree in 1872 for a reason unrelated to coverage. Numerically immaterial today — both
  anomaly years have full popular-vote coverage — but the inconsistency would have been invisible.

**Action required:**
- **#139** owns the public surfacing (D047).

## D047: `count_status` and the counted measure will be surfaced publicly; the API plumbing is #139's

**Date:** 2026-08-10
**Issue:** #144 · **Supersedes:** D043 §7 · **Builds on:** D028, D030, D046

**Context:**

D043 §7 deferred the question of whether `count_status` should reach a public surface "until a public
surface actually covers these years". #139 is that surface — it widens the API's covered window back
to 1824 — so the deferral has expired and #144 is where the call is recorded.

**Decision:**

1. **Yes, both `count_status` and `president_electoral_votes_counted` are surfaced publicly.** An API
   that reports Grant at 300 electoral votes in 1872 with no way to see that 14 were refused is worse
   than one that omits the year: the number looks ordinary and contradicts every reference the reader
   can check.
2. **The plumbing is #139's, not #144's.** `usvote/join.py` gains **two** columns in `EC_PV_COLUMNS`
   here — the per-row `president_electoral_votes_counted` and the national
   `national_counted_electoral_votes` — because the analysis surface needs both for D046: coverage
   policy (c) re-sums the measure over a *restricted* state set, which a national total cannot give
   it. `snapshot_schema.DATA_COLUMNS` and the API models are untouched.
   **Both are appended, never inserted**, and that is a hard rule rather than a style note:
   PostgreSQL's `CREATE OR REPLACE VIEW` can only add trailing columns, so a mid-list insert makes
   `rebuild_views` fail against every warehouse whose views already exist. #144 shipped exactly that
   bug into review — it passed all 987 offline tests, because the pandas oracle builds any order —
   and it is now pinned by a test.
3. **Leaving them out of `DATA_COLUMNS` is safe, and was verified rather than assumed.**
   `DATA_COLUMNS` is an **independent explicit tuple** that `snapshot.py` projects with
   `[list(DATA_COLUMNS)]`; the only test coupling the two runs `DATA_COLUMNS → API model`, never
   `EC_PV_COLUMNS → DATA_COLUMNS`. So an added join-view column does not propagate to the snapshot,
   the content hash, or the served payload.

**Rationale:**
- Splitting the decision from its plumbing keeps #144 to one coherent slice (ingest 1872 + model the
  two measures) while giving #139 a settled answer to build against instead of a re-litigation.
- The containment property is what makes the split honest. Had `DATA_COLUMNS` been derived from
  `EC_PV_COLUMNS`, adding a column here would have silently changed the public payload and the
  snapshot version — a D028/D030 surprise. It is not, and a test proves the direction.

**Action required:**
- **#139** threads both columns through `snapshot.py` → the API models, and decides their public
  field names. One thing it should not re-derive: `national_counted_electoral_votes` is **never
  NULL** (an int at state grain, unlike PV), so it needs none of the `_INTEGER_COLUMNS`/`_to_int64`
  NULL handling the PV columns require.
- **Blog Post 3** (`social/drafts/2026-08-05-it-takes-270-but-270-of-what.md`) describes this model in
  the present tense and cites #57 as the record. Per D043's action item it is **the post that
  changes** where it diverges from shipped behaviour — in particular it must not describe 1872's
  electoral totals without saying which basis it means.

## D048: the public surface widens to 1824, and it carries a second provenance

**Date:** 2026-08-10
**Issue:** #139 (E8-S9) · **Implements:** #134 option 2 · **Builds on:** D024, D028, D030,
D041, D046 · **Discharges:** D047's action item

**Context:**

The public API covered **13 of 51** in-scope elections. `ec_pv_redistributable` is EC-left and
already carried every EC state row from 1824 on; `snapshot.build_snapshot` filtered the rows
without popular votes away. So 38 elections — including every year the blog series' historical
posts turn on — were unreachable on the artifact those posts point readers at, and 1824 or 1872
returned a **404**: a coverage gap rendered as a nonexistence, which is the missing-vs-zero
error the series exists to describe, committed by the series' own evidence.

**Decision:**

1. **The served window is the full EC span, 1824–2024**; the redistributable popular vote keeps
   its own narrower window. `SnapshotMeta` carries **both** (`year_min`/`year_max` and
   `pv_year_min`/`pv_year_max`), so coverage is *stated* rather than inferred from a field of
   nulls. 1,734 rows / 25 candidates → **5,623 rows / 96 candidates**.
2. **Every fact row carries a `pv_status`, `NOT NULL`.** Widening without it would have shipped
   ~3,900 bare NULL popular votes, conflating "no popular vote was ever held here" with "no
   source reaches this far back" — the exact error this project describes. 1860 South Carolina
   (`legislature_chosen`) and 1860 New York (`popular_vote`) both show a null popular vote, and
   the two nulls now mean different things.
3. **The classifications are derived from the in-repo catalog, never from `dwh.pv_state_status`**
   (#134 option (C), built in #140). Membership comes from the EC spine; the 32 catalogued
   absences supply the two absence statuses; `popular_vote` is the residual. **The warehouse
   roster is not read at all**, so no UCSB-provenanced value is on the public path and D030 stays
   structural rather than becoming an authorized editorial crossing. UCSB's roster is the
   cross-source *control* that validates ours — never an input to it — and the property is
   **proved, not grepped**: `usvote.snapshot` imports cleanly in a subprocess where
   `usvote.ucsb` is unimportable.
4. **`count_status` and both counted measures are surfaced** (D047's plumbing). Without them the
   API would report Grant at 300 in 1872 with no way to see that 14 votes were refused — a
   number contradicting every reference a reader can check. `count_status_reason` is the one
   free-text column that ships, and it ships **because it is Archives prose** (a U.S. Government
   work, 17 U.S.C. § 105) where `pv_state_status.note` is UCSB's. The build pins every served
   reason to the sentences in `COUNT_STATUS_OVERRIDES` — but that is a **containment** check,
   not a provenance one, and the distinction matters: it catches a reason arriving from anywhere
   other than the curated map (a hand-edited warehouse, a migration, a future second writer),
   while the map itself is exactly where a new correction is added. So unlike `pv_status` —
   whose enum is closed in a module no correction workflow touches — the thing keeping
   non-public-domain text off this column is **review of the catalog**, where each entry carries
   its Archives URL in a comment. A first draft of this entry claimed the guard made the
   provenance structural; it does not, and the honest close is to make the citation
   machine-checkable in `usvote/transform.py` (a per-entry source field asserted to be an
   `archives.gov` URL). Recorded as a known residual rather than asserted away.
5. **`national_rollup` gains the appointed denominator.** A counted total is not checkable
   without one: 1872 is Grant **286 of 366**, and 1824 is the **261** the contingent election
   turns on. Delegated to `hybrid.ec_denominator_by_year`, because the obvious re-derivation
   multiplies each state's allotment by the candidate count.
6. **Provenance is heterogeneous.** `snapshot_meta` gains `ec_source` / `ec_license` (NARA /
   US-PD) beside the PV pair, which keep their unprefixed names for compatibility. Recorded in
   the *artifact*, not hardcoded in the serving layer, so the advertised source cannot drift from
   the one that was built. `redistributable_note` names both sources with their windows, and
   OpenAPI's single `info.license` slot now advertises the **EC** license — it covers every row,
   where CC0 covers only the popular-vote window.
7. **A scoped warehouse can no longer build a snapshot.** The roster derives over the full
   `ec_ingest_years()` span and raises if the warehouse is short a year. This **retires the
   scoped-subset promise** `SnapshotMeta`'s docstring made, deliberately and in the same change.
8. **`SNAPSHOT_SCHEMA_VERSION` 1 → 2.** The content hash covers only `ec_pv` data rows, so a
   shape or roll-up-derivation change is invisible to it; the version must move by hand.

**Rationale:**
- The widening is *one deleted filter* at the fact level. Almost all the work is the honesty
  scaffolding around it — which is the right ratio for a public artifact whose selling point is
  "check the claim yourself".
- **Catalogue-early paid off twice.** #140 curated the absences while 1868 was still gated; #144
  settled the surfacing question. This issue therefore needed no new historical research and no
  re-litigation, only plumbing.
- The rights argument is now *demonstrated* rather than asserted. Fred's own test — "could this
  value have been obtained from a different source?" — is answered by 32 cited rows that are that
  other source.
- Two guards look redundant and are not. The pre-window PV guard's unique catch is a **fabricated
  zero** (a `min_count=1` regression turning an all-null year into `0`), not laundered UCSB —
  `assert_redistributable_only` already fires on that. And its floor is a **constant**: the
  obvious "lowest year with any PV" spelling is vacuous under exactly the failure it exists to
  catch, since repointing the build at `ec_pv_preferred` slides the observed floor down with the
  bad rows.
- No outcome changes for 1976–2024. 2000 still reads Bush 271 / rank 1 / took office against
  Gore's larger popular vote — the thesis year is untouched.

**Action required:**
- **The deploy is sequenced, not done.** The widened snapshot must reach production by the D034/
  D035 path (rebuild → GCS → hash-tagged image → Cloudflare purge), and the schema bump means the
  **image and snapshot cut over together**. #139 stays open with that as its sole remaining item.
- The **local Archives corpus does not exist on this machine**, so the D034 zero-network build
  path is unavailable; run `python -m usvote corpus` before the deploy rebuild.
- **#102 / E8-S8** inherits `MIT_PV_YEAR_MIN` and the pre-window guard for `pv_share` /
  `hybrid_score`. It should also resolve `pv_coverage` to **the in-repo catalog**, which is now
  the public roster of record — `usvote.hybrid` still reads the UCSB-inclusive
  `dwh.pv_state_status`, and publishing a coverage figure derived from data D030 excludes would
  undo point 3.
- **#130 guardrail G5** ("reproducible from the public API") becomes keepable pre-1976; amend it.
- The **2028 `LATEST_ELECTION_YEAR` bump will fail the snapshot build** until the new year is
  reviewed and added to the absence catalog. That is the designed behaviour, recorded here so it
  is recognized as the feature it is rather than treated as a regression.

---

## D049: `tooling/` joins mypy's scope when the publish path lands there

**Date:** 2026-08-12
**Issue:** #132 (E11) · **Builds on:** #152's `tooling/` test coverage

**Context:**

`[tool.mypy] files` was `["src", "tests"]`, chosen when `tooling/` held nothing — the scripts
there are not package modules, nothing imports them by name, and `usvote` is what ships. #132
puts `tooling/publish-to-pages.py` in that directory: the code that decides which bytes reach a
public website, whose whole design is a set of fail-closed conditions. #152 had already put
`tooling/render-og-card.py` under test for the same reason (it decides what every published share
card looks like).

The pre-#132 state was the worst of both: `tests/unit/test_og_card_render.py` imports the renderer
**by path**, so mypy checked the call sites in the test and never the definitions in the script.
The issue asked for a deliberate decision either way rather than an inherited default.

**Decision:**

`files = ["src", "tests", "tooling"]`. The cost was measured, not estimated: the two new scripts
were clean, and widening surfaced exactly two findings, both in the pre-existing renderer —
`Image.LANCZOS` (an untyped int the Pillow stubs don't expose; swapped for the identical-valued
`Image.Resampling.LANCZOS`) and `sys.exit(render(...))`, where `render` returns `None`, so the
call forwarded nothing and only read as if it did. Both fixed here; all three cards re-render
byte-identical afterwards.

**Rationale:**

- **Scope should follow consequence, not packaging.** "Not importable, therefore unchecked" was a
  reasonable default when `tooling/` was empty and is the wrong one now that the directory decides
  what reaches a public site and a public timeline. Nothing about `usvote` being the shipped
  artifact makes a bad `og_card_source` resolution cheaper.
- **The measurement is the argument.** Two findings across three scripts is a small enough bill
  that deferring would have been a choice to keep a known gap.
- **The ongoing cost is one rule:** a new `tooling/` script must carry annotations
  (`disallow_untyped_defs` reaches it now). That is the same bar `src/` and `tests/` already meet.
- **What this does *not* do:** ruff already covered `tooling/` (`extend-exclude` lists only
  notebooks), and pytest's `testpaths = ["tests"]` is unchanged — the ported tests live in
  `tests/unit/`, not beside the scripts as they do upstream, so they are collected by the existing
  configuration rather than a second one.

**Noted, deliberately not done here:** `scripts/` stays outside the scope, and by this entry's own
"scope should follow consequence" reasoning it has a claim —
`scripts/make_placeholder_snapshot.py` is load-bearing for CI's `docker-build` job. It is left out
because the widening was scoped to the directory #132 touches and its cost was measured there;
extending to a second directory on the same PR would be an unmeasured guess. Worth revisiting on
the next change that lands in `scripts/`.

---

## D050: the hybrid views materialize policy (b) only, with the pandas builders kept as the tested oracle

**Date:** 2026-08-22 (corrected 2026-09-11 — see the correction under the third consequence)

**Context:** #124 (E7-S5) had to expose `usvote/hybrid.py`'s computation as warehouse views —
the read seam D039 settled for #102. The module had shipped **no SQL by design** (D037 note,
architect ruling 2026-07-28) precisely so that this story could translate it, and it was written
to make that translation mechanical: every step relationally expressible, the winner kept
separable from the tie check because a view cannot `raise`.

**Decision:**

1. **Four views, two per surface.** `hybrid_preferred` / `hybrid_redistributable` at the
   per-`(year, candidate)` grain and `hybrid_summary_preferred` /
   `hybrid_summary_redistributable` at the per-`(year)` grain, all from one parameterized builder
   pair, created by `usvote.hybrid.create_hybrid_views` and rebuilt by `warehouse.rebuild_views`
   as a third step after `create_ec_pv_views`. D039 named the seam
   "`hybrid_redistributable` (+ its per-election `hybrid_summary`)" without pinning the summary's
   spelling; #124's AC requires **one per surface**, and a single `hybrid_summary` cannot be both,
   so the surface is carried in the name.
2. **The SQL implements coverage policy (b) only.** (c) stays reachable from Python alone. This is
   a property, not a limitation: it is what makes the public surface's denominator treatment
   *fixed* rather than configurable, which is what #102 relies on (D038/D042).
3. **The pandas builders become the tested oracle, not a second implementation.** The house
   dual-expression pattern of `join.py` and `pv/views.py`: the SQL string drives the live view and
   is unit-tested for shape; `build_hybrid_frame` / `build_hybrid_summary` are re-run against
   frames read back from the live views by an integration test.
4. **The view-creation preconditions are the existing guards, and their limit is stated rather
   than papered over.** (Plus one guard at the *input* grain — see the fan-out note below.) `create_hybrid_views` calls `build_hybrid_from_db` per surface first, so
   the shares-≤-1, tie, rank-agreement and roster-disagreement checks all run over the live join
   view — as `build_hybrid_from_db` promised #124 would inherit. But those validate the **pandas**
   side, so a SQL/oracle drift passes every one of them. The differential integration test is the
   only thing that covers it, and it is deliberately **not** gated on any corpus so it runs on any
   integration box.
5. **`pv_coverage`'s two nulls keep two spellings in SQL.**
   `CASE WHEN NOT EXISTS (SELECT 1 FROM roster r2 WHERE r2.year = a.year) THEN NULL ELSE
   coalesce(sum(...) FILTER (...), 0) END`. A bare `FILTER` sum returns NULL both for a year the
   roster does not reach (coverage *unknown*) and for a year it reaches with no popular-vote
   state (a real `0`), and collapsing those is exactly what D024's no-`unknown` design exists to
   prevent.

   **Correction (code review, same PR): the reach test is `EXISTS` over the roster, not `count()`
   over the joined rows.** This entry first wrote it as
   `CASE WHEN count(pv_status) = 0 THEN NULL …`, which asks a subtly different question — whether
   the roster carries the year *for a state the EC spine has that year* — where the pandas oracle
   asks whether the roster carries the year at all (`roster_years = set(resolved["year"])`). The
   two agree only while D024 §6 keeps both derived from one spine; where they part, one side
   reports a known `0.0` and the other an unknown NULL, which is the very distinction this column
   exists to preserve. `tests/unit/test_hybrid.py::TestCoverageNullEncoding
   ::test_the_roster_reach_test_matches_the_oracle_s_own` now pins the `EXISTS` form and asserts
   the `count(...)` form is absent.
6. **`party` is resolved by `min`, not required constant — a finding from the live corpus.** The
   first version of the carried-column guard required every rolled-up column to be constant within
   `(year, candidate_id)` and **failed the real two-source build**: MIT writes `REPUBLICAN` /
   `DEMOCRAT` (its `party_simplified`) while UCSB writes `Republican` / `Democratic`, and
   `pv_preferred` resolves the 1976–2024 overlap **per key, not per year** (D017), so a getter
   MIT's D019 filter drops in one state keeps its UCSB spelling there. One party, two spellings.
   `roll_up_national`'s pandas `first` would pick by row order — not merely different from the
   SQL but non-deterministic — so `party` leaves the constancy guard and is resolved with `min`,
   which is stable under row order. Deliberately not "the plurality party", which would make a
   candidate's displayed label depend on vote counts. `roll_up_national` itself is **untouched**,
   so the snapshot's `national_rollup` (D029/D037/F) and its content hash are unaffected.

   **Correction (code review, same PR): `min` is only the same pick on both sides under a
   byte-ordered collation.** This entry first claimed the two were "spelled identically in pandas
   and in SQL". That is false. Python's `min` compares codepoints; Postgres `min(text)` compares
   under the database collation, and on the usual `en_US.UTF-8` it returns `Republican` where
   Python returns `REPUBLICAN` — a disagreement on precisely the mixed-spelling case the
   resolution exists for, and one no offline test could see. The SQL therefore emits
   `min(party COLLATE "C")`. `min(candidate)` needs no cast: `assert_carried_columns_constant`
   proves it constant within the group, and `min` over one distinct value is
   collation-independent. The differential test was seeding a single party spelling everywhere,
   which is why it passed; it now seeds MIT's `REPUBLICAN` against UCSB's `Republican` on one
   candidate-year, and fails without the cast.

7. **The output-grain fan-out guards are a contract check, not a live tripwire, and say so.**
   Both frames `assert_no_fan_out` inspects are group-by outputs, so duplicate keys are
   impossible by construction; the guard is there against a future builder that stops
   aggregating. It notably does **not** catch the failure it is naturally read as catching — a
   raw `dwh.pv_votes` union leaking into the join view still collapses to one row per key here
   and surfaces as a *doubled* `national_pv_votes` (the denominator is protected by the
   per-`(year, state)` `max`). That is caught at the grain where it is expressible:
   `create_hybrid_views` runs `usvote.join.assert_no_fan_out` on the input join frame. An
   earlier docstring claimed the coverage this one disclaims (code review).

**Consequences:**

- **A breaking column change to a per-candidate view now needs a `DROP ... CASCADE` migration.**
  `hybrid_summary_*` depends on `hybrid_*`, so the D047 append-only rule that governs
  `EC_PV_COLUMNS` now binds `HYBRID_CANDIDATE_COLUMNS` and `HYBRID_SUMMARY_COLUMNS` too — with a
  second view on top, `CREATE OR REPLACE VIEW` has less room than it does for `ec_pv`. Both
  tuples now carry hand-written literal order pins (`HYBRID_CANDIDATE_COLUMNS` gained one here;
  the gap was recorded as a follow-up after #123).
- **AC-6's real-data assertions only ever run on a machine with all three corpora.** The gated
  test pins the 2000/2016 flips against real national figures, the twelve partial-coverage years
  from `docs/pv-coverage.md`, and 1824 under both policies — and skips in CI. Running it is a
  merge precondition, on the same footing as `TestRealCorpus` (D022).
- **2000's hybrid does not follow its popular vote, and that is now pinned.** On real national
  denominators Nader's votes dilute Gore's PV share (Bush 0.4908 to Gore 0.4887), so
  `hybrid_flip` is `false` in 2000 even though `pv_flip` is `true` — the opposite of what #123's
  two-way unit fixture shows, which is why that fixture deliberately declined to assert it.

  **Correction (2026-09-11, #191): the outcome and the figures above are right; the stated cause
  is false.** Nader's votes are not why the hybrid stays with Bush. **Bush's electoral margin is
  simply wider than Gore's popular-vote margin**, and the hybrid — an average of the two ratios —
  follows the wider of the two (under the conditions set out below). The shipped `hybrid_summary`
  gives 2000 as `ec_margin = 0.9294 pp`, `pv_margin = 0.5113 pp` and `hybrid_margin = 0.2090 pp` —
  the hybrid margin being half the gap between the other two. Gore's margin would have to
  **exceed 0.9294 pp** to take the hybrid, and no renormalization of the denominator gets it
  there: dropping *every* third-party vote raises both candidates' shares and moves the
  popular-vote margin only to 0.5322 pp, leaving the hybrid with Bush at 0.50053 to 0.49854.

  **Why the dilution story fails, and what that does not prove** (Fred, 2026-09-11). It fails on
  **magnitude**, and not narrowly. A popular-vote-only third party — Nader in 2000, who won no
  electors and so carries no candidate row under D007 — reaches the popular-vote half only through
  its denominator, where it scales **both** majors' shares by the same `1 - t` (its share of the
  vote). That much *is* structural: scaling is order-preserving, so it can never change **who**
  leads the popular vote, only by how much. Removing every third-party vote multiplies the margin
  by `1 / (1 - t)`, lifting Gore's 0.5113 pp to just 0.5322 pp — short of Bush's 0.9294 pp
  electoral margin by a factor of about 1.75. Closing that gap would have taken third parties at
  something like **45%** of the popular vote, at which point they would not be third parties. And
  the spoiler move of *denying* a majority has no analogue here: the hybrid has no majority to
  deny, only a highest average.

  **What this does not say is that no third-party counterfactual could move 2000's hybrid.** Two
  would. Had Nader's voters chosen Gore instead, 441,464 of them suffice — the hybrid goes to Gore
  with the Electoral College **untouched**, because that moves the popular-vote *numerator* rather
  than the denominator. And had a third party taken electors, or had Florida's 25 gone the other
  way, `ec_share` moves and the hybrid goes to Gore 0.5119 to 0.4675. Both are claims about **where
  votes would otherwise have gone** — counterfactuals about voters, which this project's data
  cannot settle. D050 claimed something narrower, and false: that Nader's votes, *by sitting in the
  national denominator*, are what kept the hybrid with Bush.

  **The relation, and the three conditions it actually needs.** Write it as
  `hybrid_margin = |ec_margin - pv_margin| / 2`. It holds when **all three** of the following are
  true, and it is worth stating them because the obvious reading of the first is that it is the
  only one. (Every figure below is rounded for reading. The relation holds in the shipped data to
  within floating-point rounding — the 2000 and 2016 residuals are ~1e-15 — and will not always
  reproduce digit-for-digit from rounded values, so `->` below is "gives", not decimal equality.)

  1. **The two leaders differ** — an EC/PV flip. All three margins are **unsigned** top-2 gaps
     (`hybrid._margin`, `src/usvote/hybrid.py:913`, returns the top-2 gap in percentage points,
     `(top1 - top2) * 100`, over scores sorted descending), so the *subtraction* arises only
     because the leaders differ. Where one candidate
     leads both measures the margins **add**: 2020 is `(13.7546 + 4.4489) / 2 -> 9.1018`,
     1984 `(95.1673 + 18.2256) / 2 -> 56.6965`.
  2. **The same two candidates are the top two on all three measures.** A flip fixes only rank 1
     on two of them. Where a third candidate takes rank 2 on one measure the arithmetic no longer
     closes: A (ec .50, pv .30), B (ec .10, pv .40), C (ec .40, pv .30) is a flip with both margins
     at 10 pp, so the relation predicts 0, while the hybrid's own top two are A and C at 5 pp.
     2016 satisfies this despite five faithless-elector rows carrying electoral votes and no
     popular vote, because those rows never reach rank 2 on either measure: `14.3123` against
     `2.0971` -> `6.1076`.
  3. **Coverage policy (b).** `hybrid_score` reads the policy-selected `ec_share_hybrid` while
     `ec_margin` reads the policy-invariant `ec_share_full`, and under (b) — the shipped default,
     and all these views materialize — the two are equal (`apply_coverage_policy`,
     `src/usvote/hybrid.py:680`, whose docstring states it). Under (c) they part, so the hybrid
     margin moves while the other two stay pinned: on real 1824 figures, **8.09 pp** under (b)
     against **14.69 pp** under (c) (`docs/pv-coverage.md`). The same divergence is pinned on the
     unit fixture — whose numbers are its own, 0.0828 against 0.1488 as ratios — by
     `tests/unit/test_hybrid.py::TestCoveragePolicySwitch::test_1824_same_winner_but_the_margin_nearly_doubles`.

  Condition 3 is why this is a note on *this* decision rather than a general property of the
  measure. None of it changes a number above: 2000 satisfies all three.

  The original bullet is left above as written; this correction is what is authoritative on the
  cause.

---

## D051: the D017 layer-3 overlap tolerance is a three-part rule at three grains, calibrated from #70

**Date:** 2026-08-23
**Context:** D017 §3 made the 1976–2024 MIT/UCSB overlap a **validation gate** — "disagreements
beyond a tolerance are flagged with provenance, not silently resolved" — but named no tolerance and
shipped no implementation, deferring both to a research task (#70). That task landed in PR #168:
[`research-pv-overlap.md`](research-pv-overlap.md) differences the two D017 single-source views
(`dwh.pv_redistributable`, `dwh.pv_ucsb`) at the `(year, state, candidate)` cell grain, at the
national roll-up grain, and at the national **margin** grain, and recommends thresholds in its §6.
It also returned the verdict D017 §3 was waiting on — **the benign-seam assumption is CONFIRMED**
(annotated onto D017 above). This entry **adopts** §6's thresholds so the gate has a decision to be
implemented from, rather than an implementation issue citing a research spike directly. The spike
deliberately declined to author this itself: `decisions.md` is append-only, so adopting a
freshly-derived number is a human-authorized act, not a side effect of measuring it.
**Decision:** Three thresholds at three grains. **Not one relative ceiling** — see the rationale.

| # | Gate | Grain | Threshold | Observed 2026-08-22 | Catches |
|---|------|-------|-----------|---------------------|---------|
| 1 | Exact-match-rate floor | cell | **≥ 90% overall**, and **≥ 80% in any single year** | 93.44% overall; worst year 84.31% (1976) | many cells drifting slightly — a methodology step |
| 2 | Per-cell relative ceiling | cell | **flag at 1%** (→ the D005 reliability list), **fail at 15%** | 7 of 87 divergent cells flag; 2 above 2%, 1 above 5%, **none above 10%** | one blown cell — a parse or unit regression |
| 3 | Margin difference | national, in **pp** | **≤ 0.25 pp** | max **0.0337 pp** | the grain E7's published outputs actually depend on |

**Thresholds 1 and 2 are the D017 layer-3 gate proper** and run at the cell grain over the PV
union. **Their relative delta has a basis, and the measure is asymmetric, so it is part of the
decision and not an implementation detail:** `relpct = |MIT − UCSB| ÷ UCSB × 100` — **UCSB is the
denominator** (research §2). #167 implements against that definition; read as `÷ MIT` or `÷ mean`
the 1% and 15% lines are different lines. **Threshold 3 is an E7 trustworthiness check** and belongs with the hybrid computation, not
with the union — it is stated here because it is the threshold on the quantity D017's benign-seam
caveat actually blesses.

**Threshold 3 presupposes a denominator, and the denominator is D017's, not a choice:** the
national margin is computed on **each source's own provided state-total column**
(`Σ_states max(state_total_votes)`, what `usvote/hybrid.py::roll_up_national` computes as
`national_pv_denominator`), **never a re-sum of candidate rows**.

**Rationale:**
- **Why not a single number.** With 93.44% of cells *exactly* equal, the failure that matters is
  not one blown cell but many cells drifting slightly — a methodology step, which is precisely what
  D017 §3 exists to detect. Any per-cell ceiling loose enough to tolerate real canvass revisions
  passes that regression while the exact-match rate collapses. Threshold 1 is the instrument for
  it; threshold 2 cannot be.
- **Why 2 fails at 15% and not 10%.** No divergent cell exceeds 10% today and one exceeds 5%, so a
  10% line sits close enough to live data to redden on an ordinary canvass revision. 15% still
  catches an order-of-magnitude error, which is what a hard fail should be for. (The exact observed
  maximum is deliberately not recorded — it is a **reconstruction vector**; see the licensing
  bullet below for what that means and where the test lives.)
- **Why 1's per-year floor is the tight one, on purpose.** 80% sits **4.3 points** under 1976's
  observed 84.31%. In *points* that is not the table's smallest gap — the overall floor's is 3.44
  — but points are the wrong unit for comparing floors over populations two orders of magnitude
  apart. In **cells** the per-year floor allows ~20 divergent cells of a year's 102 against 16
  observed in 1976, about **4 cells of slack**; the overall floor allows ~133 of 1326 against 87
  observed, about **46**. A single state-year canvass revision in a bad year could approach the
  first and could not come near the second. That is deliberate: the per-year floor is the instrument for exactly the
  *localized* regression that would move one year, so slack defeats it. **Expect this to be the
  first threshold to need review.**
- **Why 3 is in percentage points.** That is the unit the claim is made in. 0.25 pp sits ~2× below
  the smallest actual margin *in the measured window* (0.5113 pp), so within that range a passing
  gate leaves no margin close enough to flip. It is **not a guarantee on unseen data**: a future
  election decided by 0.2 pp would pass this gate and could still be source-sensitive.
- **Why the roll-up grain is deliberately not gated.** Every national roll-up row lands under
  0.15%, tighter than the cell grain, so thresholds 1 and 2 dominate it. A fourth threshold would
  fire only where one of those already had.
- **The denominator rule above is empirically vindicated, not stylistic.** D017's benign-seam
  caveat predicted in the abstract that re-summing candidate rows would make margins sensitive to
  each source's minor-candidate coverage (D007 scopes candidates to EC-getters, so a re-sum differs
  systematically between sources). #70 **hit it in practice**: an early draft re-summed, and its
  1992 margin read **6.96 pp** against the universally published ~5.6-pp Clinton–Bush margin — a
  reader's first sanity check, failed. Recomputing on the provided denominator moved the maximum
  cross-source delta 0.0498 → **0.0337 pp** and the safety ratio 10.7× → **15.2×**: the verdict
  came back **stronger**, not weaker. Threshold 3's number is only meaningful on that denominator.
  **Each ratio is taken within its own basis, and both halves move** — the re-sum basis also reads
  2000's margin as 0.5322 pp, so 0.5322 ÷ 0.0498 = 10.7, while the provided basis gives
  0.5113 ÷ 0.0337 = 15.2. Dividing the *published* 0.5113 by the *re-sum* 0.0498 mixes the two and
  reproduces neither.
  *(Those three figures — 6.96 pp, 0.0498, 10.7× — are published here for the first time rather
  than reused from the finding, so the §2 test below was applied to each rather than assumed:
  6.96 pp is a **MIT-only** quantity — Clinton minus Bush over a re-sum of MIT's own candidate
  rows — computed directly from the CC0 CSV, which also reproduces the 0.5322 pp figure above.
  It is **not**
  reproducible from research §8's recipe, which builds the full warehouse and states that UCSB is
  required, nor from the shipped `research-pv-overlap.sql`, which emits only the provided-denominator
  margin. The other two are cross-source **ratios**, the class §2 blesses and of which §5.2 already
  publishes thirteen.)*
- **The published figures here are aggregates, and that is a licensing constraint, not a style
  choice.** UCSB is `redistributable=false` (D016) and this repository is public, so committing a
  UCSB `(year, state, candidate)` value **is** redistribution. **D022 is the byte-grain rule** (no
  UCSB HTML is ever committed); the **individual-record** grain and the operative test are authored
  in [research §2](research-pv-overlap.md), and that test is *"does this figure let a reader
  reconstruct an individual record they would otherwise have to get from UCSB?"* — **not** "is this
  figure a UCSB integer?". The distinction is the whole rule, because **the leaks #70's review
  caught printed no UCSB integer either**: a per-year max *relative* deviation inverts via
  `UCSB = MIT / (1 ± rel)` once the cell is attributed, MIT being CC0 and exactly reproducible,
  which is why threshold 2's tail is carried here as **counts above thresholds** rather than as a
  maximum. Research §5.3's blockquote works one such chain end to end. **Any figure derived from
  this study inherits that test**, not merely a restatement of these thresholds — and the caught
  vector was a chain across two figures in different sections, so it is chains that need checking,
  not lines.

**What this does not settle** — unchanged by a confirming result, and restated because a table of
green numbers reads as more reassurance than it is:
- **Stationarity.** Agreement measured *inside* 1976–2024 licenses reading UCSB *before* 1976 only
  if UCSB's methodology is stationary across its own span. No in-overlap measurement can establish
  that. See the D017 trailer and research §7.
- **Accuracy.** Agreement is consistency between two modern sources, not correctness of a
  19th-century tally.
- **Raw national PV *counts* across the seam.** Only 4 of 26 roll-up rows agree exactly; small
  per-cell differences accumulate rather than cancel when summed. D017 already said so; the
  measurement confirms it rather than relaxing it.

**Action required:**
- **#167 implements all three thresholds** — it is the issue this entry exists to anchor, and
  before this it would have had to cite a research spike for its numbers. The split above is about
  *where the code lives*, not about what #167 delivers: thresholds 1 and 2 as the layer-3 gate over
  the PV union, threshold 3 (#167's own AC-5) as the E7 trustworthiness check on
  `hybrid_summary_preferred.pv_margin`, valid only on the provided-total denominator above.
- **Revisit threshold 1's per-year floor first** if any of these needs loosening. **In cells** —
  the unit the comparison holds in — it carries the least slack by design: ~4 against the overall
  floor's ~46. In *points* it does not, and that is the reading to avoid.

---

## D052: MIT's year coverage is guarded at its own read seam, by two checks and not one

**Date:** 2026-08-27
**Context:** #177 (split out of #167 to keep the D017 layer-3 gate single-concern)

MIT's loaded year set had no owner. Two failures survived:

1. **An interior hole** — MIT loads 1976…1992, 2000…2024 with 1996 simply missing. The D024
   roster assert cannot see it, because `usvote/mit/pipeline.py` derives its in-scope years from
   the rows MIT actually loaded — a frame compared against itself. The #167/D051 overlap gate
   *does* catch it (1996 sits below the frontier, reads 0%, trips gate 1's per-year floor), but
   only when UCSB is loaded, which a public EC + MIT clone never is (D022).
2. **A dropped newest year** — MIT loses 2024 entirely. The overlap gate excludes it by the very
   clause that lets a legitimate mid-refresh 2024 through, so the build stays green and 2024's
   popular vote goes silently null. It takes one malformed CSV and nothing else.

**Decision.**

- **The guard lives at MIT's own read seam** — `usvote/mit/validate.py`,
  `assert_mit_year_coverage` — not as a second clause in `usvote/pv/overlap.py`. "Did MIT lose a
  year it used to have?" is a **single-source** question; answering it inside a cross-source gate
  would drag back the data-derived ceiling #167 removed precisely because it was circular.
- **The constant `MIT_PV_YEAR_MAX = 2024` sits beside `MIT_PV_YEAR_MIN` in `usvote/pv/source.py`.**
  MIT's published span is one fact and the cycle bump should touch one file. This is not a D015
  erosion: `source.py` is the per-source-attribute reference module and already holds MIT's
  license, precedence rank, redistributable flag and floor. The *guard's* placement is what #177
  constrains; the constant's is not.
- **Two checks, because they answer different questions.** Contiguity over
  `[min(election), max(election)]` — the bounds taken *after* non-election years are screened
  out, so a single typo cannot redefine the span — reaches case 1. It **provably cannot reach case 2**: a file
  truncated after 2020 is a perfectly contiguous run of elections, so contiguity has nothing to
  object to. Case 2 needs something that *remembers* MIT reached 2024, which is the constant.
- **The high-water check is an equality, raising in both directions** — the asymmetry with
  `assert_mit_year_floor` is deliberate. A scoped build only ever *lowers* the observed maximum,
  so unlike `min(observed) > MIT_PV_YEAR_MIN` there is no benign "ordinary scoped build" reading
  of `max(election) > MIT_PV_YEAR_MAX`. Above means MIT published a newer cycle and the constant
  is stale — which makes every guard keyed on it, this one included, one election too weak.
- **Run on the raw frame, before the `years` filter.** The question is about the **file**, so a
  legitimately scoped build against the real CSV stays fully guarded and cannot launder a hole by
  selecting around it.
- **Flag topology: `validate_coverage=False` on `run_mit_pipeline`, `True` on `run_warehouse`**
  (forwarded) and explicit `True` from `usvote/mit/__main__.py`. Defaulting it on at the *pipeline*
  fails the deliberately non-contiguous offline fixtures and — worse — **reorders which guard fires
  first**, turning that function's own "no rows for requested years" `ValueError` and its D024
  `MITRosterError` into a coverage error raised ahead of both.

**The declined widening, recorded because it will be re-proposed.** The raw-frame placement makes
a *bottom* assert free, so the two checks appear to collapse into one span equality —
`observed == [MIT_PV_YEAR_MIN, MIT_PV_YEAR_MAX]`. That looks strictly stronger and is instead
**incoherent**: it demands `min == 1976` while `assert_mit_year_floor` deliberately **passes**
`min > 1976` as an ordinary scoped build, leaving two owners of the same bound with contradictory
semantics. #177's "leave the bottom alone" is honored as written; the contiguity check's lower
bound is `min(election)`, never `MIT_PV_YEAR_MIN`.

**Rationale.** The failure is single-condition and unguarded, which is a worse shape than a
low-likelihood multi-condition one. Both branches were verified against **real MIT files** rather
than only synthetic year sets: the shipped `1976-2024-president.csv` passes, and the older
`1976-2016-president.csv` sitting beside it in the same data directory is refused, naming
`[2020, 2024]` — the actual failure mode ("the pipeline was pointed at last cycle's file"),
reproduced without inventing it.

**Action required:**
- **#187 carries the integration coverage.** Every branch here is offline-testable from a year set,
  so this landed unit-tier. What no unit test reaches is the pin *against the real file*: every
  check that ships today reasons over a year set handed to it, never over the shipped bytes. Nor
  is there an end-to-end proof that a truncated CSV is refused by a real `run_warehouse` build.
  Both are #187.
- **The cycle bump should touch `MIT_PV_YEAR_MAX`** alongside `LATEST_ELECTION_YEAR`
  (`usvote/years.py`), and the `>` branch's error message says so. **It is a documented
  maintenance step, not something the code forces** — an earlier draft of this entry claimed it was
  forced, which #188's review disproved.

**The limit, stated rather than hidden** (the posture #167 took with its own). The `>` branch only
fires once the *newer* CSV is already in place. So this sequence stays green and reproduces #177's
motivating failure one cycle later: 2028 is held, `LATEST_ELECTION_YEAR` is bumped to 2028 because
the EC spine needs it, MIT publishes its 2028 file, and nobody refreshes the local CSV.
`max(election) == 2024 == MIT_PV_YEAR_MAX`, so the coverage guard passes; the overlap gate cannot
see it either, since 2028 is in neither source's years and so never enters `one_sided_years` at all
— and on a UCSB-less clone it does not run. 2028 then ships with a silently-null popular vote,
announced by `meta.pv_year_max` and `has_popular_vote` and refused by nothing.

**The obvious mechanical fix is wrong, and that is why this is a documented limit rather than a
bug.** Asserting `MIT_PV_YEAR_MAX >= LATEST_ELECTION_YEAR` would fail **every legitimate mid-cycle
build** — the spine learns about an election as soon as the constant is bumped, while MIT publishes
months later, and that window is exactly the asymmetric-refresh state #167's frontier exemption
exists to permit. It is the same trap from the other side: #177 says outright that a guard "must
not simply assert 'MIT reaches the spine frontier': that is false for every legitimate mid-cycle
build". Nothing inside this repo can distinguish "MIT has not published 2028 yet" from "MIT
published 2028 and nobody downloaded it"; the discriminating fact lives upstream. #187's real-file
pin is the nearest available instrument, and it closes the case where the file *was* refreshed
(which the `>` branch already catches) rather than this one.

---

## D053: the public hybrid is recomputed from the in-repo catalog, not read from `hybrid_redistributable`

**Date:** 2026-08-27
**Issue:** #102 (E8-S8) · **Supersedes the read mechanism of:** D039 · **Discharges:** D048's
action item for #102 · **Builds on:** D024, D028, D030, D037, D038, D047, D048, D050

**Context:**

D039 (2026-07-28) decided #102's read seam before E7 existed: the snapshot build would
*consume* `hybrid_redistributable` + its per-election summary, materializing them the way it
already materializes `ec_pv_redistributable`. Two things changed underneath that decision.

First, **#139/D048 widened the served window to 1824–2024**. D039's premise — "that surface is
MIT-only 1976–2024 where every state holds a popular vote, so `apply_coverage_policy` degrades
to identity (`pv_coverage == 1.0`)" — stopped being true: on the widened redistributable
surface `pv_coverage` is `1.0` for thirteen years and **NULL for the other thirty-eight**,
because `build_hybrid_from_db` scopes its roster read to the sources the view carries and
MIT's roster starts at 1976. (D039's *conclusion* survives for a stronger reason than it
gave: policy (b) never restricts the EC share at all, whatever the coverage.)

Second, **D048's action list named this issue directly**: "#102 … should also resolve
`pv_coverage` to **the in-repo catalog**, which is now the public roster of record —
`usvote.hybrid` still reads the UCSB-inclusive `dwh.pv_state_status`, and publishing a
coverage figure derived from data D030 excludes would undo point 3."

**Decision:**

1. **The snapshot recomputes the hybrid in-process** via `usvote.hybrid.build_hybrid_from_frames`
   on the two frames `build_snapshot` already holds — the `ec_pv_redistributable` frame and the
   **curated** `(year, state, pv_status)` roster from `derive_curated_pv_status_roster`. It does
   **not** read `hybrid_redistributable` or `hybrid_summary_redistributable`. This adds **no new
   database read**: both inputs were already arguments.
2. **`pv_coverage` on the public artifact therefore comes from `PV_ABSENCE_CATALOG`**, and is a
   real EV-weighted figure for all 51 served years (1824 = 190/261 ≈ 0.728) where the warehouse
   view reads NULL for 38 of them. **This is the one intended divergence between the view and the
   artifact, and no other column differs**: under the shipped policy (b) `pv_coverage` feeds no
   score, so every share, winner, flip and margin is identical to the view's. Pinned by
   `tests/integration/test_snapshot_build.py`, which asserts the match on 2000/2016 *and* asserts
   the view is NULL at 1824 while the snapshot is not.
3. **The guard set moved with the derivation.** `build_hybrid_from_frames` is an extraction from
   `build_hybrid_from_db`, carrying `assert_ec_shares_le_one`, `assert_no_winner_tie` on all
   three scores and `assert_ec_winner_matches_rank`; both callers use it, so the two paths cannot
   drift. Without this the snapshot would have inherited **none** of `create_hybrid_views`'
   preconditions — and `build_hybrid_summary` deliberately does not raise on a tie (a view cannot
   `raise`, so #124 split that check out), so an unguarded second path would have shipped an
   **arbitrary winner on a dead heat**, silently. Found at the architect gate, not in review.
4. **Layout:** the five per-candidate fields (`ec_share_full`, `pv_share`, `ec_share_hybrid`,
   `pv_coverage`, `hybrid_score`) are **appended to `national_rollup`**, whose grain already *is*
   the hybrid frame's public grain — a sibling table would duplicate ten columns at the same key.
   The per-election grain gets a **new `hybrid_summary` table**, because winners and margins are
   properties of the election, not of a candidate.
5. **The three winners ship as `candidate_slug` beside the display name.** The hybrid summary
   yields winners as canonical *names*; the build maps them through the same collision-checked
   `name -> slug` table the fact rows use (NULL winner → NULL slug), so a consumer can pivot to
   `/v1/candidates/{slug}` without matching on a display string (D006).
6. **Both new snapshot column tuples are independent explicit projections**, never aliases of
   `usvote.hybrid`'s tuples — the same one-way containment `DATA_COLUMNS` keeps against
   `EC_PV_COLUMNS` (D047 §3). Aliasing would make every column later added to a warehouse view
   reach the public payload automatically, which is exactly what the decoupling denies.
7. **`SNAPSHOT_SCHEMA_VERSION` 2 → 3**, by hand. The content hash covers `ec_pv` fact rows only,
   so a new table and five derived columns are invisible to it. Snapshot and image cut over
   together (D034).

**Rationale:**

- **Recomputing is the *consistent* choice, not merely an acceptable reinterpretation.** There is
  **no `national_rollup` view in the warehouse** — `build_national_rollup` has computed the
  roll-up in-process by calling `roll_up_national` since #121. Extending that pattern to the
  hybrid is continuity; reading views for the hybrid while computing the roll-up in-process, in
  the same function, would have been the inconsistency.
- D039's own intent is **honoured, not overridden**: it wanted one derivation, single-sourced in
  `usvote.hybrid` (D037/OQ4). Calling E7's builders is that. What is superseded is the
  *mechanism* — "consume the views" — which its stale arithmetic premise had motivated.
- It keeps `build_snapshot` a **pure frame function**, so the whole contract stays unit-testable
  offline from a small synthetic frame. Two new DB reads would have moved that boundary.
- The provenance argument is the decisive one. `hybrid_redistributable`'s roster scoping means no
  UCSB *value* reaches it **today** — so this is not the closing of a live leak. It is the
  removal of a **coupling**: the public path would otherwise depend on a warehouse table whose
  pre-1976 rows are UCSB-derived, and D048 §3 spent #140 making that path structural rather than
  incidental. A coupling that is currently harmless is still the thing that makes a future change
  harmful.
- **The reader gets more, not less:** `pv_coverage` becomes a real number for 38 years that
  previously read NULL, and every figure behind it carries a public-domain citation.

**What this does NOT change:**

- **The hybrid views remain live** and are not deprecated. `hybrid_preferred` /
  `hybrid_redistributable` and their summaries stay the warehouse analysis surface and the
  differential test's oracle target, and **E9's mart can still read them** — D039 anticipated
  that, and nothing here forecloses it. Do not read this decision as "the hybrid views are dead."
- **Policy (b) remains the only policy on the public surface** (D038/D050 §2). Nothing here makes
  the coverage treatment configurable.

**Action required:**

- **Deploy is sequenced, not done.** The schema bump means the snapshot and the serving image
  must cut over **together** (D034): rebuild → GCS → hash-tagged image → Cloudflare purge.
  Unlike #139, #102 closes on merge and the cutover is tracked separately — Fred's call at the
  2026-08-27 plan gate.
- The **2028 `LATEST_ELECTION_YEAR` bump's fail-loud is strengthened** by this change: the
  curated roster now feeds `pv_coverage` on the public hybrid fields as well as `pv_status`, so
  an unreviewed new year fails the build in one more place. That is the designed behaviour
  (D048's own note, `CURATED_YEAR_COUNT`'s pin), recorded here so it is recognised as the feature
  it is rather than treated as a regression.

---

## D054: Bot Fight Mode comes off the API zone — a public read-only API's clients are automated by design

**Date:** 2026-08-28
**Issue:** #148 · **Supersedes the anti-bot clause of:** D034 §1, D035 · **Leaves intact:**
D034 §3 (origin lock), §4 (version-based caching), the rate limit, the kill-switch

**Context:**

D034 §1 listed "CDN + rate limiting + Bot Fight Mode" as the Cloudflare front's job, and the
runbook's §7 step 4 told the operator to enable BFM. From the moment Cloudflare went live
(2026-07-25) the deploy workflow's `cloudflare /v1` assertion failed on **every** deploy that
ran it — 2026-07-25, 2026-08-11 (#139), 2026-08-28 (#192) — and **never once passed**. It was
read as a flaky cutover race and patched twice on that premise: first a retry loop, then a
per-run cache-buster plus a 3-minute budget. Neither helped, because neither addressed the
cause.

**What the evidence actually showed:**

1. **Cloud Run's request log recorded ZERO origin arrivals** during both inspected failure
   windows (2026-08-11 08:01:53–08:02:54Z, 2026-08-28 02:06:43–02:09:47Z), while the two raw
   `run.app` checks in the same step arrived and passed on try 1. The 403s were served by the
   edge and never reached the origin guard, so the "the Worker's secret is not arriving"
   hypothesis in #148's third comment was pointed at the wrong layer.
2. **Cloudflare Security Events logged ~45 Bot Fight Mode blocks** against the run's 45
   retries — one per try, an exact match.
3. **Try 1 of run 33134249539 was already 403 on `?deploy_smoke=33134249539`, a URL that had
   never been requested.** This kills both prior theories at once: a cache cannot hit a key
   never written, and a 60-req/min limit cannot be exceeded by a run's first request.
4. Verified after removal, from a GitHub runner (Azure AS8075, `curl/8.5.0` — the same client
   class that failed 45/45): `/health`, `/v1/meta`, the exact smoke URL, and a browser-UA
   variant all return **200**, with `origin_guard: "enforced"` still reported by `/health`.

**Decision:** Bot Fight Mode is **off** on this zone and must stay off. The runbook says so
explicitly rather than merely omitting it, because the failure is invisible from a residential
IP and a future operator would otherwise re-enable it in good faith.

**Rationale:**

- **It was breaking the product, not the test.** BFM's purpose is to block non-browser
  clients. On a public read-only JSON API, non-browser clients *are* the audience — someone's
  CI, a serverless function, a script on a VPS. For 34 days every such consumer on cloud
  infrastructure got an opaque 403, and nothing surfaced it except the gate that was being
  dismissed as flaky.
- **Free-tier BFM cannot be scoped.** Per-path exemptions and skip rules need Super Bot Fight
  Mode (Pro+), so "keep it, exempt the runner" was never available. All or nothing.
- **There is no collateral surface.** `api.` is the only hostname on the zone with DNS records
  (apex and `www` resolve to nothing), so BFM was protecting no website.
- **The origin's protection is unchanged.** BFM never guarded the origin — the shared-secret
  header (D034 §3) does, and a `run.app` bypass is still 403. What remains after removal: the
  `/v1` rate limit (60/min per IP), the long-`s-maxage` edge cache, `max-instances=1`, the
  budget kill-switch, and the origin lock. The cost posture is unmoved.

**The generalisable lesson**, worth more than the fix: a gate that is red on every run gets
re-diagnosed as flaky, and each patch that fails to fix it strengthens the flakiness reading.
Two rounds of workflow changes were spent on hypotheses that one query of the origin's request
log would have refuted in a minute — the discriminator "did the request arrive at all" is
cheap, and separates edge from origin before any theory is needed. It is now written into the
runbook next to the box that used to say "this is probably benign".

**What this does NOT change:**

- **The rate limit stays**, including its `Block` action. Note that a legitimate heavy consumer
  tripping it also receives a 403 rather than a 429 — honest-enough behaviour, but the same
  class of opaque answer, and worth revisiting if real traffic ever hits it.
- **The gate still asserts status codes only.** A deploy serving the *wrong snapshot* passes
  it. That was flagged three times on #148 and remains open; asserting `/health`'s
  `snapshot_version` against the deployed image tag is the fix, deliberately not folded into
  this change.

**Related:** D034 (the deployment this amends), D035 (the Worker front), `#148`,
`.github/workflows/deploy.yml`, `docs/deploy-cloud-run.md` §7.

---

## D055: the deploy gate asserts which snapshot is serving, and the purge check must use the canonical URL

**Date:** 2026-08-28
**Issue:** #148 · **Discharges:** D054's open item · **Builds on:** D034 §2, §4

**Context:** D034 tags the image with the snapshot content hash so "which data is live" is answerable, but the post-deploy gate never asked — it asserted status codes only, so a deploy serving the wrong snapshot passed it. Flagged three times on #148 and left open by D054.

**Decision:** the smoke step compares the run's `snapshot_version` against what is actually serving, at **both** ends of the path: the origin's `/health` field, and the **canonical** `/v1/meta` ETag (the ETag *is* the content hash). Either mismatch fails the deploy.

**The non-obvious half, and the reason this is a decision rather than a chore:** the cache-busted reachability check *cannot* be reused for the edge assertion. The Worker keys `caches.default` on the request, query string included, so a per-run url is a distinct key — always a MISS, always fetched from the origin, always carrying the new ETag. It is structurally blind to a failed purge. Only the canonical url, the one real users hit and the only key holding a pre-purge entry, tests whether the edge cut over. That matters more than it looks: the Worker's edge hold is `s-maxage` 30 days (D035, which replaced D034 §4's Cache Rule), so a purge that silently no-ops serves stale data for a month while every status-code assertion stays green. **Do not "tidy" the cache-buster onto this check** — it would disable it without changing a single line of its logic.

**What this check does not prove.** `caches.default` is **colo-local**, and one runner request samples one colo. So it establishes that *the colo the runner hit* cut over, not that every colo did. It catches a total purge failure — the likely mode, and the one worth a gate — but a purge that evicts the runner's colo and leaves another stale passes green while users in that region read month-stale data. This is not cheaply fixable from a single runner at deploy time. The compensation is #194's canary, which asserts edge/origin *agreement* oracle-free on a schedule and so samples many colos over time. The residual seam both together still leave: one non-runner colo serving stale between a silently-failed purge and the next canary run. Accepted — the data refreshes about every four years and the API is public and read-only — but recorded so it is a known seam rather than a surprise.

A second constraint, empirical: **Cloudflare rewrites the strong ETag to weak (`W/"…"`) whenever it compresses the response** — verified live, `--compressed` returns `W/"<hash>"` with `content-encoding: zstd`. The gate's extraction strips the prefix, because the *value* identifies the snapshot and the validator strength does not. Without that strip the gate would go permanently red on healthy deploys the day anything adds `--compressed` to the request — which is #148's pathology rebuilt, in the very check written to end it.

**Related:** D034 (the hash-tagged-image design this finally verifies), D054, `#148`, `.github/workflows/deploy.yml`.

---

## D056: cross-repo Pages ownership rests on a commit-subject convention, and the guard is one-sided by design

**Date:** 2026-08-28
**Issue:** #157 · **Builds on:** #132 (the port), D049 (`tooling/` is in scope for the quality gates)

**Context:**

This repo and `claude-code-sessions` publish into **one** Pages namespace — the same `_posts/`
and the same `assets/img/`. Each publisher's `build_plan` collision check sees only its *own*
repo's posts, so a cross-repo target collision enters neither plan. `write_if_changed`
content-compares, so the overwrite reads as a legitimate change, each repo's next sync flips it
back, and both Actions stay green; the symptom is a wrong image on social previews, noticed by a
reader rather than by CI. The namespace is live and shared in earnest, not prospectively.
#157 adds `assert_no_foreign_overwrite`, which asks the Pages repo's own history who last
*synced* a target before overwriting it.

**Decision:**

1. **Provenance is the sync commit subject** — `chore(sync): publish posts from <repo>@<sha>`,
   read back with `git log` — **not** a frontmatter trailer and not a sidecar manifest. Both
   alternatives were rejected for the same reason: each is a new shared artifact that is worth
   nothing until *both* repos adopt it in lockstep, and a manifest two independent writers must
   maintain reintroduces the cross-writer race it would exist to arbitrate. The subject already
   exists, written by the very mechanism that would be racing, so this adds no artifact and has
   one source. (Why the most recent *sync* commit rather than the most recent commit, and why the
   walk is left to git rather than bounded here, are mechanics with their own home in
   `git_pages_owner`'s
   docstring; they are not restated here.)

2. **The guard is one-sided and fail-closed.** This repo refuses to overwrite a target it cannot
   prove is its own, including one no publisher it recognizes owns. Until `claude-code-sessions`
   ports the guard the reverse does not hold, so the first symptom is likely to be **our** publish
   stopping over a collision we did not cause. Accepted deliberately: loud-and-late beats a silent
   wrong share image under a green run.

3. **Provenance stays out of `build_plan`** so the PR guard (`tooling/check-og-cards.py`) keeps
   running checkout-free — pinned by
   `tests/unit/test_publish_to_pages.py::test_build_plan_never_shells_out_to_git`, not by prose.
   That test exists because the regression is **silent**: the PR guard's inert stand-in targets
   never exist, so a check misplaced into `build_plan` short-circuits before reaching git and
   nothing else goes red.

**Accepted residual, and the trigger that retires it:**

The sibling's half of this contract is **unverifiable from here** — no test can pin a string
another repository controls, and reaching across the network to check it would invert the very
coupling direction this design avoids. It was verified **by hand on 2026-08-28** against that
repo's own `pages-sync.yml`, which hardcodes the identical subject.

**Drift does not degrade this guard gracefully — it silently re-opens the hole**, and that is the
residual worth stating exactly, because it was twice written down backwards before being probed.
It is not that drift stops publishing on the innocent side, and it is not that drift merely
changes which refusal message prints. Ownership is the most recent commit the subject pattern
*recognizes* (decision 1), so an unrecognizable sibling subject is not read as "theirs" — it is
not read at all. The scan walks straight past it to the next recognizable sync, and where that is
an older sync of **ours**, the target reads as ours and the overwrite proceeds. Reproduced against
a real repository whose history is our sync followed by theirs:

```
no drift → owner = 'claude-code-sessions'            → refused
drifted  → owner = 'us-presidential-vote-analysis'   → NOT refused; their bytes overwritten
```

That is the precise failure this guard exists to prevent, restored by a string change in another
repo. It is the accepted cost of skipping non-sync commits, which is not optional: reading the
most recent commit of *any* kind would let one hand edit or bulk reformat on the Pages side brick
all publishing (see `git_pages_owner`). The two failure modes trade directly against each other,
and this design takes the one that is loud when it is wrong about *our own* posts over the one
that is silent about the sibling's.

Two consequences follow. The review trigger below is not housekeeping — it is the mitigation. And
the no-owner refusal message names sibling drift among its causes because that message is the
*only* case where drift still surfaces at all: a target the sibling published and we never did.

So the operator rule — keep slugs distinct across the two series — **stands, not superseded**.
The event that retires the one-sidedness is the sibling porting the guard; at that point the
subject format should become a **shared constant** rather than two independently hand-verified
regexes, or the silent-drift surface simply doubles.

**Nothing scheduled that when this entry was written, and it did not pretend otherwise.** The
trigger fires only if a human notices the sibling has ported the guard; at the time no issue in
either repo tracked it, and #200 — filed by this same change — said so outright. Filing the
sibling-port issue was a deliberate post-merge action, not an oversight, but until it existed the
review trigger was a note rather than a mechanism.

**Updated 2026-08-29 — it is filed:** `frederick-douglas-pearce/claude-code-sessions#216`
(`epic:pages-sync`, `priority:low`), carrying the transplant steps, eight acceptance criteria and
the scratch-repo verification recipe. The trigger is now a backlog row in the repo that has to act
on it rather than a note here; the guard stays one-sided until it lands. Two things the filing
established that this entry had assumed or overstated. First, the two series' target basenames are
currently **disjoint** — verified 2026-08-29, no shared post filename and no shared card name — so
the one-sidedness is exposure without a live collision behind it, and the port is precautionary
rather than remedial. Second, the **shared constant** above is harder than "should" implies: two
repos cannot share a Python constant without a package, so the realistic form is both repos
pinning the same literal and each saying so, which halves the hand-verification but does not
retire it. Of the two residuals only #200 survives the port, being symmetric — both repos inherit
it once both run the guard.

**Related:** **#200** (whether the drift-fails-open residual above can be closed unilaterally, rather than only chosen), **`claude-code-sessions#216`** (the sibling port that retires the one-sidedness), `tooling/publish-to-pages.py` (`git_pages_owner` / `_SYNC_SUBJECT` — the mechanics
this entry does not duplicate), `tooling/check-og-cards.py`, `posts/README.md`,
`.github/workflows/pages-sync.yml`, D049.

---

## D057: `create_hybrid_views` derives through `build_hybrid_from_frames`, not `build_hybrid_from_db`

**Date:** 2026-08-30

**Context.** `create_hybrid_views` read each join view **twice** per surface: once itself, to
feed the three input-frame guards, and once again inside `build_hybrid_from_db`, which issued
the identical `SELECT * FROM dwh.<join_view>` and re-materialized it. Over the two surfaces that
is four full materializations of the join view per `rebuild_views` on a path that runs on every
`python -m usvote all` and every `--replace` build.

Efficiency is not why this was filed (#164, deferred from #124's review). The consequence that
mattered: **the guards ran over a different read than the derivation.** `create_hybrid_views`
opens no transaction and `DBC` commits per statement, so the two reads were not guaranteed to
see the same snapshot — a guard verdict that did not strictly describe the frame the views were
built from. Nothing else writes during a build today, so it was theoretical; it is also exactly
the "a verdict is bound to what it ran on" property the rest of this pipeline is careful about.

**Decision.** Extract the surface-source roster scoping into a module-private
`_roster_for_surface(dbc, ec_pv_df, *, schema)` and have `create_hybrid_views` read once, guard,
then call `build_hybrid_from_frames(ec_pv_df, roster_df)` directly. `build_hybrid_from_db` keeps
its public signature and behaviour, and becomes the same three-line composition.

**Rationale.** The alternative the issue itself recommended was an optional `ec_pv_df` argument
on `build_hybrid_from_db`, with the creator passing the frame it had already read. It was
rejected at the design gate for a reason worth recording, because the rejected shape is the one
a later reader will re-propose: **with a frame supplied, `view=` drives no computation at all** —
the roster scoping derives from `ec_pv_df["source"]`, not from `view` — so a validation on
`view` can only ever reject an invalid *name*. It cannot catch the case that matters, a valid
name paired with a frame from the other surface, which would then be documented against rather
than prevented. Under the extraction there is one loop variable throughout and **the mismatch is
not representable**.

The objection to extraction was that it would duplicate the #126 surface-scoping fix. That is
true of *re-implementing* the scoping inline in `create_hybrid_views` and false of extracting
it: `_roster_for_surface` is its single home, and a unit test pins that the
`set(ec_pv_df["source"].dropna().unique())` derivation is spelled exactly once in the module.
This also leaves **one** frame entry point (`build_hybrid_from_frames`, shared by the creator and
the snapshot build) and **one** DB entry point, rather than two overlapping "pass me frames"
idioms.

**What this changes about D050.** D050 states that "`create_hybrid_views` calls
`build_hybrid_from_db` per surface first". That mechanism is superseded here; **the guard
inheritance it was describing is not.** All four derivation guards live in
`build_hybrid_from_frames`, which the creator now calls directly, so the same guards run in the
same order over the same frames. Only the call path changed.

**`build_hybrid_from_db` now has no production caller, deliberately.** It is retained, exported
and unchanged because it is the live-warehouse entry point for a derivation **the views cannot
express**: the SQL implements coverage policy (b) only (D050 §2), so any consumer wanting policy
(c) — or a grain the four views do not carry — has no SQL path and must come through Python.
The planned E9 / `step3` mart is the named case; `docs/pv-coverage.md` already works the 1824
example under (c). It is also the oracle `tests/integration/test_hybrid_views.py` differentially
tests the emitted SQL against, which keeps the seam exercised meanwhile. **A dashboard reaches
none of this** — it reads the API snapshot (D028) or the materialized views, neither of which
opens this connection.

**Folded in with it (#178).** Three EC-domain DB seams typed `dbc: object` with two
`# type: ignore[attr-defined]` are typed `DBC`, which the module already imported
unconditionally at `hybrid.py:88` — the "this module must not import `usvote.db`" justification
given for the loose form in #167's first commit describes no invariant this repo holds
(`join.py:57` and `pv/load.py:66` both import it). And the view-creation precondition count is
replaced by an **enumeration of named guards** at every site that stated it. A scalar was the
wrong shape twice over: it had drifted to five sites, and *any* single number is wrong for one
of the two surfaces, since the licensing guard is conditional — `redistributable` runs one guard
more than `preferred`. An enumeration resolves against the body by reading; a count has to be
re-derived to be checked, and was not.

**No total is stated here either, deliberately.** An earlier draft of this entry gave the figures
as nine and eight, which review caught: the entry would then be a *sixth* site restating the
scalar it was recording the removal of, and adding a guard would falsify it exactly as adding one
falsified the last. A dated log entry could defensibly carry a snapshot figure, but not this
entry — the one whose whole claim is that the number is the wrong artifact. The enumeration in
`create_hybrid_views` is the single authority.

**Related:** #178 (superseding #164, #174, #176), D026, D038, D039, D050, `usvote/hybrid.py`
(`_roster_for_surface`, `create_hybrid_views`, `build_hybrid_from_db`),
`tests/unit/test_hybrid.py::TestTheCreatorReadsEachJoinViewExactlyOnce`.

---

## D058: Pages provenance reads two signals — the sync subject AND the sync author

**Date:** 2026-09-07
**Issue:** #200 · **Builds on:** D056 (the guard and the residual this narrows), #157 (the guard)

**Context.**

D056 rests ownership of a shared-namespace Pages target on the sync commit *subject*
(`chore(sync): publish posts from <repo>@<sha>`), read back with `git log`. It recorded, precisely,
that drift in that subject does **not** degrade safely: a subject the pattern cannot parse is not
read as "theirs", it is not read at all, so the scan walks past it to the next recognizable sync —
and where that is an older sync of ours, the target reads as ours and the sibling's card is
overwritten under a green Action. D056 accepted that residual because the alternative considered at
the time — reading the most recent commit of *any* kind — lets one hand edit or a bulk
`prettier --write` on the Pages side permanently reclassify our own post as foreign, which bricks
all publishing on every retry. The two failure modes trade directly, and #157 took the one that is
loud about our own posts over the one that is silent about the sibling's.

That trade was never the only option, and #200 asked whether it could be improved rather than
merely chosen. It can, unilaterally, because a *second* signal already exists in the same history.

**Decision.**

1. **Provenance is now read from two independent fields: the subject and the author.** A commit
   authored by `pages-sync[bot]` whose subject `_SYNC_SUBJECT` cannot parse is a **sync we cannot
   attribute** — `UNATTRIBUTED_SYNC`, a third outcome of `git_pages_owner` distinct from both a
   repo slug and `None` — and it **stops the walk and refuses**. The subject still says *which*
   publisher; the author says *that some publisher synced this at all*, which is exactly the claim
   that survives a reworded subject.

2. **The signal is the sync identity, not "any bot".** #200 proposed the broader rule. It is
   narrowed because the Pages repo has a second bot: a `[bot]`-suffix rule would refuse the day
   `dependabot[bot]` — or any later image optimizer — wrote into `assets/img/`. The narrowing gives
   up only the doubly-coordinated drift in residual 2 below, and makes the safety **structural**
   rather than contingent on what that bot happens to touch today.

3. **Author (`%an`), not committer.** They are equal for a direct-push sync in both publishers'
   Actions, but the author survives a rebase or cherry-pick of a sync commit, where the committer
   flips to whoever rewrote it — and "who originally published this target" is the provenance
   question being asked.

4. **Each refusal keeps its own remedy.** The unattributable-sync message says to realign the
   subject format across both publishers and says explicitly **not** to rename the slug: this is not
   a collision, so a rename would move a live permalink and share-card URL and leave the actual
   defect untouched. D056's no-owner message is narrowed accordingly — it named sibling-format drift
   among its causes because it was then the only place drift surfaced at all, which is no longer
   true.

5. **The anti-bricking skip is unchanged and is what the narrowing protects.** A hand edit, a web
   merge, and the site's daily ESG cron are all authored by a human, fall through to the same skip
   they always did, and still resolve ownership to the last recognizable sync. That property is what
   #157's review paid for and it is pinned by two named tests, not by this prose:
   `tests/unit/test_publish_to_pages.py::test_a_hand_edit_on_top_of_our_sync_does_not_brick_the_publish`
   (the one-off edit) and `::test_the_esg_cron_on_top_of_our_sync_does_not_brick_the_publish` (the
   site's most frequent writer).

**The empirical premise, stated as dated and time-bound.**

This decision's safety rests on a fact about another repository, so it is recorded the way D056
recorded its own hand-verification rather than asserted as an invariant. Over the **entire** history
of `frederick-douglas-pearce.github.io` (471 commits, enumerated 2026-09-07) there are four writer
identities: `Fred Pearce` ×388 (hand edits and the daily ESG cron), `Fred Pearce` via committer
`GitHub` ×58 (web/PR merges), `pages-sync[bot]` ×23 — **every** sync, both publishers — and
`dependabot[bot]` ×2, touching only `.github/workflows/**` and `package*.json`. All 23 sync commits
parse under today's pattern, so this change refuses nothing on shipping.

**What would reopen the false-refusal risk is therefore nameable:** a bot-authored writer that
begins writing into `_posts/` or `assets/img/` under the sync identity. Nothing else in that table
enters the blast radius.

**Two residuals, and the second is new.**

1. **Double drift still fails open.** If the sibling changes its committer identity *and* its
   subject, its commits are invisible again and D056's original hole reopens. Drift now costs two
   coordinated changes instead of one; it does not cost infinity. Only the shared-constant endgame
   eliminates the class, and it remains bilateral — tracked as `claude-code-sessions#216` (open,
   verified 2026-09-07). This decision does not foreclose it: after that port the author signal
   stays as a second, independent check.

2. **Our own subject drift now fails CLOSED, and that is a new way to stop publishing.** Before this
   change, a reworded subject in *this* repo's workflow was a silent no-op — our newest sync stopped
   parsing, the walk fell back to an older parseable sync of ours, and publishing continued. Now
   that commit is bot-authored and unparseable, so it is refused; and since the Action republishes
   every dated post per run and aborts the batch on the first refusal, **all** publishing stops
   until someone acts. This is D056's posture (loud about ours, never silent about theirs) taken one
   step further, and it is accepted on that basis — but it is accepted with a tripwire rather than
   on trust. Two tests tie the constants to the workflow that sets them: one binds `_SYNC_AUTHOR` to
   its `git config user.name`, and one renders the workflow's own `commit_msg=` template and puts it
   through the parser. The second exists precisely because the first is not sufficient — the
   identity tie says nothing about the subject, which is the string that actually drifts.

   **The most plausible concrete trigger is not a workflow edit at all: `git commit --amend`
   preserves the original author.** Someone rewording a sync commit in place on Pages `main` leaves
   it authored by `pages-sync[bot]` with a subject that no longer parses, which is this residual
   exactly — and reached by a routine git operation rather than by editing either publisher. (A
   `git revert` is safe by contrast: it re-authors to the reverter, so the reverting commit is
   skipped as an ordinary human write.) Named here because the two tripwires above watch the
   workflow files, and nothing watches for this.

**D056 is not edited.** The log is append-only, D056's "Related" already names #200, and this entry
is where that pointer resolves.

**Related:** #200, #157, D049, D056, `tooling/publish-to-pages.py` (`_SYNC_AUTHOR`,
`UNATTRIBUTED_SYNC`, `git_pages_owner`, `assert_no_foreign_overwrite`),
`tests/unit/test_publish_to_pages.py::test_a_drifted_sibling_sync_is_refused_not_walked_past`,
`::test_a_non_sync_bot_is_skipped_not_read_as_an_unattributable_sync`,
`::test_the_workflow_subject_template_still_parses`, `claude-code-sessions#216`.

## D059: Census resident population ingests as a labeled-basis dimension in `dwh`

**Date:** 2026-09-11
**Issue:** #181 (E10-S2) · **Builds on:** #180 (E10-S1, the source verdict), D006/D015 (source
namespacing), D021 (PV co-locates with the EC spine), D014 (per-row licensing posture), D005 (no
fabricated values), D023 (local corpus snapshots), D027 (entry-point conventions)

**Context.**

E10 needs a population denominator to express an electoral vote in people. S1 (#180) settled the
source: the Census Bureau's own published tables, resident population by state, 1790–2020, genuinely
machine-readable XLSX with **no OCR stage**, and public domain under 17 U.S.C. §105 — so unlike UCSB
this source may reach the snapshot and the public API (D030), and real source bytes may be committed
as test fixtures (D022).

Four things about the data shaped everything below, and three of them fail *silently* rather than
loudly:

1. The series spans **two files** that overlap on 1910–1990 at **different vintages** — the
   population-change table gives 1910 = 92,228,531 where the original publication gives 92,228,496
   (§7). No assert will ever catch a disagreement that size.
2. `tabs15-65.xlsx` reports every census on **present-day** state footprints, so pre-1863 Virginia
   omits the counties that became West Virginia — understating its per-capita denominator by
   **12.7%–21.3%** across the ten elections 1824–1860, and giving West Virginia a population for
   censuses in which it held no electoral votes (§4).
3. The source **backfills** states to their modern footprint's first countable census (West Virginia
   at 1790, Alabama and Michigan at 1800, Wisconsin at 1820, Arizona and Nevada at 1860; Alaska and
   Hawaii are *not* backfilled and start at 1960).
4. The second file publishes **57 area rows, not 51** — four Census regions, a national total and
   Puerto Rico alongside the jurisdictions.

**Decision.**

1. **A new source-namespaced subpackage `usvote/census/`** (D015), with `scrape` (the D023 corpus
   stage) / `parse` / `transform` / `schema` / `load` / `pipeline` / `config` / `sources` /
   `__main__`. (`sources.py` is the dependency-free source catalog — the single authority
   for each file's URL, filename and vintage, which §5's pin below resolves against.) It reads
   the EC spine and is read back only by the `warehouse.py` composition root. Census is **not** a
   popular-vote source: it conforms to no `usvote/pv/` contract, writes no `dwh.pv_votes`, and takes
   no part in the D017 resolution views.

2. **The table lives in `dwh`** (OQ3, which S1 deliberately left open as an architect call). The
   `state` FK targets `dwh.state`, which is the point of conforming at all; a separate schema would
   buy isolation this data does not need and cost a cross-schema FK. This is D021's reasoning
   applied to a second non-EC-star table.

3. **The grain is `(source, census_year, state, series)` and the boundary `basis` is a label, not
   part of the key.** Putting `basis` in the key would let a published and a corrected Virginia row
   coexist, which recreates the D017 fan-out hazard for population: every consumer joining this
   table to the EC spine (#184 first) would have to remember to filter `basis` or silently
   double-count Virginia. Instead the correction is applied **in place** with a provenance-carrying
   constant and a `docs/corrections.md` row — the pattern this repo already runs for every
   historical anomaly — and the published figure stays recoverable from the correction constant.

4. **The Virginia 1790–1860 figures are restated onto the borders then in force**, the corrected
   value being the file's own Virginia + West Virginia. It needs no external source: at 1790, 1850
   and 1860 that sum reproduces the separately-published enumerated Virginia **exactly**. The other
   censuses in the window are the same arithmetic *without* an independent cross-check, and the row
   note says which is which rather than implying evidence the correction does not have. West
   Virginia's own rows are left untouched at `present_day` basis — they are a real population for
   that territory, and #182 is what removes them from a per-capita join. The fifty-state residual
   sweep is **#208**, referenced and not absorbed.

5. **The stitch is explicit and each census comes from exactly one file** — 1790–1990 from
   `tabs15-65.xlsx`, 2000–2020 from the population-change table — so the overlap is never resolved
   by accident, or differently on two runs. The **vintage is pinned and recorded per row**, the way
   the EC pipeline pins its Archives corpus.

6. **The loader validates jurisdiction *names*, never participation.** A name that is neither a
   known jurisdiction nor a member of an explicit `NON_STATE_AREAS` constant raises. Backfilled
   pre-participation rows **survive the load** — filtering them here would destroy #182's input.

7. **`series` is labeled at one value (`resident`).** The by-state apportionment series is out of
   scope (the human's 2026-09-11 narrowing, which #181's acceptance criteria record in full): it is
   never a published column, nothing in E10 reads it, and the question it exists to answer is
   unanswerable at state grain. The label is the seam a second series would enter through, so
   admitting one later is a data addition rather than a schema migration. **This narrows #129's
   "carry both series, labeled"**, which #129 itself names as its failure mode, so it is recorded
   here rather than dropped quietly.

8. **`population` is `integer`, never `smallint`.** The EC fact types its electoral-vote measures
   `smallint`; copying that reflex overflows at 32,767 against state populations reaching ~39
   million, and it would not fail on a small fixture.

9. **The corpus manifest is keyed by a logical source id** (`resident_1790_1990`), not by year as
   the EC and UCSB manifests are, because this corpus holds a few named files spanning many censuses
   each. The per-*entry* shape is unchanged. #183 adds the seats sources as new keys with no rework.

10. **`python -m usvote.census` defaults to `load`**, with `snapshot` explicit. UCSB's `snapshot`
    default is backward compatibility for a command that predates its subcommands, not a principle;
    census inherits no history and so aligns with `usvote.mit` and the bare top-level (D027).

11. **Census is a `run_warehouse` stage**, after the EC spine and before `rebuild_views`, gated
    UCSB-style: skipped when no corpus directory is given, so a fresh public clone still builds.

**Rationale.**

The through-line is that three of this source's four hazards produce *plausible wrong numbers*
rather than errors, so each is answered by something a reader can see rather than by care: the
stitch is a constant, the vintage is a column, and the boundary is a label. The `basis` column in
particular is the D005 problem in a new place — without it a present-day-footprint Virginia and an
as-enumerated one are indistinguishable, and the difference decides whether a per-capita claim about
the 1850s is right or 27% wrong.

**One consequence recorded rather than smoothed over: `redistributable` is a per-row column here,
which sits in tension with D017.** D017 moved that flag *off* the per-row PV fact into the
`pv_source` reference table, on the reasoning that a per-source constant should not repeat per row.
This table keeps it per-row because #181's acceptance criteria require the S1 licensing verdict to
be carried as data rather than as a comment (the D014 discipline), and a `census_source` reference
table for a single source whose flag is uniformly `true` would over-engineer in the other direction.
The tension is real; it is resolved by acceptance criterion rather than by principle, and a future
second population source is the moment to revisit it.

**Also worth knowing: the `note` column's constraint is the opposite of the PV one.**
`pv_state_status.note` holds UCSB-derived prose that must be kept off the public surface (D022/D030).
Census `note` is public-domain or repo-authored provenance and **may** reach it. Stated because the
pattern-match from the PV note points the wrong way.

**Action required.** #182 conforms these rows to the EC participation roster and builds the
`election_year -> governing_census_year` mapping; #184 reads the **resident** series (§7 forbids the
apportionment base as a per-capita denominator) and depends on the basis label being in place, or it
will silently publish present-day-footprint Virginia.

**Related:** #181, #180, #182, #183, #184, #208, #129, D005, D006, D014, D015, D017, D021, D022,
D023, D027, D030, `.claude/specs/research-census-source.md` (§3/§4/§7/§10),
`src/usvote/census/`, `src/usvote/corpus.py`, `docs/corrections.md`.

---

## D060: The election→census bridge is a lookup with one exception, and conformance is a separate election-grain layer

**Date:** 2026-09-12
**Issue:** #182 (E10-S3) · **Builds on:** D059 (the census dimension), D005 (no fabricated values),
D006/D015/D027 (source namespacing and the spine's authority), D024 (the two-way roster assert
pattern), D026 (spine-left joins), D041/D046 (the appointed allotment)

**Context.**

#181 loaded `dwh.census_population` keyed on `(census_year, state)`. Every E10 consumer — #183's seat
reconciliation, #184's persons-per-electoral-vote — is keyed on `(election_year, state)`. Nothing
bridged the two, and the bridge turns out to carry three classes of silent wrongness, none of which
produces a load error:

1. **Which census governed an election is not arithmetic.** Congress failed to pass an apportionment
   act after the **1920** census — the only such failure — so the 1910 apportionment held for a second
   decade and elections **1924 and 1928 are governed by 1910**. This repo's own fact is the evidence:
   per-state `total_electoral_votes` is identical across 1912/1916/1920/1924/1928 and 32 states move
   at 1932. A bare decade lag gets those two years wrong; nearest-decade rounding additionally gets
   wrong every election held *in* a census year, 12 of 51 in total.
2. **A boundary restatement correct for one era is wrong for the next.** #181 restated Virginia's
   pre-1863 censuses in place as Virginia + West Virginia. That is right for elections 1824–1860 and
   wrong for **1864 and 1868**, which are still governed by the 1860 census but in which West Virginia
   is a separate state holding 5 electoral votes — so the restated figure double-counts its 376,688
   people.
3. **The source cannot cover every participating state, and not for one reason.** Tested over all
   **2,204** participating pairs across the 51 elections — 1,898 of them against
   ``tabs15-65.xlsx`` and the other 306 (elections 2004-2024) against the population-change table,
   because the stitch reads two files: three have no governing-census figure, and they split into a
   fact about history and a defect in this repo.

**Decision.**

**(a) `usvote/apportionment.py` is top-level, not a census stage.** It is keyed on the election year
and imports only `usvote.years`; nothing in it knows about census population, file layouts, or the
Bureau. That makes it a member of the `years.py` / `count_status.py` family — the dependency-free
EC-domain modules that sit *underneath* their consumers. Inside `usvote/census/` the first non-census
consumer (a warehouse query, or #183 written as an EC-side reconciliation) would have to import *up*
from a source subpackage, which is the D015 inversion. This **deviates from #182's own Implementation
Notes**, which suggested a `usvote/census/` module; the note's spirit — dependency-free, read by
import, never re-deriving the lag — is preserved and only the directory changes. Approved by the human
at the plan gate. The dependency-free property is now **enforced** rather than claimed, by an import
scan plus a subprocess that imports the module with pandas/psycopg2/requests/geopandas made
unimportable — with a non-vacuity twin, because the first version of that guard used `find_module`,
which Python 3.12 removed, and was silently inert.

**(b) The mapping is a derivation plus a named exception set, with a hand-written literal as its
oracle.** `governing_census_year` takes the most recent census at or before
`election_year - APPORTIONMENT_LAG_YEARS` (2) that is not in `NO_APPORTIONMENT_CENSUSES` (`{1920}`).
The 51-year map is materialized over `ec_ingest_years()` so a year admitted later needs no edit. The
test oracle is a **hand-written literal** of all 51 elections, never a re-derivation — the
`HYBRID_SUMMARY_COLUMNS` lesson. The independent cross-check against real allotments is an
**integration** test, because `total_electoral_votes` exists only in `dwh.votes`: the committed EC
roster fixture carries no counts by design (D024 §5), so no offline fixture can establish it.

**(c) `governing_census_year` carries *apportionment* semantics, and is deliberately not the
freshest-enumeration year.** At 1924/1928 the two diverge — the apportionment in force is 1910 while
the most recently enumerated census is 1920 — so #184's per-capita denominator for those two elections
is 14-year-old population, and that is the issue's specified behaviour rather than an oversight. One
field ships now; a `most_recent_census_year` would be an **additive** second field, not a break. Named
here so #184 chooses deliberately instead of inheriting staleness by accident.

**(d) Conformance is its own module at its own grain.** `usvote/census/conform.py` works at
`(election_year, state)`; `transform.py` works at `(census_year, state)` and its
`assert_known_jurisdictions` is explicitly *name* validity, which must stay that way because a
load-time participation filter would delete this layer's input. The EC spine arrives by injection, as
`transform_census` already takes it, so the layer is pure and offline and nothing under
`usvote/census/` names `dwh.votes`. It is **spine-left**: the row set is exactly what participated, so
the population source never votes on statehood. Zero-EV states are kept — the Archives print an
explicit `0` (D026's dense fact), and dropping them would hide the Virginia case entirely, since
Virginia is zero-EV in both affected years.

**(e) The frame contract is append-only and pinned to a literal.** `ELECTION_POPULATION_COLUMNS` is
`(election_year, state, governing_census_year, total_electoral_votes, population, boundary_basis,
coverage)`. It carries `total_electoral_votes` because #183 reconciles against the appointed allotment
and it is already in the injected participation frame — free here, a second spine read there. Both
label columns are **closed vocabularies**, as `basis`/`pv_status`/`count_status` are. #182 persists
nothing: no table, no view, no `years` parameter on the pipeline. The guards are the deliverable, and
they run as one seam (`assert_conforms_to_spine`) **before** the write, so a failure leaves nothing
written.

**(f) `boundary_basis` is an election-grain vocabulary, not the census `basis`.** The census label
answers "borders at census time vs modern"; this answers "borders in force at *this election*". They
disagree precisely where this work happens: for 1824–1860 Virginia the restated (`as_enumerated`)
figure is borders-at-election, while for 1864/1868 the **published** (`present_day`) figure is. Reusing
the census label would stamp an honesty warning on the figure that is correct for that election.
`present_day` stays the honest default; only Virginia's twelve elections 1824–1868 carry
`at_election`, since asserting it for all fifty states is the unverified claim **#208** exists to
settle.

**(g) The boundary succession is corrected at election grain, and D059 is not revisited.**
`BOUNDARY_SUCCESSIONS` holds one entry (Virginia → West Virginia, effective 1863) with the
predecessor's published 1860 figure as an **independently pinned literal**, `1,219,630`. The literal
is load-bearing twice over: it *checks* `apply_virginia_boundary_correction`'s arithmetic rather than
inheriting it (`restated − successor == published`, raising on drift — #208 is the story that could
cause that), and it has to be stated because **the published figure is not recoverable from the
table** at all. That last point **corrects a factual error in D059**, which says the published figure
"stays recoverable from the correction constant": no structured constant holds it — `transform.py`
embeds it only in note prose — and the real recovery path is `VA_row − WV_row`. Pushing the correction
down into the census dimension (a second column, or `basis` in the natural key) was rejected for
D059's own reason: it would drag an election-grain concern into the census grain and reopen the D017
fan-out.

**(h) Coverage exceptions carry their *kind*, and the guard is two-way.** Three entries, in two kinds:
`(1848, Texas)` is `absent_from_source` — the Republic of Texas was not enumerated by the US in 1840,
the figure does not exist, and **4 electoral votes** ride on it; `(1960, Alaska)` and `(1960, Hawaii)`
are `present_but_unparsed` — the figures exist (128,643 / 499,794) in a transposed second table the
parser does not read. Recording the second kind as the first would be a false catalog entry;
recording the first as the second would promise a fix that cannot exist. Population is an honest NULL
either way (D005). `assert_spine_states_covered` raises on an undeclared gap **and** on a stale
declaration, the second being the direction with teeth — a declared exception for a covered cell is a
false published claim nothing else would notice. Completeness is provable only over all 51 sheets, so
`TestRealCorpus` skips unless `USVOTE_CENSUS_CORPUS_DIR` is set and running it is a merge
precondition.

**(i) The Alaska "not backfilled" claim was false in four places.** `tests/_helpers.py`,
`tests/unit/test_census_parse.py`, **D059 point 3**, and `research-census-source.md` §4 all state or
imply that the source does not carry Alaska before 1960. The file carries it back to **1880**; what
starts at 1960 is the block the parser reads. A parser gap, not absent data — and that distinction is
the whole of decision (h)'s two kinds.

Three of the four are corrected **in place**: both test surfaces, and the research file (dated, with
the recovered figures). **D059 point 3 is not edited**, because this log is append-only — *this entry
is its correction*, on the same discipline a retraction follows: the earlier statement stands in the
record and is superseded here rather than quietly rewritten. Read D059 point 3 with this paragraph
attached.

**(j) One parse-level loss fixed in passing.** `_YEAR_LABEL`'s trailing class admitted only whitespace
and ASCII `.`, so South Carolina's 1790 row — whose leaders are U+2026 ellipses — failed its anchor and
was skipped entirely, losing **249,073** with no row at all. One figure in 51 sheets. Immaterial to the
electoral analysis (1790 governs only 1792/1796, below `EC_SPINE_FLOOR`) and fixed because a silent
single-cell loss is exactly what this source's guards are for. Format robustness, so it lives with the
parser rather than in the corrections catalog.

**(k) DC is considered and deliberately needs no correction, which is recorded rather than left
implicit.** #182's acceptance criteria name DC as a hard case alongside West Virginia and
mid-series statehood. For the *conformance* layer the answer is that it needs nothing: DC is not a
state and holds no census-apportioned House seats, but the Bureau publishes its resident population
from 1800, so every governing census from 1960 on (its first election under the 23rd Amendment is
1964) has a figure and the spine-left construction attaches it. No boundary restatement, no coverage
exception, no catalog row. This is recorded because "considered, and needed nothing" and "never
considered" are indistinguishable from a silent absence — and a test asserts DC appears in neither
correction catalog, so the source dropping it, or the spine changing its participation, would surface
as a finding. What *is* special about DC belongs to **#183**: its 3 votes are not apportioned, so the
`seats + 2` identity does not hold for it and it is `(X)` in every apportionment table.

**Rationale.**

Every decision above answers a failure that is **plausible rather than loud**. A wrong governing
census yields a per-capita figure that looks fine; a restatement on the wrong side of a state split
yields a population that looks fine; a missing figure yields a NULL that reads as "no data" rather
than "we know exactly why". So each is a named constant with a guard that fails on the wrong-but-
passing input, and each guard was checked against that standard by running it on bad input rather than
only on good.

The split between (a) and (d) is the load-bearing structural call. A single module would have been
smaller and would have put election-domain law inside a source subpackage, which is the one thing
D015 exists to prevent; and it would have conflated two grains in a package whose own pipeline
docstring warns that this story is where that conflation happens.

**Action required.** A follow-up issue for the transposed second table, recovering Alaska's and
Hawaii's pre-1960 series (**Alaska back to 1880, Hawaii to 1900** — the two tables differ in extent
as well as in column offset) and removing their two `present_but_unparsed` entries. Until it lands, 1960
Alaska and 1960 Hawaii persons-per-electoral-vote are NULL. #184 must also decide, explicitly, whether
it wants the apportionment denominator at 1924/1928 or a freshest-enumeration second field per (c).

**Related:** #182, #181, #183, #184, #208, #129, D005, D006, D015, D017, D024, D026, D027, D041,
D046, D059, `.claude/specs/research-census-source.md` (§4/§7/§10), `src/usvote/apportionment.py`,
`src/usvote/census/conform.py`, `docs/corrections.md`.

## D061: The transposed table is read faithfully; scope stays in the transform, and one coverage kind outlives its last member

**Date:** 2026-09-13
**Issue:** #234 (E10, follow-up owed by D060's Action-required section) · **Builds on:** D005 (no
fabricated values), D059 (the census dimension and its natural key), D060 (the election-grain
conformance layer and the coverage-exception kinds)

**Context.**

D060 shipped with three declared coverage exceptions, two of them `present_but_unparsed`: 1960
Alaska and 1960 Hawaii. Their 1950 resident populations — **128,643** and **499,794** — were
published all along in `tabs15-65.xlsx`, on a **second, transposed table** (race per row, census year
across columns) carrying neither the `NUMBER` nor the `PERCENT` marker `parse_resident_1790_1990`
keys on. Both states cast 3 electoral votes in 1960 and the 1960 election is governed by the 1950
census, so both persons-per-electoral-vote cells were NULL — on a series #184 exposes publicly.

Three things had to be decided, and each has a wrong answer that produces plausible output rather
than an error.

**Decision.**

**(a) The table is detected by its label column, and the anchor is measured rather than argued.**
The header row is the row whose column A reads exactly `Race`. Across all 51 published sheets that
selects **exactly two** — Alaska and Hawaii, pinned by
`TestRealCorpus.test_exactly_two_sheets_carry_a_column_a_race_label`. The label column is preferred
over any rule keyed on *cell shape* because a four-digit *population* is indistinguishable from a
four-digit *year* in isolation and the race-breakdown columns are full of the former — the same
reason `_parse_state_sheet` already keys on `NUMBER`/`PERCENT` rather than on cell shapes.

**Corrected twice before merge (#234 review), and the second correction is why no comparative
figures appear above.** This paragraph first asserted that the shape alternative "fires on **26 of
the 51**" — a figure reproducing under no reading of it. The re-measured counts that replaced it were
then found wrong too, in a subtler way: the rule they described, *"every non-empty cell beyond column
A is year-shaped"*, is **vacuously true** of any sheet whose title row has nothing beyond column A,
so it selects all 51 — while the test cited as its pin quietly required *at least two* such cells,
and therefore pinned a different, stronger rule than the prose stated. Two attempts, two false
statements of one measurement, the second inside the fix for the first.

So the comparative counts are **deleted rather than corrected a third time** (maintainer's call at
the review's second escalation). `TestRealCorpus` in `tests/unit/test_census_parse.py` is now their
only statement, and the claim that survives here — the `Race` column selects exactly two sheets — is
the one whose test pins exactly it. The general lesson is the one this entry keeps re-learning: a
measurement restated in prose beside its test acquires an error the test does not have.

The column→year map is read off that header row and applied positionally to the `Total` row.
**Alaska's year header begins in column B, Hawaii's in column C with column B empty**, so one code
path handles both only because the mapping comes from the header; Hawaii's empty column falls out
for free, since an empty header cell yields no year.

**(b) Off-cycle censuses are emitted faithfully by the parser; the transform decides scope.** Alaska
was enumerated in **1939 and 1929** "instead of" 1940 and 1930 — the sheet's own footnote says so.
Relabelling them to the decennial years would file figures under censuses that never happened (D005),
and `census_year` is in the natural key (D059). But *excluding* them is a which-censuses-are-in-scope
decision, which `parse.py`'s own docstring assigns to `transform.py` — and which
`SOURCE_SPANS["resident_1790_1990"] = range(1790, 2000, 10)` **already makes**, with no new code. So
the parser emits them and the span drops them.

The parser does one thing more: it **raises** on any *other* non-decennial header. A silent skip
would drop a re-issued column without a word — the same shape as the U+2026 leaders that silently
dropped South Carolina 1790 (D060/#182). Absent is silent (49 sheets have no such table); a table
that is **present but unreadable** is loud.

**(c) The two `present_but_unparsed` entries are retired; the kind stays defined with no members.**
`assert_spine_states_covered`'s stale-declaration direction forces the first half — an exception
claims the source cannot supply a figure, so keeping one after the figure is in hand is a false claim
in `docs/corrections.md`. The catalog is now exactly one row, `(1848, Texas)`, `absent_from_source`.

`KIND_PRESENT_BUT_UNPARSED` and `EXCEPTION_KINDS` keep it anyway. **"No instance today" is not "the
concept does not exist"**: the kind is the vocabulary that keeps a defect in *this repo* from ever
being filed as a fact about history, which is the distinction D060 turns on. With no member
referencing it, nothing else in the suite would fail if a "remove the unused constant" cleanup
deleted it, so that is pinned by its own test.

**Rationale.**

The (b) split is the one worth defending, because the smaller version — skip them in the parser —
passes every test and ships identical data. It fails two other ways. It duplicates scope logic the
transform already owns, leaving the module's two readers inconsistent: one faithful, one selective.
And it makes the property **unfalsifiable**: a single "1939 is absent from the frame" assertion
cannot distinguish a parser that skipped it from one that relabelled it to 1940 and then
deduplicated — and the second would put 72,524 people in the wrong census with the suite green.
Split across the layers, each half is checkable: the parser proves 1939 is emitted and 1940 is never
invented, the transform proves 1939 never reaches the frame.

(a)'s `Total` anchor carries the same shape of risk, and the mutant it defeats is **narrower than
this entry first claimed**. On both real sheets a caption row — `(leading dots indicate sub-parts)` —
sits between the header and `Total`, and its cells are empty, so the wide substitution "the first row
after the header" reads blanks, returns NULL populations, and the accept-side assertion on Alaska
1950 kills it unaided. What the published bytes **cannot** distinguish is "the first row after the
header *that carries a parseable number*", which lands on `Total` on both sheets precisely because
that caption carries none. That is the mutant the synthetic sheet — race rows *first* — exists to
kill, and it is pinned there.

**Corrected before merge (#234 review).** This paragraph first said the wide substitution was
byte-identical across every published byte and unkillable by any test reading the fixture or the
corpus. Neither is true, and the plan-time architect pass recorded the same claim, so the plan gate's
own record inherited it. This is #182's surviving-mutant lesson applied before the fact rather than after: there,
every assertion around a regex was an acceptance one, so loosening its reject half changed no output.
For the same reason the NUMBER-block-wins precedence is pinned by a constructed overlap — no year is
published in both tables on either real sheet, so that guard is otherwise dead-tested.

**Consequence.** Alaska's series now reaches **1880** and Hawaii's **1900** (the extents genuinely
differ — Hawaii was an independent kingdom in 1880 — so neither is derived from the other). The
coverage catalog drops to one permanent row, and D060's Action-required item is **discharged** except
for its second clause, which belongs to #184: whether that story wants the apportionment denominator
at 1924/1928 or a freshest-enumeration second field per D060(c). Hawaii's sheet joins the committed
trimmed fixture, because it is the only offline witness to the column-C case — without it, a
"hardcode column B" reading is correct for Alaska, wrong for Hawaii, and green in CI, since the only
other check that sees Hawaii is the corpus-gated `TestRealCorpus`.

**Related:** #234, #182, #184, #129, D005, D059, D060, `src/usvote/census/parse.py`,
`src/usvote/census/transform.py` (`SOURCE_SPANS`), `src/usvote/census/conform.py`,
`docs/corrections.md`, `tests/fixtures/census_tabs15-65_trimmed.xlsx`.

## D062: D060's coverage-exception paragraph and its Action-required section are superseded

**Date:** 2026-09-13
**Issue:** #234 (E10) · **Supersedes:** D060 §(h) and D060's "Action required" section ·
**Builds on:** D061

**Context.**

This log is append-only, and the working rule is that only its **most recent** entry may be edited in
place. D060 is no longer that entry — D061 sits after it — so two passages in D060 that #234 has made
**false** rather than merely dated cannot be corrected where they stand. They are passages a reader
arrives at directly: `conform.py`'s doc-comment and `CLAUDE.md` both cite D060 for the
coverage-exception story.

**Decision.**

**Read D060 §(h) and D060's "Action required" section with this entry attached.**

- §(h) records three entries in two kinds, and says 1960 Alaska and 1960 Hawaii **are**
  `present_but_unparsed` because "the figures exist ... in a transposed second table the parser does
  not read". As of #234/D061 the parser **does** read it. The catalog holds **one** entry —
  `(1848, Texas)`, `absent_from_source` — and `KIND_PRESENT_BUT_UNPARSED` stays defined with no
  member, deliberately (D061(c)).
- "Action required" asks for a follow-up issue covering the transposed second table, and states that
  "until it lands, 1960 Alaska and 1960 Hawaii persons-per-electoral-vote are NULL". That follow-up
  **was** #234 and it has landed: both cells now carry 128,643 and 499,794. **Its second clause
  remains open** — whether #184 takes the apportionment denominator at 1924/1928 or a
  freshest-enumeration second field (D060(c)) — and this entry does not touch it.

Nothing in D060 is rewritten. The superseded text stands in the record as what the project believed
when it shipped.

**Rationale.**

Supersession-in-place is this log's own idiom for a correction: D060 §(i) corrected D059 point 3
without editing it — *"the earlier statement stands in the record and is superseded here"* — and D035
revised D034's mechanism the same way. The alternative, editing D060, would breach the append-only
guard and erase the history the guard exists to keep.

A separate entry rather than a sentence inside D061 is the maintainer's call at #234's scope gate, and
it is the one that matches the rule above: D061 is itself an entry, not a place to amend an earlier
one, and a reader who reaches D060 from `CLAUDE.md` needs the pointer at log level rather than buried
in a neighbour's prose.

**Action required.** None. #234's acceptance criterion 5 — *"`docs/corrections.md`'s
coverage-exception table **and D060** are updated to match; the two kinds stay distinct"* — is
discharged by this entry under the supersession reading, which the maintainer approved at the #234
scope gate; the criterion's wording was amended on the issue to say so.

**Related:** #234, #184, D035, D059, D060, D061, `docs/corrections.md`,
`src/usvote/census/conform.py`.

---

## D063: The published seat series is curated in-repo, not parsed at runtime

**Date:** 2026-09-14
**Issue:** #183 (E10-S4) · **Builds on:** D059, D060 · **Architect ruling:** #183 plan gate, Q1

**Context.**

#183 reconciles the census-derived electoral allotment against the recorded
`total_electoral_votes`. It needs published House seats per state for the **20** censuses that
govern an in-scope election (1820–1910 and 1930–2020; 1920 governs none, per D060). The Census
Bureau publishes that full span in exactly one place: **CPH-2-1 Table 3, a two-page text-layer
PDF** covering 1789–2010, plus a separate 2020 release.

This repo ships no PDF reader, and that is deliberate rather than incidental: `census/parse.py`
reads XLSX with stdlib `zipfile` + `xml.etree` specifically to avoid adding `openpyxl`. Reading
the PDF at runtime would mean **`poppler-utils`** — a *system* binary, unpinnable in `uv.lock` —
on the CI critical path of the one package built to avoid exactly that.

Three shapes were considered. A fourth-looking option, **mixing sources** (the machine-readable
`apportionment.csv` for 1910–2020, the PDF only for the older years), was **falsified at plan
time** and is recorded here because it is the one a later reader will re-propose: the two
published Bureau tables **disagree on 1950 by construction**. Table 3 gives Alaska and Hawaii one
seat each and totals **437**; `apportionment.csv` leaves both blank and totals **435**. Both are
correct — 435 as enacted, 437 as the House stood once both states were admitted — but the 1950
census governs the **1960** election, in which both cast electoral votes, so **only Table 3's
basis reconciles**. A mixed design disagrees with itself at exactly one year and produces a false
mismatch at another.

**Decision.**

**The seats are curated into `usvote/census/seats.py`** as a provenance-carrying constant, on the
`PV_ABSENCE_CATALOG` precedent — available here because the source is a US government work in the
public domain, unlike UCSB under D022. `scripts/extract_census_seats.py` **renders the published table for comparison** — it writes no
file, and its raw output is deliberately not the committed constant: it would emit 1920 (which
governs no election and is omitted) and cannot emit 2020 (which comes from a different published
file). Curating means selecting. The verification path is
`tests/unit/test_census_seats.py::TestRealCorpus`, which re-extracts the published PDF and compares
all **969** PDF-sourced cells, skipping when `USVOTE_CENSUS_CORPUS_DIR` is unset. **One authority for
the whole span**: the 2020 column is folded in rather than stitched from a second live source.

**Rationale.**

- **No new dependency, and no PDF reader in `src/`.** The four extraction hazards — the mirrored
  page 2, the header-driven column→year map, the strict-cell rule, the 1920 exclusion — move to
  the local tool and its corpus-gated test, where CI never meets them.
- **The reconciliation becomes always-on and offline.** With the seats in-repo it runs on *every*
  warehouse build with no corpus present, which is strictly stronger than a gate that fires only
  when someone has snapshotted one. Under a runtime-parse design the gate would have had to either
  skip silently when the seats corpus was absent or couple every build to that corpus.
  **Curating the seats permits this property; the wiring is what delivers it, and #183's first
  revision claimed it while wiring the opposite.** `assert_seats_reconcile` was reachable only from
  `run_census_pipeline`, which reads the population corpus first, and `warehouse.py` gates the whole
  census stage on `census_corpus_dir is not None` — so the gate fired exactly when a corpus was
  present. Code review caught it. `run_warehouse` now calls the guard **outside** that branch, and
  `usvote/__main__.py` catches `SeatReconciliationError` so a breach is a message rather than a bare
  traceback after a multi-minute build.
- **The trade is a transcription surface**, discharged by the same cross-check that any curated
  catalog gets.

**One published cell is corrupt, and the hazard runs opposite to the obvious one.** Michigan's
1980 cell renders as `l8` — lowercase L, then `8`. A strict `int()` **raises**, which is safe; a
permissive `\d+` scavenge silently yields **8**, an 11-seat error wearing a plausible number. So
`_read_cell` rejects any cell that is not wholly `(X)` or digits, and resolves this one only
through a declared `PUBLISHED_CELL_DEFECTS` entry whose value (18) is confirmed from a *different*
published Bureau file. A corpus-gated test asserts the defect is **still present**, so the
declaration cannot outlive the thing it describes.

**Three states per cell, not two.** A digit, an explicit `(X)` (*the source says no apportioned
seats*), and **a key that is absent** (*a curation omission*). The last must fail unconditionally:
collapsed into `(X)`, a forgotten cell needs only a plausible exception declaration to pass, and
the acceptance criterion that an **unexplained** gap fails the build stops being true.
`assert_seats_series_complete` is that guard, spine-left so the census never votes on which states
existed (D006).

**Which direction catches what — stated because the obvious reading is backwards.** The EC fact is
**dense** (D026): a state that cast nothing is an explicit `0`-vote row. So *both* historical
exception kinds — the 14 Reconstruction rows with seats and no votes, and West Virginia 1864/1868
with votes and no seats — are caught by the direction that **iterates the electoral record**, and
an earlier draft of #183's plan wrongly advertised the reverse direction as the West Virginia
catcher. **A reverse guard was written and then removed**: both of its inputs derived from one call
to `spine_participation` over one frame, so its difference was empty for every possible input, and
review demonstrated the whole suite stayed green with its call deleted. It had been documented in
three places as a density-regression backstop it could not be. A guard that cannot fail is the
defect class this repo names as Class B; shipping one *with prose asserting it guards* is worse
than not having it. The check with real teeth is the **stale-declaration reciprocal**: a declared
exception that starts reconciling must fail, since nothing else reads that claim.

**A third exception kind, added under review, for the one row where the *record* is wrong.**
`(1864, Nevada)` reconciles to 3 (one seat under the 1860 census + two senators) and the record says
**2**. Nevada was admitted eight days before the election; the recorded 2 is a count of votes
**cast**, as is that year's national 233. This is the same appointed-exceeds-cast case as 1832
Maryland and 2000 DC, differing only in which figure the Archives printed in the allotment column —
so `total_electoral_votes` carries a cast figure in a slot D041 defines as appointed, and this
reconciliation is the first thing that ever looked. `KIND_RECORD_UNDERSTATES_ALLOTMENT` names that
honestly rather than recording the register as correct there, which would enter the D046 inversion
into a corrections catalog. **The spine correction is deferred to its own EC-domain issue, #243**: it
moves 1864's `ec_denominator` 233 → 234, changing `ec_share_full` and the public API snapshot
content hash. The entry is **self-cleaning** — when that lands, the row reconciles and the
stale-declaration guard requires its removal.

**Scope note.** `SEAT_RECONCILIATION_EXCEPTIONS` holds **17** rows in three kinds. 1872 has **none**
— a finding, not a silence: every state was readmitted, and Arkansas's and Louisiana's refused
votes are a `count_status` matter (D046), not an allotment one. Georgia 1868 is likewise absent:
its nine votes were `disputed` (D044) and its allotment intact.

---

## D064: Persons-per-electoral-vote is a view over a persisted election-grain table

**Date:** 2026-09-18
**Issue:** #184 (E10-S5) · **Builds on:** D059, D060, D063 · **Architect ruling:** #184 plan gate, Q1–Q4 (Q3 overridden by the human)

**Context.**

#184 exposes **persons per electoral vote by `(election_year, state)`** — the derived series E10
exists to produce. The numerator is the governing-census resident population; the denominator is
the **appointed** allotment the EC fact records (`total_electoral_votes`, D041's appointed measure).
Public exposure on `/v1` is **not** in this story: it was split out as **#245**, sequenced after
#243 so one D034 content-hash cutover serves both.

The question the story opens with is where the ratio's *input* comes from. #182 built exactly the
right frame — `build_election_population`, returning `ELECTION_POPULATION_COLUMNS` at
`(election_year, state)` grain behind four guards — and then **threw it away**: #182 persisted
nothing, so there was no relation for a view to read.

**Decision.**

**(a) The election-grain frame is persisted as `dwh.election_population`, and the view is a thin
ratio over it.** The pure-SQL alternative — a view joining `dwh.census_population` against the EC
fact, with the governing-census calendar rendered as a `VALUES` CTE — is rejected as a blocking
design error, and the decisive argument is not duplication in general but one specific
irrecoverability: **D059 keeps `basis` out of the census natural key**, so `dwh.census_population`
holds only the *restated* Virginia row. The published 1860 figure exists nowhere in the warehouse;
it survives solely as the pinned literal in `BOUNDARY_SUCCESSIONS`. A SQL view would therefore
either surface the wrong Virginia population for 1864 and 1868, or copy that literal into a query —
a second copy of a constant whose entire purpose is to *check* the first. One derivation, in
pandas, run once.

The pipeline now writes both census tables in **one transaction**, from **one build** of the frame:
`build_and_validate_election_population` runs the four guards and returns what it validated, so the
object the guards certified is the object that reaches the database. `assert_conforms_to_spine`
remains as the discarding wrapper, and both spellings are pinned by the guard-coverage test —
otherwise the seam that actually runs before a write would be the unpinned one.

**(b) `population_series` is appended to `ELECTION_POPULATION_COLUMNS`, carried as a column rather
than asserted as a literal.** The acceptance criteria require the view to state which series its
denominator came from. Emitting `'resident'` as a SQL literal would keep saying `resident` on the
day a second series is admitted as data — which is the one thing D059 created the census `series`
column to allow. The label is **NULL exactly where the population is NULL**, and the coupling is
asserted in both directions: writing `'resident'` beside an absent figure asserts the provenance of
a value that does not exist, and a figure whose label went missing is what a merge that dropped the
column looks like while every other check still passes.

**(c) There is no `per_capita_status` column; a NULL ratio is explained by its own operands.** The
design gate proposed a third vocabulary (`no_population_figure` / `electoral_votes_withheld` /
`computed`); **the human overrode it, and the override is correct** — though not by the route
originally offered. It is *not* true that the reasons sit in `dwh.votes`: `COUNT_STATUS_OVERRIDES`
holds four entries and `ELECTORAL_VOTE_SHORTFALLS` two, and **none of the fourteen zero-allotment
cells is in either**, because `count_status` asks whether *cast* votes were counted and these
states cast nothing. The reasons are in `census/reconcile.py`'s `SEAT_RECONCILIATION_EXCEPTIONS`
(#183), catalogued in `docs/corrections.md` with statutory citations. The conclusion stands anyway:
the view carries `population`, `total_electoral_votes`, `coverage` and the ratio, so the two null
causes — no governing-census figure, or a zero allotment — are readable off the row. A status
column would be derived from two of its own neighbours and carry nothing beyond them.

**What enforces that on the live view is the SQL, not a Python guard — corrected under review, where
the first version of this paragraph said otherwise.** `NULLIF` plus SQL's NULL semantics make the
ratio's NULL set exactly `population IS NULL OR total_electoral_votes = 0`, in both directions, so
the property holds by construction. **That argument has one premise, and it is worth stating
because it is invisible at the call site**: `total_electoral_votes` is `not null` in the
`dwh.election_population` DDL. Widen that column to accept NULL and `NULLIF` passes the NULL
straight through — the ratio goes NULL for a reason the row cannot explain, breaking the
honest-gap promise without a line of `per_capita.py` changing. Surfaced by #184's round-2
re-check, which declined to accept the by-construction claim without it.
`assert_ratio_null_only_where_explained` and `assert_no_fan_out`
are **offline oracles**, called by tests and deliberately **not** by `create_per_capita_view`; the
shipped fan-out guarantee is the table's `UNIQUE (election_year, state)` constraint. That is a real
departure from `create_ec_pv_views` and `create_hybrid_views`, which *do* run guards as
preconditions, and the discriminator is whether the property can fail: `assert_db_pv_matches_ec` and
`assert_no_winner_tie` guard data-dependent facts a view cannot express, while these two check
something the schema has already made impossible — at a cost of one full 2,204-row read per
`rebuild_views`. The human's ruling at the review stop was YAGNI: keep them as oracles, correct the
prose. Both directions still matter *as an oracle contract* — an unexplained NULL would break the
honest-gap promise, and a figure with no operands to compute it from would mean something
synthesized a number.

**(d) The division guard is `NULLIF`, and it is necessary by measurement rather than inference.**
Settled in a throwaway `postgres:16` container at plan time: `1.0::double precision / 0` **raises**
`division by zero` — Postgres does not yield infinity — and, the part that decides the shape,
**`CREATE VIEW` over a zero row succeeds while the `SELECT` is what fails.** An unguarded view
therefore builds green and breaks latently at read time. Fourteen `(election_year, state)` cells
are exactly that case: eleven states in 1864 and three in 1868, whose votes were withheld. The
numerator's `::double precision` cast is separately mandatory — Postgres integer-divides two
integers and would emit a plausible-looking floor-divided count. The pandas oracle **explicitly
masks a zero denominator**, because numpy divides `x/0` to `inf`, a *number* where the view
produces an absence; without the mask the two expressions would disagree on precisely the fourteen
cells the guard exists for. The differential integration test's year subset therefore **must**
include a zero-allotment year, or neither half is exercised.

**(c-bis) The view rebuild lives in each entry point's composition layer, not in the shared
pipeline.** Found under review, by reproduction against a live database: `create_table(replace=True)`
issues `DROP TABLE ... CASCADE`, so a `python -m usvote.census load --replace` took the dependent
view with it and left it dropped while exiting 0 — and a *plain* `census load` never created the view
at all, which only `python -m usvote all` did. The repair goes in `usvote/census/__main__.py::
_run_load`, **not** in `run_census_pipeline`. A per-package `__main__` is a composition root under
D027 exactly as `warehouse.py` is, so each entry point's composition layer owns view creation
(`all` → `rebuild_views`; `census load` → `_run_load`) while the shared pipeline stays view-free like
its MIT and UCSB siblings. Putting it in the pipeline would have built the view twice on an `all`
build and split view-ordering knowledge across two modules, undercutting `rebuild_views`' documented
role as the one place it is expressed.

**(e) The view builder skips when its input is absent, where every other view builder raises.**
`create_per_capita_view` probes `dwh.election_population` and returns `False` rather than raising.
The asymmetry is the decision: PV is **not optional** — every warehouse has it, so a missing
resolved view is a broken build — while census **is** (`python -m usvote all` auto-detects
`USVOTE_CENSUS_CORPUS_DIR` and skips census with a NOTICE when unset), so on a public EC + MIT
clone the input legitimately does not exist and `rebuild_views`' own contract is to make views
consistent with *whatever facts are present*. **D063's argument for calling a guard unconditionally
does not transfer**, and the discriminator is what the thing reads: `assert_seats_reconcile` moved
out of the census branch because it reads always-present inputs, so gating it made it fire only
when a corpus happened to exist. A *view* reads a relation that exists only when census loaded.

**(f) The module lives at `usvote/census/per_capita.py`, not at the top level — and the plan said
otherwise.** #184's approved plan placed it beside `join.py` and `hybrid.py` on cohesion grounds,
the design gate having established that census placement was *permitted* rather than forced.
Implementation found the top-level placement is **not available**: the view must name
`dwh.election_population` and its column contract, both of which are census's, and
`test_no_top_level_module_imports_a_source_subpackage` forbids exactly that import from every
top-level module but the two composition roots (D006/D015). The alternatives were to copy the
contract into a second place or to exempt a module from a layering invariant to keep a filename.
This is recorded rather than quietly done because the plan's own text says the opposite. What makes
census placement legal is that the layering guard is a literal scan for **`dwh.votes`**, and nothing
here names it: the appointed allotment arrives as a *column* on `election_population`.
`usvote/warehouse.py` composes the builder beside the join and hybrid ones as planned — a
composition root sits above every source and imports from all of them (D027).

**Rationale.**

- **The Virginia irrecoverability is the durable half of (a).** Duplication arguments are
  aesthetic until one of the duplicated things cannot be recovered; this one cannot, and it is the
  same fact D059 chose deliberately and D060 then had to correct a claim about.
- **Each of (b), (c) and (d) answers a failure that produces a plausible wrong number rather than
  an error** — a stale series label, an unexplained absence, a floor-divided ratio — which is the
  standard this epic has held to throughout.
- **(e) is the one place this story loosens something**, and it loosens it toward the public clone,
  which is the population D022 makes the default.

**Scope note.** The per-capita series reaches **no public surface** in this story: no snapshot
table, no `SNAPSHOT_SCHEMA_VERSION` bump, no `/v1` route, no `usvote/api/` change. #245 owns all of
it, and carries the architect's C8 finding with it — a new snapshot table's values sit **outside**
the content hash, which covers only the `ec_pv` rows, so a census reload that changes a population
figure would move per-capita numbers without firing the D034 edge-cache cutover.

---

## D065: The repo is MIT + CC-BY-4.0, and the prose grant is closed rather than carved

**Date:** 2026-09-19
**Issue:** #249 · **Relates to:** D014, D016, D022, D030 · **Supersedes:** nothing (Apache-2.0 was never decided)

**Context.**

`LICENSE` was Apache-2.0 from the first commit — `e38e448`, 2021-12-07, in which it is the *only*
file. That is the signature of GitHub's "add a license" dropdown at repo creation, and nothing in
this log, no source header, and no SPDX tag ever recorded a rationale for it. `git shortlog` shows
one human under two identities, both the maintainer's, so no contributor's grant was made under
Apache terms. Every other project in the account is MIT. This entry exists so the question is not
re-litigated on the assumption that a deliberate choice is being reversed: **there was no choice to
reverse.**

What Apache-2.0 buys over MIT is an express patent grant with retaliation (§3), a trademark
disclaimer (§6), and NOTICE / state-changes obligations (§4). This repo is a scraper, a star
schema, and a read-only API: no patentable subject matter, no marks, and NOTICE machinery that is
pure overhead for a solo project. Anyone who pulled an earlier commit keeps Apache rights to *that*
commit, which costs nothing.

**Decision.**

**(a) Code is MIT; prose under `posts/` and `docs/` is CC-BY-4.0.** MIT is a software license and
says nothing sensible about an essay; `posts/` is a published blog series and `docs/` is a set of
browsable catalogs. CC-BY says the thing actually wanted — reuse freely, with attribution. The
MIT `LICENSE` carries a trailing **Scope** block naming the split, which is the half that makes the
dual license bind: without it an unscoped MIT grant sits over the same prose and a recipient may
simply take that instead, owing no attribution.

**(b) The prose grant is a closed positive sentence with its exclusions *inside* it**, not a grant
beside a not-covered list. A license is a grant, so **over-inclusion is the dangerous direction and
under-inclusion is cheap**. An exclusion that lives in a Scope section or a bulleted list next to
the operative sentence does not carve anything out — the sibling `claude-code-loop` port shipped
exactly that shape and three review lenses caught it. `LICENSE-prose.md` therefore reads *"everything
committed under `posts/` and `docs/`, whatever its format, … except third-party material quoted
within it"*, and everything after that sentence is explicitly explanatory. Scoping **by path rather
than by content type** is part of the same choice: a content-type definition ("markdown text,
images, diagrams") leaves every `.csv`, `.json` or `.sql` asset beside a post unlicensed, which in
a data project is most of the interesting material. **`LICENSE`'s exception is worded to the same
axis** — "everything committed under `posts/` and `docs/`, whatever its format" in both files — so
the pair cannot leave a file claimed by both or by neither. An earlier draft excepted "the prose
content under" those directories, which would have handed the first `.csv` added beside a post to
MIT and CC-BY at once: the exact over-inclusion this clause exists to prevent, reintroduced by the
*other* file.

**(c) `docs/ucsb-html-formats.md`'s verbatim UCSB markup is rewritten schematically rather than
carved out.** Three fenced blocks held real UCSB bytes — the Case 1 legislature-chosen `<tr>`, the
Case 2 non-participation footnote, and the Case 4 `0.0`-percent decoy row with its Alabama total.
A blanket CC-BY over `docs/` would have purported to grant redistribution and adaptation rights
over content D022 says this repo holds none for, which is the exact overclaim D022 and D030 exist
to prevent. All now carry only the sentinel substrings the parser actually matches on
(`electors chosen by state legislature`, `did not participate`, `--`, `0.0`), with everything else
a `[placeholder]`. **Four blocks, not three:** Case 3 was held up as the model the others were
rewritten toward, and on inspection it still opened `<td>Connecticut</td>`, so it was schematized
with them — a reminder that the exemplar is the last thing anyone re-reads.

**What this does and does not achieve.** No fenced block in that file now reproduces UCSB
expression, which is the form that made a CC-BY grant over `docs/` untenable. Short verbatim
strings remain outside the blocks, where **the exact token is the finding** and a placeholder would
erase it: the source typos `HORACE GREEFLEY` and `New jersey`, two UI prose fragments in the
row-classification catalog, and the published percents in §4 and §9. Those are covered by the
exclusion in (b)'s grant sentence, not by their size — D022's own rejected option 1 says an excerpt
"reduces the volume redistributed but not the fact of it; the licensing question is unchanged by
size", and that reasoning is not weakened by being inconvenient here.

**The same is true of `posts/`, and the asymmetry is deliberate.** The 1864 post quotes the Case 2
footnote verbatim — the identical sentence removed from `docs/` — to make a point about how two
sources record the same absence, and it is left in place. Quoting a sentence in an essay for
commentary is the ordinary case the exclusion is written for; reproducing a source's markup in a
reference file is not, because there the bytes are the artifact rather than the subject. So `docs/`
gets the strong treatment (the ambiguity removed) and `posts/` relies on the exclusion (the
ambiguity documented). Preferring the first where it is available does not mean the second is
unsound — it means (b)'s exclusion has to be operative, which is why it sits inside the grant.

**(d) The attribution term names the license, because CC BY 4.0 requires it.** §3(a)(1)(C) obliges a
reuser to indicate the material is licensed under the Public License and to include its text, URI,
or hyperlink — a **different** duty from §3(a)(1)(A)'s retention of supplied notices. The template
this port was taken from asks for creator credit, a repository link, and an indication of changes,
and never for the license link, so a reuser following it exactly produces a non-compliant
attribution.

**(e) `.claude/specs/` stays MIT and the root `README.md`/`CLAUDE.md` stay MIT.** Both document the
codebase; a third licensing surface would buy nothing. `posts/README.md` sits inside `posts/` and
follows it. `license-files` in `pyproject.toml` keeps `LICENSE` alone — the sdist and wheel contain
no prose, so shipping the prose license with them would assert coverage over nothing.

**(f) "MIT" is now overloaded on this repo's provenance surface, and the fix is prose, not code.**
`usvote/api/provenance.py` maps `SourceDisplay(code="MIT", name="MIT Election Lab")`; `MIT` is a
**source** code there and in `meta.provenance`, `docs/api-snapshot.md`, and D016. Writing
`license = "MIT"` into `pyproject.toml` puts a second, unrelated meaning of that token into exactly
the surface that exists to keep provenance unambiguous. The README License section disambiguates in
one paragraph. **No code changes**: the snapshot's source/license codes are untouched, `ec_license`
still emits `US-PD`, and `CC-BY-4.0` **remains an unknown license code** that
`provenance.license_display` rejects — `tests/unit/test_api_provenance.py::test_unknown_license_fails_loud`
uses it as its sentinel and passes unmodified. Adding it to `_LICENSES` would be a real regression,
letting a nonexistent *data* license through the D005 fail-loud guard. The repo's prose being CC-BY
and no served row being CC-BY are simply different facts.

**(g) The affiliation disclaimer ships on the API surface as well as the README, and does not bump
`API_VERSION`.** The README is read by developers browsing GitHub; the domain-confusion risk lives
with whoever curls `api.us-presidential-election-center.org` or opens `/docs`, and that domain reads
like an authority it is not. The home is `_DESCRIPTION_TEMPLATE` in `usvote/api/app.py` — one
literal that both `_install_live_openapi` and the static `API_DESCRIPTION` render from, so the two
cannot drift. The paragraph carries no tokens, so `_render_description` is unchanged. The bump rule
in `API_VERSION`'s docstring is *the served contract changed* (0.2.0→0.3.0 for pre-1976 years going
404→200; 0.3.0→0.4.0 for the five hybrid fields); a description string is not the contract, so
**0.4.0 stands**. The snapshot content hash is unaffected — the OpenAPI description is served, never
snapshotted — and no `/v1` response body or model changes. The disclaimer deliberately does *not*
go in `meta.provenance` or `/v1/meta`: that would change a public response model, bloat every
response with a constant string, and turn a documentation statement into a data field.

**(h) `AI-DISCLOSURE.md` names only gates this repo actually runs, and says which are conditional.**
The failure mode a diligence statement exists to prevent is over-claiming review rigor, so the file
separates three tiers: `ci.yml` has no path filter and its `ruff`/`mypy`/unit, live-Postgres
integration, and container-boot jobs run on **every** PR and push to `main`; the architect pass
(`loop.config.md` §2) and `/security-review` (§4) fire **by route and trigger**, and are skipped for
docs-only changes like this one; and the UCSB and census `TestRealCorpus` tiers plus the #167
overlap gates **cannot run in CI at all**, so they are local-only merge preconditions no green
checkmark proves. That third tier is three mechanisms, not one, and the file says so rather than
collapsing them: the UCSB corpus is absent because D022 forbids committing it; the census corpus is
absent for reproducibility and size, its publications being public domain and its bytes already
committed as fixtures; and the overlap gates are warehouse-build gates that stand down on an empty
`pv_ucsb` table, with unit tests over synthetic frames that do run every build. Collapsing them
would have attributed a licensing motive to a public-domain source. The file also records that the 2021–2022
notebook and `db_tools.py` predate any AI involvement, rather than letting "built with Claude Code"
read as covering the whole history.

---

## D066: A per-capita denominator uses borders at the election — vintage, footprint and provenance are three separate axes

**Date:** 2026-09-21
**Issue:** #253 (E10) · **Raised by:** #208 §6.6 · **Consumed by:** #251 ·
**Builds on:** D059, D060, D064 ·
**Supersedes:** three statements of a span this entry makes false or partial, and the spans differ
because the statements sit at different grains — **D059 point 4**, census-grain, false for the
**1800–1840 censuses**; **D060 §(f)**, election-grain, false for **elections 1824–1844** (both
Family A below); and **D060's Context item 2**, true on the West Virginia axis only (Family B
below).

**Context.**

`dwh.election_population` and the `dwh.election_per_capita` view divide a census population by an
electoral-vote allotment. #208's boundary sweep asked which **footprint** that population is stated
on — the borders in force at the **election**, or the basis the state's **apportionment** was
computed on — and deliberately did not answer it. The two differ exactly when a boundary moved
between a census and an election, which is every case #208 examined.

It decides a live number and a criterion question: whether the Alexandria correction #251 ships
covers six elections or seven, and whether the **criterion** clears Ohio of a Toledo Strip
residual for 1840. (Whether such
a residual *exists* is a separate question this entry does **not** settle — see (i).)

One premise in #253 is imprecise and is corrected rather than inherited. The issue says
`conform.py` and `apportionment.py` "encode different answers". In `src/`,
`governing_census_year` is only ever a **vintage** selector — `build_election_population` picks
which census year's population to merge, and `usvote/census/reconcile.py` picks which
apportionment's seats to read — and never selects a footprint. `apportionment.py` encodes no
footprint answer at all. The contradiction was between #208's **report**, which used the
apportionment basis throughout and said so, and `conform.py`, which both states and implements
borders-at-election.

**Decision.**

**(a) Borders at the election governs `dwh.election_population` and `dwh.election_per_capita`.**

**(b) Three axes, not two.** Naming only two deflects the opposing case instead of answering it:

1. **Vintage** — which census supplies the figure. `governing_census_year`. An apportionment fact.
2. **Footprint** — which territory the figure describes. `boundary_basis`. **The axis (a) rules on.**
3. **Denominator provenance** — where `total_electoral_votes` came from. An apportionment artifact.

The apportionment-basis case is that axis 3 is apportionment-derived so axis 2 should be. Answered:
axes 1 and 3 are apportionment facts and axis 2 is not, because they answer different questions —
*whose allotment is this* versus *whose people are these*. So both modules are already right, and
#253's AC-2 resolves on its third branch.

**(c) Why — the deciding argument is structural.** Apportionment basis is **not consistently
implementable at election grain**, and the shipped code had to violate it to be correct.
`build_election_population` is spine-left: its rows are the states that participated *in that
election*. For 1864 the governing census is 1860, and Virginia's apportionment-basis footprint
includes the West Virginia counties — but West Virginia is its own row in the same frame with its
own 376,688 people, so those people sit in two rows of one frame. That is the defect D060 found and
`BOUNDARY_SUCCESSIONS` fixes, restoring the published 1,219,630 and labelling it `at_election`.

Two precision notes, because overstating this would be its own false claim:

- **The blast radius is aggregates only.** Virginia holds zero electoral votes in 1864 and 1868, so
  no per-state figure is affected; the defect is live for any **aggregate**.
- **Stronger, and free.** Under apportionment basis West Virginia's own 1864 footprint is
  **undefined** — its 5 electoral votes came from the admission act, not the 1860 apportionment, so
  there is no apportionment footprint to name. A criterion that cannot assign a value to a
  participating state is not a criterion.

**(d) The counter-argument, and why it loses.** Axis 3 is apportionment-derived: 1848 Virginia's 17
electoral votes were apportioned from the 1840 *enumerated* Virginia, which excluded Alexandria,
while (a) divides them into a population that includes it — a real within-row incoherence of about
0.8%. It loses because (c)'s failure is a cross-row double count of an entire state, and for West
Virginia an undefined value. The bounded, nameable error is preferred to the unbounded one.

**(e) The criterion is not the label, and `boundary_basis` has three states in practice.** The
criterion is what the column tries to be; the label reports whether a row is established to achieve
it. **(a) relabels nothing.**

D060 gave the label two readings — achieved (`at_election`) and unverified (`present_day`). #208
created a third: **established NOT to achieve it.** Six rows are in it: `(1824, 1828, 1832, 1836,
1840, 1844) × Virginia` carry `at_election` — `build_election_population` maps `as_enumerated` to
`at_election`, and `VIRGINIA_CORRECTION_CENSUSES` makes every 1790–1860 Virginia census row
`as_enumerated` — on figures #208 §5.2 proves include Alexandria County.

**Those six keep `at_election` until #251 makes it true.** `present_day` asserts *"we have not
established this is the as-at-election figure"*, which is false — the defect is established and
quantified at 0.79%–0.91%. And no third value is minted for a condition #251 deletes: that would be
a migration on a CHECK-constrained column for a transient state.

**(f) The span is a RULE, never a year list — and it is TWO sets, which must not be conflated.**
Both are derived over `ec_ingest_years()`; for Alexandria the effective date is **7 September
1846**.

- **The correction set** — elections whose figure must have Alexandria subtracted: those **held
  before the effective date** whose governing census carries an Alexandria cell. Executed, that is
  the six in (g).
- **The reversal set** — under a census-grain correction, elections where that subtraction must be
  undone, because the election was held *after* the effective date while its governing census
  precedes it:
  `governing_census_year(Y) < effective < Y`. Executed, that is **{1848}**, and it is the
  **complement** of the correction set within the seven elections those censuses govern.

The two are complements, not synonyms, and only the second is a *reversal*. Stating the rule as a
derivation rather than a list follows `usvote/pv/absences.py`'s `CURATED_YEARS` pattern, and
`governing_census_by_election` already defaults over the spine the same way. A frozen list
under-corrects **silently** if D010 widens the spine below 1824: the **correction** set grows to
take in 1804–1820, where the 1800 (5,949) and 1810 (8,552) Alexandria cells become live, while the
reversal set stays `{1848}`.

**(g) Alexandria is SIX elections: 1824, 1828, 1832, 1836, 1840, 1844.** `governing_census_year`
maps both 1844 and 1848 to the 1840 census, and retrocession on 1846-09-07 put Alexandria inside
Virginia for November 1848 — so the file's Alexandria-inclusive figure is **correct** for 1848.
In-span Bureau figures: 1820: 9,703 · 1830: 9,573 · 1840: 9,967. #208 §1's "seven" is the
apportionment-basis count and is superseded by (a). The rank flip §3.1 reports for 1832/1836/1840 is
untouched — all three are inside the six.

**(h) Two verified constraints on #251's mechanism — findings, NOT a prescription.** Both were
established by **executing** the code, not by reading it:

- **H1 — the census-grain key is over-permissive.** `assert_no_interpolated_population` admits a row
  on **either** of two branches: it matches the census table's figure, or it matches a declared
  restatement. Because `allowed_restatements` is keyed on the census year, a pin motivated by one
  election licenses that value for *every* election that census governs. **Executed:** with
  `(1840, "Virginia")` pinned, a **wrong** 1844 carrying that value is accepted. The key shape
  therefore does not *block* the six-election answer; what it loses is the ability to tell the two
  elections apart.
- **H2 — the `BOUNDARY_SUCCESSIONS` idiom can neither express nor verify this correction.**
  `apply_boundary_successions` verifies `restated − successor == published` and **raises** when the
  successor has no row; Alexandria's counterparty is the District of Columbia, which does not
  participate in 1848 (DC first participates in 1964). And the idiom is semantically inverted: it
  models a predecessor **losing** territory to a **participating successor state row**, whereas
  Alexandria is Virginia **gaining** from a non-participating jurisdiction. **Executed:** a
  literal entry raises `Virginia in election 1848 needs its published 1840 figure, but the pin
  cannot be verified: … District of Columbia is absent.`

**Those two bullets are the whole of what this entry asserts about #251's mechanism
constraints.** Both are records of what
was run and what came back. This entry deliberately does **not** go on to say what they imply for
#251 — whether an election-grain key is necessary or merely prudent, and what shape a working
applier takes, are #251's to determine against whatever it builds. Earlier drafts of this section
did characterise them, and every such characterisation was found false on execution.

**Why this stops at constraints.** Not because a decision log may not carry implementation-shaped
content — it may, and splitting decisions across documents to keep the log "pure" would forfeit the
single source of truth it exists to be (maintainer's ruling, 2026-09-21). The reason is specific:
**the design space is open.** At least two routes exist and they have different consequences:
correcting at census grain in `transform.py`, which is what raises the question of an election-grain
reversal at all; or correcting purely at **election** grain, leaving the census row as published.
Which constraints bite, and how hard, depends on that choice — which is precisely why this entry
records the constraints and leaves the choice. The census-grain route carries a real argument —
it is what finally makes
`basis = as_enumerated` **true** for those rows (#208 recommendation 1) — but that is for #251 to
weigh, not for #253 to rule.

**The count is consumable as a specification, not as a licence to implement it a particular way.**
Six is (f)'s **correction** set — elections held before 1846-09-07 whose governing census carries an
Alexandria cell — and neither the effective date nor `governing_census_year` touches the guard or
the applier, so nothing in (h) disturbs it.

**(i) The criterion no longer clears Ohio for 1840; whether a residual exists is CONDITIONAL.**
Under (a) the apportionment-basis reading that cleared Ohio is superseded. **Whether Ohio in fact
carries a residual depends on #208 §6.5's ATTRIBUTED premise** that the strip was never restated out
of Michigan's column; *if* that premise holds, Ohio is short by exactly what Michigan is long.
Immaterial on either branch: condition 3 of #208's §3 threshold fails — no source gives the strip's
population. **This entry settles the criterion and upgrades no evidence label.** The cession took
effect 26 January 1837, *after* the 1836 election, so 1836 is unaffected on either criterion.

**(j) `usvote/census/reconcile.py` is untouched, and why is the cleanest illustration of (b).**
#183's seat reconciliation reads `governing_census_year` as a pure vintage selector — three call
sites, all choosing which apportionment's seats to load — and compares published seats against the
recorded allotment. That is an **apportionment question end to end** — both sides of its equality
are apportionment artifacts — so it is correctly on the apportionment basis. Two surfaces in one
repo legitimately sit on different bases because they ask different questions.

**(k) No figure moves — but shipped statements become false or partial, in TWO families needing
OPPOSITE treatments.**

**Family A — flatly false, corrected.** The sentence reads that for **1824–1860** Virginia's
restated figure **is borders-at-election**. False for 1824–1844, whose figures include Alexandria —
borders-at-election is exactly what Alexandria breaks. **Four sites:** `conform.py`'s
`BOUNDARY_AT_ELECTION` doc-comment and the `docs/corrections.md` sentence under "Census conformance
to the electoral record (#182)" → "Boundary succession…", both repaired in place to
**1848–1860**; and **D059 point 4** and **D060 §(f)**, both superseded above rather than edited, on
the **D062** precedent.

**Family B — narrowly TRUE, qualified.** The sentence reads that the #181 restatement **is correct**
for 1824–1860. It *is* — **on the West Virginia axis**, which is what it contrasts. It is not false;
it is silent about a second axis, and after (a) that silence reads as a licence to leave 1824–1844
alone. Four sites: `conform.py`'s `BOUNDARY_SUCCESSIONS` doc-comment and the 1864/1868 row in
`docs/corrections.md`, both qualified to the West Virginia axis; **D060's Context item 2**,
superseded above; and **`CLAUDE.md`**, deferred to **#255** — outside this change's file scope, and
this project batches `CLAUDE.md` edits into a dedicated pass with the causing change already merged.

**Correcting a false sentence and qualifying a true-but-partial one are different acts**, and the
two families are listed separately so neither is mistaken for the other. **The correct span is
1848–1860, with 1824–1844 pending #251.** Nothing in D059 or D060 is rewritten; the superseded text
stands in the record as what the project believed when it shipped.

**Rationale.**

The choice had to be made somewhere, and #251 was the alternative — the wrong place: a `src/`
constant would have encoded six-or-seven by implication, with no argument attached and nothing to
point a later reader at. #208 filed #253 rather than answer it because the sweep's remit was *which
cases are material*, not *what a denominator means*.

Recording the span as a rule (f) rather than as a list follows this repo's preference for
derivations where scope can widen — `pv/absences.py`'s `CURATED_YEARS` and
`GOVERNING_CENSUS_BY_ELECTION` are the precedents. The failure mode a list invites is silent
under-correction, not a loud error.

**One process note, because it shaped (h).** An earlier draft of this entry ruled a four-item
mechanism for #251 and justified it by claiming the guard would *refuse* the six-election answer.
That claim was derived by **reading** the guard; executing it inverts the conclusion, and the
prescription it produced raises in `apply_boundary_successions` — the **applier**, not the guard
it named. Both are gone from the decision
above. The lesson is not that a decision may not be implementation-shaped — it may — but that
**a decision-grade claim about what code will do must be executed before it is recorded.**

**Action required.**

**#251 inherits (f) and (g)** — the span as a rule, and six elections — **plus (h) as two verified
constraints, not a mechanism.** Its body is amended for three things: "seven" → six, a stale
Toledo line, and a withdrawn refusal claim that a correction banner there now records.
**#208 stays open until #251 lands.**

**`CLAUDE.md` is deferred to #255**, covering its Family B sentence and the absent D066 entry.

**#245's sequencing was restated on 2026-09-21** (issue comment) with the corrected count — done,
not owed. D064's scope record still stands: a **new** snapshot table sits outside the content hash,
so folding per-capita rows into that hash remains #245's own acceptance criterion.

**The Toledo Strip stays open as a magnitude**, not as a criterion. One figure closes it: the 1830
census enumeration for the strip's territory within Monroe County, Michigan Territory. Filing that
is not owed here.

**Related:** #253, #251, #208, #245, #255, #183, D059, D060, D062, D063, D064,
`.claude/specs/research-boundary-sweep.md`, `src/usvote/census/conform.py`,
`src/usvote/apportionment.py`, `docs/corrections.md`.

---

## D067: Alexandria is removed at census grain and put back for 1848 at election grain

**Date:** 2026-09-24
**Issue:** #251 (E10) · **Builds on:** D059, D060, D066 · **Discharges:** D066(e)'s interim third
state of `boundary_basis`, and #208's last open item

**Context.**

D066 ruled that a per-capita denominator uses the borders in force at the election and fixed the
Alexandria span as a rule: a **correction** set (elections held before 7 September 1846 on a census
that carries an Alexandria cell, which is 1824–1844 over today's spine) and a **reversal** set
(`governing_census_year(Y) < effective < Y`, which is {1848}). It deliberately left the grain of the
fix open. Correcting at census grain in `transform.py` makes `basis = as_enumerated` true for the
1800–1840 rows, but it needs a reversal for 1848. Correcting only at election grain leaves the
census rows as published, and so leaves them carrying a label that is known to be false. D066(h)
recorded two executed constraints: a census-keyed D005 pin is over-permissive (H1), and the
`BOUNDARY_SUCCESSIONS` idiom can neither express nor verify this case (H2).

**Decision.**

**(a) Census grain, plus an election-grain reversal.** `transform.ALEXANDRIA_RETROCESSION` holds the
five Alexandria figures. Four are Virginia Note 2's, as printed. 1810 is 8,552: Note 2 prints
8,852, which is a misprint, and the value rests on the published `Arlington` row, with the District
note's subtraction as the tiebreak. `apply_alexandria_retrocession` subtracts them in a **separate
step after** `apply_virginia_boundary_correction`, so the 1800–1840 Virginia rows become the
enumerated Virginia as the Bureau composes it from published components. That is the enumerated
figure by construction for 1800, 1830 and 1840. For 1810 and 1820 it matches the original-return
totals, both CONTRADICTED against the 1850 restatement (research §5.4). `conform.BOUNDARY_RETROCESSIONS` is built from the same constant, and
`apply_boundary_retrocessions` adds the figure back for the derived reversal set. Neither set is
listed as years.

**(b) A new shape, not a succession entry.** `Retrocession` is a recipient **gaining** territory from
a jurisdiction that may hold no row, which is the inverse of `BoundarySuccession`. Keeping it
separate is what H2 requires.

**(c) The D005 guard admits the reversal keyed on the election.** `assert_no_interpolated_population`
takes `retrocessions=` beside `successions=` and admits a reversal only at `(election_year, state)`.
That answers H1: 1840 governs both 1844 and 1848 and only 1848 may carry the added-back value.
Successions stay keyed on the census because the elections a succession pin serves (1864, 1868)
want the same value. This is a scope choice, not a claim that the census key is right in general.

**(d) The reversal is checked for consistency, and nothing verifies it independently.** The
District does not participate in 1848, and both sides read one constant, so any cross-check is
circular (H2). `assert_retrocession_restored` pins the mechanism's footprint (exactly the figure, on
exactly the reversal set) and is labelled a consistency check. The values are pinned against the
real corpus by the corpus-gated `TestRealCorpus`.

**(e) `census_population` loses Alexandria's people, deliberately.** The District's row already
excludes Alexandria (the Bureau's District note), so after (a) those people are in no row for
1800–1840, and those five census years mix bases: Virginia `as_enumerated`, the District
`present_day`. That is accepted because the District holds no electoral votes before 1964, the table
was already not sum-consistent (the deliberate West Virginia double count), and no guard asserts a
per-year sum. Crediting the District would restate a row the source publishes correctly for its own
footprint.

**(f) Verification has three states.** `VIRGINIA_VERIFICATION` replaces the binary
`VIRGINIA_VERIFIED_CENSUSES`: `published_total` (1790/1850/1860), `published_components`
(1800–1840), and absence, meaning unverified. That stays expressible even though no census in the
window currently uses it.

**(g) The two corrections are asserted disjoint.** `assert_boundary_corrections_disjoint` runs first
in the validating builder and refuses any succession and retrocession of the same state that share a
census or an election.

**Rationale.**

(a) is the only route on which every row in `dwh.census_population` says something true about
itself. Its cost is a single derived reversal, and D066(f) had already named that as the complement
of the correction set. The election-grain alternative would have kept the census table simpler by
leaving a false `basis` on five of its rows, and the reason `basis` is a column (D059) is so that
this kind of falsehood is visible.

**Consequences.** Six `dwh.election_population` rows move down (Virginia 1824–1844). 1848 keeps its
value (1,249,764), now reached by a different route. No public surface changes, because per-capita
is not in the API snapshot until #245. D066(e)'s "three states in practice" is retired: the six rows'
`at_election` is now true. `CLAUDE.md` still states the interim position and is left to **#264**,
following the #253→#255 precedent.

**Related:** #251, #208, #253, #245, D059, D060, D066, `src/usvote/census/transform.py`,
`src/usvote/census/conform.py`, `docs/corrections.md`,
`.claude/specs/research-boundary-sweep.md`.

---

## D068: Nevada 1864's appointed allotment is restored in the spine; the appointed-elector correction covers a printed cast figure

**Date:** 2026-09-25
**Issue:** #243 · **Builds on:** D041, D045, D046, D063 · **Supersedes:** D063's deferral of the
Nevada correction and its "17 rows in three kinds" scope note

**Context.**

D063's seat reconciliation found `(1864, Nevada)` recorded at 2 against an apportionment of 3, and
catalogued it under `electoral_record_understates_allotment` rather than fixing the spine, because
the fix moves a public number. The Archives' own 1864 page settles which figure is right: Table 2
note 2 reads "Nevada was allocated three electoral votes, but one elector did not vote." So the
table prints the votes **cast** in its allotment column, and its 233 total is a cast figure where
the appointed whole number (D041) is 234.

**Decision.**

(a) **Two entries, one in each existing constant.** `APPOINTED_ELECTORS_NOT_IN_TABLE` gets
`(1864, "Nevada"): 3` and `ELECTORAL_VOTE_SHORTFALLS` gets `(1864, "Nevada"): 1`. Nevada is the
first state in both: the first because the table understates the allotment, the second because
fewer electors voted than were appointed. `assert_row_votes_sum_to_total` checks cast + shortfall
against the allotment, so removing either entry without the other fails the build.

(b) **The appointed constant's values stay absolute, and it now covers two ways of understating.**
The table prints `-` (1872 Arkansas and Louisiana) or prints the cast figure (1864 Nevada). Its
values remain the full appointed allotment, not a delta over the printed cell.

(c) **The printed-totals check subtracts what each corrected state printed.** Check (c) of
`assert_corrections_reconcile_printed_totals` expected `printed_total + Σ appointed`, which holds
only when every corrected state printed 0. It would have failed the build on the correct 234
(expecting 236). It now expects `printed_total + Σ (appointed − printed_state_allotment)`, reading
the per-state printed values from a sibling snapshot, `_printed_state_allotments`, taken before
the correction runs.

(d) **The appointed constant can only raise an allotment.**
`_apply_appointed_elector_corrections` raises when a catalogued value is at or below what the
source prints for that row. An equal value is an entry the source has since fixed, and a smaller
one would lower a real allotment. This makes the constant self-cleaning, the same way the seat
reconciliation's catalog is.

(e) **The seat-reconciliation kind stays, with no member.** The Nevada `SeatException` is removed,
as its self-cleaning design required. `KIND_RECORD_UNDERSTATES_ALLOTMENT` stays in
`SEAT_EXCEPTION_KINDS` on the D061 `present_but_unparsed` precedent, because it names a class the
reconciliation can find again.

**Rationale.** (a) reuses the two mechanisms that already describe the two facts involved: an
understated allotment and an elector who did not vote. A new constant would split
"appointed-but-not-printed" across two homes. (b) keeps the value the independently checkable
number (seats + 2 = 3). A delta would be meaningful only relative to whatever the source currently
prints.

**Consequences.** 1864's `ec_denominator` moves 233 → 234, so every candidate's `ec_share_full`
for that year moves. No winner and no `ec_determinative` outcome changes. The counted and cast
measures are unchanged (Nevada contributes 2 to Lincoln under both), and `pv_coverage` for 1864
stays 1.0 (234 / 234). The API snapshot's content hash changes; `SNAPSHOT_SCHEMA_VERSION` does not.
The live cutover is deliberately **not** made for this change alone: #245, sequenced after #243,
carries the one D034 cutover for both. `CLAUDE.md` still describes the Nevada row as open and is
left to a follow-up docs issue, following the #253→#255 and #251→#264 precedent.

**Related:** #243, #183, #245, D041, D045, D046, D061, D063, `src/usvote/transform.py`,
`src/usvote/census/reconcile.py`, `docs/corrections.md`.

## D069: The per-capita series ships as a hashed snapshot table read by name, and census becomes a required snapshot input

**Date:** 2026-09-25
**Issue:** #245 · **Builds on:** D028, D034, D047, D048, D064, D066 · **Discharges:** D064's scope
note (the architect's C8 finding that a new snapshot table would sit outside the content hash)

**Context.**

#184 built persons per electoral vote as the warehouse view `dwh.election_per_capita` and left
public exposure to #245 (D064). The census source is public domain (S1 / #180, Branch A), so the
series may reach the snapshot and `/v1`. The issue's implementation note assumed the snapshot
build could import `usvote.census`. It cannot. `usvote/snapshot.py` is a top-level module, and
`test_no_top_level_module_imports_a_source_subpackage` (`tests/unit/test_ec_corpus.py`) forbids any
top-level module except the two composition roots from importing a source subpackage. That is the
same guard that placed `per_capita.py` under `usvote/census/` (D064(f)).

**Decision.**

(a) **A fifth snapshot table, `per_capita`, keyed `(year, state)`.** Its column tuple is an
independent explicit projection in `snapshot_schema.py`, following the D047 §3 one-way rule. The
view's `election_year` becomes `year` to match every other table, and `state_usps` is joined from
`dwh.state` as it is for `ec_pv`.

(b) **The build reads the view by SQL name, not by import.** `snapshot.py` holds the view name and
the columns it reads as local literals, the way it already reads `dwh.state`. The three closed
vocabularies (`coverage`, `boundary_basis`, `population_series`) are copied into stdlib-only
`snapshot_schema.py`, which the serving layer imports and which therefore also cannot import
census. `TestPerCapitaContract` in `tests/unit/test_snapshot.py` pins every copy to its census
original. Exempting `snapshot.py` as a composition root was rejected, because it is an EC-domain
reader with its own entry point, and D064(f) already refused to exempt a module to keep a
placement.

(c) **The content hash covers `per_capita`, minus the ratio.** `per_capita` holds a second
source's numbers rather than a derivation of `ec_pv`, so a census reload that moves a population
must move `snapshot_version`. Otherwise the D034 cutover never fires. This discharges the C8
hazard D064's scope note handed to #245, and keeps the older rule that *derived* tables stay
outside. The ratio is left out because it is a pure function of two hashed integers and the view's
formula, which keeps the hash float-free (the `_INTEGER_COLUMNS` invariant). The hashed column set
is pinned by a literal in `tests/unit/test_snapshot.py`. `build_per_capita_table` checks the
premise and refuses a ratio that is not `population / total_electoral_votes` (to `rtol=1e-12`),
so a change to the view's formula cannot pass silently: it fails the build until the snapshot
code is updated, which is when the schema version should move. A separator byte sits between
the two tables' rows as defence in depth. It has no test: on clean data the two tables
serialize to different field counts, so it changes nothing. Mutation testing showed the premise
behind that — no string value contains the hash's `\x1e`/`\x1f` delimiters — is not enforced, and
a colliding pair exists for inputs that break it. That is accepted as a known limit (human
decision at the #245 acceptance gate), with a build guard rejecting control characters left to a
follow-up issue.

(d) **Census is a required snapshot input and UCSB stays forbidden as one.** `read_per_capita`
fails loud when the view is absent. A public EC + MIT clone can still build a warehouse but not a
snapshot. That is acceptable because the census corpus is public domain and fetchable. It is the
opposite of UCSB, whose absence from the required set is a licensing firewall (D022/D030).

(e) **Guards at the build.** The table must be unique on `(year, state)`, must cover the same
`(year, state)` set as `ec_pv` in both directions, and must carry the same `total_electoral_votes`
as `ec_pv` for every key. The key sets catch a stale census load that is missing or has extra
states. The allotment comparison catches one that keeps every key and carries an old allotment,
which is the shape of #243's Nevada 1864 correction. Labels must fall inside their vocabularies,
`population_series` must be NULL together with `population`, `coverage` must be
`no_governing_figure` exactly where `population` is NULL, every row needs a `state_usps`, and the
ratio must be NULL exactly where its operands explain it. The view guarantees some of these structurally (D064(c)), but the
snapshot is a second consumer across a process and file boundary, and the public artifact is where
a silent defect would be served.

(f) **Serving.** Two routes: `/v1/elections/{year}/per-capita` and `/v1/states/{usps}/per-capita`.
They mirror the existing by-year and by-state resources and 404 on an unknown path identifier.
`PerCapitaRow` exposes the allotment as `state_electoral_votes`, the name `EcPvRow` uses. Every
response's `meta.provenance` gains `census_source` / `census_license` (USCB / US-PD) plus display
fields. `redistributable_note` gains a sentence naming the Census Bureau and its license. That note
lists where every served figure comes from, which is its own docstring's point, so without census
a per-capita response's note would name every source except the one that produced its data.
This reverses the plan-time ruling that left the note alone on the grounds that it only stated
the UCSB exclusion boundary. That premise was wrong, as code review found. `SnapshotRepository.open`
now reads `schema_version` before the full metadata row, so a server on an older-schema snapshot
reports the version mismatch rather than a missing column. `SNAPSHOT_SCHEMA_VERSION` 3 → 4 and
`API_VERSION` 0.4.0 → 0.5.0.

**Consequences.** Merging does not deploy. The v4 snapshot and the image that serves it cut over
together (D034), and that one cutover also carries #243's Nevada change. `CLAUDE.md` is left to a
follow-up docs issue.

**Related:** #245, #184, #243, #180, D028, D034, D047, D048, D064, D066, `src/usvote/snapshot.py`,
`src/usvote/snapshot_schema.py`, `src/usvote/api/routes.py`, `docs/api-snapshot.md`.

## D070: The analytical mart is deferred under YAGNI; E9 becomes a public dashboard that reads the public API

**Date:** 2026-09-27
**Builds on:** D001, D002, D028, D029, D030, D034 · **Re-scopes:** E9 (ROADMAP)

**Context.** The roadmap named E9, "Analytical explorer data mart", as the query surface
behind the what-if explorer (M3). It was never filed: it had no epic label and no issues. D029
had already removed it as a dependency of the API. Meanwhile the serving side became a read-only
snapshot with no live database (D028). The snapshot carries every table a first dashboard needs:
the joined fact, the national roll-up, the per-election three-method summary and the per-capita
series. The planned `step3` notebook's "data mart schema for dashboards" was written before any
of that existed. Fred has decided to build the public dashboard now. It is scoped in
`.claude/specs/backlog-dashboard.md`, which the `pm` agent drafted and the `architect` agent
reviewed.

**Decision.**

(a) **No data mart now.** E9 is re-scoped from "mart" to "public dashboard", under the label
`epic:dashboard`. No mart work is scheduled.

(b) **The dashboard consumes the public `/v1` API** at its public hostname and bundles no copy
of the data. This is enforced structurally. The dashboard's runtime code reads data only over
HTTPS from one configured API base URL. It references no `run.app` URL, ships no data files, and
a Python frontend imports nothing from `usvote` at runtime.

(c) **New data shapes are built only on concrete need.** When a chart or table needs data the
API does not serve, it gets a story that names that chart. The need is met by a **new snapshot
table or `/v1` endpoint**, not a Postgres mart object, because the serving side never touches
Postgres (D028). A new snapshot table needs a `SNAPSHOT_SCHEMA_VERSION` bump and the D034
snapshot-and-image cutover. A new endpoint over an existing table needs only an `API_VERSION`
bump. "Need" means visualization, reporting or measured performance, not anticipation. One case
needs a decision, not just an endpoint: a what-if view that toggles the coverage policy. The
public surface fixes policy (b) (D038, D050 §2).

(d) **Earlier references to the E9 mart.** D029 and D039 anticipate a mart behind the snapshot
seam, and that remains possible. D053 says "E9's mart can still read [the hybrid views]". That
stays true and is simply unexercised. **D057 gave two grounds for retaining
`build_hybrid_from_db`. This decision defers the first, which named the planned E9/`step3` mart
as the function's consumer.** The second ground still holds: the function is the oracle that
`tests/integration/test_hybrid_views.py` differentially tests against. So the function stays.

(e) **D001's frontend-host deferral is lifted as to *whether and when*, and not as to *which
host*.** The dashboard is in scope now as E9, and it is the dev loop's next epic. The host and
platform are chosen by E9-S1, a research spike the architect reviews, against Fred's criteria in
priority order:
1. cost, with a $0/month target and a $10/month hard ceiling;
2. ease of implementation and maintenance;
3. Python-based and marketable, since this is a portfolio project;
4. support for a custom domain;
5. cold start;
6. sharing, meaning shareable URLs and link previews;
7. forward compatibility, as a tie-breaker.

S1's accepted verdict is recorded as D071. Some things are settled now, whatever host is
chosen. The audience is non-technical readers first. The dashboard is served at
**`explore.us-presidential-election-center.org`**, which supersedes the expectation in
`docs/deploy-cloud-run.md` §0 of the apex or `www` on GitHub Pages. Delivery is phased: skeleton
→ raw tables → charts → narrative tabs → landing page. Otherwise D001 stands. The guiding star
is unchanged, and the Looker prototype is still not the intended host.

**Rationale.**
- **The snapshot already answers the early questions.** It answers every question Phase 1 and
  the early Phase 2 charts ask. A mart built ahead of those charts would guess at shapes they
  have not yet shown they need.
- **One source of truth.** A dashboard with its own copy of the data would have two artifacts to
  keep in step. Readers could not see version skew between them. Reading the API makes the
  dashboard the API's first real consumer, which meets D002's MVP bar literally. It also exposes
  API defects where they would reach users anyway.
- **D030 holds structurally.** A dashboard whose only input is the redistributable snapshot
  cannot show UCSB data.
- **Recording the lift and the host separately keeps the log honest.** The *decision to build*
  was made today and the *host* is not yet chosen. One entry claiming both would be half false.
- **Cost accepted.** The dashboard inherits the API's constraints: edge caching, the per-IP rate
  limit, CORS, and the cold start of a scale-to-zero origin on uncached URLs. The architect's
  review found that a browser-side dashboard is expected to meet cached responses without CORS
  headers, because the canary and the deploy smoke test fill canonical URLs without an `Origin`.
  E9-S1 must measure these costs rather than assume them.

**Related:** `.claude/specs/backlog-dashboard.md`, E9-S1, `docs/api-snapshot.md`,
`src/usvote/api/`, D001, D038, D050, D053, D057, #10 (the original notebook mart issue,
closed).

## D071: The dashboard is Plotly Dash on App Engine standard, one pinned F1 instance in its own GCP project, served at `explore.` through a DNS-only CNAME

**Date:** 2026-09-28
**Builds on:** D070(e), D031, D033, D034, D035 · **Discharges:** D070(e)'s host question ·
**Evidence:** `.claude/specs/research-dashboard-platform.md` (E9-S1, #276), architect-reviewed

**Context.** D070(e) left the platform and host to a research spike scored against Fred's
criteria, in priority order: cost ($0 target, $10 ceiling), ease, Python and marketable, custom
domain, cold start, sharing, and forward compatibility.

The spike evaluated the five named candidates, a "none of the above" scan (browser-side Python on
static hosts, a non-Python control, and a sweep of general-purpose
app hosts), and four throwaway
deployments. Neither finalist was on the original list. Five findings shaped the decision:
1. **The Cloudflare Workers free quota is account-wide** (100,000/day), and the API's Worker
   already spends it.
2. **Browser-side Python takes 8.7–19.2 s to a live view** on a desktop CPU.
3. **No Streamlit hosting path meets the ceiling, the custom domain, per-URL link previews and an
   acceptable cold start at once.** On every server-side host Streamlit serves a static index with
   no per-URL Open Graph tags. Community Cloud also has no custom domain and needs a click to
   wake; App Engine standard has no websockets; Cloud Run needs a paid Worker or its Preview
   domain mapping, and scales to zero; and stlite would need an undemonstrated per-path build for
   OG tags (INFERRED) and boots in 16–19 s.
4. **Cloud Run's own domain mapping is Preview**, "not production-ready".
5. **The existing $5 budget covers the whole billing account**, and its kill-switch can pause only
   the API.

**Decision.**

(a) **Framework: Plotly Dash.** Shareable views are **paths** (Dash Pages, `/election/<year>`), so
each view server-renders its own Open Graph card in the first HTML response. Link scrapers do not
run JavaScript. The query string carries filters within a view.

(b) **Host: Google App Engine standard,** in a **new GCP project dedicated to the dashboard** on
the existing billing account:
- `python314`, us-west1;
- one F1 instance pinned with `min_instances: 1` and an explicit `max_instances: 1`, with warmup
  enabled;
- the previous version deleted after each promotion, because both settings are per version.

It costs about $0 in compute: one pinned instance uses 24 of the free tier's "28 hours per day of
F1 instances", per project. Pinned, it stayed warm for every request of a ~40-minute probe
session; how often App Engine recycles it over days is UNVERIFIED and is a flip condition. MEASURED
on a throwaway: a fresh browser reached a rendered table in 1.7 s. After a deploy, warmup had the
new instance up before traffic, so a first visitor got OG HTML in 0.82 s and data in 2.11 s at
10 Mbps / 100 ms; a truly cold instance took 2.30 s and 3.75 s. The pin and warmup are
load-bearing.

(c) **Domain:** App Engine custom-domain mapping (GA) for
`explore.us-presidential-election-center.org`, via a **DNS-only CNAME**. The zone-wide "Always use
https" setting the API sits under stays untouched. The `appspot.com` host redirects to `explore.`.

(d) **Data access:**
- only `https://api.us-presidential-election-center.org`, never `run.app` (D070(b)), and never
  the origin secret (#276's API sub-question);
- an **in-process cache** keyed on `snapshot_version`, with a TTL or ETag recheck;
- **one cache per instance**, so one process;
- first fills throttled below the API's 60/min/IP rule;
- a throttled **prefetch** of the canonical `/v1` URLs **on warmup and on every
  `snapshot_version` change**, swapping the cache atomically. Each API deploy purges the edge
  while the pinned instance stays up, so warmup alone would not cover it.

The prefetch is required, not an optimization: with the dashboard warm and the API idle (about 40
minutes, INFERRED), a never-fetched view took 9.1 s (MEASURED), which fails the target in (g).

**No CORS, Worker, rate-limit or origin-secret change to the API is needed.** Hypothesis (d), a
cached response without CORS headers, is CONTRADICTED: the edge keeps separate entries for a
request with no `Origin` and one with an `Origin` (MEASURED). That two allowed origins also get
separate entries is INFERRED.

(e) **Code lives in this repo:**
- a top-level `dashboard/` directory with its own `dashboard` dependency group (never `serve` or
  the base dependencies, per D033);
- `dashboard/` is the deploy root, with a `.gcloudignore`;
- no runtime module imports `usvote`. #277 designs the guard; since `usvote` is installed in the
  dev environment, it cannot rely on an import failing.

The dashboard's tests may import the vocabulary modules, as S2's AC already allows. The AC calls
them stdlib-only, which is false for `usvote.pv.status` (it imports pandas); #287 corrects that
wording.

(f) **Prerequisites, filed 2026-09-28:**
- **#283 (S1b), required before Phase 0 goes live.** Scope the existing budget to `uspv-api`, and
  give the dashboard project its own budget and a kill-switch that disables only the dashboard
  app (`USER_DISABLED`; never `max_instances: 0`, which App Engine reads as no cap), on
  least-privilege service accounts (the D034 §5 pattern).
- **#284 (S1a), optional:** `Literal` vocabularies in the API models, on D031 grounds.
- **#285:** Workers Paid, a separate API-resilience decision under E8.

(g) **MVP cold-start target** (set by the owner, 2026-09-28): any shareable path returns its Open
Graph HTML in ≤ 1 s TTFB, and a cold shared link reaches its first data cell in ≤ 3 s at a 390 px
viewport on 10 Mbps / 100 ms, both with the dashboard cold and with the API's edge cold. #277
measures against it. Later performance work goes only where it affects users most.

**Runner-up, and when to flip to it.** The runner-up is **Dash on Cloud Run behind Firebase
Hosting**: also about $0, with a GA domain. Its CDN served a cached page in 0.15 s, but a visitor
waited 6.2 s after idle; the likeliest cause, INFERRED, is that Dash's POST callbacks woke Cloud
Run. Flip to it if any of these holds (the research doc's §1 carries the same list):
- the real dashboard outgrows F1 (384 MB / 600 MHz), or fails #277's load test at
  `max_instances: 1`;
- the pin proves billable;
- App Engine recycles the instance often enough that visitors see cold starts;
- abuse makes the DNS-only origin's uncapped egress a real cost;
- App Engine standard is deprecated, or its Python runtime starts to lag.

The code location flips, not the host, if a future Dash release's pins conflict with the
pipeline's resolution: the dashboard then moves to a separate repository.

If both GCP options fail live, the paid fallbacks are Fly.io (≈ $2–3/month) or Render Starter
($7/month).

**Rationale.**
- **Cost first.** Both GCP finalists are about $0. App Engine then wins on ease (one service, one
  deploy) and on cold start, and ties on everything else. Host marketability is scored by the
  platform that runs the compute (the owner's rule): both are Google Cloud, 24.6% in Stack Overflow 2025. With the API on
  Cloud Run, App Engine adds a second GCP compute product to the portfolio.
- **What was rejected, in one line each:**
  - Streamlit Community Cloud: no custom domain, and 12-h sleep with click-to-wake.
  - Posit hosting: $59–349/month for a domain.
  - HF Spaces: $9 of the $10, for weak sharing.
  - Shinylive: no URL state.
  - stlite: a 16–19 s boot.
  - Vercel Hobby: overage is an outage of up to 30 days.
  - The non-Python control: not Python.
- **The dedicated project** buys a per-project free tier and, once #283 lands, a budget and
  kill-switch that cannot pause the API.

**Consequences.**
- #277's implementation notes are re-cut by this decision; the doc's §11 carries the list.
- `loop.config.md` §3/§4 gain the `dashboard/` path and its deploy surface. That edit is the
  human's.
- The egress estimate (≈ $1.1 on a 10,000-visit day, research doc §1 item 1) assumes compressed
  responses (Dash's `compress=True`) and, once charts arrive (S6), plotly.js served from its CDN;
  served from the app it is ≈ $3 (INFERRED). Both are requirements, the second set by the owner on
  2026-09-29 and open to re-evaluation when S6 is worked. S6's plan chooses the mechanism: Dash's
  `serve_locally=False` is app-wide and would load every bundle it has a CDN link for from
  third-party CDNs (VERIFIED, Dash 4.4.1 source).
- `docs/deploy-cloud-run.md` §0's apex/`www` GitHub Pages expectation was already superseded by
  D070(e).

**Related:** #276, #277–#280, #283, #284, #285, #287, `.claude/specs/research-dashboard-platform.md`,
`.claude/specs/backlog-dashboard.md`, D001, D070.

---

## D072: The dashboard's MVP prefetch is `/v1/meta` and `/v1/elections`; a year is filled on a miss

**Date:** 2026-10-02
**Builds on:** D071(d), D071(g) · **Supersedes:** D071(d)'s prefetch-extent clause only ·
**Decided by:** the owner (2026-10-01), recorded by #305 (E9-S3a)

**Context.** D071(d) made a throttled prefetch of "the canonical `/v1` URLs" required, not an
optimization, because a never-fetched view took 9.1 s with the dashboard warm and the API idle,
which fails D071(g)'s 3 s first-data target. Read at full extent, that means prefetching every
year's `/v1/elections/{year}` on warmup and on every snapshot version change. The first pages to
read more than one path (#305–#308) raised the question of how far the prefetch must reach before
anything ships.

**Decision.**
- **The refresher prefetches `/v1/meta` and the `/v1/elections` index, and nothing else.** Pages
  declare what is prefetched, so the index joins `/v1/meta` when #306 registers the first page
  that reads it. A year's response is filled on a cache miss, by the visitor's request, under the render's
  deadline (`MAX_REQUEST_WAIT_S`, with each fill capped at `VISITOR_FETCH_TIMEOUT_S`, #305).
- **The cost is accepted, not hidden.** A link to a year that is cold at both the API edge and the
  origin may show the dashboard's degraded state ("isn't responding") instead of a slow page,
  against D071(g)'s 3 s target. #310 measures how often, and decides whether to widen the prefetch.
- **A stale edge has its own window, in both directions.** A page pins the version `/v1/meta`
  named when its render started, and refuses a year response that names another (#305). So a
  year's page stays degraded while the API edge answers that year path with an **older** snapshot
  version than `/v1/meta`, and equally while the edge answers `/v1/meta` with an older version
  than a freshly filled year path. Before #305 the second case returned the newer body; now it
  shows the degraded state. Both windows run from the API's cutover to the deploy's edge purge,
  plus up to `MIN_RECHECK_INTERVAL_S` for the refresher's next recheck: the purge closes them,
  not edge expiry. A stale entry written after the purge, or a missed purge, would hold for the
  Worker's `s-maxage` (30 days) unless purged by hand; #314 asks whether that can happen. The
  refresher's interval bounds its rechecks, not these windows. Keeping newer-version bodies aside
  to seed the next snapshot was considered and not adopted; #310 revisits it if its measurements
  show the windows matter.
- **D071 stays as written.** Only its clause making the full-extent prefetch "required, not an
  optimization" is superseded, and only for the MVP; the rest of D071(d) (one host, the
  in-process cache keyed on `snapshot_version`, the throttle, the atomic swap) is unchanged.

**Rationale.** The full extent costs one fill per served year on every API deploy, against a
30/min bucket shared with visitors' misses, before the dashboard has a single year page or a
measurement of how often a year link is doubly cold. Prefetching the index keeps the elections
table (#306) and the year list warm, and leaves widening as a measured decision (#310). The
mechanism for a body-derived prefetch list moved to #310 with that decision (#305's scope
amendment, 2026-10-02).

**Related:** D071, #305, #306, #307, #310, #312, #314.

---

## D073: A dashboard path names its canonical URL from the page Dash matches; anything else is a 404

**Date:** 2026-10-03
**Builds on:** D071(a), D071(g), D072 · **Decided by:** the owner, approving the architect's
rulings at #305's plan gate (2026-10-02) and #312's (2026-10-03); recorded by #312 (E9-S3a's AC4)

**Context.** Dash Pages answers every path with the same index HTML and a 200. Until #312 the
dashboard wrote a canonical link and `og:url` naming the raw request path into every response, and
Dash added its own `twitter:url` from the raw request URL, query string included. So `/no-such-view`
and `/election/1825` (a year the API does not serve) each claimed to be a canonical page, and a
filtered link's `og:url` dropped its filters. Both matter from #306 on, when views take filters and
path variables.

**Decision.**
- **Matching is Dash's own.** A path is what `dash._pages._path_to_page` says it is, greedy as Dash
  is, so the server never 404s a path Dash's router would render. Dash's router matches the
  browser's still-encoded `location.pathname`, while the server sees the path percent-decoded; so a
  path whose escapes change it when decoded (the raw target in gunicorn's `RAW_URI`, normalized to
  one leading slash as the decoded path is, differs from it) is not found. A manual post-deploy
  check confirms the front end passes the raw target through (`docs/deploy-dashboard.md` §9). No page path needs an escape, so only junk is refused, and
  both sides then agree: a 404 here, and nothing or a not-found state from the router.
- **Dash's custom-404 module** (`pages/not_found_404.py`, whose layout Dash's router renders for an
  unmatched path) is never served as a page of its own.
- **A matched path** gets a canonical link built from the page's path template and its variables,
  with no query string, and an `og:url` that is the canonical URL plus the query normalized by the
  page's own `query=` parser (de-duplicated, sorted, re-encoded, unknown parameters dropped). The canonical link
  collapses filter variants for search engines; `og:url` keeps them, so a shared filtered card
  reopens the filtered view. Dash's `twitter:url` is not emitted.
- **An unmatched path, or one a page's `validate=` rejects,** answers HTTP 404 with
  `<meta name="robots" content="noindex">` and neither tag. Previously crawled junk paths will show
  as 404 in Search Console; that is expected.
- **The index never waits on the API (D071(g)).** `validate` judges from the one source path a page
  names and prefetches, read from the snapshot already in memory. A source not cached yet counts as
  matched: a junk year can carry a canonical link until the first refresh. A judge that raises
  refuses (logged), so a bug in one is a 404, never a server error.
- **What a render may fetch is decided at render, never at the index.** Dash's router merges the
  query string over the path variables, and its routing request never passes through the index. So
  a templated page validates the variables its layout actually receives (`api.accepted`), before it
  formats one into an API path. With the source cold, that read may fill the source itself, never a
  path built from a variable.
- **Three Dash privates are relied on** (`_path_to_page`, `_parse_query_string`,
  `_page_meta_tags`), each pinned by name and behaviour in `tests/unit/test_dashboard_app.py`, so a
  Dash upgrade that moves one fails the build.

**Rationale.** A 404 and `noindex` together keep junk paths out of an index and out of link
previews; `noindex` alone would still answer them as pages. Reusing Dash's matcher rather than a
stricter local one keeps the status and the rendered page from disagreeing. Validating at render
is the only place it protects the API's fill budget, because neither the query override nor the
routing request passes through the index.

**Related:** D070, D071, D072, #305, #306, #307, #312.

---

## D074: A page's `validate` source may be filled on a miss, from a coverage variable, but never from the value it judges

**Date:** 2026-10-07
**Builds on:** D072, D073 · **Amends:** D073's "judges from the one source path a page names and
prefetches" · **Decided by:** the owner, approving the architect's rulings at #279's plan gate
(2026-10-07); recorded by #279 (E9-S4)

**Context.** D073 lets a templated page validate its path variables only from a literal source it
prefetches. The state history (`/state/<usps>`, #279) has no such source: the state roster lives in
the latest election's rows, `/v1/elections/{year_max}`, which D072 leaves filled on a miss and
whose year is data, not a path variable. Validating syntax alone and checking the roster in the
page would have let `/state/ZZ` keep a canonical link and a 200 for good. (Under this decision
that window still reopens with every new snapshot version, until a render fills the roster, since
the roster is not prefetched.) The candidate history (`/candidate/<slug>`) has no roster at all; filling
`/v1/candidates/{slug}` and reading its 404 as not-found was considered and rejected (below).

**Decision.**
- **A `validate` source may be (i) a literal the page prefetches, as before; (ii) a literal it
  declares in `on_miss`; or (iii) a template over a closed set of coverage variables,
  `api.COVERAGE_VARS` (today `year_max`), declared in `on_miss`.** It is never built from a path
  variable, so judging a value never fills a path made from it. `TestRegistryContracts` enforces
  this, and that every `on_miss` placeholder is a path or coverage variable.
- **A coverage variable is validated as a path variable is.** `api.coverage_vars` reads it from
  the prefetched `/v1/elections` and accepts `year_max` only if it is the latest year that same
  body serves as a row (the roster means "every state in the latest election" only then);
  otherwise the render degrades with no fill. It is never read from the request, so
  `?year_max=` changes nothing.
- **At the index**, `app.resolve` judges a template source when the index and the resolved source
  are both cached, and counts it matched otherwise, as D073 does for a cold literal. **At render**,
  `api.accepted` resolves the template and reads the source, which D073 allows ("that read may fill
  the source itself"). The source is an `on_miss` path like any other: once cached, a refused value
  costs nothing for the rest of the snapshot; until then each render that misses it fills it, at
  most once per render, concurrent renders may each fill it, and a failed fill caches nothing, all
  under the shared token bucket (single-flight is #333).
- **A variable with no roster source is not validated by fetching it.** Filling an unvalidated
  slug and treating its 404 as not-found breaks D073's fill bound: distinct junk values are
  unbounded, and the API's 404 carries no `ETag`, so it cannot be pinned to a snapshot or safely
  cached. The candidate history waits for a `/v1/candidates` index to validate against (#330,
  #331), which is D070(c)'s concrete need.

**Rationale.** One mechanism serves every source a page cannot prefetch, so the state roster and
the later candidate index need no per-page special case, and a warm junk code 404s at the index as
D073 intends. Widening the prefetch to include the roster stays #310's measured decision (D072).

**Related:** D070, D072, D073, #279, #310, #330, #331.

---

## D075: A table's CSV download is built at render time into its link, with a `#,` provenance preamble and the API's raw field names

**Date:** 2026-10-09
**Builds on:** D070(b), D072 · **Decided by:** the owner, approving the architect's rulings at
#309's plan gate (2026-10-09); recorded by #309 (E9-S3 family)

**Context.** #309 asks every dashboard table to offer exactly its filtered rows as a CSV that
names its sources, built from the response already cached for the view, with no API request on
download. It left the attribution's shape (lines or columns) to the architect.

**Decision.**
- **The file is built in the render, into the link.** Each table's link is an `html.A` whose
  `href` is a `data:text/csv;charset=utf-8,` URL, percent-encoded with `quote(…, safe="")`, built
  from the same row list as the table's body (`components.table`). A click downloads in the
  browser: there is no route or callback, so a download makes no request, and the file is always
  the snapshot and the filters the reader is looking at. A `dcc.Download` callback was rejected:
  re-reading the cache at click time could cross a snapshot swap, and would need a pin to keep
  "no request after render". The cost is page weight (the largest table, 2016's T2, is tens of
  kilobytes before compression). With no rows there is no table and no link. The link is the
  table's scroll box's next sibling, outside it (`components.table` returns them adjacent, and
  `TestEveryTable` checks that sibling); a wrapper around the two was considered at the plan
  gate and is not needed. A character UTF-8 cannot encode (a lone surrogate) is written as `?`
  rather than failing the page.
- **Shape.** A UTF-8 byte-order mark; a preamble of two-field rows, a bare `#` and a sentence
  written by the same writer as the data; a blank row; the header; the rows. The preamble names
  each source the table carries with its license and the license's URL, the snapshot version, the
  years the Electoral College source covers and, where the table carries popular votes, the
  popular-vote years (provenance carries no census window; each per-capita row names its census
  in `governing_census_year`), the view's URL (its path and the filters the render applied, in the
  `og:url` normal form), the table's notes (which explain its nulls, what `has_popular_vote`'s
  `false` means, and which filters a per-capita table follows), and that an empty cell is a null.
  It states provenance, never a license condition. A spreadsheet opens the data as a block under
  its header. Every field holding a `#` is quoted, so only a preamble row starts with a bare `#`:
  `pandas.read_csv(f, comment="#", encoding="utf-8-sig")` skips the preamble and never cuts a
  data row short.
- **Sources follow the columns.** Every field a rendered table exports is in exactly one of three
  sets (`export.EC_FIELDS`, `POPULAR_VOTE_FIELDS`, `CENSUS_FIELDS`;
  `test_the_field_sets_are_disjoint_and_cover_every_column` in `test_dashboard_export.py`): the
  Electoral College source is always named, the popular-vote and census sources when a field of
  theirs is present.
- **Columns** are raw public `/v1` field names: the table's displayed fields in display order, then
  the count status's reason where the table shows it inside a cell, then the keys a filter or
  another year needs (`state_usps`, `candidate_slug`, `year`). The owner kept the appended keys
  "for now" (2026-10-09).
- **Cells.** A null, or a non-finite number, is empty; a boolean is `true`/`false`; a number is
  written as served; any other value is text, and text starting with `=`, `+`, `-`, `@`, a tab or
  a carriage return, at its start or after any leading whitespace, gets a `'` prefix against
  formula injection (OWASP's list). Full-width signs and `;`-locale separators are #340.
- **No `csv` or `io` module.** Both are on the D070(b) guard's banned list for runtime modules, so
  `export.row` writes RFC 4180 rows itself; the module builds the file's text in memory and
  neither writes nor reads a file.

**Rationale.** Building the file where the table is built makes "exactly the view" and "no
request" true by construction rather than by a pin and a test of it, and adds nothing the D070(b)
guard must newly drive: its success run renders every table's link.

**Related:** D070, D072, D073, #306, #307, #309, #340.

---

## D076: The dashboard's refresher keeps the API origin warm with one `/health` ping per refresh interval

**Date:** 2026-10-10
**Builds on:** D034, D070(b), D071(d)/(g), D072 · **Decided by:** the owner, choosing a
dashboard-side ping for the MVP over #343's backfill (2026-10-10: "see how it works and revisit
the design if there are problems") and approving the architect's amendments at #346's plan gate;
recorded by #346 (E9)

**Context.** #310 measured a shared `/election/<year>` link three ways (runbook
`docs/deploy-dashboard.md` §12, "Cold year links"). With the year cold at the API's edge and the
Cloud Run origin idle, every run degraded: the origin's cold start put the first fill at
1.8–2.6 s, past the 1.5 s visitor fill cap. With the origin warm, the same links reached data in
1.59–1.62 s. The origin scales to zero about 15 minutes after its last request (#310's
measurement, runbook §12), and nothing kept it warm: the dashboard's 5-minute `/v1/meta` recheck
is answered by the edge.

**Decision.**
- **What.** After every refresh attempt, succeeded or failed, the refresher (`explore/api.py`,
  `Client._ping`) GETs `/health` through `fetch` if one `REFRESH_TTL_S` (300 s) has passed since
  the last ping *started*. It is stamped at the start of the attempt, success or failure, so a
  failing ping is debounced like a working one. Timeout `FETCH_TIMEOUT_S`. It takes no fill token,
  logs `api ping /health <elapsed>s`, never `api fetch`, and never counts as a failed cycle: no
  backoff, no change to the last-check stamp. An unavailable API logs a warning; any other error
  is a bug, logged at error level with its traceback; neither ever escapes. Warmup, `refresh()`
  and a visitor's request never ping.
- **Why `/health`.** The API serves it `no-store` (checked 2026-10-10: `cf-cache-status:
  DYNAMIC`), so the edge never answers it and every ping reaches the origin. The rate-limit rule
  is `URI Path starts_with "/v1"` (`docs/deploy-cloud-run.md`), so the ping can be neither
  throttled nor counted against the dashboard's `/v1` budget. It is already the infrastructure
  probe: the deploy smoke test and the daily canary read it.
- **The `/v1`-only rule widens by exactly one literal.** `build_url` accepts `/v1/` paths and the
  string `HEALTH_PATH == "/health"`, nothing else (`/health/`, `/health?x`, `/HEALTH`,
  `/v1/../health` stay refused), and the scheme and host check runs on it as on every path. Both
  fill paths refuse it, so no page, prefetch or `validate` source can read it. Two guards in
  `test_dashboard_guards.py` pin the ping's one entry point: no runtime module but `api.py` names
  the path (`test_only_api_names_the_keep_warm_path`), and `Client._cycle` is the one place any
  runtime module refers to `_ping` (`test_only_the_refresher_cycle_calls_the_ping`). They do not
  check who calls `_cycle`; `TestKeepWarm` checks that warmup and a visitor's miss never ping.
  D070(b)'s chokepoint is unchanged: `fetch` is still the one function that opens a connection.
- **The body is discarded.** `/health` names the *origin's* `snapshot_version`. It is never a
  version source: the cache stays keyed on `/v1/meta`'s body, so a ping can never swap a snapshot.
- **The gap.** A debounce alone allows nearly 2 × TTL between pings: a visitor's wake-up just
  before the ping is due runs a cycle that skips it, and the next cycle comes a whole TTL later.
  So once a ping has been attempted, the wait after a successful cycle also ends when the next
  ping is due. The worst gap between ping starts is then, best effort, one TTL plus one
  unwakeable 30 s wait (`RETRY_BACKOFF_S` or `MIN_RECHECK_INTERVAL_S`) plus one full refresh
  (`/v1/meta` and, on a new version, every prefetch, each a socket timeout plus token waits and
  DNS): about 6 minutes at D072's extent, inside the origin's ~15-minute idle window. The cost is
  at most one extra edge-answered `/v1/meta` check per TTL, only when a wake-up has moved the
  cycle off the ping. The cycle that the ping-due wait ends refreshes as well as pings, and is not
  held to `MIN_RECHECK_INTERVAL_S`, so that extra check can come sooner than 30 s after the woken
  one (decoupling the ping from the refresh was judged not worth its complexity).
- **Effect on D034's scale-to-zero.** While the dashboard runs, the origin no longer scales to
  zero. Under request-based CPU it is billed only while serving, so 288 short requests a day cost
  about $0; they are also 288 Worker invocations a day against the account-wide free 100,000 a
  day (D071 finding 1). D034's intent otherwise stands: the origin still scales to zero whenever
  the dashboard is paused or down.
- **Rejected: Cloud Run `min-instances`.** A minimum instance is billed while idle, against the
  API's $5 budget, which #283 scoped to `uspv-api`; and the API's kill-switch pauses it by setting
  `max-instances=0` (D034), which a standing minimum would have to be changed with. The ping costs
  nothing standing, and stops with whatever stops the dashboard.
- **Kill-switches.** The dashboard's, like a pause by hand (dashboard runbook §10), stops the
  ping with the app; there is no lever to pause the ping alone. The API's leaves the dashboard
  pinging a paused service: one failed, logged ping per TTL, no backoff and no effect on the
  cache.
- **The residual** (architect verification, 2026-10-10), measured and decided in #347: every
  un-pause, by the kill-switch or by hand, including the first `REFRESH_TTL_S` after warmup,
  because a refresher that starts with a snapshot already serving waits one TTL before its first
  cycle and its first ping (the same holds after App Engine recycles the instance); an instance
  that starts with no warmup and gets no request (the refresher is lazy, so nothing pings); and a
  rare Cloud Run instance replacement between pings.
- **Escalation to #343** (widen the warm set) is #347's to decide, stated as log queries and the
  outcome that escalates (for example, a visitor's year link meeting an origin cold start not
  caused by a deploy), not as a number fixed in advance.

**Rationale.** The measured failure is the origin's cold start, not the edge miss: an edge-cold
year with a warm origin met D071(g) with a second to spare. Keeping the origin warm turns the
failing state into the passing one with one request every five minutes, from the component that
already runs a timer, at no standing cost, and without widening what a page can read.

**Related:** D034, D070, D071, D072, #295, #310, #343, #344, #346, #347.

---

## D077: A candidate's party in an election is their nominating party, from Archives Table 1 or a cited US-government work

**Date:** 2026-10-17
**Builds on:** D006, D014, D022, D041, D046, D069(c) · **Amends:** D018's "Party *authority*
lives in the EC candidate dim (D006)" · **Decided by:** the owner, accepting #384's verdict and
making its six calls (2026-10-17), after the architect's plan-gate and verdict reviews; recorded
by #384 (E8-S10)

**Context.** The served party is MIT's `party`, which covers 1976 on and only the recipients MIT
lists (D018: a popular-vote ballot line, descriptive-only). Before 1976 no candidate has a party
on `/v1`. The Archives print a party only for the two Table 1 candidates per election, and
`dwh.candidate.party`/`party_2` aggregate it per candidate across years, so it cannot answer
"which party in which election". #384 researched the field's definition and sources, and its
evidence record is [`research-candidate-party-source.md`](research-candidate-party-source.md),
with the derivation script beside it.

**Decision.**
- **The field.** A candidate's **nominating party** in an election is the party whose nominating
  body named them for President for that election. It is stored at most once per (year,
  candidate) in `dwh.candidate_party` (#385), as one value from a closed vocabulary of snake_case
  codes. The field's name does not use the bare term `party`, whose `/v1` sense stays MIT's
  (D018); the reader's label is `ba`'s, at #389.
- **The rules** are the doc's §1, rules 1–8: national bodies count (1); where no national body
  nominated, the party the source of record names counts only for 1824 outside the caucus, 1828
  and the 1836 Whigs, a closed list (2); a national
  body's endorsement counts as its nomination (3); a joint nomination is two or more national
  bodies naming the same person for President (4); the nomination must stand when the electors
  vote (5); a party running several candidates gives each its own row, and the two 1860
  Democratic nominating bodies are two parties (6); only a presidential nomination counts (7); a
  US-government source of record's statement that the person was party P's candidate or nominee,
  or that a body of P nominated or supported them, is accepted as P's nomination (8). Rule 8
  decides every row whose cited passages name the party but not the body that nominated, or,
  like 1824 Crawford's, name the body but say only that it "supported" them: twelve rows today
  (doc §1).
- **The vocabulary** (doc §2) has one code per party organization, which means the same thing in
  every year. The one exception is `democratic_republican`, which is scoped to the name the
  Archives print for 1824 and 1828 and claims no continuity between the two. 1828 Jackson takes
  it because the Archives token stands: BDUSC's "Democrat" for him names no different
  nominating body, and is not treated as a second name for the same party.
  **Names are merged only for the same party:** two sources' names become one code only when
  they name the same party. The code then follows the name the higher-ranked source uses (doc
  §6.2), and the same name for two parties stays two codes (`progressive_1912`,
  `progressive_1924`). The rule fixes which name is used; `ba` sets its display form. Joint
  nominations are enumerated atomic codes that declare their components
  (`liberal_republican_democratic`, `democratic_populist`, `american_whig`), never split at a
  separator. `no_nomination` is a served value, for a recipient whom no body qualifying under
  rules 1–8 nominated for President that year, or whose nomination did not stand when the
  electors voted (rule 5). Its reader wording is `ba`'s. **There is no `independent`**, because
  no source of record assigns it to a recipient (doc §3). A code never changes meaning: adding a
  value, adding a component to a joint code, or merging codes makes a new code, by a superseding
  D-entry with an API changelog note. #385's literal pins each code with its component tuple.
- **Sources.** A Table 1 row's source of record is the Archives page, read through a year-scoped
  token map that is total over the printed (year, token) pairs (doc §4). It is overridden only by
  a correction constant, a test and a `docs/corrections.md` row, where a VERIFIED government
  source shows a different or an additional national body (1872 Greeley →
  `liberal_republican_democratic`). Every other value is a **curated row** citing one or more
  US-government works, each citation with a verbatim passage of 40 words or fewer, its URL, a
  page locator where needed, and its verification date (doc §6.1). The source order, the
  "specificity beats rank" rule, and "an unresolved conflict ships no row" are doc §6.2–§6.3.
  UCSB is never consulted (D022), and Wikipedia and Wikidata are finding aids only.
- **The population to curate** is the served candidate-years with electoral votes **cast**, not
  counted (D041/D046), minus the Table 1 rows. C1 rows have a nominating party, and C2 rows are
  `no_nomination`. A reported nomination at any evidence level bars `no_nomination` until rule 5
  rules it out. MIT plays no part in membership.
- **The null has one cause.** A served candidate-year with no `dwh.candidate_party` row is null,
  and nothing else is. A four-part build guard proves it (doc §2.3). Parts 1–3 run in the
  warehouse (#385): every Table 1 key has exactly one row; every Table 1 and curated key
  resolves to exactly one served candidate-year with votes cast; and every served candidate-year
  has votes cast. Part 4 runs at the snapshot build (#386). It reads the null set from the
  served column itself, on `ec_pv` and `national_rollup` rows, and requires it to equal the
  population minus the curated keys. No status column is added (D069(c)).
- **The row note.** Each row carries a nullable, sourced note on how its value arose, and records
  the rules it rests on as a set drawn from {2, 3, 5, 6, 8} (doc §2.4). A note is required where
  that set includes rule 3 (an endorsement), rule 5 (a withdrawal, or a nominee's death before
  the electors voted) or rule 8 (a statement with no nominating body named). It is allowed for
  any other exceptional case. A guard fails the build where a required note is blank, with the
  doc's named keys pinned as a literal floor. A null note means no note was recorded, and is not
  the value's null.
- **Provenance.** Table 1 rows keep `NARA`/`US-PD`, corrected ones included. Curated rows take
  the new pair **`USGOV`/`US-PD`**, with each citation naming the publisher. `snapshot_meta` gains
  that fourth pair, and a per-row source column ships beside the field.
- **MIT's party is a check, not a source.** `/v1`'s `party` stays MIT's, and its values are
  served unchanged. `ba` rewrites its description at #386, because "Party of record" stops being
  true. The nominating party is a new field, appended additively (#386). From #389 on, wherever
  the dashboard shows a party, it shows this one, in every year.
- **The MIT build check** maps MIT's `DEMOCRAT`/`REPUBLICAN` to `democratic`/`republican`:
  - Each non-null MIT value on a row must match the value or one of its components.
  - An MIT value outside that crosswalk fails the build.
  - A row is skipped where either side is null.
  - A disagreement is a named exception constant with a corrections row, or the build fails.
  - Every 1976+ Table 1 candidate-year must have at least one compared row.
  - The check's grain is #385's plan-gate question.
- **D018 is amended.** Party authority moves to `dwh.candidate_party` (year, candidate_id).
  `dwh.candidate.party`/`party_2` stay as a non-authoritative per-candidate summary of the raw
  tokens, and `pv`'s `party` stays descriptive-only.
- **Three authorities, each for one thing:** this entry for the rules; `usvote/party.py` (#385)
  for the vocabulary, the token map, the correction constant and the Table 1 notes and rule sets;
  the curated catalog (#387/#388) for the curated values, their notes, rule sets and citations.
  The research doc is a dated evidence record, not an authority. #385 pins the vocabulary with a
  hand-written literal test whose comment says a change needs a superseding D-entry.

**The owner's six calls** (2026-10-17): the `USGOV` source code; the `US-PD` license; no
`independent`, on the condition that no source of record assigns it, with the naming rule
above; rule 3, with a note where a component rests on an endorsement; rule 5, with a note on the
facts; and rule 8, with a note. At the code-review gate the owner chose the Archives-token reason
for 1828 Jackson, and confirmed that rule 8's note covers all eleven rows it then decided. At the
acceptance gate the owner added 1824 Crawford as a twelfth, and accepted the partial link that
makes him `democratic_republican` (doc §2.1). The per-row rule set that drives the required-note
guard is the architect's design, not an owner call.

**Rationale.** The nominating party is defined the same way in every era, which a ballot line
is not: before 1976 there is no ballot-line source, and a ballot line can differ by state. The
research found a US-government source of record for all but two of the rows left to curate (doc
§8.3), so the field can be sourced without anything the project may not redistribute. Defining
the population on votes cast keeps every served recipient inside it, the single-cause null makes
"not collected" provable rather than assumed, and the note lets a reader see where a value rests
on a ruling rather than on a plain nomination.

**Action required.** #385 builds `dwh.candidate_party` from Table 1 with the token map, the
Greeley correction, the row-note column and rule sets, and the guards. #386 serves the field and
its note, with the provenance pair, null-guard part 4 and the schema 5 bump. #387 curates the C1
rows (Hospers's source, the two-Progressives question, a rule-3 sweep), and #388 the C2 rows. #388
also decides Davis under rule 5: if his nomination stood, he is C1 under a new code by a
superseding D-entry. #389 shows it on the dashboard. Each takes its share from the doc's §12.

**Related:** D006, D014, D018, D022, D041, D046, D069, #384, #385, #386, #387, #388, #389.

---

## D077-E1: Erratum — D077 cites D069(c) where D064(c) is meant

**Date:** 2026-10-19 · **Corrects:** D077 · **Decided by:** the owner, at #386's code-review
gate (PR #396, round 1), on the architect's scope ruling

D077 cites D069(c) twice for the rule that a NULL needs no sibling status column: on its
**Builds on** line, and in its null-guard bullet ("No status column is added (D069(c))").
D069(c) is the rule that the content hash covers `per_capita`. The rule meant is **D064(c)**:
"There is no `per_capita_status` column; a NULL ratio is explained by its own operands." Read
both D077 citations as D064(c). D077's decision is unchanged. The slip came from
`research-candidate-party-source.md` §2.3, which carries it too and is left as written, as an
evidence record. Recorded as an appended entry because this log is append-only.

---

## D078: The curated catalog's first rows: rule sets follow the citations, a member's own words in the Congressional Record are a source of record, and La Follette's Socialist endorsement stays open

**Date:** 2026-10-20
**Builds on:** D077 · **Supersedes:** the owner's #384 acceptance-gate call, recorded in D077, that 1824 Crawford rests on rule 8 · **Decided by:** the owner at #387's plan gate, after the architect's plan review; recorded by #387 (E8-S13)

**Context.** #387 curates D077's C1 population: the 14 candidate-years with electoral
votes cast that a party nominated and Archives Table 1 does not cover. Before planning, two
fresh agents re-matched #384's passages and searched for three things: a source for 1972
Hospers, a source for the two Progressives, and a second national nominating body for each
row (the rule-3 sweep). The parent then re-matched every passage the catalog cites against a
fresh download (research doc §15). Three findings needed the owner.

**Decision.**
- **(a) The catalog is the third authority D077 names**, in `src/usvote/party_catalog.py`.
  It holds a source registry that states each source's public-domain basis, the rows, and
  their citations. Each citation records the source, a locator, a verbatim passage of 40
  words or fewer, its verification date and the codes it supports. A check at import
  (`party_catalog.check_curated_catalog`) refuses, among other defects, a row with no
  citation, a value outside the vocabulary, a key a Table 1 constant names (a correction, rule
  set or note), an unregistered source, or a joint code with a component no citation supports.
  A key Table 1 covers without a constant is refused by the build's overlap guard in
  `transform.build_candidate_party` ("Archives takes precedence";
  `test_a_catalog_row_on_a_table1_candidate_year_fails_the_build`). The build merges the
  catalog by default. The snapshot (`snapshot.assert_nominating_party_matches_catalog`) pins
  every served note to its own row's entry, and each curated value to the catalog's; a Table 1
  value is the build's, checked there.
- **(b) A row's rule set follows its citations.** 1824 Crawford cites VPB p. 107 ("the
  Republican caucus nominee"), and 1924 La Follette cites the 1927 *Biographical Directory*
  ("the ticket nominated at Cleveland by the conference for progressive political action").
  Each names the body that nominated him, so neither rests on rule 8, and D077's count of
  "twelve rows today" becomes ten, plus 1972 Hospers. Crawford carries no note. The owner
  accepts that the Conference for Progressive Political Action's nomination is the
  `progressive_1924` value: the body's name differs from the party name SFB-LaFollette gives
  ("the Progressive Party ticket"), so La Follette carries a note naming the conference. The
  1836 Whigs White and Webster rest on rules 2 and 8, matching Harrison on rule 2, not on
  rule 6, which the research doc keeps for the two 1860 Democratic nominations.
- **(c) A member's own words in the bound Congressional Record are a federal source of
  record**, Extensions of Remarks included. Matter inserted into the Record (a reprinted
  article or letter) is not. On that basis 1972 Hospers takes `libertarian` under rule 8, from
  Rep. Ron Paul's remarks of October 1, 1976 (vol. 122, p. 35649): "In 1972, its presidential
  candidate, Prof. John Hospers".
- **(d) 1924 La Follette's Socialist endorsement is left open**, and he is `progressive_1924`
  alone. The reason is narrower than "no source names the body": 1856 Fillmore's Whig
  component already rests on a passage that names the party and no body. Rep. Berger's first
  passage, "the Socialists of the Nation indorsed his candidacy", names no party. His second,
  "the Socialist Party of the United States whole-heartedly joined the movement", names the
  party but does not say it nominated, endorsed or supported him for President. Rules 3 and 8
  need one passage that does both, and joining two passages is an inference the evidence bar
  does not allow. A joint code could never change meaning, so shipping one early would cost a
  superseding D-entry. Adding one later is the documented path. The item joins #394's open
  endorsements.

**Rationale.** The rule set is the catalog's per-row record of which rules a value rests on
(D077, the row note). A rule-8 note says "the sources name the party, not the body", so it
would be false beside a citation that names the body. Letting the rule set follow the
strongest cited passage keeps every note true. The Congressional Record call keeps D077's bar,
"another US-government work with its public-domain basis stated", while saying which part of
the Record qualifies. A member's remarks are an official act; an inserted text keeps its own
author's status. The registry records that basis per source, rather than inferring it from a
`.gov` host, which research doc §0.2 rules out.

**Related:** D077, D022, #384, #387, #388, #394.

---

## D079: The curated catalog's C2 rows: an origin citation backs no code, a search record stands for the absence, and Mangum and Davis stay null

**Date:** 2026-10-21
**Builds on:** D077, D078 · **Decided by:** the owner at #388's plan gate (Q1 Mangum, Q2 Davis,
the Byrd note, the notes' wording), after the architect's plan review; recorded by #388
(E8-S14)

**Context.** #388 curates D077's C2 population: the candidate-years with electoral votes cast
that no party nominated for President. A C2 row's sources say how the votes arose; none can
quote an absence (research doc §6.1). Two members, 1836 Mangum and 1872 Davis, did not meet the
evidence bar. Research doc §16 is the evidence record.

**Decision.**
- **(a) A C2 citation backs no code.** `Citation.supports` names the codes a passage backs, and an
  origin passage ("A Washington (State) elector voted for Ronald Reagan.") backs none, so it is
  empty. A `no_nomination` row instead needs at least one citation, a note, and a `searched`
  record of what was searched for a nomination, which `CatalogEntry` carries and which is never
  stored or served. `party_catalog.check_curated_catalog` refuses a `no_nomination` row missing
  any of them, an empty `supports` on any other row, and a citation backing a code that is
  neither the value nor one of its components. `supports={"no_nomination"}` is reserved for a
  passage that states the absence or a withdrawal, as a future Davis row under rule 5 would.
- **(b) A C2 row rests on no rule.** Its rule set is empty: none was nominated for President, so
  rule 5 belongs to 1872 Greeley's Table 1 row, not to the electors who then voted for Hendricks,
  Brown or Jenkins. Brown, Bentsen and Edwards were nominated for Vice President; that is rule 7's
  case, which is outside the rule-set domain by D077's design. The note a C2 row needs follows
  from its value, not a rule, so the catalog check requires it, and no C2 key is added to
  `party.NOTE_REQUIRED_FLOOR`, where an empty rule set would pin nothing.
- **(c) A C2 note says how the votes arose**, from the row's own citations, and does not repeat
  what `no_nomination` means. "Faithless" appears only where the cited passage uses it (ARCH-2016).
  1960 Byrd's note names Mississippi's unpledged Democratic electors and gives Alabama's six and
  Oklahoma's one with no kind, because US-government sources conflict on them (research doc §16.1;
  §6.3). 1832 Floyd's note does not say South Carolina's legislature chose the electors, because
  the only government source, *McPherson v. Blacker*, covers 1832 only by inference; that
  resolves the South Carolina item research doc §12 passed to #388, unused.
- **(d) 1836 Mangum stays null.** VPB places him among the Whigs' regional candidates "nominated
  at the state and local level", a reported nomination that bars `no_nomination` (research doc
  §6.1), and no passage names him a Whig candidate. This revises research doc §3 and §8.1, which
  class him `no_nomination`: an evidence update, not a rule change. A single US-government passage
  naming him a Whig candidate for President in 1836 would make him `whig` under rule 2.
- **(e) 1872 Davis stays null, and D077's "#388 also decides Davis under rule 5" is not
  discharged.** No US-government passage names his Labor Reform nomination or its withdrawal, and
  public domain by age is corroboration only. The open question lives in research doc §16.2, and
  the snapshot build's uncollected report names him on every build. A future source decides it:
  a withdrawal makes him `no_nomination` with rule set {5} and a required note; a standing
  nomination needs a new code by a superseding D-entry (D077).

**Rationale.** Keeping `supports` true to what each passage says keeps the catalog's citation
record honest: an origin passage backing `no_nomination` would claim a source states an absence
it does not. The search record is where §6.1 already put the absence. Leaving Mangum and Davis
null keeps the null single-cause and the evidence bar unbent; both are named, so neither reads as
an oversight.

**Related:** D077, D078, #384, #387, #388, #394.

---

## D080: The keep-warm's residual is accepted as measured; a visitor during boot after an un-pause has a 6 s exception, and the un-pause waits for an instance

**Date:** 2026-10-23
**Builds on:** D071(g), D076 · **Amends:** D076's "The residual" and "Escalation to #343"
bullets, which left both to #347 · **Decided by:** the owner, after the live re-measure run
with the agent on 2026-10-23 (AskUserQuestion: the exception and its target, the gap, the
un-pause step); #343's deferral at #347's plan gate (2026-10-21); recorded by #347 (E9)

**Context.** D076 named what its ping leaves uncovered and left measuring it to #347. Runbook
`docs/deploy-dashboard.md` §12 holds the evidence: "Keep-warm residual (#347)" for the seven
days from #346's deploy (2026-10-11T10:27Z to 2026-10-18T10:27Z), and "Un-pause, re-measured
(2026-10-23)" for #295's sequence run again with a pre-ping.

**Decision.**
- **(a) The residual, as measured.** Five API cold starts in the seven days, classified by the
  first request each new instance served (selected by its instance id): two absorbed by the
  ping and one that served nothing (Cloud Run instance replacements), two from a deploy,
  **none first reached by a visitor's fill**. The longest real gap between pings was
  10.0 minutes (one failed ping); App Engine replacing the pinned instance caused gaps of
  9.1–9.6 minutes. Both are under the ~15 minutes after which the origin scales to zero; the
  no-warmup case did not occur.
- **(b) The gap is accepted as measured.** No code change: the no-warmup case never occurred
  in the window, the measured gaps never let the origin idle, and a ping at instance start
  regardless of warmup would reverse D076's lazy refresher (it never starts at import) and
  would need measuring again.
- **(c) Escalation to #343 is not met**, so #343 is deferred (it stays open). The test, as the
  runbook states it: the first request a new `usvote-api` instance serves is a visitor's fill
  from the dashboard, meaning a `/v1/` request from `usvote-explore` other than `/v1/meta` and
  the exact `/v1/elections` (the prefetch), with starts caused by a deploy or a measurement
  run excluded. A start after an un-pause is **not** excluded: the procedure in (d) pre-pings
  the API, so a visitor meeting one means the procedure failed. The queries run after every
  un-pause and whenever a visitor reports the degraded page; a run that finds such a start
  ends #343's deferral.
- **(d) The un-pause procedure** (runbook §10 and §6 probe 3, kill-switch README) has four
  steps: `/health` returns 200 immediately before the `PATCH`, which also wakes the API
  origin the paused dashboard stopped pinging; the `PATCH`; **wait until `gcloud app
  instances list` shows an instance**; then `/health` again and the operator's own `GET /`.
  App Engine sent `/_ah/warmup` on both un-pauses measured, so the refresher waits one
  `REFRESH_TTL_S` after warmup before its first ping. The pre-ping keeps the origin warm for
  about 15 minutes, which a long wait for an instance can use up; the second `/health`
  renews it, so the origin is warm when the first ping is due whatever the wait. The
  operator's `GET /` confirms the pause is lifted; it does not shorten the wait for a
  visitor who arrives meanwhile. Step 3 assumes App Engine starts the instance itself, as it
  did on both un-pauses measured.
  An origin-cold measurement run skips both `/health` requests (runbook §12).
- **(e) `SERVING` does not mean an instance.** Un-paused 2 min 41 s after a pause, the app
  reported `SERVING` but App Engine started no instance for 5 min 20 s, and every request
  failed (500 or 503). After a 13-minute pause the instance started 0.5 s after the un-pause.
  The cause is not established (one sample each); step 3 of (d) covers either. That window is
  an outage, not a slow load, and (f) does not cover it.
- **(f) A narrowed D071(g) exception.** A visitor whose first request reaches a new instance
  while its warmup is running, after an un-pause, may reach first data in **≤ 6 s** (set by the
  owner); that request's TTFB includes the same wait and is held to the same 6 s, not to 1 s.
  Such a request waits in App Engine's pending queue until warmup returns (#295; seen again
  2026-10-23). With the pre-ping, warmup took 3.9 s and 1.7 s, mostly the app's own start, and
  the first visitor after it reached first data in 1.04 s (TTFB 0.17 s) against #295's 5.02 s
  (4.12 s); a visitor during warmup is therefore expected near 5 s. That figure is inferred
  from the logs, not measured with the browser. Every other case keeps D071(g)'s targets.

**Rationale.** The ping did what D076 asked of it: in a week of real traffic no visitor met a
cold origin, so the backfill #343 would add has nothing measured to fix. The one case the ping
cannot reach is the boot after an un-pause, which happens only after the owner or the
kill-switch has paused the app; the procedure keeps the API warm across it, and the exception
covers a visitor who arrives during warmup. Waiting for an instance keeps the operator from
declaring the un-pause done while no instance serves; it does not shorten that window for
visitors.

**Related:** D034, D071, D076, #277, #295, #343, #344, #346, #347.

---

## D081: On a templated page the path's value wins; a query key named after a path variable is dropped before Dash's router runs

**Date:** 2026-10-24
**Builds on:** D073 · **Amends:** D073's "What a render may fetch" and "Three Dash privates"
bullets · **Decided by:** the owner, approving the architect's rulings at #326's plan gate
(2026-10-24); recorded by #326 (E9)

**Context.** Dash's Pages router calls a layout with the query string merged over the path
variables, so `/election/1824?year=1872` rendered 1872 while the index answered 200 with a
canonical link, `og:url` and card naming 1824 (D073). No shipped page writes such a key, since
every filter goes through the page's own `query=` parser and `TestRegistryContracts` fails a
parser that emits one; so only a hand-edited or crafted link reached it, but such a link's
preview described a different page from the one it opened. The issue allowed either the path
winning or the request being refused.

**Decision.**
- **The path's value wins.** `explore/app.py`'s `before_request` hook rewrites the Pages
  routing request before Dash reads it: from its `search` input it drops every query key named
  after a path variable of the page the `pathname` input matches (`_path_to_page`, after
  `app.strip_relative_path`, as the router does), so the layout receives the path's value and
  the render always matches the canonical link. Refusing was not chosen: a generic refusal
  would need a not-found render every page owns separately.
- **Keys are read as the router reads them** (`parse_qs(keep_blank_values=True)`): split on
  `&` only, each part's key everything before its first `=`, then `+` and percent-escapes
  decoded. So `?ye%61r=1872` and a bare `?year` are dropped and `?year%3Dx=1` is kept. Every
  other part is kept byte for byte and in order.
- **The hook is gated as Dash dispatches**, on the callback endpoint and on the request's
  `output`, which is what Dash looks the router up by, and reads `pathname` and `search` by
  position, as Dash hands them to the router, never by input id. It writes into the body
  Werkzeug caches, which is the object Dash's own `get_json()` returns, and parses it with
  `silent=True`, never `force=True`, so a body Dash refuses is still refused. A malformed body
  is left untouched.
- **`api.accepted` stays** on every templated layout. It still refuses a hostile *path* value
  (`/election/..`, a greedy `1824/x`), and it is the fallback if a Dash upgrade disables the
  hook.
- **More Dash internals are relied on**, beside D073's three privates: the router's two output
  ids (`dash.dash._ID_CONTENT`, `_ID_STORE`), from which the hook builds the `output` it
  matches; the router's input positions; the dispatch endpoint's name; Werkzeug's cached
  `get_json` object being the one Dash reads; and no `routing_callback_inputs`, which merge into
  a layout's keywords after the query and could override a path variable again. Each is pinned
  in `TestDashPrivates`, and `TestPathVariableWins` drives the real routing request on every
  registered templated page, so a Dash that reads the body another way fails the build.
- **The parser rule stays, for a new reason.** A `query=` parser still may not emit a key named
  after a path variable: the render would now drop that key while `og:url` names it.

**Rationale.** One hook at the routing request covers every templated page, present and
future, with no page edits, and keeps the index's 200 and canonical link consistent with what
renders. Rewriting the request rather than wrapping each registered layout leaves the layouts
as they are, so tests still reach a page module through its layout's `__globals__`. Wrapping
would rely on fewer Dash internals, re-deriving the path variables from the router's pathname
input, but it must reach every page however it is registered and still names a private input
id; `inspect.unwrap` would answer the `__globals__` cost. Reconsider it when a Dash upgrade
breaks a `TestDashPrivates` pin.

**Related:** D071, D073, #307, #312, #326.

---

## D082: The dashboard's browser tests are a deselected `e2e` tier, run in CI only on changes that can alter what they check

**Date:** 2026-10-28
**Decided by:** the owner, at #321's plan gate (2026-10-28), on the architect's review;
recorded by #321 (E9)

**Context.** #306's manual check of the elections index, a throwaway Playwright script run
at a phone's width, caught a real layout defect (slider labels running together), and #307's
needed the same; each script was lost with its scratchpad. The unit suite drives the
dashboard's callbacks in Python and never runs the browser's router, `dcc.Location`
navigation or layout. #321 asked for the checks in the suite, and for a decision on whether
CI runs them, since each run installs a browser.

**Decision.**
- **A third test tier, `e2e`,** beside the default offline tier and `integration`: tests
  under `tests/e2e/`, each marked `e2e`, which `addopts` deselects. A bare `uv run pytest`
  and `HERMETIC_TEST_CMD` select exactly what they did before. `playwright` and
  `pytest-playwright` are in the `dev` group only, never `dashboard` or `serve`.
- **They read recorded responses, never the live API.** `tests/e2e/serve.py` serves the app
  with `api.CLIENT` replaced by a client over `tests/fixtures/dashboard/` (the seam
  `test_dashboard_app.py` uses), and refuses any non-loopback name lookup or connection; the
  browser refuses any request off the loopback host. The launcher lives under `tests/`, so the
  deploy root's allow-list cannot ship it, and D070(b) is untouched.
- **CI runs them in a workflow of their own, `e2e.yml`,** on pull requests and pushes to
  `main` that touch `dashboard/`, the e2e tests or their fixtures, `tests/conftest.py`,
  `pyproject.toml`, `uv.lock` or `.python-version`. CI's unit job passes no `-m` of its own,
  so `addopts` is the one statement of what a default run selects.
- **The check is advisory**, as every check in this repo: `main` has no branch protection
  (#260).

**Rationale.** The browser install, a minute or two, is paid only by changes that can alter
what the suite checks; a suite left to be run by hand is what lost #306's script. Recorded
responses make a run deterministic and offline, which is what lets it run in CI without the
live API. A Playwright MCP server for exploratory checks was left out (#414 compares ways to
load one only when needed).

**Related:** D070, D071, #306, #307, #321, #414.

---

## D083: A not-found link's title, card and tab read as its not-found heading, and a title names a value only once it is checked

**Date:** 2026-11-01
**Builds on:** D073 (amends its list of Dash privates), D081 · **Decided by:** the owner, at
#325's plan gate (2026-11-01), on the architect's review and `ba`'s label spec; recorded by
#325 (E9)

**Context.** D073 made a link the dataset does not serve answer 404 with `noindex`, but the
page's `title=` callable still ran on the unvalidated path variable, so `/election/1825` carried
`og:title` "The 1825 election — …" and, once Dash's client router ran, the same browser tab,
over a body saying the year is not served. An unmatched path showed the bare site title over
Dash's built-in "404 - Page not found". The static `<title>` was always the site title: the
claim lived in the card tags and the tab. Link-preview crawlers do fetch 404 pages (Meta's did,
in the dashboard's request logs).

**Decision.**
- **A not-found state is registered.** Every page with a `validate=` registers
  `not_found=api.NotFound(heading, sentence)`; so does Dash's custom-404 page, which now exists
  (`pages/not_found_404.py`, still never served as a page of its own). The not-found render's
  `H1` is the heading, with no lede, and the title is the heading followed by the site title, so
  the page, the tab and a preview say one thing. Headings say "… not found", about the link,
  never "No such …": that would be false for a real election outside the dataset, a code in the
  wrong case, or a listed candidate link in another letter case.
- **A title names a value only once the index has checked it.** `resolve` decides the title and
  description with the canonical link, from the same snapshot read: a refused value gets its
  page's not-found heading and sentence; a value whose `validate` source is not cached yet (still
  a 200, per D073) gets the page's title called with no variables, which names no year, code or
  slug; an accepted one gets the page's own. An unmatched path gets the custom-404 page's. A
  percent-encoded path gets the not-found state of the page Dash's router matches on the raw
  path (it renders that page's not-found state), chosen by the match alone: the raw path's
  variables reach no title.
- **The index builds the card tags itself** from that title and description, and writes the
  title, HTML-escaped, as `<title>` (Dash interpolates it unescaped). It no longer calls Dash's
  `_page_meta_tags`, which would call the registry's title and read the snapshot a second time.
  A found page's static `<title>` is now its page title rather than the bare site title.
- **The tab follows the same rule.** Dash's router calls the registry's `title` after the
  layout, in the same request, and its client sets `document.title` from it. app.py's
  `follow_validation` wraps each validated page's registry `title` to judge from the snapshot in
  memory, never filling or waiting; a layout's fill on a miss lands before the call, so a cold
  refused value reads as not found too. A page title is therefore called only with an accepted
  value or none.
- **Dash privates relied on**, each pinned in `TestDashPrivates`: `_path_to_page` and
  `_parse_query_string` (D073), and now the router reading `page["title"]` from the registry per
  request after the layout, and the clientside callback setting `document.title` from it (with
  `update_title=None`). `_page_meta_tags` is no longer relied on.
- **Accepted:** two windows, both only during a snapshot swap, and two cases where the page
  degrades. A swap between the layout and the title gives the generic title over a not-found
  body; a fill on a miss that names the new version degrades the page while the tab reads
  "… not found". A degraded render of an accepted value keeps that value's title over the
  degraded heading, as before. A percent-encoded path's 404 carries its matched page's not-found title even when the render degrades (its source cold
  and the API down): the status and the title still agree, and routing the encoded branch
  through the check instead would pass raw-path variables to a judge and put a generic card over
  the common cold-but-up not-found body (#325's scope ruling).
- **Not taken here:** refusing a value by its shape before the source is cached (`/state/ga`
  while the roster is cold answers 200 with the generic title); filed as #422.

**Rationale.** One rule, decided in one place for the index and judged by the same helper for
the router, keeps the three title surfaces from disagreeing; constants keep a not-found title
total and free of request text. Naming no value before the check keeps D071(g)'s index that
never waits on the API, at the cost of a generic preview title for a valid state or candidate
link while its source is cold.

**Related:** D071, D073, D081, #312, #325, #422.

---

## D084: T3 shows one electoral share; shipping coverage policy (c) must revisit it

**Date:** 2026-11-02
**Builds on:** D037, D038 · **Decided by:** the owner, at #358's plan gate (2026-11-02) and on
the architect's scope ruling in its code review; recorded by #358 (E9)

**Context.** T3, the national results on `/election/<year>`, showed both `ec_share_full` and
`ec_share_hybrid`, with a note explaining that the second repeats the first. Under D038's shipped
coverage policy, (b), the two are equal for every year (`src/usvote/hybrid.py` sets one to the
other). Policy (c) is kept in `COVERAGE_POLICIES` as an unshipped seam, reachable from Python
only. The API serves both shares so a consumer can check the equality.

**Decision.**
- T3 shows `ec_share_full` only, on the page and in its download; `labels.EC_SHARE_HYBRID_NOTE`
  and `LABELS["ec_share_hybrid"]` are deleted, and the field is in no export field set, so no
  dashboard page shows it and no download carries it. The API is unchanged.
- T3 now relies on the equality: it shows `ec_share_full` beside `hybrid_score` under
  `labels.HYBRID_NOTE`, which says the score averages the electoral share and the popular-vote
  share. **A change that ships policy (c) must revisit T3** (show the hybrid's input share again,
  or reword the note). The build-side equality tests
  (`test_the_two_ec_shares_are_equal_under_the_shipped_policy` in `tests/unit/test_snapshot.py`,
  and the summary-row check in `tests/unit/test_api_e2e.py`) say so where that change would have
  to edit them.
- Not taken: detecting a divergence at render time on the dashboard, a fixture-equality test on
  the dashboard side, and an exact pin of T3's notes (#358's scope ruling).

**Rationale.** A column identical to another column of the same table on every served year gives the reader
nothing, and a note about an internal input explains a detail the reader cannot act on. Shipping
(c) would already supersede D038 and change the views, the snapshot and the API docs; that
change is where T3 is revisited, and the record sits in the tests it must edit.

**Related:** D037, D038, #352, #358.

---

## D085: A single choice is a group of `aria-pressed` buttons where Dash has no native radio; a third-party asset carries its notice in the shipped file

**Date:** 2026-11-05
**Builds on:** D071 · **Decided by:** the architect, at #447's design gate, and the owner, at its
plan gate (2026-11-05); recorded by #447 (E14)

**Context.** #447 replaced the theme choice's radio pills (#359) with a three-position icon
toggle: Dark, Auto, Light. `dash.html` has no `Input` component, so a native radio cannot be built
outside `dcc.RadioItems`, and Dash 4 renders `dcc.RadioItems` as an unnamed `role=listbox` of
`role=option` labels that each wrap a native input (#444's residual). The icons are copied from
Tabler Icons (MIT), and the deploy root ships only `.css` under `explore/assets/`
(`_deploy_root_file_allowed` in `tests/unit/test_dashboard_guards.py`).

**Decision.**
- **A single choice that `dcc.RadioItems` would otherwise carry, and that must not inherit #444's
  markup, is a `role="group"` named by its label constant, holding one `html.Button(type="button")`
  per choice with `aria-pressed`** (`components.theme_control` is the instance). Each button's name
  is visually hidden text inside it; its icon is `aria-hidden`. Enter and Space choose natively. A
  radiogroup of `role="radio"` buttons was not taken: its roving tabindex and arrow keys would need
  a document `keydown` listener written inside an inline clientside callback, which no unit test can
  reach. Accepted residuals: one Tab stop per choice, and pressing the pressed button again leaves
  it pressed. #444 may reuse or reject this for the year buttons and the elections checklist.
- **The visible selection is drawn by the stylesheet from the state the page already holds**
  (here `<html data-theme>`, set before first paint), and `aria-pressed` is a callback output derived
  from that same state, never set on the element directly: React owns it.
- **A third-party asset copied into the dashboard carries its copyright and permission notice
  inside the file that ships it**, beside the copied material (Tabler's MIT text sits in a comment
  next to the icon rules in `explore/assets/style.css`), because a notice anywhere outside the
  deploy root does not travel with the copy.

**Rationale.** The buttons meet #447's accessibility criteria (named, state exposed, keyboard,
no listbox) with only the browser's native behavior, which keeps the inline callback to state, not
widget code. Drawing the selection from the attribute the head script sets keeps the first frame
right without waiting for Dash. Keeping the notice in the shipped file is the one placement the
deploy-root allow-list cannot drop.

**Related:** D071, #359, #444, #447, #448.

---

## D086: The site navigation holds at most four entries and never collapses; each page names the link it marks; where Dash renders no `aria-*`, the inline callback writes it

**Date:** 2026-11-06
**Builds on:** D085 · **Decided by:** the owner, in #448 and at its plan gate, and the architect,
at #448's design gate (2026-11-06); recorded by #448 (E14)

**Context.** #448 added a top navigation bar to every dashboard page: the site name, linked home,
then Elections, States and API docs, then the theme toggle (#447). The bar sits in `app.layout`'s
header, outside `dash.page_container`, so a client-side navigation never re-renders it, and its
current-page marker must follow the URL in the browser. The design gate found that `dcc.Link`
renders no `aria-*` attribute (it accepts none; `_valid_wildcard_attributes` is empty in Dash
4.4.1), and that matching a path by its first segment would mark Elections on `/election` and
`/elections/x`, which Dash's router matches to no page.

**Decision.**
- **At most four entries at the right, counting the theme toggle**, so the bar fits one row at
  390 px with no collapse or hamburger menu. A fifth entry needs an owner decision and a
  collapse-menu story first. The toggle follows the `nav` inside the header, so the landmark named
  for site navigation holds only links.
- **Each page names the link it marks**, with `nav=` in `dash.register_page` (a
  `components.NAV_LINKS` key, or `None`); `app.py` builds `NAV_TABLE` from the registry at import
  and fails the import for a page without one. A page marks its own link with
  `aria-current="page"`; a detail page marks its index's link with `aria-current="true"`
  (`/election/<year>` marks Elections, `/state/<usps>` States), and the candidate history and the
  custom 404 page mark nothing. The marker is matched by Dash's router rule with the app served
  at the root (`strip_relative_path` then strips only slashes; `app.py` refuses at import any
  other `requests_pathname_prefix`): `_path_to_page`, slashes stripped, never decoded, each
  page's template then path, in registry order. So a not-found year still marks its section and
  a path the router matches to no page marks nothing.
- **The marker's input is the Pages router's own Location** (`dash.dash._ID_LOCATION`, a Dash
  private pinned in `TestDashPrivates`): it agrees with what the router routes on by
  construction, and a second Location would be a component able to write the URL that only needs
  to read it.
- **Carve-out from D085's "never set on the element directly".** Where Dash renders no `aria-*`
  attribute for a component (`dcc.Link`), the inline clientside callback writes it onto the element
  itself, and the stylesheet draws the visible state from that attribute; the callback's declared
  output is a React-owned `data-*` on a container (`data-current` on the `nav`). React manages no
  such attribute on the element, so nothing overwrites the write. If a Dash upgrade lets
  `dcc.Link` take `aria-*`, the pin `test_dcc_link_renders_no_aria_attribute` fails, and the
  marker can become a declared output.

**Rationale.** The cap is what keeps one row at a phone's width without a menu, which would be a
second widget inside an inline callback. Declaring the mark beside each page's other registry keys
keeps the table and the router from drifting: a page's own mark is one line in its
`register_page`. A new link, such as a future candidate index, is not: it is a fifth entry, which
the cap routes to an owner decision and a collapse-menu story, and it needs a `NAV_LINKS` key, a
label and an entry in `components.site_nav`.
Drawing the marker from `aria-current` means what is seen is what assistive technology hears.

**Related:** D071, D085, #359, #444, #446, #447, #448.

---

## D087: Charts load plotly.js from plotly's CDN, lazily and with no SRI; the app still serves no copy

**Date:** 2026-11-06
**Builds on:** D071, D086 · **Decided by:** the owner, on #432 (2026-11-05: CDN, lazy, no SRI), and
the architect, at #432's design gate (2026-11-06); recorded by #432 (E14-S3)

**Context.** A `dcc.Graph` needs plotly.js, about 4.8 MB. #430 stopped the app serving dcc's
bundled copy, which no page used, so until #432 no page could render a graph. Dash 4.4.1's renderer
reads `serve_locally` from the client config in exactly one place, to set
`window._dashPlotlyJSURL` to the local package path or to the config's `plotlyjs_url`, and Dash
sends `plotlyjs_url` only when `serve_locally` is false. dcc's `Graph` loads plotly.js inside its
async factory, when the first graph mounts: it appends `<script src=window._dashPlotlyJSURL async>`
with no `integrity` or `crossOrigin` attribute, and skips the fetch when `window.Plotly` is
already loaded.

**Decision.**
- **plotly.js comes from plotly's CDN.** `ExploreDash._config()` sends the browser
  `serve_locally: false` and `plotlyjs_url = self._plotlyjs_url`, the address Dash derives from
  the installed plotly (`https://cdn.plot.ly/plotly-<version>.min.js`), so there is no second
  literal and the version follows `uv.lock`. The app-wide `serve_locally` stays true: every other
  asset is still served from the app, and the app still serves no plotly.js (#430).
- **Lazily.** No page's index carries a plotly.js script; dcc fetches it when the first chart
  mounts, so it is never on the first data cell's path, and a page with no chart never fetches it.
  A chart is progressive enhancement: it is never a page's success marker, and if the fetch fails
  the page, the chart's title, caption and table pointer, and its companion table still render.
- **With no SRI.** dcc injects the script without an `integrity` attribute, and the app does not
  patch the loader.

**Rationale.** The alternative, an eager SRI-tagged script in every page's index, would put 4.8 MB
on every page, chart or not, before its first data cell, against D071(g)'s budget; and serving the
file from the app's single F1 instance would spend its egress and memory on a static file a CDN
already serves.

**Residual risks, accepted.**
- **No subresource integrity.** A compromised or altered file at the versioned CDN address would
  run in the dashboard's origin on chart pages. The address is pinned to the locked version, and
  the dashboard holds no secret or session a script could take, but nothing verifies the bytes.
- **A third-party request.** A reader's browser contacts `cdn.plot.ly` on chart pages only, which
  tells plotly's CDN that the reader opened one. No page without a chart makes the request.
- **A future CSP** needs `script-src https://cdn.plot.ly` (beside the inline theme script's hash,
  D085) or every chart silently disappears.
- **The versioned file must exist.** If plotly withdrew it, every chart would vanish while the
  tables still worked, so nothing would fail loudly. After a deploy that changes the plotly
  version, check that the address answers 200 (`curl -sI` on the `plotlyjs_url` the live
  `_dash-config` names).
- **A blocked CDN makes Dash loop** (found by #432's blocked-CDN browser test; owner decision,
  2026-11-06). The page, the chart's title, caption and table pointer, and its companion table
  still render, but dcc's lazy `Graph` rethrows its rejected plotly.js load on every render and the
  renderer's error boundary remounts it, so the console logs the script's error event without end,
  about 130 times a second. A bare `dcc.Graph` with no callback does the same: it is Dash 4.4.1's
  behavior. #432 ships no chart a reader sees, so it is accepted here; #452 stops the loop before
  C1 (#433), which depends on it (stopped by D088, #452).

**Related:** D070, D071, D086, #430, #432, #433, #452.

---

## D088: A chart's graph mounts only after plotly.js has loaded, once per document; a blocked CDN costs one error and no loop

**Date:** 2026-11-07
**Builds on:** D082, D087 · **Amends:** D087's "Lazily" and "With no SRI" bullets and its "A
blocked CDN makes Dash loop" residual · **Decided by:** the owner, on #452 (2026-11-07: plan as
revised by the architect; keep this fix after 4.5.0 was found to bound the loop, and file no
upstream report), and the architect, at #452's design gate; recorded by #452 (E14-S3)

**Context.** D087 left dcc's lazy `Graph` to load plotly.js, and #432's blocked-CDN browser test
found Dash looping when that load fails. A spike on #452 (Dash 4.4.1, Chromium) placed it: in a
minimal `use_pages=True` app with one `dcc.Graph` and a MATCH figure callback, an aborted CDN
request made the console log the script's error `Event` 294 times, and the figure callback run 149
times, in 3 s; the same app without Pages logged it twice and stopped. dcc's factory holds the
load as `Promise.resolve(window.Plotly||new Promise(<append the script>))`, so it never runs its
own load when `window.Plotly` is already set. Dash 4.5.0 (2026-10-29) ships the same loader but
bounds the loop: the same minimal app under Pages logs the error event twice and stops. The likely
cause is its plotly/dash#3881 (callback-returned children no longer remounted on every update, a
4.2.0 regression), which is inferred and not bisected. The app pins 4.4.1, and the upgrade is #456.

**Decision.**
- **No `dcc.Graph` is in any server-rendered layout or server callback's output.**
  `components.chart` renders the chart's `role="img"` wrapper as an empty **mount point**
  (`charts.mount_id`). `TestEveryChart` fails any `dcc.Graph` in a rendered layout (the shared one
  included) and checks each mount point by identity, and a lint
  (`TestMountCallback.test_no_runtime_module_builds_a_graph`, `test_dashboard_charts.py`) fails a
  runtime module that names `Graph` other than to read its `_type` or `_namespace`, reaches it by
  `getattr`, or writes dcc's namespace literally.
- **The app's mount callback loads plotly.js and then mounts the graph.**
  `charts.CHART_MOUNT_CALLBACK`, an inline clientside MATCH callback on the chart's source store
  (so once per mount: no callback declares a source store as an output, and nothing but the
  theme listener calls `set_props`:
  `TestMountCallback.test_no_callback_writes_a_chart_source_store`),
  returns a Promise. It checks `window.Plotly` first, on every call; otherwise every chart shares
  one load, a Promise kept on `window` (`charts.PLOTLYJS_MEMO`), set
  before anything waits on it and never cleared. The load appends
  `<script src=window._dashPlotlyJSURL async>`, the address the renderer sets from `_config`
  (D087's, no second literal), and resolves `true` once the script has defined `window.Plotly`
  and `false` on its error, after `charts.PLOTLYJS_TIMEOUT_MS` (30 s, dcc's own wait), or with no
  address (logged once). It never rejects and the callback never throws. Loaded, it returns the
  graph as Dash component JSON (type and namespace read from `dcc.Graph`, the config
  `CHART_CONFIG`, hidden), and `CHART_CALLBACK` draws it as before; dcc's loader finds
  `window.Plotly` and never appends a script or fetches. Not loaded, it returns `no_update`.
- **No retry within a document.** A reader whose CDN is blocked is usually blocked for good (an
  extension or a proxy), so a retry on every chart page would fail every time, and a retry after
  the timeout could load plotly.js twice. A reload retries.
- **Lazy still holds** (D087): the script is appended only when a page's first chart mounts, so a
  page with no chart never fetches it.
- **No SRI is now a choice, not a limit.** The app's loader could carry `integrity` and
  `crossorigin="anonymous"`: the CDN file answers with `access-control-allow-origin: *` and is
  byte-identical to the installed `plotly.min.js` (checked 2026-11-07). #455 adds it.

**Residual risks, accepted.**
- **A blocked or timed-out load** (amends D087's loop residual): the page, the chart's title,
  caption and table pointer, and its companion table render; the mount point stays empty; the
  browser logs its own resource error once per document, and nothing repeats. The timeout ends the
  wait without canceling the fetch; a script that lands later serves the next mount.
- **A lazy dcc chunk that fails to load still loops on Dash 4.4.1** (found by #452's review). dcc's
  `Graph` factory also loads its own chunks from the app (`async-graph`, 746, and the shared 384),
  and the mount callback guards only the plotly.js part of it: a probe that aborted chunk 746 on a
  chart page after plotly.js loaded saw `ChunkLoadError` logged 112 times in 3 s, without end.
  It is not specific to charts: every lazily loaded dcc component has the same exposure, including
  the year slider already in production (chunk 737; inferred, not probed). A content blocker does
  not reach it (the chunks are same-origin); a flaky network, or a tab open across a deploy that
  changes the Dash version, does. Guarding it here would need webpack internals, so it is
  accepted (owner, #452); the upgrade to 4.5.0 (#456, raised to high) is the expected bound,
  unverified for this trigger, and #456 re-runs the probe.
- **Dash privates relied on:** a clientside callback returning a component as JSON, MATCH outputs
  absent from every layout (the chart callback's graph outputs, allowed only by
  `suppress_callback_exceptions=True`, pinned by
  `TestMountCallback.test_the_chart_callbacks_graph_outputs_need_callback_exceptions_off`), dcc's
  `window.Plotly` short-circuit and the renderer's
  `window._dashPlotlyJSURL` (both pinned in `TestDashPrivates`).
- **The browser tests are advisory** (D082): a Dash upgrade that broke mounting a graph from
  component JSON would make every chart vanish while the unit gate stays green. On any Dash bump,
  run the chart browser tests (`tests/e2e/test_dashboard_e2e_charts.py`) by hand.
- **Why keep this on 4.5.0:** it does not rely on how Dash remounts a graph whose plotly.js load
  failed, it costs one error rather than three, and dcc's loader never appends a script or
  fetches. No upstream report was filed, because the latest release already bounds the loop
  (owner, #452).

**Related:** D070, D082, D087, #432, #433, #436, #452, #455, #456.

---

## D089: On Dash 4.5.0 a dashboard path is matched decoded, as Dash's router now matches it; a content-encoded callback request is refused

**Date:** 2026-11-07
**Builds on:** D073, D081, D083, D086, D088 · **Amends:** D073's "Matching is Dash's own" bullet
(the refusal of a path whose escapes change it, and its post-deploy check); D081's matching of the
routing request's pathname and its list of Dash internals; D083's title rule for a percent-encoded
path; D086's "never decoded"; D088's lazy-chunk residual · **Decided by:** the owner, approving the
architect's rulings at #456's plan gate (2026-11-07: decode at all three sites; refuse a compressed
routing request in this change; `dash[compress]>=4.5`; no pointers added to the amended entries);
recorded by #456

**Context.** The dashboard moves from Dash 4.4.1 to 4.5.0 (#456). Three rules rested on "Dash's
router matches the browser's still-encoded `location.pathname`": the index's refusal of a path
whose escapes change it (D073, D083), the routing hook's match (D081) and the site navigation's
marker (D086). 4.5.0's router (`router_sync` and `router_async`) now matches
`strip_relative_path(unquote(pathname))` (plotly/dash#4074, read in the installed `dash/dash.py`),
so on 4.5.0 the router rendered `/election/18%32%34` as 1824 while the index answered 404 (five
unit tests failed), the hook would have left `/election%2F1824?year=2020` unstripped so the router
rendered 2020 under a URL naming 1824 (`api.accepted` still validated it; no test sent an encoded
pathname), and the marker missed `/%65lections`. Both of the
marker's oracles re-implemented the old rule, so they kept passing. Separately, 4.5.0's Flask
dispatch decompresses any callback body sent with `Content-Encoding: gzip`, whatever the callback
(plotly/dash#3925), which the hook, reading the body with `get_json`, cannot read.

**Decision.**
- **One rule, Dash's: a pathname is decoded once, then stripped and matched.** `app.router_key`
  states it (`unquote`: UTF-8 with replacement, `+` kept). The index matches `request.path`, which
  gunicorn and Werkzeug have already decoded once and which, slash-stripped, is the same key; it is
  never decoded again (`/election/18%2534` is the year `18%34`, refused). The hook matches
  `router_key(pathname)` and leaves a pathname the router's strip refuses for Dash. `NAV_CALLBACK`
  decodes each run of escapes with `TextDecoder` (never `decodeURIComponent`, which throws on a
  malformed escape the router decodes) before it strips and matches. `raw_path` is gone.
- **So a percent-encoded link gets what the link it spells gets** (amends D083's encoded-path
  rule): `/election/18%32%34` is 200 with `/election/1824` as its canonical link,
  `/election%2F1825` is the election page's not-found state with its title, and `/%2F` is the home
  page. A path whose decoded form holds a newline never reaches the index: Flask's catch-all path
  converter answers its own 404 for the document, so the app does not load.
- **The rule is pinned to the router, not to a copy of it.** `DECODED_PATHS`
  (`tests/unit/test_dashboard_app.py`) is one literal table of pathname → key → path variable that
  the router (observed by spying `dash.dash._path_to_page` in a real routing request), the hook and
  the index each answer to; each row fails one direction of change (stops decoding, decodes twice,
  strips first, decodes only variables after matching, `unquote_plus`, a strict or latin-1
  decode, no DOTALL). The marker's and the strip's oracles read the router's own choice the same
  way.
- **A content-encoded callback request is refused.** `refuse_encoded_dispatch` answers 415 to a POST
  to the dispatch endpoint with any `Content-Encoding` but identity, before Dash reads it, with
  Werkzeug's default body (no text of the app's own). No callback sets `compress_payload`, so Dash's
  client never sends one. Without the refusal, a gzip routing request reaches the router with its
  query unfiltered, and a small body can expand to Dash's 64 MB cap on the one instance. Pinned: the
  refusal and its control (the bypass, with the refusal off), that no callback asks for compression,
  and that Dash's Flask backend decompresses only on `Content-Encoding` and otherwise reads
  `get_json()`.
- **Dash's MCP server is off, whatever the environment says.** Dash (since 4.3, inferred from its
  changelog) can serve an MCP route of its own that runs callbacks, which the routing hook never
  sees; it needs no extra package and turns on with `DASH_MCP_ENABLED`. Nothing sets that today
  (`app.yaml` sets no environment variable, and
  `test_dashboard_guards.py::test_app_yaml_is_exactly_the_pinned_configuration` pins the file), but
  one variable would expose every callback as a tool, so the app passes `enable_mcp=False`, which
  Dash's config ranks above the variable. It predates 4.5.0; it is closed here as hardening (owner,
  #456's review).
- **More Dash internals relied on** (to D081's list): the router's decode-then-strip
  (`TestDashPrivates.test_the_router_decodes_the_pathname_once_before_it_strips_and_matches`, which
  also observes the key the hook matched by), its DOTALL match, the Flask backend's body read, and
  the MCP server's off switch and its precedence over the environment
  (`test_the_mcp_server_is_off_whatever_the_environment_says`).
- **D073's post-deploy check changes.** The runbook (`docs/deploy-dashboard.md` §9) no longer
  checks that the front end passes the raw target through; it checks that nothing in front of the
  app decodes a path before it does, since a double decode would make `/election/%2531824` a 200.
- **D088's lazy-chunk residual is bounded on 4.5.0.** The probe, 3 s in Chromium with plotly.js
  fulfilled and one chunk aborted: on 4.4.1, `async-graph` on a chart page logged 76
  `ChunkLoadError` lines and the year slider's `async-slider` on `/elections` 74, without end; on
  4.5.0 each logs 2, plus the browser's one resource error, and stops. The cause is inferred from
  4.5.0's in-place reconciliation fix (plotly/dash#3881), not bisected. Two browser tests pin the
  mechanism, never a count Dash or webpack chooses: the chunk, matched by file name and never by
  chunk id, is requested at least once and at most `CHUNK_ERROR_BOUND` (4) times, each aborted
  request explains exactly one resource error, the `ChunkLoadError` lines number between one and
  four, and they stop: after the first, nothing new for a 2 s window (restarted on each line,
  under a deadline), then a console marker as a barrier and no new line before it. A loop slower
  than one line per 2 s is out of reach; the harm pinned is D088's tight loop. Another test checks
  a same-page re-render hands the renderer the chart's mount point empty and the chart is drawn
  after it, which #3881 could have broken. They are advisory like the rest of the suite (D082),
  so D088's note stands: on any Dash bump, run the browser tests by hand.

**Rationale.** Matching as Dash matches is what D073 chose; the upgrade changed Dash's rule, so
following it removes code (`raw_path`, a special title case) rather than adding hook behavior to
keep refusing escaped paths, which would have rewritten a second input of the routing request on
the dashboard's most sensitive surface. Tying every oracle to the router's observed decision is
the fix for how the drift went unseen. The compressed-body refusal costs nothing the app uses and
closes a bypass the upgrade itself opened.

**Related:** D073, D081, D082, D083, D086, D088, #326, #448, #452, #456.

---

## D090: Every Location the API sends is relative; the root redirects to the docs and trailing-slash redirects are off

**Date:** 2026-11-08
**Builds on:** D032, D035 · **Decided by:** the owner, approving #461's plan (architect-ruled fork)

**Context.** Published posts (Posts 1 and 2), the README and LinkedIn copies link the API's bare
address, `https://api.us-presidential-election-center.org/`, which answered 404. While planning
the fix (#461), a probe through the public host showed a live leak on another path: `/v1/meta/`,
`/docs/` and `/health/` each answered `307` with `location: http://usvote-api-…-uw.a.run.app/<path>`.
The Cloudflare Worker rewrites `Host` to the raw `run.app` origin (D035), and Starlette's
trailing-slash redirect builds an absolute URL from that host. The redirect exposed the origin
the lock exists to keep out of view, downgraded to http, and for a `/v1` path ended in the origin
lock's 403. The same probe showed the Worker passes a 307 through to the client unfollowed.

**Decision.**
- **Every `Location` the API sends is relative.** Nothing builds a redirect from the request's
  host (`request.url_for`, `request.url`), because through the Worker that host is the origin.
- **`/` redirects to the docs**: `GET` and `HEAD`, `307` (temporary, so the docs can move or `/`
  can become a page), `Location` the relative `app.docs_url`, out of the OpenAPI schema. The route
  exists only while the app serves docs, as it always does today. It lives in the app, not the
  Worker: the Worker's source is not in the repo and nothing tests it, D035 keeps its job to the
  Host rewrite, the origin secret and `/v1` caching, and D032's provider-agnostic image means
  the behavior travels with the container.
- **`redirect_slashes` is off.** It was the one source of an absolute `Location`. A
  trailing-slash path now 404s. No published link uses one, the `/v1` ones already ended in a 403,
  and the rest worked only by sending the visitor to the origin.
- **Checked end to end.** The canary asserts `/` answers exactly `307` with the raw header
  `/docs`, and fails if any header from the public host names `run.app`. The deploy smoke step
  checks `/` and that `/v1/meta/` 404s with no `Location`. The Worker must not follow redirects
  (`docs/deploy-cloud-run.md` §7).

**Rationale.** Turning off one framework default removes the whole class of leak at its source,
where a middleware rewriting `Location` would keep a behavior nobody relies on at the cost of
security-sensitive code that could itself produce an open redirect (a protocol-relative `//host`).
`tests/unit/test_api_root.py` pins the redirect and the 404s, with a twin test that shows the
default still leaks under the same foreign `Host`, so a Starlette change that makes slash
redirects relative turns a test red and this decision can be revisited.

**Related:** D032, D034, D035, #374, #461.


---

## D091: A chart shows its companion table's cell strings; a missing value is a labeled marker, never a bar of zero length

**Date:** 2026-11-09
**Builds on:** D087, D088 · **Decided by:** the owner, approving #433's plan (architect-reviewed)

**Context.** C1 (#433) is the first chart a page renders: each candidate's electoral share
beside their popular-vote share on the one-election view, with T3 as its companion table. #432's
review left three figure rules for C1 to rule on: `charts._channels` credited a direct label to
`text` even where plotly draws `texttemplate` instead; "numbers in full" was enforced only on axis
`tickformat`, not inside hover or text templates or an axis `hoverformat`; and a trace's own bar
`width` or `offset` could defeat the template's `bargap` and `bargroupgap`. C1 also had to decide
how a value T3 shows as no figure (2016's five candidates with no popular-vote figure) is drawn,
how a real zero (1872, Greeley's counted electoral share) is told apart from it, and where the
chart sits on a page whose first table runs to dozens of rows.

**Decision.**
- **Every hover and text label a chart shows is a string its page wrote, and a chart's are its
  companion table's cells.** The figure rules enforce the first half (`charts.template_problems`):
  a hover or text template's `%{…}` placeholders may name only strings the page wrote
  (`customdata` or a part of it, `hovertext`, `text`) or the trace's name, never a value or a
  format; every item of a trace's `text`, `hovertext` and `customdata` is a string (owner, #433's
  round 1); and `hoverformat` (an axis's, or a trace's `xhoverformat` and the like) is refused.
  That those strings are the table's cells is each chart's reconciliation test's to show (C1's:
  `TestC1` in `test_dashboard_election.py`). Axis tick labels are the exception: plotly writes
  them, under the template's full-number formats and a chart's `tickformat`, which
  `charts.override_problems` holds to types that write a number in full. A chart draws the served
  value and computes none, and draws it only where `labels.finite` (public since #433) accepts it
  and the table's cell for it is a figure.
- **A missing or unrecognized value gets a labeled marker in its bar's slot, never a bar of zero
  length; a zero is drawn and labeled.** Every drawn bar carries its cell as a text label, so a
  zero reads "0.0%", a missing popular-vote figure reads `labels.C1_NO_FIGURE`, a null electoral
  share (never served) `labels.C1_NO_SHARE`, and any other value the page has no label for
  `labels.UNRECOGNIZED`. C1's marker sits at the center of its slot, `(1 − bargap) / 4` either
  side of the row's center (`test_c1_on_2016_is_readable_at_390_px` in
  `tests/e2e/test_dashboard_e2e_election.py` observes it against a drawn bar),
  `bargap` read from `charts.TEMPLATE`, on a numeric row axis (T3's order, reversed), so two
  candidates of one name never merge. `scattermode` and its `offsetgroup` alignment were rejected:
  a scatter's default orientation is vertical, and bars and scatter points are positioned in
  separate passes.
- **No bar sets its own `width` or `offset`, and no figure sets `scattergap`**
  (`charts.bar_problems`), so the template's gaps always part neighboring bars.
- **A direct label is read from the string plotly draws:** `texttemplate` when set, else
  `text`. Placeholders are not resolved, so a series named only through `%{text}` is not
  credited: a conservative refusal that can refuse a figure but never passes a color-only pair
  (resolving it is deferred to #468).
- **C1's form and place.** Horizontal grouped bars (electoral share solid, the upper bar;
  popular-vote share with a `marker.pattern` overlaid in the page color, so the two differ without
  color), a dashed line at 0.5 labeled as half of the electors appointed, a horizontal legend. The
  National results section (its heading, C1, T3) moves above Results by state, so the chart sits
  near the top of a phone page. In a year with no popular-vote figures, the year sentence above
  T3 stays and the caption says why no popular-vote share is drawn.
- **Browser tests derive their plotly.js bound.** Without a `plotlyjs_fetches` marker, the e2e
  guard allows at most one plotly.js fetch per document, and only from a path a live `CHARTS`
  row's template matches, whatever state the page rendered there (owner, #433's round 1: the
  rule keys on the path); a test of a chart itself still declares an exact count, and so does a
  test of a state that renders no chart on such a path (`/election/1825`, not found: exactly 0).
  So a test that only passes through a chart page needs no marker, and C2–C5 need no ripple.

**Rationale.** A chart that formats its own numbers can disagree with the table it points to, and
a reader has no way to tell which is right; reusing the table's cell strings makes them agree by
construction, and a test can then reconcile the two cell by cell. A zero-length bar is
indistinguishable from a zero, which the glossary forbids ("0 for a missing figure: never"), so a
missing value needs a mark of its own, and labeling every bar is also what makes 2016's
sub-pixel bars readable at 390 px. The three rules close the gaps #432's review found before a
second chart can rely on them.

**Related:** D070, D075, D087, D088, #432, #433, #364.

## D092: An election has an overview and one subpage per table section, each filling one path; old filtered overview links redirect (302)

**Date:** 2026-11-10
**Builds on:** D070(c), D073, D081, D083, D089, D091; amends #280's T6 filter rule · **Decided by:** the owner, approving #465's plan (architect-reviewed)

**Context.** `/election/<year>` held the earlier and later links, the panel, National results
(C1 and T3), Results by state (T2 and its four filters) and People per electoral vote (T6), with
C3 (#435) to come. The owner (2026-11-09) found this too much for one view, above all on a phone,
and chose to split it into an overview and two subpages, one story in one PR. Four things needed
ruling: where the shared code lives (a page module cannot import another), how the subpages route
when the overview's `<year>` is greedy (Dash's matcher turns `election/1824/states` into
`{'year': '1824/states'}`), what an old link carrying T2's filters does, and what T6's state
filter is checked against once T6 no longer sits beside T2.

**Decision.**
- **An overview and `/election/<year>/<section>` subpages.** `/election/<year>` is the overview
  (the panel, National results with C1 and T3, the provenance footer; no filters).
  `/election/<year>/states` holds T2 and its four filters; `/election/<year>/per-capita` holds T6
  and a `state` filter, and C3 when it lands (#435's body amended with the owner's OK). A summary
  that spans tables is a chart on the overview, filed as its own story; this split adds no chart
  and leaves no empty slot (#364's rule).
- **One fill per page.** The overview fills `/v1/elections/{year}`, the states page the same path
  (none after the overview, one cold), the per-capita page `/v1/elections/{year}/per-capita`, its
  heading and neighbours coming from the prefetched index. No new data shape, endpoint or request
  (D070(c)). A later overview chart over per-capita data would bring the second fill back to the
  overview; that story decides.
- **Routing precedence by `order=`.** The two subpages register `order=`, so they sort before every
  unordered page in the registry Dash's router walks, the overview included, whatever their module
  names; Dash re-sorts on every registration, so an `app.py` reordering would be undone, and Dash
  templates take no constraint syntax. `test_every_page_s_path_routes_to_that_page` fails any
  shadowing a later page brings. An unknown section (`/election/1824/x`) reaches the overview,
  whose `validate` refuses it: 404.
- **The shared pieces are a shared module, `explore/election_view.py`.** It holds the section
  suffixes (the one source for every template, link, view URL and the redirect target), the
  year-body checks, both filter parsers, the earlier and later links, the section links and the
  not-found state, importing only `labels` and `query` (`TestSharedPieces`). Each page builds its
  own `VALIDATE` from its `served_year`. Their wording is in `labels.py`. One module registering
  several pages was declined: it breaks registry key = page module, which the guards walk.
- **Old filtered links: 302, scoped to an accepted year.** The overview declares
  `moved=(keys, target template)`; `app.py` checks at import that the target is a registered page
  over the same path variables with a `query=` parser and the same `validate`, and uses that
  parser. A document request for the overview whose query, parsed as the router parses it, names
  any of T2's four keys gets 302 with a relative `Location`: the target filled with the accepted,
  router-decoded year, plus the target parser's normalized query (unknown keys and `year`
  dropped, D081). Only when the snapshot in memory accepted the year: a refused year answers the
  overview's 404, and before the first snapshot the overview answers 200, unfiltered, as a
  client-side route does. 302, not 301: the canonical link never carries a query (D073), and a
  301 is cached by browsers with no undo, while the overview might read a key later. A link that
  narrowed T2 and T6 together (`?state=GA`) lands on the states page only (accepted).
- **T6's `state` filter is checked against T6's own rows** on the per-capita page, falling back
  to every state when the code is not among them, per parameter as `og:url` is. This replaces
  #280's rule that T6 followed T2's resolved state, never re-resolved against T6's rows.
- **Section links.** Each page, on success only, carries a landmark linking the three pages; the
  page being read is text with `aria-current="page"`, drawn with more than color, and the links are
  unfiltered. The earlier and later links on a subpage go to the same subpage of the neighboring
  served year, unfiltered (owner, 2026-11-09: it supports comparing one table across years).

**Rationale.** One fill per page halves an overview's misses, and the overview opens on the
result instead of two long state tables. A redirect keeps every link shared before the split
working without making the overview read filters it no longer shows. Checking T6's filter against
its own rows is the only rule a page that reads no T2 rows can apply.

**Action required.** None beyond #465. The e2e plotly.js bound now decides a chart page by Dash's
router rather than a pattern of the template, which the overview's greedy `<year>` would let
match its subpages (`tests/e2e/conftest.py`, `is_chart_path`); C3's row will name the per-capita
template.

## D093: A chart beside a filtered table is never narrowed by the filter; the selected item is a second trace; every chart page is checked under its filters

**Date:** 2026-11-10
**Builds on:** D087, D088, D091, D092 · **Decided by:** the owner, approving #435's plan (architect-reviewed)

**Context.** Chart C3 (#435) is the first chart beside a table that the page's filter narrows: T6
on `/election/<year>/per-capita`, whose `state` filter #465 checked against T6's own rows (D092).
C4 and C5 (#436) will sit beside state-filtered tables on `/elections`. Three questions recur for
each: whether the filter narrows the chart, how the chart shows what the filter selected, and how
a test sees a filtered render, since `TestEveryChart` rendered each page's default view only, so
a filter that emptied the companion table (leaving the caption's pointer aimed at no table) went
unseen. #432's review asked that a selected item be marked by a second trace, because
`color_only_pairs` compares a per-point symbol list as written.

**Decision.**
- **(a) A chart beside a filtered table is never narrowed by the page's filter.** It draws every
  row the page read; the table alone is narrowed. A caption sentence says so whenever the filter
  selects something (C3: `labels.C3_SELECTED_NOTE`), so the fixed pointer
  (`labels.CHART_TABLE_POINTER`) stays honest while the table holds one row.
- **(b) The selected item is marked by a second trace with a non-color channel**: one point, a
  marker symbol no other trace draws, never per-point styling of the data traces. C3's is a diamond filled with the page color and ringed in the text color, at zero in the selected state's row, drawn before the no-figure markers, with no hover of its own (`hoverinfo: "skip"`), so it covers no drawn number and the half over a bar's start is parted from it at 3:1 in both palettes; the row names stand off the axis to leave it room.
- **(c) Every chart page is checked under its filters.** `CHART_QUERIES`
  (`tests/unit/test_dashboard_export.py`) lists each chart page's path values and queries, each
  `filtered` (a value the rows hold) or `absent` (one they do not); `TestEveryChart` runs `chart_problems` on each and checks that each chart's traces, other than its selected item's (`SELECTION_TRACES`), and its row labels equal the unfiltered render's; a `filtered` query on a page with a filter draws one selected point and narrows the companion table, and an `absent` one does neither.
  `test_every_chart_page_with_a_filter_lists_its_queries` fails a live chart page with a `query=`
  parser that lists no query of each kind, so a chart story adding a filtered page lists its own.
- **(d) C3's form, as D091 recorded C1's.** One horizontal bar per state and DC, drawn rows by
  `persons_per_electoral_vote` (most first, ties by state name), then every row with no figure in
  state-name order, each a marker at zero with a short label looked up from T6's cell (`labels.C3_MARKER_LABELS`; a figure that rounds to zero or less reads
  *Unrecognized value*, #435's review) and T6's cell in full in its hover, never a zero-length bar or an
  infinity. The bars are two series split on T6's border cell, sharing one `offsetgroup` so each
  row draws one centered bar: striped exactly for present-day borders, in every year, so the
  encoding does not change between neighboring years. The governing census year is in the title
  when every row's cell names the same year (never derived, never degrading the page when it does
  not). Value-axis tick labels are hidden, since every bar and marker carries its own label. No
  average line: the API serves none (D070(c)).
- On this page T6 is never empty on a successful render (an empty body degrades the page, and a
  filter naming a state T6 does not hold shows every state), so no second pointer wording exists;
  (c) is the guard. A body naming one state twice is malformed and degrades the page, since (b)
  marks one row.

**Rationale.** A filter that narrowed the chart would hide the very thing a chart beside a
one-state table adds: where that state ranks. Marking the selection as its own trace keeps
`color_only_pairs` sound and keeps the data traces identical with and without a filter, which (c)'s trace comparison then checks. A hand-written query table, rather than queries derived from
each parser, makes each story state the filtered views it means to support, and the completeness
assert makes forgetting it fail.

**Action required.** #436 (C4, C5) lists its `/elections` queries in `CHART_QUERIES`, names its selected-item trace in `SELECTION_TRACES`, and follows (a) and (b). #470 re-measures D071(g) on `/election/<year>/per-capita` with C3's selector
(`#c3 .main-svg`), which discharges #435's re-measure.

---

## D094: An all-years route reads a derived table whole; it is named under `/v1/elections/` and fails loud where the per-year route renders null

**Date:** 2026-11-10
**Amends:** D031 · **Builds on:** D070(c), D072, D074(ii) · **Decided by:** the owner, approving #431's plan (architect-reviewed)

**Context.** Phase 2's cross-election charts (C2 #434, C4/C5 #436, the headline metrics #437)
need every election's national figures. #431 serves them in one response at a path with no query
parameters, so the dashboard fills it once per data version (D074(ii)'s precedent; D072
unchanged). It is the first route to return a table's rows with no scoping `WHERE`. D031 ruled
out pagination because "every endpoint is already scoped by year/state/candidate", and the
`MAX_ROWS` comment said no unscoped `SELECT` existed, which was already untrue: `list_years` (#97)
and `list_candidates` (#330) read whole tables but aggregate them. #428 (every state's
per-election row) is the next such route.

**Decision.**
- **(i) A read with no scoping `WHERE` is allowed only when its result is at most one row per
  (election, state) or (election, candidate).** It is one of two kinds: a derived table read
  whole whose primary key is that grain (`national_rollup`, `(year, candidate_slug)`, 132 rows,
  and `hybrid_summary`, `year`, 51 rows, for #431, measured on snapshot `37af4064`; `per_capita`
  for #428), or a `GROUP BY`/`DISTINCT` down to that grain (`list_years` over `national_rollup`,
  #97; `list_candidates` over `ec_pv`, #330). The fact grain `(year, state, candidate)` is
  excluded, so `ec_pv` rows are never returned unscoped: every row-level `ec_pv` read goes
  through `_data_rows`, which always carries a `WHERE`. Every read goes through the capped select
  (`MAX_ROWS`). A whole-table read also needs a grain test with a twin proving it fires, since a
  fan-out would show as a repeated key long before it reached the cap: for #431,
  `_assert_summary_grain` and `test_the_summary_grain_check_fires_on_a_duplicated_row` in
  `tests/unit/test_api_endpoints.py`. A `GROUP BY`/`DISTINCT` read is at its grain by
  construction and needs none.
- **(ii) Naming.** The all-years form of `/v1/elections/{year}/<x>` is `/v1/elections/<x>`, a
  literal declared before `/elections/{year}` in `routes.py` (`{year}` has no path convertor, so
  declared after it the literal would match `{year}` and answer 422). #431 is
  `/v1/elections/summary`; its response is `{data, elections, meta}`, `elections` being the list
  form of the per-year `election`. #428's plan gate decides its name under this rule.
- **(iii) The all-years route fails loud where the per-year route renders null.** The per-year
  `/summary` renders a missing comparison as `election: null`, since failing there would
  withhold that year's good rows. On the all-years route a missing year would be a silent gap in
  a list, found only by cross-checking `/v1/elections`, so `SnapshotRepository.national_summary_all`
  raises (a 500, never edge-cached) unless the roll-up and the comparison cover the same years,
  in both directions. The snapshot build refuses the same mismatch
  (`assert_rollup_and_hybrid_summary_cover_the_same_years`), so the serve-time check guards a
  snapshot that reached the server some other way.
- **(iv) Order is total.** `president_electoral_rank` is dense, so ranks can tie (2016 has four
  candidates at rank 4). Both `/summary` routes order by year, rank, then `candidate_slug`, so the
  all-years rows for a year equal the per-year rows, order included.
- **(v) The deploy requests it after the purge.** The post-deploy smoke step requests the
  canonical `/v1/elections/summary` (200, this run's ETag, a self-consistent body). The request
  also triggers the Worker's caching of GET `/v1` 200s, which refills the entry at the runner's
  colo only (`caches.default` is colo-local); the step does not verify that the entry was
  stored. #478 tracks a check that the Worker caches at all.

**Rationale.** Reading a derived table whole costs one query per data version and keeps every
series out of the dashboard. A primary-key grain bounds the read by the number of elections, so
the cap keeps its meaning (a large result is a fan-out, not a valid answer). One naming rule
saves #428 from re-arguing it. Failing loud follows the codebase's rule against silent drops; the
per-year null stays because that route has rows worth serving without the comparison.

**Action required.** #428 follows (i), (ii) and (iii) for its table and takes `API_VERSION`
0.9.0 if it merges after #431. #434 is implemented only after #431 is deployed, since its
`on_miss` fill would otherwise meet a live API without the route.

## D095: A chart whose figure breaks the chart rules is not drawn; its page renders, and the failure is logged at error level and fails the unit suite

**Date:** 2026-11-11
**Amends:** D087 (its "Lazily" bullet) · **Builds on:** D088, D091 · **Decided by:** the owner, approving #467's plan (architect-reviewed)

**Context.** `components.chart` raised `ValueError` when a figure failed `charts.figure_problems`.
No page's layout catches it (each catches `ApiUnavailable`, `KeyError` and `TypeError`), so the
routing callback errored and the page rendered none of its tables. It did not reach its degraded
state, as #467 had assumed: it reached no state at all. Served data can reach those rules: #433's
review found a served candidate name holding `var(` that failed the color rule (closed there by
escaping the name). D087 made a chart progressive enhancement for a failed fetch of plotly.js; a
failed build had no such rule. C2 (#434) and C4/C5 (#436) are next, so the contract is set before
them.

**Decision.**
- **(a) The split is by cause.** What served data can reach leaves the chart not drawn; what only
  a code change can reach still raises `ValueError`. So a figure that `figure_problems` refuses is
  not drawn, and an unregistered or retired ID, another companion table, an empty caption or a
  title that is not plain text raises. No title or caption C1 or C3 builds can fail those checks
  from served data (C1's title formats the year; C3's names a census year only when every row
  agrees). **A chart story whose title or caption names served text** (C4/C5's state filter, for
  one) words it so it cannot fail those checks, or moves that check onto the not-drawn path in
  that story.
- **(b) The shape of a chart that is not drawn** is the chart's `figure` element with its DOM id
  (so a fragment link still lands), its title as page text and its caption ending in the table
  pointer, with **no mount point and no source store**. With no store neither MATCH callback
  (`CHART_MOUNT_CALLBACK`, `CHART_CALLBACK`) runs for it, so plotly.js is not fetched for it. A
  reader sees what D088's blocked load shows: the title, the caption, the pointer and the table.
  The match is visual: for assistive technology, a blocked load leaves an empty image named by
  the chart title, while a chart that is not drawn has no image, only its title and its caption,
  ending in the pointer, as text. No message names the failure to readers.
- **(c) The failure is logged** at error level on the `explore.components` logger, naming the
  chart's ID, its page, its problem count and the first `components.LOGGED_PROBLEMS` problems
  (a problem can repr a served value, one per row), with the chart's ID on the record as
  `chart_id`.
- **(d) The unit suite fails on that log.** An autouse fixture in `tests/unit/conftest.py` fails
  any `tests/unit/test_dashboard_*` test that leaves such a record it did not declare with
  `@pytest.mark.expected_chart_failure(chart_id, count=1)`, exactly that many per chart
  (`tests/chart_log.py`); the marker anywhere else is refused at collection with a usage error
  (`tests/conftest.py`). `TestEveryChart.test_every_rendered_page` renders every registered
  page's default view, so a shipped chart that is not drawn there fails the suite. The D070(b)
  guard's success run, which caught the old failure as a failed routing request, now fails on the
  log line on its stderr. `TestChartNotDrawn` breaks each live chart alone on its page and
  requires every other component the page renders.
- **(e) It holds for every chart** through `components.chart` (E14): a chart story inherits it
  with nothing added, and its page's chart is in `TestChartNotDrawn` by its registry row.
- **(f) No page catches around `components.chart`**, and no layout's `except` is widened for it.
- **(g) Residuals.** Nothing alerts on the log line in production (App Engine's logs only). A
  figure builder (`_c1_figure`, `_c3_figure`) raising anything other than `KeyError` or
  `TypeError` still takes its page down; those two degrade the page, and they come from the rows
  the tables read too. `charts.figure_problems` itself runs on served values, so a check that
  raises instead of returning a problem costs the page its tables as a builder raising does: a
  `KeyError` or `TypeError` degrades it, anything else takes it down (not new: before this entry
  either outcome did; totality is #484). The title and caption
  caveat in (a).

**Rationale.** A chart is never a page's success marker (D087), so a chart the page cannot draw
must not cost the tables that carry the same numbers. A broken figure is still a developer's
bug, so it is loud where a developer looks (the log, and a red test on any page's default
render) rather than swallowed, and quiet where a reader looks. Reusing the blocked-load shape
adds no reader state and no wording. A bare `except ValueError` around the call would also catch
the static refusals in (a), which must stay failures.

## D096: Chart C2 shows every election's Electoral College leader against the majority line; no filter reaches it or its table, and a failed N1 read degrades only its section

**Date:** 2026-11-11
**Amends:** D093(c) (which tables a chart page's filter narrows) · **Builds on:** D072, D074(ii), D091, D094, D095 · **Decided by:** the owner, approving #434's plan (architect-reviewed)

**Context.** #434 adds chart C2 to `/elections`: one point per served election, the Electoral
College leader's `ec_share_full` (counted votes over electors appointed, D041/D046), against the
majority line. Its data is N1, `/v1/elections/summary` (#431, D094). `/elections` already carries
T1 and two filters (a year range and "only years with a popular vote"), and #436 will add a state
filter for C4 and C5. D093(c)'s check required a filtered query on a chart page to narrow the
chart's companion table.

**Decision.**
- **(a) Form.** A horizontal dot plot, one row per year `/v1/elections` serves (oldest at the top,
  the year as tick text; C2's own row height, one tick line), one circle per row at the leader's
  served `ec_share_full` on a fixed 0–100 % axis, labeled with the companion table's cell for it
  (`labels.share_cell`, so 1876 reads 50.1 % and 2000 50.4 %), and C1's dashed majority line at
  0.5 as a layout shape, labeled above the plot and again below the share axis (the chart is
  about 1.4k px tall). The hover names the year, the leader, the share, electoral votes counted
  and electors appointed, and every year the served `ec_determinative` (`labels.ec_majority`).
  A share the table does not show as one is a labeled `x` marker at zero, never a dropped year.
  The chart derives nothing; title and caption are constants, so they name no served text
  (D095(a)).
- **(b) No filter reaches C2 or its companion table.** The table (`elections-leader-table`,
  `year`, `candidate`, `national_electoral_votes_counted`, `national_electoral_denominator`,
  `ec_share_full`, `ec_determinative`, `took_office`) is a national all-years summary, like T3
  and the election panel: the page's filters narrow T1 only. D093(c) is amended: the tables
  each chart page's filter narrows are a hand-written literal, `FILTERED_TABLES`
  (`test_dashboard_export.py`); under a `filtered` query every one listed narrows and under an
  `absent` one none does, a chart's companion table not listed equals the unfiltered render
  under every query, and every live chart page with a `query=` parser must list at least one.
  D093(a) (a filter never narrows a chart) is unchanged.
- **(c) The N1 read.** `api.SUMMARY_PATH` is a literal in `/elections`' `on_miss`, filled on
  first use (D074(ii)); D072's prefetch extent is unchanged. It is read in the same view as
  `/v1/elections`, after it. A body is accepted only if every year in it and in the index is a
  checked year (`election_view.row_year`) inside the served span, every N1 year is served, and
  every served year has exactly one `elections` item and exactly one `data` row whose
  `electoral_rank` is the `int` 1 (a `bool` is refused). A tie at rank 1 is valid API data
  (D094(iv)) but has no single leader, so it is refused by design; no served year has one.
- **(d) A failed or malformed N1 degrades only C2's section.** The section shows its heading and
  `C2_UNAVAILABLE` (`elections-leader-unavailable`), with no chart and no companion table and
  deliberately no `c2` id, so the D070(b) guard's chart check keeps its meaning; T1, the
  filters and the footer render, and the page's success marker is unchanged. This differs from
  the election panel's rule, where a malformed `election` block degrades the page: that block
  shares T3's body, while N1 is a separate response whose defects say nothing about T1. The
  section's `try` covers everything built from N1 (the validation, the figure, the cells, and
  the companion table and its download, which read each row's slug and the provenance the CSV
  preamble names), never `components.chart` (D095(f)). Cost: in that state each filter change
  retries N1 once (at most `MAX_REQUEST_WAIT_S` of render wait and one fill token). Residual,
  as D095(g): an N1 defect that raises anything but `KeyError` or `TypeError` still takes the
  page down.
- **(e) The guard's burst.** With N1, the D070(b) guard's success run plans ten fills, the
  bucket's whole `FILL_BURST`; the next page to add a fill on a miss (#428, #436, #437) trips its
  static assert unless the guard's bucket is made permissive there.
- **(f) After deploy.** D071(g) is re-measured on `/elections` (`#c2 .main-svg`) and recorded in
  the runbook's §12 by a docs PR, which closes #434.

**Rationale.** The chart puts the years the series quotes (1824, 1876, 2000, 2016) among every
election. A state filter (#436) could never reach a national leader table, so letting the year
filters narrow it (the alternative) would leave the page with a split rule; T3 and the panel
already set the never-filtered precedent. A section that degrades alone keeps the page's list of
elections, which needs nothing N1 carries.

## D097: The dashboard computes a summary only as a count, sum or mean over served rows of one grain; each mean shows its own N and years, and none is recomputed from a served figure

**Date:** 2026-11-11
**Builds on:** D070(c), D072, D094, D095, D096 · **Decided by:** the owner (the rule, 2026-11-05, #437's issue body; the plan, approved at #437's plan gate, architect-reviewed)

**Context.** #437 adds headline metrics to `/elections`: the number of elections the filters show,
and the average Electoral College and popular-vote margins over them. The API cannot serve totals
for filters the reader chooses without a request per filter change and an edge cache split into
many entries, so the dashboard computes them. The two margins cover different years: `ec_margin`
is served for every election (1824–2024), `pv_margin` only inside the popular-vote window
(1976–2024), so the default view averages 51 elections against 13.

**Decision.**
- **(a) The rule (owner, verbatim).** Inputs are served fields of one grain, from the render's
  pinned view. Only count, sum and mean over rows. Never a ratio of fields, and never recomputing a
  figure the API serves (for example, a margin rebuilt from shares, or a national total). A mean
  excludes nulls and shows its N ("over N elections"). A sum with any null reads "no figure". A
  null flag is never counted as false. Wherever a served figure exists, the metric reconciles to it.
  The reader wording of each "no figure" state is a `ba` spec's (for #437: "No average: <reason>").
- **(b) Scope.** The rule governs every figure the dashboard computes over more than one served
  row (a count, sum or mean), on any page, now and later. It does not govern formatting one served
  value into a cell, or a chart drawing served values (D091).
- **(c) Inputs.** One grain, one pinned view; responses are joined only on the grain key, and each
  response's items are checked by one pure function that every reader calls. A reader may refuse
  more on its own reads. On `/elections`, N1's `elections` items are checked by `n1_items`
  (`pages/elections.py`), which C2's `leaders` also calls (D096(c)); C2 also refuses a missing
  `ec_determinative` and applies its rank-1 rule to `data` rows, and the averages refuse a missing
  margin among the years shown. The averages never reuse C2's rank-1 check, since a tie at rank 1
  is valid API data (D094(iv)) that only C2 refuses.
- **(d) The row set** is the rows the page's own table shows under its parsed query (`/elections`:
  T1's `shown`), so `og:url` reopens the same figures. A mean counts each year once, however often
  the index lists it (#334). The count follows the table's rows, a year the index lists twice
  included, until #334 refuses duplicates.
- **(e) A mean** states its N and its window: the earliest and latest years whose value entered it,
  not the filter's bounds. No contributing value ⇒ no figure, never 0 or NaN. A value that is
  neither null nor a figure (`labels.finite`) makes the whole metric read `labels.UNRECOGNIZED`;
  it is never left out, which would drop a year and misstate N. A non-finite result reads the same.
- **(f) One module.** Every summary is computed in `explore/metrics.py`, a shared module (it reads
  no API and imports only `labels`). Its `METRICS` table names each metric's source as a public
  `/v1` `(model, field)` pair, and the page reads the field from it. Labels are
  `labels.METRIC_LABELS`, keyed by metric key; `LABELS` stays keyed by public field name.
- **(g) Stable ids, no registry.** Metric keys and their DOM ids are never renamed or reused, as a
  chart ID is (`charts.CHARTS`). Metrics get no `CHARTS` registry ID: a registry row implies a companion
  table and the figure rules; a narrative tab (E9-S7) can link a metric by fragment, and a registry
  is added when one needs more.
- **(h) Failure, on `/elections`.** The count reads T1's rows and always shows on success. An
  unreadable N1, an item-level defect (`n1_items` refuses it), a missing margin field or a malformed
  popular-vote window replaces both averages with `METRICS_UNAVAILABLE` (never
  `UNAVAILABLE_MESSAGE`'s wording); a rank-level defect degrades C2 only; a bad margin value makes
  that average read "Unrecognized value". The page's success marker is unchanged.
- **(i) Requests.** The metrics add no API path, fill or `view.get`. A filter change makes no
  request once N1 is cached; while N1 fails, each filter change retries it once, C2's own retry
  (D096(d)), which the metrics inherit and do not add to.
- **(j) Not decided here.** Whether #436's state filter narrows the national metrics, and whether
  #428's N2 rows feed any. A metric at another grain is a separate metric with its own N and
  window, never mixed with an election-grain one; a national total rebuilt from state rows is a
  recomputed served figure, which (a) forbids.

**Rationale.** A summary the dashboard computes is a claim the API never made, so it is held to
what a reader can check: served inputs, one grain, the simplest aggregates, and its own N and
years in view. Two averages over different years read as one comparison unless each says which
elections it covers. Checking a response's items with one function every reader calls keeps the
rule for a valid item in one place.

## D098: The all-years state route is `/v1/elections/states`; a state's popular-vote total is its one non-null value

**Date:** 2026-11-12
**Amends:** D094(ii) · **Builds on:** D070(c), D094(i), D094(iii), D094(v) · **Decided by:** the owner, approving #428's plan (architect-reviewed)

**Context.** #428 (N2) serves every `(year, state)` in one response: the `per_capita` fields,
plus the state's `state_popular_total` and `pv_status`, for C4/C5 (#436) and the spread of persons
per electoral vote across states (#429). D094(ii) names an all-years route by dropping `{year}`
from its per-year form, which would give `/v1/elections/per-capita`. But this row carries two
popular-vote fields the per-year per-capita route does not, so that name would say the rows are
the per-capita rows, and an API user looking for state popular-vote totals would not look there.
Both added fields come from `ec_pv`, where they repeat on every candidate row of a state. Measured
on snapshot `37af4064`, `pv_status` is constant per `(year, state)`, but `state_total_votes` is
not: in 1976, 1988, 2004 and 2016 every state carries a NULL total beside its real one. That NULL
belongs to the dense EC-left row of a candidate with no popular-vote figure (a faithless
elector's choice), and `usvote.hybrid.roll_up_national` already takes the state's total as the
`max` over those rows. Until now no check refused two different non-null totals in one state, so
that `max` would have resolved them silently.

**Decision.**
- **(a) Naming (amends D094(ii)).** An all-years literal under `/v1/elections/` names the per-year
  segment when its rows are that per-year route's rows (`/v1/elections/summary`). Otherwise it
  names the grain, so `/v1/elections/states` means one row per (election, state). It is declared
  before `/elections/{year}`, as D094(ii) requires, and tagged `Elections`. Its row is
  `ElectionStateRow`, a subclass of `PerCapitaRow`, so the shared fields have one definition on
  both routes.
- **(b) One total and one status per state.** A state's popular-vote total is its **at most one
  distinct non-null** `state_total_votes`. A NULL beside it is a candidate with no figure, never a
  second total: `state_total_votes` and `candidate_votes` are null on the same rows. A state has
  **exactly one** `pv_status`. The build refuses any other shape
  (`snapshot.assert_state_popular_fields_are_per_state`), before the national roll-up, so the roll-up's
  `max` is covered too. The route refuses a second total or a second status again at serve time
  (`SnapshotRepository.state_rows_all`, a 500), together with `per_capita` and `ec_pv` covering
  different `(year, state)` keys in either direction (D094(iii)). Both reads are D094(i) kinds: `per_capita` whole (primary key
  `(year, state)`), and `ec_pv` grouped down to `(year, state)`. They are merged in the repository,
  on `(year, state)`, so the route handler aggregates nothing. No snapshot schema bump.
- **(c) The deploy requests it after the purge**, through the same check as `/v1/elections/summary`
  (D094(v)). The smoke step's `probe_json` runs both routes: 200, this run's ETag, and a
  self-consistent body, which here means `meta.count` equals the rows and no `(year, state)`
  repeats.

**Rationale.** A name should say what the rows are, and the D094(ii) rule's purpose, a list form
recognizable from its per-year form, holds only where the rows are the same. The null-tolerant
rule is the one the national roll-up already relies on, now checked rather than assumed. The
literal reading ("one value, NULL counted") would refuse every real snapshot. The dashboard
cannot rebuild these rows itself: taking a state's total from candidate-grain rows, or joining
the per-state routes, would break D097(a) and (c).

**Action required.** #436 registers the path in `on_miss` (#428's dashboard AC lands there) and
is implemented only after #428 is deployed, since its fill would otherwise meet a live API without
the route (a 422 from `{year}`). #428 closes after the deploy's smoke passes.

## D099: The chart rules check is total: a figure must be a JSON value of bounded depth before any rule reads it, and each slot a rule reads has a declared kind

**Date:** 2026-11-12
**Closes:** D095(g)'s third residual · **Builds on:** D091, D095 · **Decided by:** the owner, approving #484's plan (architect-reviewed)

**Context.** D095 makes a figure that `charts.figure_problems` refuses cost only its chart. The
check itself runs on figures built from served values, so a check that raised instead of returning
a problem still cost the page its tables (D095(g)). At #484's plan step, a sweep of every slot of a
two-trace figure against 15 value kinds found two ways to raise: nesting 5,000 deep (a
`RecursionError` in every recursive walk), and values that are not JSON (a `set` reaching
`json.dumps`, an integer key reaching a key pattern). It also found 369 cases where a value of an
unexpected type passed silently, and a placeholder pattern, `%\{[^}]*\}`, that took 58 to 116 s
on a 400 KB string of `%{`, on the app's one worker. `components.chart` also deep-copied each
figure before checking it, and `copy.deepcopy` recurses. Doctoring each live chart's served rows
(every first-row field of C1, C2 and C3, 11 JSON kinds, about 530 renders) left no chart not
drawn: the builders stringify and escape served text and pass numbers through `labels.finite`.
The cases that did not draw degraded the page before the chart (D095(g)'s builder residual).

**Decision.**
- **(a) A structural check gates every rule.** `charts.json_problems` refuses a key that is not a
  string; a value that is not an object, a list, a string, a finite number, a boolean or null (so a
  tuple, a set, NaN and infinity are refused, a deliberate tightening: before this, a tuple was
  never walked, so a color inside one went unchecked); an integer beyond `charts.MAX_INTEGER`
  (2**53 − 1, JavaScript's largest exact integer, since plotly.js reads every number as a double;
  compared, never written as text, which raises past 4,300 digits, the one raise #484's review
  found after the first fix); and nesting deeper than `charts.MAX_DEPTH` (16). Depth counts containers from the root, the figure included: the figure is 1, `data` 2, a
  trace 3, its `marker` 4 and `marker.pattern` 5, as deep as any live chart's figure nests. It
  walks with its own stack and stops descending at the bound, so it ends on any input. Its messages
  name a path and a type, never a value's `repr`. `figure_problems` returns its problems **alone**:
  every other rule recurses, and some `repr` values, which assumes a JSON value of bounded depth.
  `test_the_depth_bound_is_sixteen` pins both bounds' values by hand. **What a rule added later
  inherits is this structural guarantee only.** Slot refusal ((c)) gates no rule, so every rule
  still reads a mistyped slot: a new rule must guard the kinds it indexes into, as each rule here
  does, and must declare each slot it reads by name in `SLOT_KINDS`, which
  `TestSlotKinds.test_every_slot_read_by_name_is_declared` enforces. `TestTotality` fails a rule
  that raises when any one slot of its base figure, or of a live chart's figure at the first
  item of each list, holds a value of each kind in `KINDS`.
- **(b) It runs before the copy.** `components.chart` runs `json_problems` before
  `copy.deepcopy`. A figure it refuses takes the not-drawn path (D095(b), (c)), with its title read
  in place, never removed from the caller's figure
  (`test_the_not_drawn_path_leaves_the_caller_s_figure_whole`). The title and caption `ValueError`s
  stay as D095(a) has them. No `except` is added anywhere, so D095(f) holds, and
  `test_no_catch_in_the_check_or_the_chart_builder` refuses a `try` or `suppress` in `charts.py`
  and in `components.chart`.
- **(c) Each slot a rule reads by name has a declared kind.** `charts.SLOT_KINDS` lists those slots
  by where they sit (a trace, its marker, pattern and line, the layout, each layout axis, each
  annotation, a key at any depth) with the JSON kinds the rule expects, a trace's `text` and
  `hovertext` (a string or a list of strings) and `customdata` (a list) among them, which #484's
  review found passing an object silently. `slot_problems` refuses any other kind, at that slot's
  path. `ANCHOR_KINDS` holds an axis and an annotation to being objects.
  Policy beyond types: `textposition` is one string, since a list credits a direct label that
  `["none", …]` never draws; and a marker symbol and a pattern shape are one string (owner, #484),
  since a per-point list would tell categories apart inside one trace, which the color rule
  already refuses for `color`. A chart that needs another kind widens its slot in its own story.
  `EXPECTED_KINDS` in `test_dashboard_charts.py` is a hand-written literal that must equal the
  table. `TestSlotKinds.test_every_slot_read_by_name_is_declared`, through its recording `dict`
  subclass `Reads`, checks that every slot the rules read by name (`get`, `[]`, `in`) is declared,
  and that every declared slot is read by a rule other than `slot_problems` (swapped out there,
  since it reads every declared slot by construction). It cannot see reads by pattern (the walk's
  `items()`, the layout's axis and second-legend scans), so those slots are declared by hand.
- **(d) The placeholder scan is linear.** `_placeholder_spans` finds each `%{` up to the first `}`
  after it and stops at the first `%{` that has no `}` after it. Its matches are exactly the
  pattern's, which `TestPlaceholderScan.test_it_matches_the_pattern_on_every_short_string` pins
  over every string of up to 7 characters from `%{}a\n`.
- **(e) AC4 of #484, reworded at the plan gate (owner; the issue comment holds it).** (1) Each live
  `CHARTS` row's own figure is broken three ways: a key the template fixes, a slot holding an
  unexpected kind, and nesting 5,000 deep. Each leaves the page's tables and success marker, and the
  chart not drawn (`TestChartNotDrawn`). (2) A served-value test doctors every field of each live
  chart's first served row with values of unexpected types. It requires the chart drawn, or the
  page (or section) degraded, never the success marker with the chart not drawn
  (`TestServedValuesReachNoFigureUntyped`; each render must read the doctored path, and some
  field's doctoring must change the built figure). `SERVED_ROWS` must name every live row, so C4
  and C5 join both halves through their registry rows (D095(e)).

**Rationale.** The structural check makes what every rule may assume a property of the input
rather than of each rule: a bounded JSON value of finite, exact numbers. On it, each rule here
guards the kinds it reads, and the sweeps show none raises. A catch would also catch the static
refusals D095(a) keeps as failures. Declared kinds turn a silent pass into a refusal, which under
D095 costs only the chart. The served-value test pins what actually protects the page today, the
builders' typing and escaping. It fails a builder whose raw served value, in its first served
row, lands where a rule refuses
its kind (markup, a token, a non-string label or hover string, a non-finite number, an integer past
2**53 − 1). A raw number in `x`, `y` or `marker.size` it does not see.

**Residuals.** D095(g)'s first two stay open: nothing alerts on the not-drawn log line, and a
figure builder that raises takes its page down or degrades it. A problem message can still `repr`
a long value from a color or markup rule, so a long string can cost up to `LOGGED_PROBLEMS` times
its length in log text. A figure that shares one container in many places is walked once per
place, so its cost multiplies with each level of sharing, up to the depth limit. Only code builds
one.

## D100: Charts C4 and C5 switch their series to the chosen state; a filter's reach is checked per key; a failed N2 keeps the all-states view

**Date:** 2026-11-13
**Amends:** D093(a), D093(c), D096(b) · **Closes:** D097(j)'s first question · **Builds on:** D074(ii), D091, D095, D098 · **Decided by:** the owner, approving #436's plan (architect-reviewed)

**Context.** #436's ACs have C4 (electors appointed) and C5 (the total popular vote) show all
states or one chosen state, and check a chosen state's values against N2's rows. D093(a),
recorded after the issue was written, says a chart beside a filtered table is never narrowed by
the page's filter, and its Action required named #436. At the plan step no design met both: one
state's figures (3 to 55 electors, at most about 17.5 million votes) drawn over the national
series (up to 538 and 158 million) sit flat near zero, and a state's share of the national figure
is a ratio D097(a) forbids. D093(a)'s reason assumes the filter's value is one of the chart's
rows (C3's states). C4 and C5's rows are years, so the filter does not choose among their rows; it
chooses whose series is drawn.

**Decision.**
- **(a) Scope of D093(a) and (b).** They govern a chart whose rows are the items the filter
  selects among. A chart whose rows are not the filter's items, where the filter chooses which
  entity's series is drawn, switches its series. Its year axis (rows and tick text) is the same in
  every mode. C4 and C5 are the first such charts; their `state` filter switches both charts and
  their one companion table together, and nothing else on `/elections` (T1, the headline metrics
  and C2 stay as they are). The list's year and popular-vote filters never reach C4, C5 or their
  table. Both rules are page text (`OVER_TIME_REACH`, `OVER_TIME_LIST_FILTERS`).
- **(b) A filter's reach is checked per key (amends D093(c) and D096(b)).** `FILTERED_TABLES`
  (`test_dashboard_export.py`) maps each table a page's filters reach to the query keys that reach
  it. Under a `filtered` query keeping one of a table's keys, the table's CSV rows differ from the
  unfiltered render's (not only its view URL); under any other query its whole CSV, view URL
  included, equals it, so a view URL naming another table's key fails. Every key a table or a
  series reads is kept by some `filtered` query in `CHART_QUERIES`, which
  `test_every_chart_page_with_a_filter_lists_its_queries` checks. `SERIES_KEYS` names the keys that choose a chart's series
  (C4, C5: `state`): under any query, every trace but a chart's selection trace equals the chart's
  render under the query reduced to those keys, so every other chart reduces to the empty query,
  which is D093(a) unchanged for C1 to C3. A chart with series keys must differ from the
  unfiltered render under a `filtered` query keeping one (not vacuous). Tick text equals the
  unfiltered render's for every chart.
- **(c) What each mode reads.** All states: C4 reads each N1 `elections` item's
  `electoral_denominator` (through `n1_items`, D097(c)); C5 reads each served year's one
  `national_pv_denominator` across N1's `data` rows (`national_pv`), strictly: a null beside a
  figure counts as two values, as D077 and D098 count NULL, and two values make the section
  unavailable. A repeated NaN is one value, shown as unrecognized. A national total has no
  `pv_status`, so its table cell never takes `labels.popular_votes`' state rule or a made-up
  status: a null reads `labels.NOT_APPLICABLE` outside the popular-vote window (the cell T3 and
  the election panel show there) and `labels.NO_NATIONAL_TOTAL` inside it (`labels.national_total`,
  from the ba spec approved at the plan gate). One state: exactly N2's rows for
  that state (`n2_rows`: one row per year and state, one name per code, no gap after the state's
  first served year, and `state_electoral_votes`, `state_popular_total` and `pv_status` on every
  row), from its first served election; the rows before it are empty, with no point, and a
  caption sentence names that first year. The dashboard adds nothing up. N2
  (`/v1/elections/states`) is a literal in `on_miss`, filled on first use (D074(ii)); D072 is
  unchanged.
- **(d) Causes, not zeros.** A zero allotment is a labeled marker naming its cause, never a bar
  (an exception to D091's "a zero is a drawn, labeled bar", which the AC requires); the table
  still shows the served 0. A null or unknown allotment is a marker in a series of its own. A
  count no bar can draw (negative, or past `charts.MAX_INTEGER`) is an unrecognized marker whose
  hover carries the table's cell (owner, #436's review). In C5 the years before the popular-vote
  window are a shaded band, and the years after it (where a snapshot has any) a second one, their
  bounds from `meta.provenance.coverage`, never literals, labeled in `annotations`; a band alone
  marks a held popular vote outside the window, which gets no marker. Every other cause (a legislature's
  choice, a state taking no part, a null inside the window, an unrecognized value) is a labeled
  marker wherever it falls, inside the band included, one series per label with its own symbol. A
  `legislature_chosen` state appointed electors, so C4 draws its bar. Every hover and label is
  the companion table's cell, or a short form looked up by it.
- **(e) Degrading.** A failed or malformed N1 shows only the section's sentence
  (`OVER_TIME_UNAVAILABLE`). A failed or malformed N2 (its rows, as (c) checks them, or a
  provenance the one-state download cannot read, checked by a dry run of `export.preamble`) keeps
  the all-states charts and table (they read N1 and the index only), hides the state control and shows `OVER_TIME_NO_STATES`; a
  `state` in the link stays in it but is not applied. T1, C2 and the metrics are unaffected
  either way. Rationale: N2 is about 680 KB uncompressed and is filled cold within a render's one
  deadline beside N1 (`api.fetch` sends no `Accept-Encoding`; #494), so a slow edge degrading the
  whole section for a choice most readers never make would cost the national charts too.
- **(f) The filter callback merges.** One callback serves the years, popular-vote and state
  controls. It replaces only the changed control's keys in the current search
  (`merged_search`), so a key no control shows (a `state` the page could not apply) survives a
  year change. The state control renders on every successful render, hidden with no options and
  no value while N2 is unavailable, and its value is always `None` or one of its options.
- **(g) The metrics.** The state filter does not narrow the headline metrics, closing D097(j)'s
  first question; whether N2 feeds a metric stays open, under D097(a).
- **(h) The D070(b) guard's bucket.** With N2 the guard's success run plans eleven fills, past
  `FILL_BURST`. Its program now replaces the process client's bucket with a permissive one
  unconditionally, and the planned-fills assert is gone (D096(e) anticipated this): the burst
  guarded the test program's warmup, never production's bucket, which is unchanged.
- **(i) D071(g).** As D096(f): the PR is "Part of #436"; after the owner deploys, a docs PR
  re-measures `/elections` with `--chart "#c5 .main-svg"` and records N2's cold fill time and the
  instance's resident memory per snapshot, not only an edge-hit render, and closes #436.

**Rationale.** A switch is the only design that shows one state's figures legibly without a
forbidden ratio, and scoping D093(a) by structure rather than by chart ID keeps it binding for every
chart whose rows are the filter's items. Checking reach per key catches both narrowing and
switching by the rows, and a view URL that names a key its table does not read by the whole file.

**Residuals.** The `/elections#c4` fragment does not land on the chart after Dash renders, so
#436's optional link from C3 to C4 does not ship (#496, a strict xfail in the e2e suite). N1's
`elections` items do not carry `national_pv_denominator`, so C5 reads N1's candidate rows (#495).

## D101: A state name with no text refuses N2

**Date:** 2026-11-14
**Amends:** D100(c) (the rules `n2_rows` checks) · **Builds on:** D100(e) · **Decided by:** the owner, at #498's plan gate ("option R")

**Context.** #498's cr.5 asked that the state control on `/elections` never offer a state as
"None" or a blank option. The API's `ElectionStateRow.state` is `str`
(`src/usvote/api/models.py`), so a null or non-text name cannot be served by a validated
response, and a blank one, which the type admits, has nothing to show. The plan step's
alternative listed such a state by its USPS code (a `ba` label spec, `STATE_NO_NAME`). The owner
chose not to: a state with no name points to a fault further up, in the snapshot or the API,
and a fallback label would hide it.

**Decision.** D100(c)'s list of what `n2_rows` checks gains one rule: every row's `state` passes
`labels.has_text` (text with something in it, #367). A row that fails it (null, blank, or not
text) raises `TypeError`, so N2 is malformed and D100(e) applies unchanged: the all-states charts
and table stay, the state control is hidden with no options and no value, and
`OVER_TIME_NO_STATES` shows. No new reader-facing string ships.

**Rationale.** Refusing surfaces an upstream fault on the page instead of papering over it, and
reuses the one degraded state the section already has, so it needs no new wording.

**Residuals.** `has_text` uses `str.strip()`, so a name of zero-width characters only still
passes (#532). `OVER_TIME_NO_STATES` promises a retry "in a minute", which is false for a
fault that lasts the snapshot's life (#533, with the page's other section sentences). The
other pages' state cells and dropdowns take the name as served (#530).

## D102: The wide layout: one 76rem breakpoint, a filter row and a pair, in source order

**Date:** 2026-11-17
**Builds on:** D092 (the three election pages), #360 (the measure and the 72rem box) · **Decided by:** the owner, agreeing #543's recommendation (E14-S4a) and approving #544's plan

**Context.** From about 1216 px the dashboard's page box reaches its 72rem cap, and everything
but tables and charts stops at the 42rem measure, so wide screens show a long single column with
an empty strip beside it (#543 measured each page live at 1280 and 1850 px). #364 asked for the
width to be used without changing the phone layout or separating reading order from visual
order.

**Decision.**
(a) **One wide breakpoint, `min-width: 76rem`** (about 1216 px, where the box reaches its full
width), so 1280 px and 1850 px get one layout. The 72rem box stays at every width. Below the
breakpoint every page is the one column it was.
(b) **Two shared pieces, each a class a page opts into, styled only inside that breakpoint:**
`.filter-row`, a second class on a page's `.filters` box, sets its dropdown filters side by
side (each 14rem to 20rem), wrapping, and lifts the measure `.filters` carries; and `.pair`,
two equal columns (`repeat(2, minmax(0, 1fr))`) each holding one section; `minmax(0, …)` is
defensive, so a child that cannot shrink (a fixed-width chart, an unbreakable token) cannot
hold a column open. Today's responsive charts size their in-flow box at 100%, so nothing
does yet (#544's acceptance gate found `1fr` lays out identically now). The filter row's
row gap is zero, a departure from #543's "gap 1rem" the owner accepted at #544's review:
each `.filter` keeps its 0.5rem bottom margin, which spaces wrapped rows, and a row gap
would double it. With four filters the row never wraps in the wide range (4 × 14rem + 3rem
< 72rem), so `flex-wrap` is pinned for later pages rather than observed. A grid item keeps
its own margins, so each column's first and last child drop their outer margin and the pair
takes a section heading's top margin (1.75rem) above and below: the space above the pair
matches the one-column page, and the table after it gets a heading's gap.
(c) **Source order is visual order.** No rule sets `order` or places a grid item; the left
column is always the earlier element in the DOM, so reading and tab order follow the eye at
every width.
(d) **Never a table in a pair:** `.table-scroll table`'s 36rem minimum is wider than a column.
A chart in a pair has its table full width below the pair. Today only the overview's unit
test (`TestWideLayout`) checks it; #545, which adds the next pairs, either adds a
`components.pair()` builder that refuses a table or extends that check to every page
(deferred there by the owner at #544's review: one pair has no second caller).
(e) **#544 applies it to the election pages:** the overview's pair holds the "Under each
method" section (left) and National results' heading, its no-popular-vote note and C1
(right), with T3 full width below; results by state and people per electoral vote take
`.filter-row`. #545 and #546 apply it to the other pages; `.filter-own-row` (a year control
kept on its own row inside a filter row, from #543's sketch) lands with its first user in
#545.
(f) **Running text includes a chart's caption and a table's party notes:** `figcaption` and
`.party-notes` join the measure list at every width (owner-approved at #544's review, which
found them running to the full 72rem). This narrows the captions of C2, C4 and C5 on
`/elections` and the party notes on `/state` and `/candidate` too, above 42rem only.

**Rationale.** One breakpoint keeps one wide layout to test and reason about; the surveyed
sites' wider boxes would only spread our few-column tables thin, and the measure already does
the job their narrower text column does. Opt-in classes keep each page's change to markup it
owns. Keeping source order is what lets the phone column stay unchanged and keeps assistive
technology in step with the eye (#543 found two surveyed sites that reorder with `order`).

**Residuals.** At wide width T3 runs under both columns while its heading sits in the right
column above C1, so it reads a little unheaded (accepted in #543; a heading of its own would
change the phone page and need a `ba` spec). The two columns' heights differ by up to about
220 px across the seven recorded years (217 px at most, measured by #544's review; the e2e
test `test_wide_the_overview_sets_the_panel_beside_national_results` prints them), leaving
some space under the shorter one.

## D103: Every pair is built by `components.pair`, which refuses a table

**Date:** 2026-11-17
**Builds on:** D102 (the wide layout) · **Decided by:** the owner, approving #553's plan and,
at its code review, the residual in (d)

**Context.** D102(d) puts no table in a `.pair` (a table's 36rem minimum is wider than a
column), and until #553 only the overview's unit test checked it, for its one pair. #553 adds
two pairs on `/elections` (the list's filters beside the count and averages, and C4 beside
C5), and its acceptance criteria ask for a test that fails if a table is placed in any pair on
any registered page. They left the mechanism open: a builder that refuses a table, or the
overview's check extended to every page.

**Decision.**
(a) **`components.pair(left, right, ident, *, left_id=None, right_id=None)` is the one way to
build a pair**, as `components.table` is for tables and `components.chart` for charts. It
returns the two column `div`s in source order under one `div` with class `pair`, and raises
`ValueError` when either column holds an `html.Table` or a component whose class list includes
`table-scroll`. Only a code change reaches that, so it fails any render that reaches it, in
tests or in production (`TestPair` in `tests/unit/test_dashboard_elections.py`). It walks
`children` only, as `TestEveryChart` does. `left_id` and `right_id` name a column itself, so a
page never wraps a column's content in a `div` of its own: D102(b)'s margin reset reaches only a
column's own first and last child (#553's review found a wrapper holding the count line 12 px
down).
(b) **A lint keeps pages on the builder.** `test_only_components_builds_a_pair`
(`tests/unit/test_dashboard_guards.py`) parses every runtime module under
`dashboard/explore/` and fails any place outside `components.pair` that sets the `pair` class:
a `className=` argument, a `"className"` dict entry or an assignment to `.className`, written
as a literal, inside a multi-class string, in an f-string, in a join, or as a module-level name
a plain, chained, tuple or annotated assignment binds to such a string. `test_the_pair_lint_catches_the_listed_ways` pins what it
catches. It reads source, so a class passed through a local variable, a return value or a
parameter, `setattr`, `exec` or `eval` is not seen. The overview's pair (#544) moved onto the
builder with its markup unchanged.
(c) **The pair keeps D102(b)'s margins on every page.** Neither of `/elections`' pairs opens
with a heading (the list's pair follows the list's heading, C4 and C5's a note), so from 76rem
the space above the list's pair grows from 1rem to the pair's 1.75rem, and above C4 and C5's
from 0.875rem (the note's 1em) to 1.75rem. The owner accepted that at #553's plan gate rather
than adding a second rule.
(d) **Residual, accepted by the owner as meeting the criterion (#553's code review).** A table
placed in a pair only on a render branch no test renders, or written into a pair's column by a
callback output, is not caught. No callback writes a pair's column, or anything inside one but a
chart's graph (the chart mount and draw callbacks), today. A later pair
(#546) should have its page's tests render the pair's degraded and empty branches, and a pair
whose column becomes a callback's output target is outside this check.

**Rationale.** The builder checks every pair on every render that reaches it, in any test or
in production, so each page's existing tests, through whatever branch they render, and the
every-page renders in `TestEveryChart` and `TestEveryTable` check the pairs they render, with
no fixture list of its own. The lint makes the builder the only way, in the shapes it reads, to
set the class. Rendering every registered page instead would check only the views that sweep
renders, which the existing every-page renders already cover, and it shares the residual in
(d). The pattern is the one `components.table`, `components.chart` and
`components.dropdown_filter` already follow.

## D104: A time-series chart puts election year on a numeric x-axis; a ranked chart stays horizontal

**Date:** 2026-11-18
**Amends:** D096(a), D100(a), D100(d) and D091's labeled-marker rule, each for the charts named
below · **Builds on:** D091, D093(c), D096, D100 · **Decided by:** the owner, approving #558's
plan (E14-S6) with the architect's review and the `ba` label spec

**Context.** C2 (D096(a)) and C4 and C5 (D100(a)) put each election on its own row, oldest on
top, so a reader scrolled down 51 rows to follow a trend, and every point or bar carried its
value as text. A reader expects time to run left to right. Four charts filed after the owner's
2026-11-17 review (C7 #560, C8 #561, C9 #563, C2 extended #564) are time series too, so the
convention is settled before they are built.

**Decision.**
(a) **A time-series chart puts election year on the x-axis.** The axis is numeric (`type:
"linear"`) and each point or bar sits at its year, so a gap between served elections is drawn at
its true width. It is one shared builder, `components.year_axis`: its range is the served
years' with `YEAR_PAD` (2) years either side, built from the served years and never from what a
filter leaves, so the axis is the same in every mode (D100(a)'s rule, kept). Its ticks are
fixed on the server at every multiple of `YEAR_TICK_STEP` (40) within the span, written as
plain years (the template's thousands separator would write "1,840") at 12 px, the
annotations' size (at 14 px, C5's ticks at 360 px sat 2 px apart in CI's browser font). Where that gives fewer
than two ticks, the first and last served years are used instead. The step is fixed rather than plotly's `dtick` so the ticks
are in the figure the D093(c)/D096(b)/D100(b) comparison reads; 40 keeps two four-digit ticks
apart at 360 px, where 20 does not. The axis is titled "Election year" (`LABELS["year"]`), and
every point's hover names its year.
(b) **A ranked categorical chart stays horizontal.** C1 (candidates in one election, D091) and
C3 (every state's people per electoral vote, D093(d)) keep their rows, since their row names
are long labels that read best down the side.
(c) **No point, bar or marker carries text** in a time-series chart: at about 51 points
across a phone, labels cannot all be drawn legibly. The hover writes the companion table's
cells (D091's rule, unchanged), and the companion table stays the accessible equivalent. C2's
points, C4's and C5's bars, and every marker lose their text (amends D096(a) and D100(a)).
(d) **A missing value is a marker labeled by its series' entry in the chart's key** (amends
D091's "labeled marker" for these charts, and extends D100(d)'s one-series-per-label rule for
C5 to C2 and C4). There is one series per label, each with its own symbol, and one symbol per
meaning across the three charts, since C4 and C5 sit side by side: "took no part" is an `x`, no
figure in this dataset an open circle, an unrecognized value an open square, C5's "legislature
chose the electors" a diamond, and C4's "no electors appointed" an open triangle. C4's zero
series splits by cause ("No electors appointed", "No electors: took no part"), and C2's and
C4's other marker series are named by their labels (`C1_NO_SHARE` or `NOT_IN_DATASET`, and
`UNRECOGNIZED`). Every marker and point is drawn whole at the plot's edge (`cliponaxis` off). The
key (`components.TIME_SERIES_LEGEND`) sits along the foot of the chart and shows only when a
marker is drawn. The hover names the cause per point, and the caption says the key does. A
missing value is still a marker at zero, never a zero-length bar.
(e) **C2's majority line is horizontal** at 0.5, its one label just below the line at the right
(the owner's choice over the architect's above-the-plot placement), shifted down past a point's
radius so a point just above the line (2000's 50.4%) stays clear of it. The value axis runs up
the side, 0–100%, titled on two lines.
(f) **C5's popular-vote band is vertical** (amends D100(d)'s orientation; its bounds still come
from `meta.provenance.coverage`, never literals). It spans the served years outside the window,
from `components.year_edges` (halfway to the neighboring served year, or the axis's own edge),
the whole height of the plot. Its label sits **above the plot**, never inside the band, since a
band after the window can be one election wide: the before-band's at its left edge, the
after-band's at its right edge, and with both drawn the before label raised above the other by
one label's room (`_BAND_LABEL_PX`, 40: two lines of 12 px text at plotly's 1.3 line height and
a gap). A chart's title is page text, so the top margin is the template's plus that room for
each band label, and C4 takes C5's top margin so the pair's plots line up.
(g) **C4's and C5's value axes show ticks** (about four, full numbers per the template, never
"80M"), since no bar carries its value any more.
(h) **D071(g) is re-measured on `/elections` after deploy**, as D096(f) and D100(i) set out:
the code PR is "Part of #558", and a docs PR records the measurement in the runbook §12 and
closes the issue.

**Guards.**
- `TestTimeSeriesAxis` (`tests/unit/test_dashboard_elections.py`) pins (a): the ticks, the
  short-span ends, the true-width gap, and no years as a `TypeError`. It pins (c): no text on
  any trace, and a hover that names its x year, markers' included. It pins (d): the key, C2's
  symbols with both its series drawn, and markers drawn whole. It pins (f): the labels above
  the plot with both bands drawn, the raise, and the pair's shared top margin. C4's symbols are
  `TestC4.test_its_marker_symbols_are_pinned_and_distinct`.
- `TestC2.test_the_companion_table_holds_the_points_values` and
  `TestOverTimeTable.test_the_rows_are_the_charts_points` tie each point's or bar's position to
  its table cell. With no text beside it, nothing else does.
- `TestEveryChart` compares each chart's row or year axis (`ROW_AXES`: x for C2, C4 and C5, y
  for C1 and C3) for tick text, tick values, range and type, and fails an empty tick text.
- The e2e readability tests (`test_c2_is_readable_at_phone_width`,
  `test_c4_and_c5_are_readable_at_phone_width`) run at 390 and 360 px. They check ticks at least
  6 px apart, no text over another, no sideways scroll, C2's line label over no point, and a
  hover on C2, C4 and C5 naming its year. The recorded responses draw no C2 marker and no band
  after the window, so C2's key and the two band labels together are checked by the unit tests
  only.

**Rationale.** Year on x is the reading order a time series is expected in. A numeric axis is
the only form that both draws gaps truthfully and keeps the ticks in the server's figure for
the filter-invariance check. Labels by key keep each cause named (WCAG 1.4.1 is met by the
symbols, and the key names what each means) where per-point text would collide at phone
width.

## D105: A state has a history page and a people per electoral vote page; their section links carry the year range, and old links need no redirect

**Date:** 2026-11-18
**Builds on:** D073, D074, D081, D083, D092, D102, D103 · **Decided by:** the owner, approving #559's plan (architect-reviewed)

**Context.** `/state/<usps>` held T4 (the state's history, with the year range, `candidate`
and `pv_status` filters) and, below it, T7 (people per electoral vote), which only the year
range narrowed. The owner's dashboard review (2026-11-17) found T7 easy to miss and the filters
beside it misleading, and agreed with D092's subpage pattern for it. Four things needed ruling:
where the two pages' shared code lives, whether the section links carry a filter (D092's
carry none), what an old link does, and where the roster reading goes once a shared module
holds the judge built on it.

**Decision.**
- **Two pages, one fill each.** `/state/<usps>` is the history (T4, its three filters, the
  party notes, the footer), filling `/v1/states/{usps}`. `/state/<usps>/per-capita` holds T7,
  with the year range as its only filter, filling `/v1/states/{usps}/per-capita`; its heading
  names the state from T7's own rows, and its span comes from that response's coverage
  (provenance is one per snapshot, and the view pins one). Both validate the code against the
  roster with the same judge before formatting it (D074). No new data shape or endpoint
  (D070(c)). It holds no chart slot until C8 (#561) lands; C8's chart rules (`CHART_QUERIES`,
  `FILTERED_TABLES`, and D093(a)'s rule that the range never narrows a chart) are #561's.
- **Routing by `order=`, as D092.** The per-capita page registers `order=0`, so it sorts before
  the history page's greedy `<usps>`. An unknown section (`/state/GA/x`) reaches the history
  page with `usps="GA/x"`, which the judge refuses: 404 at the index once the roster is cached,
  and the not-found state at render. Both pages share one not-found heading and sentence, the
  sentence reworded so it is true of an unknown section too.
- **The shared pieces are a shared module, `explore/state_view.py`,** on `election_view`'s
  pattern, importing only `labels` and `query`: the section suffixes, the roster reading
  (`roster`, moved out of `api`, since a shared module never imports `api`; the state picker
  reads it from here too, so a body one refuses all refuse), the judge `on_roster`, the rows
  check, the section links and the not-found state. Their wording is in `labels.py`.
- **The section links carry the year range, and only it, in both directions.** This departs
  from D092, whose links are unfiltered: an election's subpages share no filter, while a
  state's two pages share the year range. The range carried is the one the render applied,
  normalized against the span (a bound at its end, or outside it, is not carried), never the
  request's. A candidate or popular-vote filter is dropped on the way to the per-capita page
  and is not restored on the way back (accepted). The per-capita page's parser keeps the year
  range alone, so `og:url` there never names another key (D081); the canonical link carries no
  query (D073). Each page has its own `dcc.Location` and control ids, since Dash keys callbacks
  by output. The landmark and its marked entry are drawn by the class the election pages'
  section links use, renamed `section-links`.
- **Old links: no redirect.** No query key on the history page reached T7 alone (the year range
  is T4's too; `candidate` and `pv_status` are T4's only), so D092's `moved=` has nothing to
  move: an old `/state/<usps>?…` link lands on the history page with its filters applied. The one
  T7-only handle was the fragment `#state-per-capita`, which never reaches the server; such a
  link lands on the history page's top. That residual is not new: fragments already do not land
  after Dash renders (#496).

**Guards.** `test_dashboard_state.py` (both pages, the section links, the old-link case, the
routing and request budget); the D070(b) guard's per-render slice `STATE_PAGE_MISSES`, which
alone shows the history page no longer fills T7's path, and its not-found renders of both pages;
`READS_BEFORE`, `DOCTORED` and `UNRECOGNIZED_CELLS` per page (`test_dashboard_export.py`);
`TestSharedPieces`; `tests/nav_marks.py`; and `tests/e2e/test_dashboard_e2e_history.py` (the
client-side chain carrying the range, the not-found renders, and each page's wide layout).

**Rationale.** A table no longer sits under filters that do not reach it, and the history page
on a phone is T4. Carrying the range keeps a reader's chosen years across the one filter both
pages share, without inventing a filter for a page that has none. Moving `roster` keeps one
reading of the roster for every page that uses it.

## D106: C7 draws a state's electors appointed on its history page, from the response T4 reads, through C4's shared figure path

**Date:** 2026-11-18
**Builds on:** D070, D091, D093, D095, D096, D100, D102, D104, D105 · **Decided by:** the owner, approving #560's plan (architect-reviewed)

**Context.** A reader who wanted one state's electors appointed over time had to open
`/elections` and choose the state in C4's filter (D100). #560 puts that series on the state's
own page as chart C7, built from C4's one-state rules so the two agree, ahead of #562, which
removes C4's state filter. Five things needed ruling: which response C7 reads, where the code
it shares with C4 lives, which table is its companion, where it sits on the page, and what
#560's "a failed read degrades only C7's section" means when C7 reads no response of its own.

**Decision.**
- **(a) C7 reads `/v1/states/{usps}`, which T4 already reads,** not N2: no new fill and no
  ~680 KB cold read on 51 pages (D100(e)'s cost). That response has one row per candidate per
  election, so C7 collapses T4's checked rows (`state_view.rows`) to one record per election
  (`year`, `state_electoral_votes`, `pv_status`) and refuses a year whose rows disagree on
  either value, by D077/D098's one-value rule (a null beside a figure, and `True` beside `1`,
  are two values). Its order and gap rule is C4's own, `over_time.state_series`, which `n2_rows`
  also calls. Past the collapse, C7 draws through C4's figure builder, `over_time.c4_figure`;
  its points come from `over_time.appointed_points`, which words the allotment and status
  through the same `labels` functions as C4's `_state_points`. The two series' agreement is
  pinned against the recorded N2 rows ((h)), not by construction. On `/elections` C4 also
  takes C5's top margin so the pair lines up; C7, on its own, keeps the template's. A served
  name with nothing in it degrades C7's section, D101's rule, as `n2_rows` refuses one.
- **(b) The shared pieces are a shared module, `explore/over_time.py`:** C4's figure, moved
  whole and unchanged in behavior (its traces, layout, symbols, hover and one-value rule),
  the gap rule, and `appointed_points`, which builds one state's points from collapsed records
  (no total: C5's). C5's figure, its band and the N1/N2 readers stay on `/elections`. A shared
  module reads no API, so a source path reaches an error message only as an argument. Against
  the approved plan, C4's caption helpers (`_c4_caption`, `_first_note`) stay on `/elections`
  and C7 composes its own caption, with a "this state" first-election form; they fold
  together once #562 leaves C7 the only user of the one-state forms.
- **(c) C7 has its own companion table, `state-electors`, which no filter reaches.** T4 cannot
  be its companion: an honestly empty T4 (a year range before the state's first election) has
  no table for the chart's pointer to name, and T4 repeats the allotment on every candidate's
  row, so its cells cannot be the chart's one for one (D091). The table's CSV and view URL are
  unfiltered, so the whole file is the same under every query (D093(a), D100(b)).
- **(d) Placement.** After the section links (D105), C7's section (its heading, the chart full
  width with no `.pair`, then its table's heading and the table), then T4's section under a
  heading of its own, with the page's `Location`, the filters that narrow T4, its count and
  T4. The lede describes both; its filter sentence names the table the filters narrow.
- **(e) What "degrades only C7's section" means.** C7 reads the page's only response, so a
  failed fetch still degrades the whole page, as before #560. C7's section degrades alone when
  a body T4 accepts cannot be read as one allotment per election (a year's rows disagreeing,
  a gap) or names the state with no text (D101's rule): its heading and `C7_UNAVAILABLE` only, with no chart, no `c7` id and no table,
  while T4, its filters and the page's success marker stay. A fault in what T4 shows is never
  swallowed by C7's section: the `try` covers C7's build alone, never `components.chart`
  (D095(f)).
- **(f) No selection trace.** D093(b)'s second trace marks the filter's chosen item; C7's
  points are not the filters' items, so the filters change nothing on it, and its caption says
  so.
- **(g) D071(g)'s re-measure on `/state/<usps>`** runs after deploy, as #558's did (D100(i)).
- **(h) C7's reconciliation is pinned against the recorded N2 rows directly,** never through
  C4's render, so #562 can retire C4's one-state mode without touching C7. TX's recorded
  history waits for the next re-recording of the fixtures from one snapshot (#575).

**Guards.** `TestC7`, `TestC7Degraded`, `TestStateSeries` and the page-order test
(`test_dashboard_state.py`); `CHART_QUERIES`, `FILTERED_TABLES`, `ROW_AXES`, `SERVED_ROWS`,
`SECTION_UNAVAILABLE`, `DOCTORED` and `UNRECOGNIZED_CELLS` (`test_dashboard_export.py`);
`ISSUED`; `SHARED_MODULES`; the guard's `DOWNLOAD_IDS_BY_PAGE`; and C7's browser tests in
`tests/e2e/test_dashboard_e2e_history.py`. C2, C4 and C5's suites, unchanged by the move, are
its regression guard.

**Rationale.** The reader gets the trend where the state is, at no extra cost to the page. One
figure builder for C4 and C7 keeps "same drawing" a property of the code rather than of two
copies, a test against the recorded rows keeps "same series", and an unfiltered companion
table is the one design D093 and D091 both hold for.

## D107: The elections index splits into three pages; C4 and C5 draw all states only; an old `?state=` link names the state's page

**Date:** 2026-11-19
**Builds on:** D070, D072, D073, D091, D092, D093, D096, D100, D101, D102, D103, D104, D106 · **Amends:** D096(b), (c); D100(a), (b), (c), (e), (f), (g), (h), (i) · **Retires:** D101 · **Decided by:** the owner, approving #562's plan (architect-reviewed)

**Context.** `/elections` carried the list of elections (T1) with its filters and averages,
chart C2 with its leader table, and charts C4 and C5 with their table and a state filter. It
was long, above all on a phone. The owner's dashboard review (2026-11-17) asked for it to be
split as D092 split the election page. C7 (#560, D106) already draws a state's electors
appointed on its own page, which made C4's state filter redundant.

**Decision.**
- **(a) Three pages.** `/elections` (`pages/elections.py`): section links, T1, its year-range
  and popular-vote filters, the count and the averages; it reads the index and N1.
  `/elections/majority` (`pages/elections_majority.py`): C2 and its leader table; it reads the
  index and N1 and has no `query=` parser. `/elections/over-time` (`pages/elections_over_time.py`):
  C4 and C5 and their table; it reads the index and N1 and has no `query=` parser. Every chart
  keeps its companion table in its section (D091); C2, C4 and C5 keep their IDs, and their
  `CHARTS` rows name the new pages. Neither subpage needs `order=`: `/elections` is untemplated.
- **(b) Shared pieces.** `explore/elections_view.py`, a shared module in `TestSharedPieces`'
  list (importing `election_view`, `labels` and `query`): the three paths, the section links
  (`section_nav`, on D092's pattern: a landmark named `labels.ELECTIONS_SECTIONS_LABEL`, the
  current page as text with `aria-current="page"`, the other two unfiltered client-side links,
  on success only) and N1's item check `n1_items` (D097(c)'s one check), which all three pages
  call. A completeness assert now fails a module under `explore/` that is neither listed as
  shared nor named as not.
- **(c) C2's page and N1 (amends D096(b), (c)).** C2 has its own page, so "no filter reaches C2"
  holds by the page having no parser. N1 is still read in the same view as the index, filled on
  first use; a failed or malformed N1 degrades only the section that reads it (D096(d)'s rule),
  and each page keeps its heading, lede, section links and success marker, which sits outside
  every section's `try`.
- **(d) The one-state mode retires (amends D100(a), (c), (e), (f); D100(g) is moot).** C4 and C5
  draw all states only: the state control, the `state` key's reach, N2's read, the per-state
  download, the "selected state" title and caption forms and the merge of a state key into the
  filter callback all go. `api.ELECTION_STATES_PATH` is deleted: no page reads N2. Its recording
  stays test input for C7's reconciliation (D106(h)), keyed by its literal path; the D070(b)
  guard no longer serves it and asserts that no request names it. **D101 retires** with
  `n2_rows`, the only reader its rule constrained; C7 keeps the same rule for its own rows
  (D106). `over_time.state_series` is now called by C7 alone.
- **(e) Reach (amends D100(b), (h), (i)).** `SERIES_KEYS` is empty, so D100(b)'s branch is
  visibly vacuous until a chart's filter chooses a series again. `/elections` has no chart until
  #563 adds C9, so its `CHART_QUERIES` and `FILTERED_TABLES` entries are dropped until then. The
  guard's bucket stays permissive (D100(h)); the N2 cold-fill measurement D100(i) asked for no
  longer applies.
- **(f) Old links.** The list's keys stay on `/elections`: no redirect. A `state=` key, which
  reached only C4, C5 and their table, names the state's page: `/elections` registers
  `moved_to_path=("state", "/state/<usps>")`, **a second move kind**, not an amendment of D092's
  same-variables `moved=`. `app.page_path_move` checks it at import: the target registered by
  `path_template` over exactly one variable, with a `validate`; the source with no path
  variables of its own and a parser that drops the key; at most one move kind per page. At the
  index, `path_moved_location` answers 302 with a relative `Location` (the template with the
  value percent-quoted, no query: T1's keys never narrow T4) **only** when the target's own
  `validate` accepts the single value against the snapshot in memory. A refused value, and one
  whose judge source (the roster, filled on a miss by the state pages) is not cached yet, are
  served `/elections` with the key ignored and T1's own keys applied: no redirect to itself and
  never a wait on the API (D071(g)). The cold case is an accepted residual: the roster is not
  added to `/elections`' prefetch, which would change D072's extent for a legacy link. The
  index reads the snapshot once per request for `resolve` and both move kinds. A client-side
  route never reaches the index, so there the key is simply ignored. Fragment links
  (`/elections#c2`, `#c4`, `#c5`) never reach the server; none was found in `posts/`, `social/`
  or `README.md`, and #496 holds client-side handling. The strict xfail moves to
  `/elections/over-time#c4`.
- **(g) Owner choices at the plan gate.** C5's one-state popular vote is accepted as lost here and
  restored by a follow-up story on the state page (#582, C10). The redirect target is
  `/state/<usps>`. C9's placement on `/elections` is decided at #563's plan gate. D071(g) is
  re-measured on the three pages after deploy, in a docs PR that closes #562. The section-link
  wording is the `ba` spec approved at the gate; each subpage's heading is its former section
  heading.

**Rationale.** Three short pages read better on a phone than one long one, and each keeps D092's
one-fill shape (index plus N1). Retiring the state mode removes the dashboard's only N2 read and
its ~680 KB cold fill. A separate move kind keeps D092's contract exact and makes the new one
checkable at import; redirecting only an accepted value means a redirect never leads to a page
that would refuse it, and serving the list otherwise keeps a legacy link working without a loop.

**Residuals.** Until the roster is cached, an old `?state=` link shows the list rather than the
state's page. `labels.C5_LEGISLATURE` and `C5_TOOK_NO_PART` and their symbols stay in C5's tables
though an all-states series cannot reach them (a state's status reaches no national total); #582
may reuse them.

## D108: C2 draws the leader's popular-vote share and hybrid score beside the electoral share; a chart may draw the hybrid when it labels it the project's proposal

**Date:** 2026-11-19
**Builds on:** D037, D038, D084, D091, D093, D095, D096, D104, D107 · **Amends:** the S6 frame's "No hybrid series in S6" (`backlog-dashboard.md`); D096(b); D104(d), (e) · **Decided by:** the owner, approving #564's plan (architect-reviewed)

**Context.** C2 drew each election's Electoral College leader's electoral share against the
majority line. The owner's dashboard review (2026-11-17) asked for the same leader's
popular-vote share and hybrid score on the same chart, so the gap between the methods reads at a
glance. The S6 frame kept the hybrid out of every S6 chart until S7's labeled opinion tab. N1
already serves every figure needed (`pv_share`, `hybrid_score`, the three winners and both
flips), so no new data shape is needed (D070(c)).

**Decision.**
- **(a) Chart ID.** C2 is extended, not retired: same subject, same companion table, same
  `#c2` fragment. Its title, value axis and leader sentence are reworded for three measures.
- **(b) The hybrid in a neutral chart (amends the S6 frame).** A chart may draw the hybrid score
  when its key entry, its hover and its caption call it the project's proposal, not an official
  measure, and its companion table carries the same note. S7's labeled opinion tab stays the
  only home of argument *for* the hybrid; a chart carries the labeled series and nothing about
  its merits. #550 (C6, a compact version of this chart) inherits this rule under the same
  label requirement. T3 and the election panel, which show the score as a table cell, gain the
  label in #590.
- **(c) Marks.** For each served year: the leader's `ec_share_full` (a circle, as before), their
  `pv_share` (a solid upward triangle) joined to the circle by a thin line with no hover and no
  key entry, and their `hybrid_score` (a star). Each mark is drawn wherever its companion-table
  cell is a share, never by the popular-vote window; a share or score with no figure inside the
  window, or one no figure can show, is a marker at zero (D091's exception), one open-circle
  series named `C2_NO_FIGURE` for any missing mark and one open-square series for an
  unrecognized value. Drawn in the order connector, triangles, stars, circles, so the circle is
  on top. Under policy (b) the star always sits at the midpoint of the line (D038, D084); it is
  kept as the issue asks.
- **(d) Disagreements.** A strip of marks above 100% (the value axis runs to 112%, its ticks
  stop at 100%): one series per method, drawn only where the served `pv_flip` or `hybrid_flip`
  is `True`, never from a list of years. A hexagon marks a popular-vote winner who is not the
  leader, a pentagon a hybrid winner who is not; each is named in the key, and its hover names
  the table's winner cell. A ring on the mark was rejected: in 2000 the three marks sit about
  6 px apart at phone width. `leaders()` makes the flags' baseline provably C2's leader: the
  section degrades when the rank-1 row's slug is not the item's `ec_winner_slug`, when a flip is
  anything but `True`, `False` or `None`, or when a flip is `True` while that method's winner is
  the leader.
- **(e) Bands.** The years before (and, in a later snapshot, after) the popular-vote window are
  shaded from the index's `coverage`, labeled above the plot with C5's band text, through one
  shared function, `over_time.pv_bands`, which C5 now calls too. The caption says shading means
  this dataset has no popular-vote share or hybrid score for those years, not that no popular
  vote was held.
- **(f) Symbols (extends D104(d)).** One meaning per symbol across C2, C4, C5 and C7 still
  holds. C2 adds `triangle-up` (popular-vote share), `star` (hybrid score), `hexagon` and
  `pentagon` (the strip). The fill carries the triangle's meaning: C4's and C7's open upward
  triangle means no electors appointed, and no chart may draw an open triangle for anything
  else. A test pins the table.
- **(g) Key and majority label (amends D104(d), (e)).** C2's key is always shown: it has three
  series at least. The majority line's label moves from just below the line at the right, where
  the leaders' popular-vote shares now sit, to just below the line at the left, starting at the
  second served year so it clears the first year's leader, the one share below the line there
  (1824's 37.9%).
- **(h) Companion table (amends D096(b)).** Its columns are D096(b)'s seven, then, appended:
  `pv_share`, `hybrid_score`, `pv_winner`, `hybrid_winner`. The two shares follow T3's year rule
  (`has_popular_vote` from the index row: `labels.NOT_APPLICABLE` outside it even for a value,
  `labels.NO_NATIONAL_FIGURE` for a null inside it), through `labels.national_pv`, now shared by
  T3 and C2, so the leader's share reads the same on `/election/<year>` and here; the winners
  follow the panel's rule (`labels.winner` with the window). Its notes add what the two winner
  columns name and that the hybrid is the project's proposal. The four fields join
  `export.POPULAR_VOTE_FIELDS`.
- **(i) Owner choices at the plan gate.** "The project's proposal"; the caption's plurality
  example, William J. Clinton in 1992 with 43.0%, pinned to the served value; the label at the
  left; one no-figure series; a triangle for the popular-vote share; the hybrid strip's key
  entry without the proposal label, to fit 360 px (its hover carries it); the star kept; the
  D071(g) re-measure after deploy, in a docs PR that closes #564.

**Rationale.** Every mark is a served value whose table cell its hover writes (D091), so the
chart derives nothing; drawing by cell rather than by window means a wider popular-vote window
(#565, #566) needs no change here. The strip keeps the disagreements legible where the marks
crowd. Labeling the hybrid in the chart itself states what it is without arguing for it, which
is the one labeled-opinion exception the series allows.

**Residuals.** The recorded N1 has no hybrid disagreement, so the hybrid strip and the key at
its largest are checked only offline (a doctored body); the browser tests see the recorded
key. Nothing yet labels the hybrid under T3 and the panel (#590).

**Amended in review (#564, round 1; owner, 2026-11-19).**
- **(d), the flags.** `leaders()` requires each flip to agree with the winner it names, on the
  producer's own rule (`usvote.hybrid`): null exactly when that method has no winner; true
  exactly when its winner slug is text and not the leader's; false exactly when it is the
  leader's. Any other body is malformed, and the section degrades (D096(d)). So drawing the
  strip from the flags and from the slugs gives the same years on every body that is not
  degraded. The recorded N1 meets the rule in every year.
- **(c), (h), the window.** The index's popular-vote window and each year's `has_popular_vote`
  are checked by the page, not the section (#562's review, cr.1: the index's rows are the page's,
  as `elections_view.served_years` states):
  the window through `query.year_span`, each flag a `bool`, and each flag true exactly inside
  the window, so the marks (T3's rule) and the bands and caption (the window) follow one rule. A
  disagreement degrades the whole page as an index defect.
- **(c), the markers.** Missing marks are one point per label and year, their hovers joined, so
  each is reachable. Two different labels in one year (an open circle and an open square at the
  same point) remain a residual: it needs a null and an unrecognized value in one year.
- **Rationale, corrected.** Drawing by cell means a wider popular-vote window (#565, #566) needs
  no change to how the marks are drawn. It does not mean the chart needs none: the majority
  line's label, at the second served year and just below the line, clears the marks only
  because no popular-vote share or hybrid score is drawn before 1976; a leader's popular-vote
  share can sit under 50% (1992's does, in served data), so a wider window may put marks under
  the label. **Residual:** re-placing the label belongs to #565 and #566.
  A unit test (`test_the_majority_label_sits_over_no_mark_left_of_the_window`) fails on any
  re-recorded fixture that puts a popular-vote, hybrid or missing-value mark there.

## D109: One color per measure on every chart; C2's crossbar, asterisk and single majority line; C4 above C5; the key above the plot; chart captions collapsed

**Date:** 2026-11-19
**Builds on:** D087, D091, D093, D095, D100, D102, D103, D104, D106, D108 · **Amends:** D102 and D103(c) (C4 and C5 side by side); D104(a) (12 px year ticks), (d) (the key along the foot), (f) (band labels above the plot, never inside a band; the before label raised; C4 taking C5's top margin); D106(a) (C4's margin, which C7 shares); D108(c)–(f) (the star, the hexagon, the band label's place, the symbol list) · **Decided by:** the owner, approving #593's plan (architect-reviewed, `ba` wording spec) with its seven decisions

**Context.** The owner's review of `/elections/majority` and `/elections/over-time` (2026-11-19) found C2 cramped after 1976 (its 13 popular-vote-window years cluster between 45% and 60%, and in 2000, 2004 and 2020 the circle, triangle and star overlapped), its majority line reading as a doubled stroke (the 1 px 50% gridline is drawn over the 2 px dashed shape, a `layer: "below"` shape sitting under the gridlines), C4 and C5 side by side when they share a year axis, long captions pushing the tables down, and one color meaning different things on different pages (`--chart-1` blue was electoral on C1 and C2, electors appointed on C4 and C7, and the total popular vote on C5).

**Decision.**
- **(a) One color per measure.** The positional `--chart-1/2/3` are renamed `--chart-ec` (electoral-vote-derived values: electoral share, electors appointed), `--chart-pv` (popular-vote-derived values: popular-vote share, total popular vote) and `--chart-hybrid` (the hybrid score), red, blue and purple, in all three palette blocks (light `#c62f2f`, `#1f7fd6`, `#6a2c9e`; dark `#e8605a`, `#3f86e3`, `#d7a6ec`). Each meets 3:1 on the page and on the band, and every pair stays at CIEDE2000 ≥ 10 unsimulated and under the three simulations (`TestChartColors`; worst pair 15.2 light, 13.2 dark: blue and purple, the pair a red-green reader confuses first). A trace names its measure's token (`charts.EC_COLOR`, `PV_COLOR`, `HYBRID_COLOR`), never one by position; `TEMPLATE`'s colorway is the three, a fallback no chart reaches. C1: electoral share red, popular-vote share blue. C2: circle red, triangle blue, crossbar purple. C3: red, since people per electoral vote is counted per elector. C4 and C7: red. C5: blue (`over_time.bar_trace` takes its color). The owner chose red and blue knowing they read as party colors; the glossary records that they are not, and no page names a color.
- **(b) C2 (amends D108(c), (d), (f)).** Height 560 px. The hybrid score is a short horizontal crossbar (`line-ew`, size 16, a 3 px stroke) on the connector: the mean of the other two shares, it sits at the connector's midpoint under policy (b) (D038, D084), and a unit test pins that. The popular-vote strip mark is a plain `asterisk` (3 px stroke), not `asterisk-open`, since an open symbol here means a missing value; the hybrid strip mark stays a pentagon. The value axis draws no gridlines of its own; the others (25%, 75%, 100%) are shapes from its ticks, drawn after the bands and before the majority line, so no gridline shows through the line's dashes and the 50% tick keeps its label. The caption calls the mark a "crossbar", since it already says "the dashed line" for the majority line.
- **(c) The key above the plot (amends D104(d)).** `components.TIME_SERIES_LEGEND` is `yref: "paper"`, `y: 1`, `yanchor: "bottom"`, so on C2, C4, C5 and C7 a reader meets the key before the marks; plotly.js pushes the top margin for it however many rows it wraps to.
- **(d) Band labels (amends D104(f), D108).** The band before the popular-vote window spans every year before it, so its label sits inside it at its top left, on two short lines that name no year (`C5_BEFORE_BAND`, `ba`'s wording, owner's choice over one line, which does not fit the band at 360 px; the year stays in the caption and the table). The band after the window can be one election wide, so its label stays above the plot at the band's right edge, raised over the key by `pv_bands`' `key_px`: one key row (`over_time.KEY_ROW_PX`) per entry the key shows, the most rows a horizontal key can wrap to (#593's review, scope ruling approved by the owner), counted on C5 from its marker labels and on C2 from its built traces; only then does the chart set a top margin, so a wide screen shows some empty room above the key while that band is drawn. The raise of the before label is gone. **Residual:** no recorded snapshot has an after band, so that placement is tested on doctored bodies only, and `KEY_ROW_PX` assumes a 24 px row (C2's 16 px crossbar is the tallest key symbol; #565/#566's re-check measures it). If a wider popular-vote window (#565, #566) narrows the before band, its label's fit is theirs to re-check.
- **(e) Year ticks at 14 px where they fit (amends D104(a)).** `YEAR_TICK_FONT_PX` is the template's 14 px, the value axis's size, on C2 and C7; `year_axis` takes `tick_px` for a chart whose ticks crowd. Measured in the browser, C4's and C5's ticks at 14 px sat 4 px apart at 360 px (the check's floor is 6 px), since their fixed left margin narrows the plot, so they keep 12 px (`YEAR_TICK_NARROW_PX`), the fallback the owner approved at the plan gate.
- **(f) C4 above C5 (amends D102, D103(c), D106(a)).** On `/elections/over-time` C4 and C5 are stacked in one column, not a `components.pair`, so one year reads down both. They share one fixed left and right margin (`OVER_TIME_MARGIN`, 112 px and 16 px, sized for C5's widest value tick and its axis title, and no wider, since at 360 px the before band's label needs every pixel of the band) with `yaxis.automargin` off, so their plots start and end at the same x; each keeps its own top margin, and C4 no longer copies C5's. The fixed margins are that page's, never `over_time.time_layout`'s, so C7 keeps its own width.
- **(g) Collapsed captions.** `components.chart` puts a chart's caption in a `details` closed on load, opened by `labels.CHART_CAPTION_SUMMARY`, with the table pointer after it, outside it and always shown, its own sentence. `collapsed=False` keeps C1's caption open: its bar-order sentence is its one cue apart from color, its key showing swatches only (WCAG 1.4.1). The summary takes the site's focus ring. The figure is named by its chart title (`aria-labelledby`), as its drawing is, since a closed caption leaves its text out of the figure's name (#593's review). A filter change on C3's or C7's page re-renders the page and closes a caption the reader opened (accepted). With the caption closed, C2's hybrid is still labeled the project's proposal on load by its key entry and its hover (D108(b)).

**Rationale.** A chart's colors and shapes are its vocabulary; one meaning per color across pages and one meaning per symbol across charts (D104(d)) let a reader carry what they learned on one page to the next. The crossbar shows the hybrid as what it is, a point between the other two shares. A shared year axis is read top to bottom. The captions are reference, and the key, now first, carries what a reader needs to read the marks.

**Action required.** D071(g) is re-measured on `/elections/majority` and `/elections/over-time` after deploy (owner deferral; #593 stays open until then). #582 (C10) and #550 (C6) inherit (a)–(c), and C6 scales the crossbar's stroke with its size.

## D110: The elections pages share one year filter, which narrows C2, C4 and C5; C5's value axis writes its numbers short; C2's crossbar is 10 px and drawn last, and its majority line is a key entry

**Date:** 2026-11-20
**Builds on:** D073, D092, D095, D099, D102, D105, D109 · **Amends:** D093(a) (a filter never narrows a chart: except C2, C4 and C5 on the elections pages); D096(b) (no filter reaches C2 or its table); D104(a) (the year axis built from served years, never from what a filter leaves; its fixed 40-year step), (e) and (g) (C4's and C5's value ticks in full); D105's note that the election pages' section links carry no filter (now: the elections pages' do); D107(a)–(c) (the subpages have no `query=`, their section links are unfiltered, C4 and C5 show every year); D108's majority-line label placement and its residual; D109(b) (the crossbar's size and the drawing order), (d) (the before band's label always inside its band) and (f) (`OVER_TIME_MARGIN` at 112 px); the glossary's rule that axis numbers are never shortened · **Decided by:** the owner, reviewing #594's charts (2026-11-20) and approving #596's plan (architect-reviewed, `ba` wording spec) with four decisions at its gate

**Context.** At 360 px the band before the popular-vote window took about 80% of C2's width, squeezing the 13 elections that show three measures into about 65 px, where 16 px crossbars touched their neighbors. C5's full-number ticks ("150,000,000") set a 112 px left margin shared with C4, about a third of a phone's width. The owner asked for the list's year filter on both chart pages, carried between all three pages, for C2's crossbar at 10 px, and for C5's ticks written "0, 50M, 100M, 150M".

**Decision.**
- **(a) One filter for the three elections pages (reverses D096(b); amends D093(a), D107(a)–(c)).** `/elections/majority` and `/elections/over-time` take `/elections`' year-range slider and popular-vote checkbox, with its keys (`year_from`, `year_to`, `pv`) and its one parser, `elections_view.parse_filters`, registered as each page's `query=`. The parser, the helpers, the controls (`filter_controls`, wording in `labels.YEARS_FILTER` and `labels.PV_ONLY_FILTER`), the empty note (`no_match`, `labels.NO_ELECTIONS_MATCH`), the popular-vote rule (`index_rule`, moved from the majority page, and `shows`) and the **one filter callback** live in `elections_view`: the three pages render the same three ids, so one callback serves each, and a page module would have made the others depend on its being imported. That registration is the shared module's one exception to "pure functions". The filters narrow C2, C4, C5, their tables and the tables' downloads (whose view URL names the filters); with none, every year shows. N1 is checked over every served year before the filters apply, so a filtered view never shows what the default view would refuse. The filters render inside each chart section, so a failed N1 shows only that section's unavailable sentence, and each page's `FILTER_SENTENCE` shows exactly when they do. A filter that leaves no year shows `NO_ELECTIONS_MATCH` in place of the charts and table; the page keeps its success marker. An old `?state=` key is dropped by the parser and still changes nothing on `/elections/over-time`.
- **(b) The section links carry the filters (amends D105's note, D107(b)).** Each elections page's section links carry the filters its render applied (`applied_search`), as a state's two pages carry the year range (D105). The canonical link stays query-free (D073, the owner's choice at the plan gate); `og:url` names the filtered view.
- **(c) The year axis follows the years shown (amends D104(a)).** `components.year_axis` is built from the years a chart shows. A span shorter than the full one takes the smallest step of 4, 8, 10, 20 or 40 years that writes at most five ticks, and no tick within a quarter step of either end, where a first tick at the plot's corner ran into the value axis's "0%" at 360 px (the e2e check on a filtered C2 found it). The bands follow the years shown, so with the popular-vote years alone none is drawn. The before band's label sits inside its band only when the band spans at least half of the axis (`over_time.BAND_INSIDE_SHARE`); a narrower band, which only a filter leaves, has its label above the plot at its left edge, raised over the key, and one label's room higher again when the after band's label is there too (amends D109(d)).
- **(d) C2 (amends D108, D109(b)).** The crossbar is 10 px (`_C2_HYBRID_PX`), a little wider than the 7 px circle and the 8 px triangle, and is drawn last, so neither can hide it; each keyed trace's `legendrank` keeps the key's order. The majority line is a dashed trace under every mark, named in the key by `labels.C2_MAJORITY_KEY` (the words of `C2_MAJORITY_LINE`, on two lines), not a label in the plot (the owner's choice at the plan gate): under a filter starting at 1976 or later the label sat among the triangles, and with one year it ran past the plot. That retires D108's residual and its tripwire test. The key counts one row per line of each entry when it raises a label above it. Each C2 trace carries a stable `uid`, which the e2e tests select by, since a filter changes the drawing order's positions. With no year shown inside the popular-vote window, C2's title, value axis and caption name the electoral share alone (`labels.C2_TITLE_NO_PV`, `labels.C2_VALUE_AXIS_NO_PV`), as C1's do (`ba` option B, the owner's choice).
- **(e) C5's short value ticks (amends the glossary's numbers-in-full rule and D104(g)).** C5's value axis writes d3's SI form with trailing zeros trimmed (`tickformat` `~s`: "0, 50M, 100M, 150M"); its hovers and its table keep full numbers, and its caption says what "50M" is (`labels.C5_SHORT_TICKS_NOTE`, the owner's choice), only when a bar is drawn. The exception is C5's registry row (`Chart.short_value_ticks`, checked a `bool` by `registry_problems` and pinned in `ISSUED`), which `components.chart` passes to `figure_problems` as a keyword-only `bool`; it admits exactly `~s` on `layout.yaxis` and nothing else, for no other chart. With no bar drawn (a span wholly before the window) C5's axis runs 0 to 1, where `~s` would write "200m", so it writes no value ticks at all. **Accepted residual:** the rule reads `tickformat`, never page-written `ticktext`, which is wording, as C1's and C3's row names are; no guard reads it for shortened numbers.
- **(f) The shared margin (amends D109(f)).** `OVER_TIME_MARGIN` is 72 px left and 16 px right: measured at 360 px under every filtered view, it leaves each axis title 9 px from the chart's edge (plotly.js places the title by the margin, with the axes' own margins off); an e2e check holds 8 px for every value tick and title of C4 and C5 under five views.

**Rationale.** A phone shows a fifth of C2's years at the width a reader needs to tell three marks apart; letting the reader choose the years, and keeping that choice across the three pages, answers that without giving up the all-years overview the default still draws. The filter, the controls and the callback are one piece of state shared by three pages, so they live in one module. The short ticks trade C5's full axis numbers, which its hover and table still give, for about 40 px of plot width on both charts.

**Action required.** D071(g) is re-measured on `/elections/majority` and `/elections/over-time` after deploy, once for #593 and #596 together (#593's re-measure was deferred to this change).

**Addendum (#596's review, round 1).** (a) is made true by reading, not by structure alone: each subpage builds every served year's cells and table row before the filters apply (`_leader_cells` and `_leader_row` on C2's page, `_all_states_points` and `_over_time_row` on C4 and C5's), so a row defect in a year a filter hides degrades the section exactly as the default view would. And since `index_rule` moved to `elections_view`, `/elections/over-time` checks the index's popular-vote window and flags as the page's, as `/elections/majority` did: a snapshot whose `has_popular_vote` disagrees with its coverage now degrades the whole over-time page too, where before it rendered. The acceptance criteria's "`og:url` and the canonical link" is read as `og:url` only, and "about 60 px" as the measured 72 px ((b) and (f), the owner's choices at the plan gate), recorded on #596.

**Addendum (#596's review, round 3).** (c)'s step rule, stated precisely: a shorter span takes the smallest of 4, 8, 10, 20 or 40 years that goes into the span of years shown at most five times, checked before the quarter-step end trim, so the axis writes at most five ticks; a smaller step might also fit once the trim drops ticks (1900–1924 takes 8 and draws 1904, 1912 and 1920, where 4 would draw five), and the rule does not look for it (the owner's choice: no change of tick choices in this PR). `test_a_short_span_still_names_its_ends` pins that case and `test_no_span_writes_more_than_five_ticks` checks the bound over every span the served years allow.

**Addendum (#596's acceptance gate).** The first addendum's list is narrowed: C4 and C5's page builds every served year's points (`_all_states_points`, which reads each allotment and total) before the filters apply, but not their table rows, since `_over_time_row` only wraps cells a point already holds and can refuse nothing (the mutation pass found the loop guarded nothing, and it was removed). C2's page still builds every leader's table row, since `_leader_row` reads the leader's `candidate`, which no cell does; `test_a_hidden_year_s_table_row_defect_degrades_the_filtered_view_too` pins it.

## D111: Each page section is one card: a top and a bottom rule with space around them, built by `components.card`, its edge decorative

**Date:** 2026-11-20
**Builds on:** D102, D103, D104, D110 · **Issue:** #567 (E14-S7, from the owner's dashboard review of 2026-11-17)

**Context.** A page's sections ran together: a heading, a chart, its table and the next section's heading shared one undifferentiated column. Sections had no element of their own: they were runs of sibling elements in each page's success `Div`.

**Decision.**
- **(a) What a card frames.** A *page section* is the run of a page's content that a section heading opens, or, on a page whose content has no section heading (the election states and per-capita pages, the state per-capita page, the candidate page, the majority and over-time pages, the States list), that whole run, named by the page's `H1`. Each page section is one card. A chart and its companion table share one card, and so do a pair and the table below it. So the election overview's one card holds two headed sections, the panel and National results: a pair's columns are never framed on their own (D103). The States list and home's "What it covers" are cards; home's two browse links are navigation and sit outside. The term is kept apart from the glossary's *section links*, the links between pages.
- **(b) What stays outside.** The page's `H1` and lede, the earlier-and-later bar (which has its own edge), the section links, the provenance footer (page chrome with its own `--rule` edge and `H2`, a deliberate exception to (a)'s heading rule), and the whole-page degraded and not-found states, which have no sections. A section's own unavailable or empty note (`PANEL_UNAVAILABLE`, `C7_UNAVAILABLE`, `C2_UNAVAILABLE`, `OVER_TIME_UNAVAILABLE`, `METRICS_UNAVAILABLE`, `no_match()`) sits in that section's card. A page's filters sit in the card of the section they narrow. A filter that narrows more than one card would sit above them, outside any card; no page has one (the state history's filters narrow T4 alone).
- **(c) The builder.** `components.card(children)` is the one way to build a `.card`: a plain `div` with no id, role, landmark, accessible name or tab stop, so it adds nothing to the accessibility tree and leaves reading and tab order unchanged. Unlike a `<section>` with `aria-labelledby`, it needs no new ids or names: seven cards are opened by no section heading (five hold no `H2` at all; the majority and over-time cards hold only their table's, further down), and two hold two: the election overview's (the panel's and National results' headings) and the state history's C7 card (C7's heading and its table's). It refuses a card in a card, and `components.pair` refuses a card in either column, both with `ValueError` (D103(d)'s residual applies to both). `pair` uses the walk it already had; `card`'s own walk reads each node's class directly and does not descend into a table or its scroll box, where no card can be, so a card around a long table costs no per-cell walk. It also refuses a single component passed as its children (`TypeError`), which would otherwise iterate as its descendants' ids. `test_only_components_builds_a_card` is the pair lint (D103(b)) for another class name, reading the same shapes and missing the same ones; the class's constant is private (`_CARD_CLASS`), so no page can import it round the lint.
- **(d) What a card draws.** `.card { border-block: 1px solid var(--card-edge); padding-block: 0 1rem; margin-block: 2rem }`, at every width, outside the 76rem block, with no new breakpoint. **No side edge and no side padding** (the owner's choice at the plan gate, "let's give the dropping sides a try"): a card costs no width, so the tables sized to fit about 1280 px (#544, #545, #553) and the time-series charts measured at 360 px (D104, D110(f)) keep exactly their space. The full four-sided card with a side inset was the plan's first form; switching to it needs each table's slack at 1280 px and each chart's at 360 px measured first (#567's architect review, B2 and I2). No top padding: a card's first child's own top margin sets the space under the top rule. That is 1.75rem for a section heading, or a pair's own `margin-block` from 76rem, so D102(b)'s pair spacing holds inside a card at every width; 1rem for a `.filters` box (the election states, state per-capita, candidate, majority and over-time cards); and on the election per-capita card, whose first child `figure.chart` has no margin, the chart title's paragraph margin (1em), which collapses through the figure. The States list (`ul`, margin 0) is the one first child that would otherwise touch the rule, so it takes 1rem. The e2e suite holds every card's inset at 12 px or more, so a change to any of these margins that brings content against the rule fails there. No rule names `.pair`, `.filter-row` or `.filter-own-row` outside the 76rem block, which `test_neither_piece_applies_below_the_breakpoint` requires.
- **(e) The edge is decorative.** `--card-edge` (light `#c4c4c4`, 1.74:1 on `#fff`; dark `#474747`, 2.02:1 on `#121212`) is below WCAG 1.4.11's 3:1 by design. The space around a card is what separates the sections, so the edge is never the only cue. It is stronger than `--rule` (the table rules inside a card) so the two read apart. The header records the exemption ("decorative, exempt from 3:1"), and `DECORATIVE` in `test_dashboard_theme.py` must equal the set of tokens the header marks that way (`--chart-grid` and `--card-edge`), each held below 3:1. The claim is measured: `test_dashboard_e2e_cards.py`, on every carded page at 360, 390, 1100, 1280 and 1850 px, holds each card at least 24 px from what is before and after it and at least 12 px between its rules and what it holds, and the space into a card larger than any gap between the things inside it.
- **(f) Forced colors.** A solid border is forced to a system color, so the rules stay visible; the e2e suite holds them solid, at least 1 px and at 3:1 against the backdrop in both forced palettes. No forced-colors rule is added.

**Rationale.** The smallest change that frames each section is one wrapper at each page's existing assembly site, moving and reordering nothing. A plain `div` frames visually without adding landmarks a screen reader would have to wade through. Dropping the side edge trades a closed box for top and bottom rules, and buys a card that costs no width, which no table or chart then has to be re-measured for. A future page with two headed sections gives each its own card unless they form a pair.

**Action required.** None. The owner judges the top-and-bottom form on the live dashboard; (d) records how to switch to the four-sided form.

## D112: Headline figures beyond `/elections`: counts of a served flag, a select kind, and the row set each page's figures cover

**Date:** 2026-11-21
**Amends:** D097(a) (a fourth kind, *select*; the reconcile clause, for the candidate year count only), D097(d) (the row set, per page, in (g)), D097(e) (how a count names its window, in (b)) · **Builds on:** D098, D106, D110, D111 · **Issue:** #569 (E9-S6, from the owner's dashboard review of 2026-11-17); split at its plan gate into this slice and #600, #601

**Context.** #569 carries #437's headline metrics (D097) to the elections subpages, a state's two pages and a candidate's page. Two of its figures choose one served value from many (first and latest, lowest and highest), which D097(a)'s count, sum and mean do not allow and D097(b)'s "formatting one served value" does not reach. Others needed rulings on which rows they cover and what they count. The owner approved every ruling below at #569's plan gate (2026-11-21), on the architect's review. This slice builds `/elections/majority`'s figures; #600 builds the over-time and state per-capita figures and #601 the state history and candidate figures, each under these rules, adding an addendum here if one changes.

**Decision.**
- **(a) A count of a served flag.** `metrics.flag_count` counts how many of the elections shown hold one value of a served boolean flag (`Metric.kind` `flag_count`, with `counted` the value), out of N, the elections whose flag is a value. Only a null is left out of N, and it is never counted as false (D097(a)). Any other value that is not a boolean makes that one figure read *Unrecognized value*, with no N or years; the page's other figures, charts and tables stay (D097(h)'s precedent). It is shown as two counts, "N of M", never a percentage. `metrics.KINDS` is the closed set of kinds, each computed by the module function of the same name.
- **(b) Naming a count's window.** A count names the earliest and latest years whose flag entered N, never the filter's bounds (D097(e)). A count read against the popular-vote window also shows, while it shows a number, a note naming that window from `coverage` (`pv_year_min`–`pv_year_max`), never a literal; with no year shown inside the window it reads *No figure* and names the window instead. This is how #569's "names its window from `coverage`" is met.
- **(c) `/elections/majority`.** Two counts over the years C2's table shows, following the shared year and popular-vote filters (D110): elections whose Electoral College leader had no majority (`ElectionSummary.ec_determinative` false, never a share compared with one half), and elections in which a different candidate won the popular vote (`ElectionSummary.pv_flip` true). They sit in C2's card after the filters and before the chart (D111(b)). They read the same checked N1 rows as C2 (D097(c)), so a failed or malformed N1, or a flip C2's own check refuses, removes the section, counts included; the page keeps its heading, lede, section links and success marker. That is #569's "degrades only that page's figure" on this page.
- **(d) Select.** A fourth kind, D097(a) amended: the first, latest, lowest or highest value of one served field at one grain. It is taken over the rows shown that have a value, so under a year filter "first" is the first year shown, and the figure names the year or years. A null is never an extreme. A tie names every year that holds it. A span of one year shows one value, not two. The figure states N, the years with a value. Its values are formatted by the same `labels` function as the companion table's cell, so the two cannot disagree. It never shows a difference, ratio or percentage change. `coverage` supplies only a popular-vote window note, never the first year.
- **(e) A state's history.** "Took part" counts the years with a non-zero allotment, from `pages/state.py`'s `electors()` collapse (one `state_electoral_votes` per year, which already degrades C7 on a disagreement), never a second equality check; a zero-allotment year is not counted. The candidate who took office is the year's one row with `took_office` true; no such row or two make that figure unrecognized, and a null is never read as false. A year counts toward "electors went to the candidate who took office" when that row's cast `electoral_votes` is above 0: cast, not counted, since it describes what the electors did; a split delegation counts if any cast vote went to that candidate. Shown as "N of M", M being the years counted as taken part. Whether a year the state took part in can lack a row for that candidate is confirmed against the API by #601 before it builds the figure, and recorded in an addendum.
- **(f) A candidate's totals.** The years with electoral votes, and the sum of the per-year `national_electoral_votes` and of `national_electoral_votes_counted`, each one value per year checked equal across that year's rows (D098's pattern), never a sum of state `electoral_votes` (D097(j)). D097(a)'s reconcile clause is amended for the year count alone: reconciling it at render to the candidate index's `years` would need a second `view.get` of an index the render already read (D097(i)), so a test asserts it against the recorded index instead.
- **(g) Row sets, D097(d) amended.** The majority and over-time figures follow the shared year and popular-vote filters (D110); the state per-capita figures follow that page's year range; a candidate's figures follow the year choice and never `state` (national totals); a state history's figures are unfiltered and sit in C7's card, reconciling to C7's unfiltered companion table (D106), since a candidate or popular-vote-status filter would make "took part" misleading. Each set is a function of the parsed query, so `og:url` reopens the same figures.

**Rationale.** A count of a flag is the smallest figure that answers "how often", and a null that lowers N rather than counting as "no" keeps it honest about what the dataset holds. Selecting a served value with its year shows the value exactly as the table does, recomputing nothing, but it is a different operation from a count, sum or mean, so it is named rather than read into (b). Recording every ruling here, before the slices that build them, keeps the three PRs on one rule.

**Action required.** #600 and #601 build their figures under (d)–(g), with an addendum here for anything they rule further (#601's density check under (e) first).

**Amendment (#602's code review, 2026-11-21, owner-approved).** (a) now reads: a null or a blank (`labels.is_blank`, the dashboard's one rule of what is null) is left out of N, and neither is ever counted as false (D097(a)); any other value that is not a boolean makes that one figure read *Unrecognized value*, with no N or years; the page's other figures, charts and tables stay (D097(h)'s precedent). So a figure classifies each row as its companion table's cell does. (b) adds: the note says the count includes only elections with a popular-vote winner in this dataset; it does not say the counted years lie inside the window, since the count reads every year whose flag is a value. Refusing a popular-vote winner outside the window in C2's validation is #603.

## D113: Chart C10, a state's total popular vote, in its own card below C7; its total is read only from rows that carry one; C5's figure shared; short ticks and one margin with C7

**Date:** 2026-11-21
**Amends:** D106(b) (C5's figure no longer stays on `/elections`: its core moves to the shared `over_time.py`), D110(e) (short value ticks: C5 and now C10), D111(c) (the state history's card count: three, not two); narrows D077/D098's null counting for one field, `state_popular_total` on `/v1/states/{usps}` (b) · **Builds on:** D091, D093(a), D095(f), D096(d), D100(c)(d), D104, D106, D109 · **Issue:** #582 (E9, filed at #562's plan gate)

**Context.** #562 retired C5's one-state mode, the only view of a state's total popular vote per election. #582 puts it on the state history page, read from `/v1/states/{usps}`, the response T4 and C7 already read (no new fill, D070(c)). The issue left the form to the plan, from (A) a chart of its own, (B) a pair with C7, or (C) C7 extended. Its one-value rule ("a null beside a figure is two values") was checked at plan time against the recorded `/v1/states/GA`, and it fails on served data: `EcPvRow.state_popular_total` is a joined field, documented as "None if no PV", so it is null on a candidate row with no popular-vote record in the state (GA 1976 Reagan, 1988 Bentsen, 2004 Edwards, five rows in 2016) beside the figure on the others. Read literally, the rule would degrade C10 on the live page.

**Decision.**
- **(a) Form (A).** C10 is a chart of its own, in its own card directly below C7's, with its own companion table `state-popular-total` (`year`, `state_popular_total`, `pv_status`; CSV extra `state_usps`). Only this form lets a popular-vote fault degrade C10 while C7 keeps its chart *and* its table, which a table shared with C7 (A′, B) cannot. (C) needs a second axis across a 3–55 against ~17.5M scale gap and would couple the two charts' degrades. Stacked, not paired, after D109.
- **(b) The one-value rule for `state_popular_total`.** A year's rows are read for their total except a row whose `popular_votes` and `state_popular_total` are both `None` (strict `is None`; a blank or NaN is read, never skipped); every total read must be one value (`over_time.same`), so two figures, or a row with a candidate figure and a null total beside a figure, still refuse. A year where every row is skipped reads a null total, whose cell names the cause from `pv_status`. This narrows D077/D098's "a null beside a figure is two values" for this one joined field on this one endpoint, because the field's own documented meaning makes such a null carry no state total. No API change.
- **(c) What degrades what.** A `state_popular_total` disagreement degrades C10 alone; a `state_electoral_votes` disagreement degrades C7 alone. A `pv_status` disagreement, a field both charts read, degrades both (`_per_year` in `pages/state.py` holds that shared check once). T4, its filters and the page's success marker stay in every case.
  - **(c), location updated (#640, D120):** that shared check is now `state_view.per_year`, which C7's collapse (`state_view.electors`) and the page's C10 collapse (`popular_totals`) both call; `pages/state.py` defines no `_per_year`.
- **(d) C5's figure is shared.** `over_time.total_figure` draws the total popular vote for C5 (all states) and C10 (one state), parameterized by a `TotalChart` constant per chart (series name, marker labels, symbols, year-tick size); `_c5_figure` stays as a thin wrapper on its page, and C5's output is unchanged. `point_hover`'s one-state total form is C10's.
- **(e) C10's value axis writes its numbers short**, as C5's does (its `CHARTS` row sets `short_value_ticks`), with no value ticks when no bar is drawn, and its caption says so (`C10_SHORT_TICKS_NOTE`). D110(e)'s "for no other chart" now reads "for C5 and C10".
- **(f) One margin with C7.** C7 and C10 share one fixed left and right margin (`over_time.STATE_MARGIN`, as D109 did for C4 and C5), C10 takes C7's year-tick size, and neither value axis pushes its own margin, so their plots line up down the page.

**Rationale.** (b) follows the field's documented meaning, not convenience: the rows skipped are exactly those the API defines as carrying no state total, and every row that carries a total is still compared. (a) and (c) keep AC5's isolation clean. (d)–(f) reuse C5's figure and D109's alignment rather than a second copy.

**Action required.** None beyond #582. A `ba` follow-up may clarify the `EcPvRow.state_popular_total` description ("null where this candidate has no popular-vote record in this state"); #379 already holds that description's wording.

**Amendment (#605's code review, round 1, 2026-11-21, owner-approved on the architect's scope ruling).**
- (b) now reads: a row is skipped only when its `popular_votes` and `state_popular_total` are both `None`; **every other row must carry a non-null total**, and all of them must be one value. A candidate figure with a null total contradicts the premise (b) rests on and refuses, alone in its year or not. Before this amendment, a year whose only row read had a figure and a null total read a null total. The premise was checked against the live `GET /v1/states/GA` on 2026-11-21 and matched the recording. #606 tracks serving the total on every row, which would retire the skip.
- (c) now reads: a fault in what both charts read degrades both: a year's `pv_status`, a year missing after the state's first (`over_time.state_series`), or a served name with no text. A fault in `state_electoral_votes` degrades C7 alone. A fault in `state_popular_total`, or in the popular-vote window (checked through `query.year_span`, as on C2 and C5), degrades C10 alone. As first written, (c) named only `pv_status` as degrading both.
- **Key.** C10's key has one entry for both of its null-total cells. `NOT_IN_DATASET` maps to `C5_NO_TOTAL`, drawn as the open circle, so the open circle keeps one meaning ("no figure in this dataset") across C4, C5, C7 and C10, and on `/state/<usps>`. `C10_SYMBOLS` equals C5's. Each table cell and hover still names its own case.
- **Not adopted:**
  - One builder for C7's and C10's sections (KISS: about ten parameters).
  - Moving the skip rule into the API in this change; that is #606.
- **Qualification of (c) (#605's code review, round 2, owner-approved).** "Alone" holds only for a fault T4 does not also read. T4 shows the allotment and compares each year with the popular-vote window. A row missing `state_electoral_votes`, or a window T4 cannot compare (a string or a null bound), degrades the whole page, as any fault in what T4 shows does (`test_a_row_without_the_allotment`, `test_a_window_t4_cannot_compare_degrades_the_page`).

## D114: Addendum to D112 — the select kind as built, one per-page shape for headline figures, and where #600's figures sit and degrade

**Date:** 2026-11-22
**Amends:** D112(d) (the tie, the unrecognized rule, the one-year rendering), D097(f) ("numbers only": a select carries its value's table cell) · **Builds on:** D097, D110, D111, D112 · **Issue:** #600 (#569 slice A); architect review on #600 (issue comment 7076743254); owner decisions at #600's plan gate (2026-11-22)

**Context.** #600 builds D112(d)'s select on `/elections/over-time` (the earliest and latest electors appointed and total popular vote) and `/state/<usps>/per-capita` (the state's lowest and highest people per electoral vote), and carries two follow-ups from #602's review: one builder for a figure's label and value (cr.7), and one per-page shape for every page with figures (cr.9). D112 is not the latest entry, so what this slice rules is recorded here.

**Decision.**
- **(a) The select.** `metrics.select` takes `(year, value, cell)` triples, `cell` being the companion table's own string for the value, and returns a `Selection` that can be built only as values (N, `first` and `latest` as `(year, cell)`, `lowest` and `highest` as `(cell, years)`), no value, or unrecognized. A null or blank is left out and is never an extreme. A value `labels.finite` refuses, **or one whose own cell reads *Unrecognized value*** (a float allotment, a ratio of zero or less), makes the whole selection unrecognized, so both figures of one field read it, with no N or years. This widens D097(f)'s "numbers only" by the cell, which is what makes figure and table unable to disagree.
- **(b) Ties by the cell (owner).** The extreme is chosen by value, then every year whose cell equals the chosen year's cell is named. D112(d)'s "a tie names every year that holds it" is read against what the table shows, so the figure never names one of two years whose cells are equal.
- **(c) One year.** Both entries of a pair, and their ids, stay (D097(g)); the first shows the value with its year and "the only election shown with a figure", the second names the first (`labels.METRIC_SELECT_SAME`), so one value shows, not two (D112(d)).
- **(d) Per-metric properties live on the metric.** `Metric` gains `pick` (set exactly on a select, one of `metrics.PICKS`) and `reads_pv_window` (exactly `pv_margin_mean`, `pv_flip_count`, `pv_total_first`, `pv_total_latest`). A count's and a select's wording for every value null is `labels.METRIC_NO_FIGURE`, keyed by exactly the `flag_count` and `select` keys; a mean words its own. Each page keeps one per-key table, `METRIC_IDS` (key → stable DOM id, in display order), the cross-page contract `TestMetricLabels` reads (cr.9). `METRIC_NO_COUNT_PV_YEARS` is renamed `METRIC_NO_FIGURE_PV_YEARS`, its text unchanged, since counts and selects share it.
- **(e) One builder.** `components.metric_entry` builds every figure's `dt` and `dd` on `/elections`, `/elections/majority` and the two pages here, the value in its `metric-value` span where text follows, the `dd` through `labels.cell` (cr.7).
- **(f) Over-time.** The four figures sit in the charts' card after the filters and before C4 (D111(b)), over the years the shared filters show (D110, D112(g)), in `elections-over-time-metrics`. They read the same checked N1 points as C4 and C5, so a failed or malformed N1 removes them with the section (D112(c)'s precedent), and when the filters leave no year *No elections match* shows and no figure does. With no year shown inside the popular-vote window the total popular vote figures read `METRIC_NO_FIGURE_PV_YEARS` (D112(b) by analogy, owner); while one shows a number, `METRIC_PV_TOTAL_WINDOW_NOTE` names the window from `coverage`.
- **(g) Per-capita.** The two figures sit in the page's card after the year control and before the count line, over T7's shown rows (D112(g)), in `state-per-capita-metrics`; T7's cells are worded once per row and read by both. The page's one read is the figures' only input, so "a failed read degrades only the figure" (#569) is met as the only degrade there is: a failed read degrades the page, a value no figure can show makes both figures unrecognized and keeps T7. A year range holding no election for the state reads `METRIC_NO_FIGURE_NO_ELECTIONS`; every value null, its key's `METRIC_NO_FIGURE`.

**Rationale.** Carrying the cell into the select is the smallest change that makes D112(d)'s "formatted by the same function as the table" a property of the code rather than of each page, and it settles both the unrecognized case and the tie against what a reader can see. Keeping per-metric facts on the metric leaves a page nothing to keep in step but its ids.

**Amendment (#609's code review, 2026-11-22, owner-approved on the architect's scope ruling).** (a) adds: a null or blank is left out whatever its cell says, including a cell that reads *Unrecognized value* (an unknown cause code on a null figure): that cell names why the value is missing, not a value, and N counts only years with one, as `mean` and `flag_count` already leave a null out whatever its cause; so the cell clause reaches only a non-blank value. (g) adds: a per-capita body naming a year twice is malformed, and the page refuses it in its render with `TypeError`, so the whole page degrades (a malformed body is read as a failed read, as C3's page treats a state named twice); `state_view.rows` does not refuse it, since T4 holds many rows per year, and `Selection`'s refusal of a repeated tie year stays as the backstop for a caller bug. Deferred: moving the pages' in-handler `TypeError` for a misconfigured figure off the degraded state (#610; `TestMetricLabels.test_each_page_names_only_the_kinds_it_computes` (`tests/unit/test_dashboard_elections.py`) now pins each page's `METRIC_IDS` to the kinds it computes, with the `pick` and `counted` pins beside it, so it cannot fire in shipped code), and one shared window check for the three metric wording functions (#611).

## D115: Addendum to D112 — the state history's and a candidate's headline figures: a derived flag, the sum kind, and where they sit and degrade

**Date:** 2026-11-22
**Amends:** D112(a) (a count of a flag the page derives), D114(d) (`METRIC_NO_FIGURE` also keyed by the sum keys), D097(a) (a fifth kind, *sum*, as D097's "sum" names it) · **Builds on:** D097, D098, D106, D112(e)–(g), D114 · **Issue:** #601 (#569 slice B); architect review on #601 (issue comment 7080070011); owner decisions at #601's plan gate (2026-11-22)

**Context.** #601 builds D112(e)'s two figures on `/state/<usps>` and D112(f)'s three on `/candidate/<slug>`. D112(e) asked for a density check against the API before the took-office figure is built, to be recorded here; the review raised where each figure's checks live and how each degrades.

**Decision.**
- **(a) The density check (D112(e)).** On the live API (snapshot `b09807f…`, 2026-11-22), for all 51 states: every state-year with an allotment above 0 (2,190) has exactly one row with `took_office` true and none with it null; 14 state-years have an allotment of 0; 33 are split delegations (Maine and Nebraska 2008–2024, New York 1824 and 1828, Texas 2016 among them), each counting under D112(e). Nationally, cast and counted differ only for Grant 1872 (300, 286), Seymour 1868 (80, 71) and Greeley 1872 (3, 0), and no candidate-year has 0 or null `national_electoral_votes`.
- **(b) A count of a derived flag (D112(a) amended).** `state_took_office_count` is a `flag_count` over one flag per year the page derives, not a served flag: in each year the state appointed electors, the one row with `took_office` true picks the candidate, and that row's cast `electoral_votes` decides, above 0 true and 0 false. A null or blank vote is left out of N, as D112(a) leaves a null flag out, so N may be smaller than the elections count. No such row, two, a row whose `took_office` is null, missing or not a bool, or a took-office vote that is not an `int` at or above 0 makes this figure alone unrecognized (the page passes `metrics.UNRECOGNIZED_COUNT`; no sentinel). Its `Source` is `EcPvRow.took_office`, the field that picks the row.
- **(c) "Appointed electors".** D112(e)'s "took part" is, in reader text, "appointed electors": a year whose allotment, from `electors()`'s collapse, is an `int` (never a `bool`) above 0. Any allotment that is not an `int` at or above 0 makes both state figures unrecognized while C7 stays. A note under the figures names the years with an allotment of 0 (owner), so GA's 50 beside C7's 51 years is explained.
- **(d) The sum kind.** `metrics.sum` (`Metric.kind` `sum`; `KINDS` gains it) takes one `(year, value)` pair per year and returns a `Total` that can be built only as a total (an `int` at or above 0, N, first and last), no figure, or unrecognized. A null or blank among the years reads no figure (D097); a value that is not an `int` at or above 0 reads unrecognized and wins over a null. Zero is a value. The function shadows the builtin in `metrics.py`, which never calls it.
- **(e) The per-year check lives in the page.** `metrics` imports only `labels` (D097(f)), so the one-value-per-year check of the candidate's national fields is the page's (`pages/candidate.py` `_per_year`, through `over_time.same`, D098's pattern), per field and per year: a disagreement, a null beside a value, or a row without the field makes that total alone unrecognized; a year null on every row passes its null, so that total reads no figure.
- **(f) A count's source.** A `count`'s `Source` names the field that decides which rows it counts: `state_electoral_votes` for the state's elections, `year` (the grain key, as for `elections_shown`) for the candidate's.
- **(g) Where they sit and degrade.** The state figures sit in C7's card after its heading and before the chart (`state-history-metrics`), unfiltered (D112(g)). C7's collapse is their input and stays inside C7's `try`, so a collapse fault removes C7 and the figures together (D112(c)'s precedent); everything else they read is computed outside that `try` and raises nothing, so no fault only they can see removes C7. The candidate figures sit in T5's card after the controls and before the count line (`candidate-metrics`), over the candidate's rows under the year choice alone, never T5's shown rows; a note says they cover every state while the State filter is applied (owner). A year choice outside the candidate's years falls back to every year, as T5 does, so `og:url` reopens the same figures.
- **(h) The year count reconciles in tests only** (D112(f)): `TestCandidateFigures.test_the_count_reconciles_to_the_candidate_index` (`tests/unit/test_dashboard_candidate.py`) checks it against the recorded index's `years`. Cast and counted are shown apart on a doctored body whose values are N1's recorded Grant 1872 figures (`test_cast_and_counted_differ_as_n1_serves_them`), since the recordings share one snapshot older than the live one.
- **(i) `METRIC_NO_FIGURE`** is keyed by the flag-count, select and sum keys (D114(d) amended); a plain count's no-figure wording is a constant of its own.

**Rationale.** A flag the page derives from two served fields is still a count of years, and naming it here keeps D112(a)'s rule (a null is never a "no") on it. Keeping the per-year check in the page keeps `metrics` free of page knowledge, and checking per field keeps one bad field from hiding a good total. Building the state figures outside C7's `try` is what makes "degrades only that figure" true on that page.

**Amendment (#612's code review, 2026-11-22, owner-approved on the architect's scope ruling).** (e) adds: a null and a blank are one null (`labels.is_blank`, the dashboard's rule of what is null, D112(a) as amended), so `_per_year` reads a blank as `None` before `over_time.same`; a year whose rows hold a null on one and a blank on another holds one null and its total reads no figure, while a null or blank beside a value still disagrees (owner, option A). This is a figure rule; C7's and C10's collapses keep their strict comparison (D113(b)). `labels.metric_elections` takes the years, not their count and bounds (owner), so no page derives them. (f) adds: means and sums read their field from `METRICS`; a count's or flag count's `Source` records the field that selects its rows, and the state page reads its own fields, never through a metric entry (architect: C7's collapse must not depend on one). Deferred: the state page checks a figure's kind only after an unreadable allotment has short-circuited both figures, so its in-handler `TypeError` runs only on clean data; it cannot fire in shipped code (`TestMetricLabels.test_each_page_names_only_the_kinds_it_computes` pins `pages.state` and `pages.candidate`), and moving it is #610's, whose scope now names both pages.

**Amendment (#612's code review, round 2, 2026-11-22, owner-approved on the architect's scope ruling).** The previous amendment's "`labels.metric_elections` takes the years, not their count and bounds" is replaced: `labels.metric_elections(n, years, no_figure)` takes the count, which each page computes as `metrics.count` over the distinct years (D097: `metrics` is the one module that computes a summary, and each kind is computed by its function of the same name, D112(a)), and the years only for their earliest and latest, so `labels` words the figure and computes nothing, and no page derives the bounds. `TestStateFigures.test_the_count_is_metrics_count` and `TestCandidateFigures.test_the_count_is_metrics_count` pin it.

## D116: Chart C9 and T1's N1 columns on `/elections`: a page-only column, C9 narrowed with T1, no bar text, the recipients' reconciliation, two degradation tiers

**Date:** 2026-11-23
**Amends:** D075 (a table may show page-only columns its download leaves out), D093(a) via D110(a) (C9 joins the charts the elections pages' year filters narrow) · **Builds on:** D091, D095(f), D096(d), D097(c), D104(c), D110 · **Issue:** #563; architect review on #563 (issue comment); owner decisions at #563's plan gate, 2026-11-22

**Context.** #563 adds chart C9, how many candidates received electoral votes in each election, above T1 on `/elections`, and extends T1 with N1's two #570 fields (`electoral_votes_outside_top_two`, `electors_without_a_counted_vote`), the electoral and popular-vote margins, and who received electoral votes. The last is several served values per year with no public field name, while every `LABELS` key and every CSV header must be one. The issue predates D110, which narrows every chart on the elections pages with their year filters, and D104(c), which puts no text on a time-series mark.

**Decision.**
- **(a) A page-only column (D075 amended).** `components.table(..., page_only=((header, sources), ...))` appends columns after the served fields that the table shows and its download leaves out: each header is the page's text with the marker class `components.PAGE_ONLY_CLASS` and, as its tooltip, the served fields it is built from; `render_row` writes their cells last; the CSV is built from `fields` and `extra` alone, and a table note says what the download leaves out and where it is (`RECIPIENTS_DOWNLOAD_NOTE`). The column-name list names it from the same pair (`labels.glossary(..., page_only=)`). `link_problems` in the export tests accepts page-only headers only at the end of the row and checks the download's header against the others. T1's Recipients column is the first; the rule is reusable.
- **(b) C9 narrows with T1 (D110).** C9 joins C2, C4 and C5: its bars are the distinct years T1 shows, on `components.year_axis` over them. AC4's "the list's filters never change C9" is read through D110. A filter leaving no year shows T1's empty note and no chart.
- **(c) No bar text (D104(c)).** The issue's "each bar's text label is T1's cell" is superseded: the count is in the hover, with the year and the year's Recipients cell, its names escaped (D091).
- **(d) The recipients and their reconciliation.** `elections_view.n1_recipients` is the one check of N1's `data` rows C9 and the Recipients cell read: every row's year served, its name has text, cast an `int` above 0, counted an `int` from 0 to cast (`bool` refused); then every index row's `candidate_count` an `int` equal to its year's number of rows. It runs over every served year before the filters apply. C9's height is the served `candidate_count`, never a count the dashboard makes; after this check it is always a figure, so C9 has no labeled-marker branch.
- **(e) Two degradation tiers.** An index defect degrades the whole page, as before. N1 unread, `n1_items` failing or an item lacking one of T1's four N1 fields (tier 1): every N1 cell reads `T1_N1_UNAVAILABLE_CELL`, C9 shows `labels.C9_UNAVAILABLE`, and `T1_N1_UNAVAILABLE_NOTE` leads T1's notes, which says the download's empty cells in those columns mean "not read"; each T1 row still carries the four N1 keys (`None`), so the download never raises. `n1_recipients` failing in any served year (tier 2): C9 and the Recipients cells only; the #570 fields and margins stay. `components.chart` is called outside the `try` (D095(f)).
- **(f) One margin cell function.** `election_view.margin_cells` builds the three margin cells for the election panel and T1's two, so they always agree for a year.

**Rationale.** A page-only column keeps every CSV header a public field (the rule the export and label tests pin) while letting the table show a composite the reader needs; naming the sources on the header keeps the column traceable to served data. Following D110 and D104(c) keeps C9 consistent with the charts beside it. Reconciling the recipient rows with the served count before drawing makes the bar and the hover agree by construction, and checking every served year, not just those shown, means a hidden defect cannot appear when a filter changes.

**Amendment (#627's code review, 2026-11-23, owner-approved on the architect's scope ruling).** (d) adds: a row with no votes cast is refused, never filtered out: the API counts every N1 row in `candidate_count` (both read the national roll-up), so such a row is a contract break, and AC2's "rows with cast votes above zero" is the offline oracle, equal to every row in the recording. Each `candidate_count` must also be at least 1, so no year reconciles to an empty bar. (e)'s tier 1 is replaced by: N1 unread, `n1_items` failing, the index's popular-vote window's bounds failing `query.year_span`, or any served year's item lacking a field T1's cells or `election_view.margin_cells` read (the four N1 fields and `hybrid_margin`), all read inside the one check over every served year before the filters; the tier comes from that check, never from a cell, so its note shows on an empty filter result too. A missing window bound stays the page's defect, as before #563, since T1's download preamble reads the window. (f) adds: `margin_cells` builds its cells over `election_view.MARGINS`.

**Amendment (#627's code review, round 2, 2026-11-23, owner-approved).** The previous amendment's "A missing window bound stays the page's defect, as before #563" held only where T1 has rows (its download preamble reads the window). `_n1_rows` now reads both bounds before tier 1's check, so a missing bound degrades the whole page in every view, the empty filter result included; only bounds that are present and fail `query.year_span` are tier 1.

## D117: One table for C7 and C10 on `/state/<usps>`, with C10 directly under C7; each chart's column degrades alone inside it

**Date:** 2026-11-23
**Amends:** D106(d) (placement: C7's table no longer follows C7 directly), D106(e) (C7's degrade no longer removes a table), D111(c) (the state history's card count: two, not three; one card holds C7, C10 and their table, with three H2s), D113(a) (form A′, one table, is now chosen, and the `state-popular-total` table and its columns are retired), D113(c) with both its amendments (what degrades what, restated below) · **Builds on:** D091, D093(a), D095(f), D096(d), D097(g), D115(g), D116(e) · **Issue:** #618; owner's ruling on #618 (issue comment, 2026-11-23); architect review on #618 (issue comment); owner decisions at #618's plan gate, 2026-11-23

**Context.** The owner's review of the state pages (2026-11-23) asked `/state/<usps>` to mirror `/elections/over-time`: C7, then C10 directly under it, then one companion table for both, in place of C7's and C10's own tables. D113(a) had kept them apart only so a popular-vote fault would degrade C10 while C7 kept its chart and its table. The owner ruled that the isolation be kept inside the one table.

**Decision.**
- **(a) One section, one table.** One card holds C7's heading, the headline figures (D115(g)), C7, C10's heading, C10, then the shared table's heading, the table and its column-name list. The table keeps C7's id, `state-electors`, and appends `state_popular_total` to its columns (`year`, `state_electoral_votes`, `pv_status`, `state_popular_total`; CSV extra `state_usps`); `CHARTS["C10"]` names it, as C4 and C5 share theirs. `state-popular-total`, `state-popular-total-glossary` and `state-popular-total-csv` are retired, never reused (D097(g)). `state-popular-total-unavailable`, C10's sentence, keeps the retired prefix and stays live: it is a different id, so leave it as is. No filter reaches the table (D093(a)); its view URL stays unfiltered.
- **(b) Two halves, one join.** Each chart is built in a `try` of its own (`_electors_part`, `_totals_part`), returning its collapsed records, points, figure and caption, or `None`. `components.chart` and the table are built after both (D095(f)). `merge` joins the halves on the year: both end in `over_time.state_series` over the same rows, so a year mismatch is a code fault and raises `ValueError`. Each column's cells are the ones its chart's hover writes (D091); the status column is C7's (both halves word it the same way, tested on every recording). The table build reads only what the halves checked, so no served value reaching it takes the page down (tested over every served kind in both fields).
- **(c) What degrades what** (replaces D113(c) as amended):
  - A fault only C10 reads (a total, or a popular-vote window `query.year_span` refuses where T4 can still compare it): `C10_UNAVAILABLE` in C10's place; the table's total column reads `labels.UNAVAILABLE_CELL` in every row, empty in the CSV, with `TOTALS_UNAVAILABLE_NOTE` first among its notes and no window note. C7, the figures, the electors and status columns, T4, its filters and the success marker stay.
  - A fault only C7 reads (an allotment): `C7_UNAVAILABLE` in C7's place, with no figures (they are built from C7's collapse, D115(g)); the electors column reads unavailable likewise, with `ELECTORS_UNAVAILABLE_NOTE` first. C10, its column, T4 and the page stay.
  - Both halves failed, for any cause (a year's `pv_status`, a year missing after the state's first, a name with no text, or two independent faults): both sentences, and `ELECTORS_TOTALS_TABLE_UNAVAILABLE` under the table's heading in place of the table. The code keys only on the two halves being `None`; it never classifies faults.
  - A fault T4 also reads (a row without the allotment, a window T4 cannot compare) degrades the whole page, unchanged from D113's round-2 qualification.
- **(d) Notes.** `C4_BASIS` and `C5_BASIS` always (they define headers that stay); the popular-vote window note only when C10's half was built; a degraded column's note first. The empty cells follow D116(e)'s precedent: the column stays in the file and its note says the cells were not read, overriding the preamble's general empty-cell line.
- **(e) Accepted leftover.** The file always carries `state_popular_total`, a popular-vote field, so its preamble writes "Popular votes cover …" from the window as served, even when C10's half refused that window. T4's and T1's preambles already do the same. Accepted rather than special-cased in the exporter (owner, #618's plan gate).
- **(f) One cell wording.** "Not available right now" moves from `pages/elections.py` (`T1_N1_UNAVAILABLE_CELL`) to `labels.UNAVAILABLE_CELL`, unchanged, so T1 and this table share it.

**Rationale.** One table is the owner's layout and matches `/elections/over-time`. Building each half in its own `try` and degrading a column rather than the table keeps D113(c)'s isolation: a fault one chart reads never removes what the other shows. Keying the both-failed case on two `None`s keeps the code from re-deriving fault classes the halves already decided.

**Action required.** #620 (the state page's year range) will filter this table: `FILTERED_TABLES["/state/<usps>"]` then lists `state-electors`, D093(a) changes for this page, and the two halves stay decided over every served year, before any filter, as D116's tiers are. #619 (T4 to its own subpage) makes this card the page's main section; the whole-page rule for a fault T4 reads, and the window line in this file's preamble, are to be re-decided there.

**Amendment (#629's code review, round 1, 2026-11-23, owner-approved on the architect's scope ruling).** (b) as first written ("the table build reads only what the halves checked, so no served value reaching it takes the page down") was false: the shared table's download preamble also reads the response's popular-vote window bounds, since `state_popular_total` is a popular-vote field, so a missing bound took the page down there while T4's empty view otherwise kept it. (b) now reads: the table build reads what the halves checked plus the response's provenance; `render` reads both popular-vote window bounds before either half (as `pages/elections.py` reads T1's, D116's round-2 amendment), so a **missing** bound degrades the whole page in every view, T4's empty result and the both-halves-failed case included; a bound that is present and fails `query.year_span` stays C10's alone ((c)), and the preamble still writes it as served ((e)). (c)'s "a popular-vote window `query.year_span` refuses" means a present window. The tests behind (b): `TestSharedTable.test_c7_s_and_c10_s_status_cells_agree_every_year` (the status column), `TestSharedTable.test_no_served_value_takes_the_page_down` (every served kind in either value field), and `TestC10Degraded.test_a_missing_window_bound_degrades_the_page_in_every_view`, `test_a_missing_bound_degrades_the_page_where_nothing_else_reads_it` and `test_a_malformed_window_with_t4_empty_degrades_c10_alone` (the window), all in `tests/unit/test_dashboard_state.py`. Unchanged and left to #619: a present null or string bound with T4 empty still degrades C10 alone, as on main. Not adopted here: one shared setup for the two halves (#630).

## D118: A state's results by election is a page of its own at `/state/<usps>/elections`; the history page reads no filter, and T4's two keys move there

**Date:** 2026-11-23
**Amends:** D105 (a state has three pages, not two; "Old links: no redirect" no longer holds for `candidate` and `pv_status`; the history page's section links carry no year range until #620), D117(b) as amended (the pv-window pre-read is kept, on a new rationale), D117(c) (no "where T4 can still compare it" qualifier; the T4 bullet moves to the results page), D111(c) (the state history's card count: one) · **Builds on:** D073, D075, D081, D092, D093(a), D097(g), D102, D111 · **Issue:** #619; architect review on #619 (issue comment, 2026-11-23); owner decisions at #619's plan gate, 2026-11-23

**Context.** The owner's review of the state pages (2026-11-23) asked to make the data visible and cut scrolling on `/state/<usps>`: T4, one row per candidate per election, was the longest element on the page, below the charts, figures and shared table. #559 had already moved T7 to `/state/<usps>/per-capita`, and #465 had split the election pages (D092).

**Decision.**
- **(a) The page.** T4 moves verbatim, with its three filters (year range, `candidate`, `pv_status`), its CSV and its column-name list, to `pages/state_results.py` at `/state/<usps>/elections`, registered with `order=1` so it sorts before the history page's greedy `<usps>` (the per-capita page keeps `order=0`; two literal suffixes cannot overlap, so their relative order is immaterial). It fills `/v1/states/{usps}`, the path the history page fills, so a visit after the history page makes no request and no fixture is new. It validates the code against the roster as the other state pages do, with its own not-found id, `state-results-not-found`, and the shared `STATE_NOT_FOUND_*` wording. Its name is "Results by election" (`labels.SECTION_RESULTS_BY_ELECTION`), the state's form of an election's "Results by state"; the suffix mirrors `/election/<year>/states`. Its CSV is `state-{usps}-by-election.csv` (D075).
- **(b) Retired ids.** T4's ids on the history page are retired, never reused (D097(g)): `state-history`, `state-history-csv`, `state-url`, `state-years`, `state-candidate` and `state-pv-status`. The results page's are `state-results`, `state-results-url`, `-years`, `-candidate`, `-pv-status`. `state-history-metrics` and `state-history-metrics-note` stay on the history page unchanged. An old fragment link `/state/GA#state-history` now lands at the history page's top, the same residual as D105's `#state-per-capita` and #496's.
- **(c) The history page reads no filter.** It declares no `query=` (a year-range-only parser on a page that applies no range would make `og:url` name a view the page does not open, D073, and would owe a filter sentence and a filtered table it does not have). `labels.C7_FILTERS_NOTE` is retired with the filters. Its section links carry no year range; links to it from the subpages carry the range they applied, which it ignores. Until #620 gives it a year control, the range no longer passes through the history page (per-capita → history → results loses it): D105's "both directions" is narrowed for that hop.
- **(d) Old links.** The history page declares `moved=(("candidate", "pv_status"), "/state/<usps>/elections")` (D092): a document request naming either key answers 302 to the results page, the year range riding along through its parser. The year keys are not moved: the section links write them on every state page's URL, and #620 gives them meaning on the history page. Two accepted residuals: an old year-only link (`/state/GA?year_from=1900`, which meant "T4 from 1900") now lands on the history page unfiltered; and `moved=` fires only when the roster, the page's validate source, is cached against the snapshot in memory (it is filled on a miss, not prefetched), so on a cold roster the history page serves with the key ignored, the residual `/elections`' path move already accepts.
- **(e) What degrades what.** The history page keeps reading both popular-vote window bounds in `render` before either chart's half, now because the shared table's download preamble reads both bounds outside both halves (D117(e)), not because of an empty T4: a missing bound degrades the whole history page, and #620's filtered empty table will keep that consistent. A present but malformed bound degrades C10 alone (D117(c), with no T4 qualifier). The results page checks the window once, up front, with `query.year_span`, as `labels.in_pv_window` requires, so a missing or malformed window degrades it in every view, the empty filtered one included: T4's cells read the window only on some rows, so without the check the outcome would depend on the filters. A fault only T4 reads (a missing `candidate_slug`, a row T4's cells cannot word) degrades the results page and no longer the history page.

**Rationale.** A page per table is the owner's layout and the pattern D092 and D105 set. Moving only the two keys T4 alone read keeps every URL the section links write from redirecting, and keeps the year range free for #620. Keeping the pre-read keeps one rule ("a missing bound is the page's") that the shared table's CSV already forces.

**Action required.** #620 (the history page's year range): re-add a year-range-only `query=` to the history page, which must drop the moved keys; add a `page_move` tripwire that a source page with its own `query=` drops every key it moves (mirroring `page_path_move`'s, deferred here because nothing can trip it until #620); put the range back on the history page's section links; and update `CHART_QUERIES` / `FILTERED_TABLES["/state/<usps>"]` for the shared table. #584 (shared section links) should take a per-section search.

**Guards.** (d) is pinned by `TestMovedStateFilters` and `TestMoveContract` (`tests/unit/test_dashboard_app.py`), the cold-roster residual by `TestMovedStateFilters.test_a_cold_roster_serves_the_history_with_the_key_ignored`, and in a browser by `test_an_old_filtered_history_link_lands_on_the_results_page` (`tests/e2e/test_dashboard_e2e_history.py`). (e)'s results-page rule is `TestPopularVoteWindow` (`tests/unit/test_dashboard_state_results.py`). D117's amendment and its qualification of (c) name three tests in `tests/unit/test_dashboard_state.py` that #619 renamed: `test_a_missing_window_bound_degrades_the_page_in_every_view` is now `test_a_missing_window_bound_degrades_the_whole_page`, `test_a_malformed_window_with_t4_empty_degrades_c10_alone` is now `test_a_present_malformed_bound_degrades_c10_alone`, and `test_a_window_t4_cannot_compare_degrades_the_page` is now `test_a_window_t4_cannot_compare_degrades_c10_here_and_t4_s_page`.

## D119: The state history narrows by year from the state's first election; C7, C10 and their table narrow together, the figures do not

**Date:** 2026-11-23
**Amends:** D093(a) and D106/D113 (C7 and C10 and their shared table are narrowed by a filter), D105 and D118(c) (the history page reads a year range again and its section links carry it; a range before the state's first election is no longer an honest empty result on this page), D112(g)/D115(g) (restated: the history's figures stay unfiltered beside a filter that narrows the charts) · **Builds on:** D092, D100, D104, D110, D111, D115(c), D117, D118 · **Issue:** #620; architect review on #620 (issue comment 7121330870); owner decisions at #620's plan gate, 2026-11-23

**Context.** The owner's review of the state pages (2026-11-23) asked that a state's history open at the state's first election rather than at the dataset's first year, and that one Years slider narrow both charts and their table, as D110's does on `/elections/over-time`. Before this, 27 of the 51 served states (the live 1824 roster names 24) opened on an axis starting at 1824 with nothing drawn until their first election. D118 left the history page with no `query=` and named the year range as this story's action.

**Decision.**
- **(a) A state's first election.** The first year of C7's collapse (`electors()`) whose allotment is an `int` (never a `bool`) above 0: D115(c)'s "appointed electors", the rule the elections count uses. One function, `first_election` in `pages/state.py`, which #621's figure reads too. On served data every state's first row is its first election (checked against the live API for all 51 states at #620's plan).
- **(b) The span and the range.** The page's span is the state's first election to the latest served year. Where C7's collapse cannot be read, or (never on served data) no year has electors, it starts at the state's first served row, where both collapses start; it depends on data only, never on whether a chart could be drawn. The page's one `query=` keeps `year_from`/`year_to` only (`query.parse_year_range`), so it drops D118(d)'s moved keys and their 302 is unchanged. A bound outside the span falls back to that end of it, per bound, as `og:url` is: a range wholly before the state's first election opens its whole history. This replaces, on this page only, D105's and #279's "a range before the state's first election is an honest empty result"; the results page keeps that rule. The slider's track is the state's span, so the slider's value is the selection and the callback never writes back a bound the reader did not move.
- **(c) What narrows.** Each collapse runs once per render, over the state's whole history. C7, C10 and their table draw only the records in the range, filtered in lockstep by one predicate, so the two halves keep the same years and `merge`'s join holds; each chart's axis is the years shown (D104). The headline figures read C7's whole collapse and are not narrowed (owner, plan gate; D112(g), D115(g)); while a narrower range than the span applies, `labels.METRIC_ALL_YEARS_NOTE` says so under them. The figures go with C7, as before.
- **(d) What renders.** The slider sits in a filters box at the top of the page's one card (D111), and the lede gains `FILTER_SENTENCE`, both only where at least one collapse could be read; with neither there is nothing to narrow, and the page shows the three unavailable sentences as before. A range holding no election (the slider moves a year at a time, so TX 1849–1851 does) shows `labels.STATE_NO_ELECTIONS_IN_RANGE` in place of both charts and the table, under the slider and the figures; the page keeps its success marker (D110(a)'s pattern). The caption sentence `labels.FIRST_ELECTION_START_NOTE` names the state's first election only when the chart starts there and it is after `coverage.year_min`; the four first-election notes it replaces are retired.
- **(e) What carries the range.** The section links and the CSV view URL carry the applied range in the normal form over the state's span (`state_view.year_search`), and `og:url` names it through the parser; one callback writes the normalized query to a page-local Location and reads no API. New ids `state-history-years` and `state-history-url`; D118(b)'s retired ids stay retired.
- **(f) No popular-vote checkbox** on this page (the issue's rationale: in a combined table it would hide years that still have elector data). The owner leaned toward one at the plan gate and chose to decide it as its own story, #632.
- **(g) `moved=` drops what it moves.** `app.page_move` now refuses a source page whose own `query=` keeps a key it moves (D118's action). Each key is probed with values from `MOVE_WITNESSES` (a USPS code, a slug and every closed `pv_status` and count-status value) that the target's parser keeps, and a key the target keeps under no witness also raises, so the probe is never vacuous; `page_path_move`'s `"GA"` probe would miss a key kept only as a slug or a closed value.

**Accepted residuals.** A history link carries its applied range in the history's normal form, so `?year_to=1900` from TX's history opens the results page from the dataset's first year: the same rows, since TX has none before 1848. A state whose first served row had an allotment of 0 or an unreadable one would have that row trimmed from the default view while the results page shows it; no served state has that shape, and an unreadable allotment also turns both figures to *Unrecognized value*. When both collapses fail, the section links still carry a requested range, clamped to the fallback span, though no slider shows.

**Rationale.** Opening at the first election removes the empty leading stretch that most state pages had, and one range for both charts and their table is the pattern D110 set for the national pair. Narrowing after the collapse keeps `state_series`' no-gap rule intact and lets the figures read the same collapse unfiltered, which `/states` (#623) must reconcile to. The state-span track is what keeps the slider's value equal to the selection.

**Action required.** #584 (shared section links) should take a per-section search, so the history can hand each subpage a range in that page's own normal form. #621 reads `first_election`.

**Guards.** (a) `TestFirstElection`; (b)–(d) `TestYearsFilter` (`test_both_charts_and_the_table_hold_the_same_years`, `test_georgia_s_narrowed_figures_are_the_default_s_with_a_note`, `test_a_zero_allotment_keeps_its_marker_and_row`, `test_a_range_wholly_before_texas_s_first_election_is_the_default`, `test_a_range_holding_no_election_shows_the_note`, `test_both_collapses_failed_shows_no_slider`, `test_a_c7_collapse_fault_starts_the_span_at_the_first_row`, `test_a_drawing_fault_does_not_move_the_span`, `test_the_start_sentence_shows_only_where_the_chart_starts_there`) and `TestStateFigures.test_a_filtered_url_renders_the_same_figures` (`tests/unit/test_dashboard_state.py`); (e) `TestCallback` there, and `CHART_QUERIES` / `FILTERED_TABLES` / `NARROWED_CHARTS` for `/state/<usps>` under `TestEveryChart` (`tests/unit/test_dashboard_export.py`); the filter sentence's states, `BREAKS["pages.state"]` (`tests/unit/test_dashboard_ledes.py`); (g) `TestMoveContract` (`test_a_source_page_that_still_reads_a_moved_key_fails_the_import`, `test_a_target_that_keeps_no_witness_of_a_key_fails_the_import`, `test_the_registered_moves_pass_the_check_on_their_own_parsers`) in `tests/unit/test_dashboard_app.py`. In a browser (`tests/e2e/test_dashboard_e2e_history.py`): `test_c7_and_c10_narrow_with_the_query`, `test_narrowed_c7_and_c10_are_readable_at_phone_width`, `test_the_years_slider_writes_the_url_and_back_and_forward_restore_it`, `test_the_chain_carries_the_range_from_the_history_page`, `test_a_range_holding_no_election_shows_the_note` and `test_the_years_slider_labels_keep_apart`.

**Amendment (#620's code review, round 1; architect scope ruling, owner decision 2026-11-23).**
- **(c), revised:** the figures go with C7's collapse: they show under C7's heading wherever it could be read, whether or not C7 could be drawn and whatever the range. This replaces "The figures go with C7, as before".
- **(d), extended:** the slider and the filter sentence show only where at least one collapse could be read **and the served state name has text**; a name with none fails both charts whatever the range, so it counts as neither collapse read, as before #620, and the span falls back to the first served row. What shows outside each chart's place (the slider, the filter sentence, the figures and the no-elections note) follows the collapses, never whether a chart was drawn, since a drawing reads the narrowed records and so could depend on the range. One flag, returned by the section builder, decides both the slider and the filter sentence.
- **(e), corrected:** `og:url` names the query as the page's parser keeps it (syntactic, as on every page), so a well-formed bound outside the state's span stays in `og:url` while the render applies that end of the span. The section links and the CSV view URL carry the range the render applied.
- **Accepted residuals, added:** `/state/TX?year_from=1840` (inside the dataset, before Texas's first election) shows `og:url` `?year_from=1840` while the render and its links carry the default; before #620 only an out-of-dataset year could do this. A slider can still show over no charts where C7's drawing fails for a range-dependent reason and C10's popular-vote window is malformed; never on served data.
- **Deferred:** the year-only filter's parser and `search_for`, duplicated with `pages/state_per_capita.py`, move to a `state_view` helper with #584 (noted there).
- **Guards, added:** `TestYearsFilter.test_a_blank_name_counts_as_neither_collapse_read`, `test_a_drawing_fault_moves_neither_the_span_nor_the_figures` (empty and non-empty ranges) and `test_texas_with_c7_s_collapse_unreadable_names_no_first_election` (`tests/unit/test_dashboard_state.py`); `TestMoveContract.test_every_witness_the_target_keeps_is_probed_not_only_the_first` and `test_a_source_keeping_the_key_under_another_value_fails_the_import` (`tests/unit/test_dashboard_app.py`). `test_a_blank_name_counts_as_neither_collapse_read` and `test_a_drawing_fault_moves_neither_the_span_nor_the_figures` replace `test_a_drawing_fault_does_not_move_the_span`, named in the Guards above, which no longer exists.

## D120: Addendum to D112 — three more state history figures: the change kind, a popular-vote count from `pv_status`, and one shared computation for the state page and the `/states` map

**Date:** 2026-11-24
**Amends:** D097(a) (a sixth kind, *change*), D112(d) (the difference rule), D114(d) and D115(i) (`METRIC_NO_FIGURE` keys), D115(b) (a second derived flag), D115(c) and (g) (an unreadable allotment covers every state figure), D119(a) (where `first_election` lives) · **Builds on:** D097, D112, D114, D115, D119 · **Issue:** #621 (from the owner's review of the state pages, 2026-11-23); architect review on #621 (issue comment 7125528860); owner rulings at #621's plan gate (issue comment 7126744728)

**Context.** #621 adds three headline figures on `/state/<usps>`: the state's first election in this dataset, in how many of its elections it held a popular vote to choose its electors, and the change in its electors from its first election to its latest. They are the source of truth for the `/states` map (#623): every map metric first appears on the state pages, and the map must reconcile to them. Two needed rulings, because D112(d) said a figure "never shows a difference", and D112(b) has a popular-vote count name the popular-vote window.

**Decision.**
- **(a) The change kind (D097(a) amended; owner, Q1(a)).** A sixth kind, `change`: the signed difference between the latest and the earliest values of one served integer field, over the years with a value. `metrics.change` takes `(year, value, cell)` triples and returns a `Change` that can be built only as a value (a signed `int`, zero allowed, with `first` and `latest` as `(year, cell)`, the first year earlier), no figure (fewer than two years with a value), or unrecognized. Which years have a value is `select`'s rule, through one private helper (`metrics._kept`), so the two never disagree; `change` also refuses a value that is not an `int` (a `bool`, a float), as `sum` does, so the difference is exact. It names both years and both values, which is how it meets D097(e); it has no N.
- **(b) D112(d) amended.** A select never shows a ratio or a percentage change; a difference is shown only through `change`.
- **(c) `METRIC_NO_FIGURE`** is keyed by the flag-count, select, sum and change keys (D114(d), D115(i) amended).
- **(d) The popular-vote count (D115(b) extended; owner, Q2(i), Q4).** `state_pv_elections_count` is a `flag_count` over a flag derived from the closed `pv_status`: true for `popular_vote`, false for `legislature_chosen`, over the years the state appointed electors in, so M is the elections count's N (unless a status is null). A null or blank is left out of N. A code outside `labels.PV_STATUS`, or `not_participating` in a year with electors appointed (which contradicts itself; on served data the 14 `not_participating` state-years are exactly the 14 zero allotments), makes this figure alone unrecognized. `pv_status` is served for every year, while `coverage`'s popular-vote window bounds the popular-vote totals (1976–2024 on the recording), so the count is **not** read against the window (`reads_pv_window` stays `False`) and shows no window note. **#621's AC3 ("names its window from `coverage`") is read accordingly**: the count states its N and years, and names no window, since it counts how electors were chosen, not vote totals. Restricting it to the window would read "13 of 13" for every state.
- **(e) The first election (D119(a)).** The figure picks the first year with an allotment above 0, a `select` with pick `first` over the allotment. `first_election` moves to `explore/state_view.py`, so the Years filter's start (D119) and the figure read one rule; a test checks the figure's year equals it.
- **(f) An unreadable allotment (D115(c), (g) amended).** Every state figure is over the same row set, the years with electors appointed, so an allotment that is not an `int` at or above 0 makes all five unrecognized while C7 stays. A `pv_status` fault makes the popular-vote count alone unrecognized; a took-office fault, the took-office count alone. A fault in C7's collapse removes the figures with C7, as before.
- **(g) One computation (#623).** `state_view.history_figures(records)` computes the elections count, the first election, the popular-vote count and the change over one state's per-year records (`year`, `state_electoral_votes`, `pv_status`): C7's collapse on the page, and N2's rows per state-year for the map. Its precondition is one record per year, which C7's collapse guarantees; a repeated year at an extreme raises `ValueError`. The rule of an election with electors appointed and the popular-vote flag live in `state_view`; the arithmetic is `metrics`'. `state_view` now imports `metrics` (no cycle). The took-office count stays the page's: it needs the candidate rows N2 does not carry.
- **(h) Wording (`ba`, owner-approved).** "In this dataset" in the first-election and change labels (the dataset starts in 1824; most states voted earlier); "to choose its electors" in the popular-vote count's label; the change signed with "+", U+2212 or an unsigned 0, never characterized; the first election shows no N (the elections count beside it states it). Display order: elections count, first election, popular-vote count, change, took office; each DOM id is new and stable.

**Rationale.** A choropleth of change needs one signed number per state, and two selects would leave the map to subtract outside `metrics`. Counting `pv_status` over the whole history is the only reading that varies between states and that the served data supports for every year. One function shared by page and map is what makes "the map reconciles to the state pages" a property of the code.

**Action required.** #623 calls `state_view.history_figures` per state, after running N2's rows for that state through the same per-year check (`over_time.state_series`), so the map and each state page cannot disagree.

**Guards.** `TestFurtherStateFigures` and `TestHistoryFiguresOnN2` (`tests/unit/test_dashboard_state.py`: the hand values for GA and TX, the order, the popular-vote count against the table, the first election against `first_election`, the status faults, the change's sign, one year, and all 51 states on N2 with the 13/8/30 spread); `TestChange` and `TestChangeAndFirstElectionWording` (`tests/unit/test_dashboard_elections.py`); `TestMetricLabels.PAGE_KINDS` and `test_no_figure_wording_is_keyed_by_exactly_the_counts_selects_and_sums` there; `UNRECOGNIZED_CELLS["/state/<usps>"]` (`tests/unit/test_dashboard_export.py`); and `test_the_state_figures_read_inside_phone_width` (`tests/e2e/test_dashboard_e2e_history.py`).

**Amendment (#635's code review, round 1; architect scope ruling, owner decision 2026-11-24).**
- **(a), corrected:** "one helper" is now checked: `TestChange.test_select_and_change_share_one_rule_of_which_years_have_a_value` spies `metrics._kept`. `change` does **not** detect a repeated year: the stable year sort keeps the first of two rows at either end, and only rows all in one year make `Change` raise (`test_rows_all_in_one_year_raise`, `test_a_repeated_year_at_an_end_is_not_detected`).
- **(d), extended (owner, B(1)):** a `pv_status` in a year with an allotment of 0 is outside the row set and is not read, so an unknown code there leaves the count as it is; that year's table cell words it (`TestFurtherStateFigures.test_an_unknown_status_in_a_year_with_no_electors_is_not_read`).
- **(e), corrected:** the Years filter's start and the first-election figure follow **one rule**, `state_view.allotment` (an `int`, never a `bool`, at or above 0 that `labels.finite` accepts, read as above 0), computed twice (`first_election`, and a select in `history_figures`) and checked to agree; "one rule", not "one function".
- **(f), extended:** an allotment too large for a float is one `allotment` cannot read, so all five figures read *Unrecognized value*, as for any other (`TestHistoryFiguresRefusals`).
- **(g), corrected:** `history_figures` itself refuses a year named twice, or a year that is not an `int`: every figure reads *Unrecognized value* (`TestHistoryFiguresRefusals`). This replaces "a repeated year at an extreme raises `ValueError`", which the code never did.
- **The three `METRICS` rows are descriptive (owner, A(1)).** `history_figures` computes the figures and reads none of the rows' fields, so the shared module holds no page registry; `TestMetricLabels.test_the_state_history_rows_are_pinned` pins every field. `_figures` dispatches by metric key, not by kind (departing from #621's plan step 4), since two of the page's figures are flag counts; `TestFurtherStateFigures.test_the_figures_show_in_the_approved_order` renders every `METRIC_IDS` id, so its `TypeError` branch is reachable only by a code change. A took-office metric with no `counted` raises `TypeError` again (a code fault, never shown as a data fault).
- **Action required, replaced:** #623 moves the page's own per-year collapse (`pages/state.py` `_per_year` and `electors`, which refuse a year whose rows disagree on the allotment or `pv_status`) into `state_view`, and the page and the map both call it before `history_figures`, so the two refuse the same rows. `over_time.state_series` alone checks only served years and gaps and is not that check. Until then, `history_figures`' refusal of a year named twice is the backstop.
- **Deferred:** the double `_kept` pass and the unused lowest and highest (no behavior change); the map and page disagreeing on a schema fault such as a missing `pv_status` (to #623, with the collapse); `TestNoRawValues` reaching only the all-five path (a guard-hardening follow-up).
- **Guards, renamed:** `test_no_figure_wording_is_keyed_by_exactly_the_counts_selects_and_sums` is now `test_no_figure_wording_is_keyed_by_exactly_the_counts_selects_sums_and_changes`; in `TestStateFigures`, `test_an_allotment_no_count_can_read_makes_both_unrecognized_and_keeps_c7` and `test_no_year_with_electors_says_so_for_both` are now `…_makes_every_figure_unrecognized_and_keeps_c7` and `…_says_so_for_every_figure`.
- **(a), corrected again (#635's code review, round 2, owner-approved):** the amendment's "the stable year sort keeps the first of two rows at either end" is wrong at the latest year: it keeps the first of two rows at the earliest year and the **last** at the latest (`test_a_repeated_year_at_an_end_is_not_detected` covers both ends). `history_figures` refuses either before calling, so no figure reads it.

**Amendment (#640, 2026-11-25; architect review and owner approval at its plan gate).** The round-1 amendment's "Action required, replaced" is done, by #640 rather than #623: C7's per-year collapse is in `state_view` (`per_year`, `electors`, and `collapsed`, which reads a `KeyError` or `TypeError` as `None`), the history page runs `state_view.collapsed(state_view.electors, …)` before `history_figures`, and the `/states` table and map (#641, #623) are to run each state's N2 rows through the same call after checking them as the page does with `state_view.rows` (residual (1)), so the two refuse the same rows. This supersedes the original entry's "Action required." paragraph ("after running N2's rows for that state through the same per-year check (`over_time.state_series`)"), and (g)'s "N2's rows per state-year for the map" now means those rows read through the same collapse, after the row check below. C10's collapse, `popular_totals`, stays on the page, which alone draws C10. `state_view` now imports `over_time` (`same`, `state_series`), and `TestSharedPieces` pins `{labels, metrics, over_time, query}`.
- **The deferred missing-`pv_status` case is settled:** the shared collapse refuses a row without `pv_status` for the page and for N2's rows alike, so both read no figures. `popular_vote_flags`' null reading of it, and `history_figures`' own refusal of a year named twice, stay as each function's totality backstop for a direct caller.
- **Residuals #641 inherits.** (1) The collapse covers the per-year rule only. It checks neither a row's own `state_usps` (each record takes the `usps` argument) nor the type of its year, so the row checks the page runs first (`state_view.rows`: a mapping, the state's own code, a year `query.checked_year` accepts and the index serves), and the page's gate on a served state name with nothing in it, stay each caller's: #641 applies an equivalent to N2's rows before the collapse. (2) `collapsed` returning `None` is a third state for a `/states` cell, beside D121(f)'s *No figure* and *Unrecognized value*; the page shows no figures at all there. #641 needs a `ba` ruling on how that cell reads. (3) The page's path, which #641 is to take for each state's N2 rows, is `state_view.rows` on the state's rows (passed as `{"data": rows}`), then `state_view.collapsed(state_view.electors, …)`, then `history_figures` (`n2_records` in `tests/unit/test_dashboard_state.py` follows it as far as `state_view.electors`, called directly, so a refusal raises there; `TestHistoryFiguresOnN2` then calls `history_figures`). This PR feeds N2's rows to the collapse only in tests, so no guard yet shows that a `/states` render takes that path; #641's tests are to spy on `state_view.rows`, `state_view.electors` and `state_view.collapsed` from the `/states` render, as `TestSharedCollapse.test_the_page_reads_the_shared_collapse` does for the page. How `/states` reads one state's refused rows (that state's figures, or the whole table) is #641's to decide.
- **Guards:** `TestSharedCollapse` in `tests/unit/test_dashboard_state.py` (each refusal kind, a null beside a value among them, refused for the page's rows and N2's alike; the collapse refusing rows that `over_time.state_series` alone reads as recognized figures; a spy showing the page's render calls `state_view.collapsed` on `state_view.electors` with its checked rows and passes the returned records to `history_figures`; `collapsed` reading only a `KeyError` or `TypeError` as `None`; the moved names absent from the page) and `TestC7Degraded.test_a_row_without_pv_status`; `n2_records` runs each state's N2 rows through `state_view.rows` and then `state_view.electors`, so `TestHistoryFiguresOnN2`'s pins hold along the page's path. N2's one row per state-year stays `TestN2Fixture.test_count_and_no_repeat`'s check: the collapse accepts a repeated identical row.

## D121: The `/states` map is a geographic choropleth of three token bins with a colorbar, admitted by a registry flag; its state outlines are self-hosted, built from Natural Earth

**Date:** 2026-11-24
**Builds on:** D006, D070(b), D071(g), D085, D087, D088, D091, D095, D099, D109, D110(e), D120 · **Issue:** #622 (research for #623, from the owner's review of the state pages, 2026-11-23); architect deliverable review, 2026-11-24; owner rulings, 2026-11-24 (F1–F3, and Q1–Q5 at PR #636's first code-review round)

**Context.** #623 adds a US map of per-state history metrics (the D120 figures) to `/states`. The chart foundation refuses a choropleth as built today: `charts.color_problems` refuses any key matching `.*colorscale`, and a plotly.js choropleth (4.1.1, bundled with plotly 7.1.0 and dash 4.5.0) has no color path other than a colorscale over `z`. Its `marker` holds only `line` and `opacity`, with no `color` and no `pattern`. By default plotly.js also fetches the state outlines at runtime from `https://cdn.plot.ly/un/usa_110m.json`, a second third-party request beside D087's, at an unversioned address whose file was last replaced on 2026-11-10. #622 measured four things against the chart rules, using the rules' own code (`figure_problems` run on candidate figures; `TestChartColors`' own contrast, CIEDE2000 and color-vision helpers; and a throwaway app driven by Playwright at 390, 360 and 1280 px). Scripts and results stay outside the repo.

- **Rules.** A single choropleth trace whose `z` is a bin index and whose stepwise colorscale has `var(--token)` stops is refused by the colorscale rule alone. `CHART_CALLBACK`'s `resolve` already recurses into lists, so the token stops resolve, and `tokens_named` already finds them. One trace per bin is also refused by `color_only_pairs`, since a choropleth trace has no non-color channel for `_channels` to credit, and it would still need a colorscale per trace.
- **Colors.** Under `TestChartColors`' bar (3:1 on `--page`, pairwise CIEDE2000 ≥ 10 unsimulated and under the three Machado simulations), with no near-black bins (L* ≥ 25), the most bins a single measure hue holds **in both palettes** is three for red (Light caps it) and four for blue and purple, with Light's four-bin margin at only 10.4–10.7 ΔE. Adjacent bins differ by only about 1.7–2.6:1 (1.68–2.58:1 for the candidates in (e)), so the bins need borders (WCAG 1.4.11). A `--page`-colored border clears 3:1 against every bin in both palettes, by construction.
- **Phone width.** At 390 and 360 px nothing scrolls sideways, a swipe that starts on the map scrolls the page, and `dragmode: False` stops panning. But DC is drawn at about 1 px and cannot be hovered or tapped, and RI, DE, CT, NJ, VT, NH and MA are each under 10 px on at least one side. On touch, plotly's hover label is removed about 1 ms after it appears; only `plotly_click` survives.
- **Topojson.** Setting `topojsonURL` in the graph's config to a local directory served the file with zero off-host requests. The file is plotly.js's own MIT-licensed build, 68,514 bytes (23,369 gzipped). Its `subunits` object holds the 51 state and DC outlines, drawn from Natural Earth's `admin_1_states_provinces_lakes` (public domain). Its other objects (coastlines, countries, lakes, land, ocean, rivers) come from UN geoportal and other Natural Earth data. The UN terms were not checked. The layers share one `arcs` array, and some of the arcs `subunits` uses are shared with UN-sourced layers, so pruning the file's `objects` does not by itself establish a public-domain file. The code review measured 743 arcs in all, 426 used by `subunits`, of which 104 are shared, and 317 used only by other layers.

The architect's review preferred a tile grid on cost and phone reach. The owner chose the geographic map: users know election results as a US map, the analysis audience mostly arrives on desktop, and relative state size is context for the population-related figures.

**Decision.**
- **(a) Shape: one choropleth trace (owner, F1(A)).** The map is exactly one `choropleth` trace with `locationmode: "USA-states"`. Scope and projection come from the template (c); the figure sets neither. Its `z` holds integer bin indexes from 0 to k − 1, with `zmin = −0.5` and `zmax = k − 0.5`. Its `colorscale` is a list of `[number, var(--token)]` stops, paired so that each bin is one flat color. `coloraxis`, `autocolorscale`, `reversescale`, `zmid` and `zauto` are refused. One trace per bin is not used. A state whose figure for the metric shown is *No figure* or *Unrecognized value* is not in `locations` at all (see (f)), so every `z` is a bin index.
- **(b) The rule exception is granted by the registry, on D110(e)'s precedent.** A new `Chart` field, `map_bins: bool`, is checked a `bool` in `registry_problems` and pinned in `ISSUED`, and `components.chart` passes it to `figure_problems` keyword-only. Only under the flag does `color_problems` admit `data[0].colorscale` (skipping its stops, which inherit the key through `_walk`). A new `map_problems` then pins the shape in (a) and the colorbar in (d). Because the stops are skipped by `color_problems`, `map_problems` re-applies its token rule to every stop: each stop's color is a token reference (`_is_token`) and is not `var(--font-body)`. Every other chart still gets "no colorscale", and `color_only_pairs` is unchanged, since a single trace never forms a pair. `SLOT_KINDS` declares the slots `map_problems` reads by name:
  - under the trace anchor: `z`, `locations`, `locationmode`, `colorscale`, `zmin`, `zmax`, `showscale` and `colorbar`;
  - under the colorbar: `tickmode` and `tickvals`;
  - under the layout anchor: `geo`;
  - every trace's `type`, a string (for (b′)).

  It adds a number kind, a boolean kind, a colorbar anchor and a stop anchor where none exists, as `test_every_slot_read_by_name_is_declared` requires. How the totality tests run with the flag on is #623's.
- **(b′) Trace types are an allow-list (owner, Q5 and D1).** Today `color_problems` refuses only a `colorscale` key. A `choropleth` that omits it, or names a `coloraxis`, passes `figure_problems` and is drawn in plotly's default colorscale, which is no token. So do several other plotly.js types that color by a number (`heatmap`, `histogram2d`, `densitymap`, `surface` and more; code review, reproduced). So every trace type other than `scatter` and `bar` is refused, on every chart. A trace with no `type` is read as `scatter`, as `charts.py` already reads it. A `choropleth` is admitted only on a chart whose registry row sets `map_bins`, and only in (a)'s shape. The existing charts (C1–C10) draw only `scatter` and `bar` traces. A closed list fails closed as plotly.js adds types, where a list of refused types would go stale. Tests that feed an unknown type to `color_only_pairs` through `figure_problems` are adjusted in #623.
- **(c) Template and fixed keys.** `TEMPLATE.layout` gains a `geo` section:
  - `scope: "usa"`, `projection.type: "albers usa"` and `resolution: 110`, so plotly requests exactly the shipped file (`usa_110m.json`). Plotly's default scope is `world`, which would request a file that is not shipped;
  - `bgcolor` `var(--page)` (plotly's default is white in either palette);
  - `fitbounds: false` (no filter narrows the map, and fitting would re-zoom it);
  - every base layer off, with any color key it sets named as a token: `showland`, `showlakes`, `showrivers`, `showcountries`, `showcoastlines`, `showframe`, `showocean`. The shipped file holds no layer but the states' (i), so a layer switched on would make plotly read an object that is not there;
  - `showsubunits: true` with `subunitcolor` a token at ≥ 3:1 on `--page`. That draws every state's outline, including a state the trace leaves out (f).

  State borders between bins are drawn by the trace's `marker.line.color`, in `var(--page)`, because adjacent bins do not contrast with each other (the Context's Colors bullet). A `FIXED_GEO_KEYS` tuple holds every key the template sets in `geo` (`scope`, `projection`, `resolution`, `fitbounds`, `showsubunits` and the base-layer switches), and joins `override_problems`, which refuses a figure that sets one. A second geo subplot (`geo2`) is refused as `legend2` is. `TestChartColors.test_what_the_template_paints_is_what_these_tests_measure` raises on a template color it does not measure, except that it passes any `bgcolor` key unchecked. So every new geo color is added to what those tests measure in the same change, and #623 asserts `layout.geo.bgcolor == "var(--page)"`. `dragmode: False` already stops geo panning (the phone probe confirmed it) and `CHART_CONFIG`'s `scrollZoom: False` stops wheel zoom. The e2e suite pins both (Action required).
- **(d) A colorbar is shown (owner, F3).** The trace sets `showscale: true`. Its colorbar has one tick per bin, at the bin's center (0 … k − 1), labeled with the bin's range as written text. "No figure" is its own entry, outside the scale (see (f)). Every colorbar color key (`tickfont.color`, `outlinecolor`, `bordercolor`, `bgcolor`) holds a token, and `title` and `ticktext` are page wording. `map_problems` pins `tickmode: "array"` with `tickvals` equal to the bin indexes. As with C5's and C10's page-written `ticktext` (D110), the labels are wording, not numbers the rules check. The written ranges are, with the companion table, how a bin's meaning reaches a reader without color (WCAG 1.4.1): a choropleth state carries no glyph or pattern. `figure_texts`, which `TestNoRawValues` scans, is extended to the colorbar's `title` and `ticktext`.
- **(d′) Bin boundaries are fixed per metric (owner, Q3).** Each metric's three ranges are fixed breaks, chosen in #623 against the snapshot and worded by `ba`. They are never quantiles over the served states, which would move with every snapshot and leave `ba`'s labels unable to be final. The change in electors appointed splits by sign.
- **(e) Bins: three per metric, in its measure's color (owner, F3(i); D109).** Each metric's bins are a sequential ramp in its measure's hue. The elections count, the first election and the change in electors appointed derive from the electoral allotment, so they are red. The count of elections with a popular vote (*Elections in which a state held a popular vote to choose its electors*) counts popular votes held, so it is a popular-vote measure and is blue (owner, Q1). Three bins hold in both palettes for every hue. Four would leave red unequal and Light's margin thin, so three it is for every metric.
  - **Change in electors appointed** is signed (D120(a)). Its three red bins hold fewer, the same number and more (placeholder names; wording: #623, `ba`, against D120(h)'s rule that the change is never characterized). The direction is in the colorbar's written labels and the table, never in hue. No diverging pair is added: red↔blue would put the popular-vote hue on an electoral measure, and a new hue pair would have no measure. The owner's concern stands, and #623 shows the result before merge.
  - **Tokens.** New bin tokens, one ramp per measure per palette, are held by a new tuple in `test_dashboard_theme.py` (for example `CHART_BINS`). Each bin must be ≥ 3:1 on `--page`, and pairwise ≥ 10 ΔE within its ramp under all four conditions. They are not added to `CHART_SERIES`, whose pairwise rule is global, since bins never share a chart with C1–C10's series. How the bin tokens are named and measured alongside the existing closure checks is #623's. A bin may reuse a series token where it fits: `--chart-ec` fits its red ramp in both palettes. `--chart-pv` does not fit Light's blue ramp; Light's blue bins are new tokens.
  - **Candidate values** measured by #622, as examples, not chosen: Light red `#602d29`, `#c62f2f`, `#d17e76`; Light blue `#273e56`, `#486d95`, `#6898cb`; Dark red `#c6001d`, `#e8605a`, `#ffd9d4`; Dark blue `#406392`, `#3f86e3`, `#bacce5`. Each is ≥ 3:1 on `--page`, and in each ramp the least separated pair is ≥ 13.6 ΔE.
- **(f) No figure and Unrecognized value (owner, Q2).** A state whose history page reads *No figure* for the metric shown is never colored as a bin. An example is the change in electors appointed for a state that appointed electors in only one election. The same holds for a state whose figure reads *Unrecognized value*. Either state is **left out of the trace's `locations`**, so it never takes a bin's index or color. The page color shows through as its fill, and its outline is the geo layer's state line in `subunitcolor` (c), at ≥ 3:1 on `--page`. Plotly.js draws the state lines beneath the trace, so where a left-out state borders a drawn one, the drawn state's `--page` border covers that line. The edge there is the neighbor's bin fill, which is ≥ 3:1 on `--page` by (e), and `subunitcolor` shows on the left-out state's other edges. The owner checks the outlines by eye before #623 merges. The "no figure" legend entry is page text outside the plotly figure, inside the chart's `figure` element (owner, D2; wording: #623, `ba`): it survives a blocked CDN as the chart title does (D088), and the page text is already scanned by `TestNoRawValues`. The companion table's cell reads *No figure* or *Unrecognized value*, so the two stay apart where the value is read. One state reading *Unrecognized value* does not stop the map being drawn.
- **(g) Non-color access.** The companion table (every state and DC, every metric, with its no-figure cells) is the chart's text alternative, as for every chart (D091, D095). The hover text is the table's cell strings (`%{hovertext}<extra></extra>`, which `template_problems` admits unchanged). The accessible name follows the existing chart wrapper. The colorbar's written ranges carry the bins' meaning. Hover is **not** a phone readout: at phone width the table is the way in for DC and the small northeastern states, and the page says so (wording: #623, `ba`).
- **(h) Phone width (owner, F2).** The map is drawn at every width, as every chart is, with no breakpoint that hides it. Its figure height is set from its width (about width ÷ 1.6 plus margins), since plotly's default 450 px height leaves about 270 px blank at 390. How the height follows the width is #623's: the figure is built on the server, which does not know the width. There is no sideways scroll at phone width: phone-width legibility (E9-S2), the floor stated in `backlog-dashboard.md`'s E14 section.
- **(i) State outlines: self-hosted, built from Natural Earth (D087's stance kept; owner, Q4).** The map does not fetch from `cdn.plot.ly`.
  - **The file.** #623 builds `usa_110m.json` from Natural Earth's 1:110m `admin_1_states_provinces_lakes` (public domain). It holds one `subunits` object, with one geometry per state and DC, in the shape plotly.js 4.1.1 reads for `locationmode: "USA-states"`. Plotly matches a feature only when it carries `properties.gu: "USA"`, then matches on its `id`. So each geometry carries `properties.gu: "USA"` and an `id` that is its USPS code. Natural Earth's own field is `gu_a3`, so the build must add `gu`. Plotly's own file is not pruned and shipped, because its shared arcs carry UN-sourced line work of unverified terms. The file lives under `dashboard/explore/assets/`, and the shared `CHART_CONFIG` sets `topojsonURL` to its directory: there is one config for every chart, and a figure may not carry its own.
  - **Licensing and provenance.** The provenance travels inside the shipped file, as D085 requires of a copied third-party asset: a top-level property plotly.js does not read, naming the Natural Earth source, its version, the build step, and a sha256 of the source data. Whether the provenance footer names it is #623's (`ba`).
  - **A failed load.** If the file fails to load, the map follows D088's failure path: one console error and no loop. #623 names it in its e2e checks.
  - **Guards.** `.gcloudignore` needs no change (`!/explore/` already uploads the package). `test_the_deploy_root_holds_no_data_files` refuses the file today (`_deploy_root_file_allowed` admits `.py`, and `.css` under `explore/assets`). It is widened by exactly that one geometry file, with its reason, and its own test case. The file is geometry, not election data, and D070(b)'s rule against bundling a copy of the data stands. The e2e `_browser_guard` needs **no** change: a loopback request passes `_off_host`, and any request to `cdn.plot.ly/un/` would be refused, which pins the self-hosting.
  - **Size and caching.** The file is served from `explore/assets/` by Dash's asset route, as `style.css` is. Neither `dashboard/explore/` nor `app.yaml` sets a cache header today, and this decision adds none. Plotly.js requests it by its plain URL, with no fingerprint, so a cache rule would have to be one that a rebuilt file cannot outlive. At plotly's file's 23,369 bytes gzipped (#623's Natural Earth build is to be measured) a repeat fetch costs little. #623 measures the request and adds a cache rule only if that measurement shows a cost.
  - **Budget and CSP.** D071(g)'s first-byte budget is unaffected, because the file loads after the chart mounts. A future CSP needs nothing new for it: it is same-origin. D087's single `cdn.plot.ly` script allowance is unchanged.
- **(j) Roster.** The map's locations are the served states. A test checks that the file's `subunits` ids equal the 51 served USPS codes in the recordings, and that every geometry carries `properties.gu: "USA"` (D006: the served roster is the authority, and the file is geometry). At runtime nothing compares the two: the runtime reads no file, and a copy of the ids in code would be a second roster. Plotly.js skips a location it has no outline for silently, so that test is the guard.

**Rationale.** A single trace keeps every other chart's rules at least as strict as they are, and (b′) closes a gap that existed before this decision: the exception is one flag on one registry row, and one function that admits one shape. Leaving a no-figure state out of the trace, and outlining it with the geo layer's state lines, is the only no-figure route one trace can draw. Three bins in measure colors keep D109's "one color per measure" literal on a map whose metric changes by dropdown, and three is what both palettes support. Self-hosting a file built from Natural Earth removes a mutable third-party geometry file from the page and leaves its provenance checkable, costs one reasoned allow-list entry, and lets the existing e2e guard prove no CDN request is made. The map's phone-width gap for small states is answered by the table, which every chart already has, rather than by a second representation.

**Action required (#623).**
- Implement (b)–(j). Register the map's chart ID with `map_bins=True`.
- Widen `_deploy_root_file_allowed` for the topojson file in its own PR, with its reason. This is the rule in the E14 section of `backlog-dashboard.md` (lines 702–704), which the owner applies to #623 (an E9 story; owner, D3).
- Add the bin tokens and their `CHART_BINS`-style tests to `style.css` and `test_dashboard_theme.py`, and add the geo colors to what `test_what_the_template_paints_is_what_these_tests_measure` measures.
- Add e2e checks at 390 and 360 px (no sideways scroll, no pan on drag, a swipe scrolling the page, the colorbar's labels inside the width), and check that no `cdn.plot.ly/un/` request is made.
- `ba` writes the colorbar's range labels, the no-figure legend entry, the map's caption and accessible name, and the phone sentence pointing to the table. Every string in this entry is a placeholder.

**Guards (to be written by #623).**
- The registry flag pinned in `ISSUED`.
- `map_problems` refusing each departure from (a) and (d), including a stop that is not a token.
- `color_problems` still refusing a colorscale on every chart without the flag, and (b′)'s allow-list: a trace type other than `scatter` and `bar` refused on every chart, a trace with no `type` read as `scatter`, and `choropleth` admitted only under the flag.
- `FIXED_GEO_KEYS` and the `geo2` refusal in `override_problems`.
- `figure_texts` reading the colorbar's `title` and `ticktext`.
- A no-figure state left out of `locations`.
- The e2e checks: 51 state paths drawn from a loopback `usa_110m.json`, and a failed load of the file following D088's path.
- `CHART_BINS`-style tests for 3:1 on `--page`, within-ramp ΔE, and borders.
- The `subunits` roster test.
- The deploy-root allow-list case for the topojson file.
- The e2e phone checks and the no-CDN-request check.

**Amendment (#637, 2026-11-25; architect review and owner approval at its plan gate; amended at its code review, round 1, on the architect's scope ruling and the owner's decisions).** (i) and (j) are resolved for the file and its guards; the map itself remains #623's.
- **What plotly.js 4.1.1 reads, completed.** (i) lists `properties.gu` and `id`. Plotly also reads `properties.ct` for `USA-states`: it anchors a location's hover label and click point there (`h.ct = d.properties.ct`; the choropleth's hover returns `c2p(s.ct)`), and computes it itself only for `geojson-id`. Without it, hover and `plotly_click` (the only touch path, (g)) break. Plotly's own `usa_110m.json` carries it on all 51 subunits. So each geometry's `properties` is exactly `{"ct": [lon, lat], "gu": "USA"}`.
- **`ct` is the area-weighted centroid of the state's largest polygon**, computed on the quantized points that ship and rounded to 2 decimals (about 1 km), as in plotly's own file. The plain mean of the vertices, which is plotly's own rule for `geojson-id` and the architect's first ruling, puts FL (in the Gulf), MD and NJ outside their states at this resolution. The area-weighted centroid keeps all 51 inside, within 0.13° of plotly's own values (owner, option 1).
- **Build step.** `scripts/build_usa_topojson.py` (stdlib only, outside the deploy root) pins Natural Earth **5.1.2** (`ne_110m_admin_1_states_provinces_lakes.geojson` at the `v5.1.2` tag of `nvkelso/natural-earth-vector`, sha256 `8e048ee20587e124e74de5c6bfeea8132ab2313a8f7f4f97e043617f8f37f7f6`, matching a fetch of that URL on 2026-11-25). It refuses any other bytes before writing, and a source the build refuses (a `BuildError`, such as a null geometry) is a clean refusal that writes nothing. The source is committed, public domain, as `tests/fixtures/natural_earth/`, so a test rebuilds the shipped file byte for byte. The script is in mypy's `files`, and `.gitattributes` keeps both files' bytes.
- **Encoding.** Quantized (10^5 steps per axis), delta-encoded, one arc per ring. Borders are not shared between neighbors: plotly.js draws each feature's fill and outline from the feature, so sharing would change only the size. A ring that is not closed, has fewer than 4 points counting its closing point, or has no area once quantized is refused.
- **Winding.** d3-geo, which plotly.js draws with and which does not rewind, reads an exterior ring as clockwise. The build refuses an exterior that is not clockwise and a hole that is not counter-clockwise (planar, on the quantized points). The source's 60 exterior rings are clockwise and it has no holes, and plotly's own file follows the same convention (65 of 65 exterior rings, measured the same way).
- **Alaska and Hawaii** are in the file at their true positions. The `albers usa` projection in (c) insets them.
- **Size, measured 2026-11-25:** 28,426 bytes raw and 10,604 gzipped (`gzip -6 -n`). Plotly's own file is 68,514 and 23,369. From the app's test client, a request sending a browser's `Accept-Encoding: gzip, deflate, br, zstd` got the file back as zstd (10,702 bytes), as it got `style.css`, while one sending only `gzip` got it uncompressed: Flask-Compress compresses a streamed response only with zstd, br or deflate. What a browser receives through the front end is #623's measurement.
- **Guards.** `test_dashboard_topojson.py` checks:
  - the roster (ids equal the recording's 51 `state_usps`, and `properties` is `{ct, gu}` with `gu` "USA");
  - each `ct` (two floats to 2 decimals, inside its own state);
  - every key the file holds, with its shape (top level, `bbox`, `transform`, `provenance` (its `source` among them), each geometry);
  - winding, the served bytes at `CHART_CONFIG["topojsonURL"] + "usa_110m.json"`, the rebuild, and the build's refusals.

  `_deploy_root_file_allowed` admits `explore/assets/usa_110m.json` by exact path. No figure carries its own config because `charts.figure_problems` refuses a `config` key (`TestColorAllowlist.test_a_figure_that_is_not_a_plain_chart_figure_fails`), and graphs receive only `CHART_CONFIG` (`TestMountCallback`). `test_only_chart_config_names_topojson_url` is a tripwire on the key's one spelling.
- **#623's Guards gain** two e2e checks:
  - a hover and a `plotly_click` on a large state (TX, say) return that state's location and hover text, the click at phone width too;
  - each drawn state path's bounding box is far smaller than the geo frame, which catches an inverted ring (it still draws a path).

**Amendment (#638, 2026-11-25; code review round 1, architect scope ruling, owner option (a)).** (b′) is in force (`charts.TRACE_TYPES`, `charts.trace_type_problems`), and it reads every trace a chart can draw, not only `data`: a top-level `frames` list, which `dcc.Graph` passes to plotly, and `layout.updatemenus` and `layout.sliders`, whose `restyle` args can set a trace's `type`, are each refused on any value. No chart uses any of them. The tests (b′) leaves to #623 are unchanged: `color_only_pairs` still reports two traces of a refused type, and `figure_problems` reports that beside the type refusal. Deferred to #645, ahead of #639: a colorbar drawn on an allowed type (`showscale`, `colorbar`, `cmin`/`cmax`, `marker.coloraxis`, `autocolorscale`), which `color_problems`' refused-key rule does not reach; #645 widens that rule, designed with #639's `map_bins` exception as one refused set with one exception (or folded into #639, owner's choice).

**Amendment (#645, 2026-11-26; plan gate, architect review, owner Q1–Q3).** #645 ran on its own, ahead of #639. `charts.color_problems` now refuses, on any value and at any depth, every key `charts._REFUSED_KEY_RE` matches: `*colorscale` (so `autocolorscale`), `showscale`, `colorbar`, `cauto`, `cmin`, `cmax`, `cmid`, `coloraxis` with any number after it, `reversescale`, `fillgradient`, `zmid` and `zauto`. That is plotly.js 4.1.1's color-scale attributes on a `scatter` or `bar` trace's `marker` and `marker.line`, a scatter's `fillgradient`, and the layout's `coloraxis` and `colorscale`. Each configures a color scale; only some draw one alone (plotly.js's `hasColorscale`: `showscale: true`, a numeric `cmin` and `cmax`, a `colorscale`, a `colorbar`), so the set is refused on any value as a precaution, not because each key draws. `zmid` and `zauto` are on no allowed trace type; they are in the set so that every refusal (a) makes for the map is in it, and #639's `map_problems` is to pin only the map's positive shape. `zmin` and `zmax` are not in the set. So (b)'s exception is to be wider than "only `data[0].colorscale`": #639 is to make `color_problems` admit, under `map_bins`, `colorscale` (with its stops' paths), `colorbar` and `showscale` on `data[0]`, and is to keep the colorbar's own color keys and the stops' tokens checked (d). #639 also carries the tests for that exception (code review round 1's scope ruling, owner-approved): every `TestRefusedColorKeys` case still refused under `map_bins` except those paths, a non-token color inside an admitted `colorbar` refused, an off-list path (`data[0].hoverlabel.showscale`) refused, and `zmin`/`zmax` admitted through `figure_problems`. The #638 amendment's premise that a trace naming a `coloraxis` passes `color_problems` no longer holds: `TestTraceTypes.test_a_choropleth_naming_a_coloraxis_is_refused` asserts both refusals. Tests: `TestRefusedColorKeys` in `test_dashboard_charts.py`.

**Amendment (#639, 2026-11-26; architect review and owner approval at its plan gate).** (b)–(e) are in force for the rules. No chart sets the flag yet; #623 registers C11.
- **The flag.** `Chart.map_bins` (default false) is checked a `bool` by `registry_problems` and pinned in `ISSUED`. `components.chart` passes it to `figure_problems` keyword-only, and only `True` admits.
- **The exception (b), as the #645 amendment set it.** It applies only under the flag and only while `data[0]` is a `choropleth`, one test (`charts._is_map`) that both rules read. Then `trace_type_problems` admits that `choropleth` at `data[0]` only. `color_problems` admits the refused keys at exactly `charts.MAP_COLOR_PATHS` (`data[0].colorscale`, `data[0].colorbar` and `data[0].showscale`), matched exactly, never by prefix. It skips the colorscale's stops, which `map_problems` checks. It still reads the colorbar's own keys, so a color there is a token. A refused key anywhere else is still refused, `data[0].hoverlabel.showscale` among them.
- **The shape (a), (c), (d), pinned by `charts.map_problems`**, which runs only under the flag. Under the flag the figure must be the map:
  - exactly one trace, a `choropleth` with `locationmode: "USA-states"`, holding only the keys in `charts.MAP_TRACE_KEYS` (so no `selectedpoints`, `selected`, `unselected`, `geojson` or `featureidkey`);
  - `z` a non-empty list of integer bin indexes from 0 to k − 1, one for each of `locations`, which are distinct strings;
  - `zmin` −0.5 and `zmax` k − 0.5;
  - `showscale: true`, and a colorbar holding only the keys in `charts.MAP_COLORBAR_KEYS` (`tickmode`, `tickvals`, `ticktext`, `title`, `outlinewidth`). Its `tickmode` is `"array"`, `tickvals` the bin indexes, and `ticktext` one non-blank string per bin, no two alike once trimmed. Without `ticktext`, plotly would label the ticks with the indexes. Its `outlinewidth` is 0, since plotly draws the outline in its own `#444`, no token. Its `title`, where it has one, holds only `text`, drawn in the layout's font. Every other colorbar key is refused. A key that could hide or rewrite the labels (`showticklabels`, `ticklabelstep`, `labelalias`, `tickprefix`, `ticksuffix`, `ticks`) stays refused, since the written ranges are how a bin's meaning reaches a reader without color (d) (owner, code review round 2). A placement or size key (`orientation`, `len`, `thickness`, `x`, `y`, `tickfont`, `title.font`, …) is #623's to add, each with its bounds and with e2e evidence at 390 and 360 px, since `len: 0` and `thickness: 0` would hide the colorbar (code review round 1's scope ruling, owner);
  - `marker` holding only `line`, and `marker.line` holding only `color`, equal to `charts.MAP_BORDER` (`var(--page)`). This pins the borders' color, keeps their width at plotly's default, and leaves no `opacity`.
  The keys (a) refuses (`coloraxis`, `autocolorscale`, `reversescale`, `zmid`, `zauto`) stay with `color_problems`.
- **The stops (b), (e).** The colorscale must equal `charts.map_colorscale(ramp)` for one of `charts.MAP_RAMPS` (one equality check, kind for kind). So every stop is a bin token in ramp order, and k is `charts.MAP_BIN_COUNT`, 3. That replaces (b)'s "each stop's color is a token, not `var(--font-body)`", which would have admitted `var(--page)`, a bin drawn like a no-figure state (f). #623 builds C11's colorscale with the same function.
- **Slot kinds.** Two new kinds, a number and a boolean. The trace slots are `locationmode`, `locations`, `z`, `zmin`, `zmax`, `colorscale`, `showscale` and `colorbar`. `marker` gains `line`. Three new anchors, `marker_line` (`color`), `colorbar` (`tickmode`, `tickvals`, `ticktext`, `title`, `outlinewidth`) and `colorbar_title` (`text`), and `layout.geo`. `slot_problems` types them on every chart's traces, as it types every slot, so a bar's `marker.line` must now be an object. No stop anchor: the stops are compared whole, never indexed into. Totality under the flag is pinned here, not left to #623 (narrows (b)'s "#623's"): `TestTotality` and `TestSlotKinds` sweep a map base with `map_bins` on (`MAP_BASE`, `test_dashboard_charts.py`). #623 shows that this also covers the real C11 figure.
- **Geo (c).** `TEMPLATE.layout.geo` is as (c) sets it. `subunitcolor` is `var(--chart-axis)`, already held to 3:1 on `--page`. `FIXED_GEO_KEYS` names every key the template sets there, `bgcolor` and `subunitcolor` included. `override_problems` refuses every key a figure sets in `layout.geo`, not only those, since `visible` or `subunitwidth` would hide a left-out state's outline. It refuses a second geo (`layout.geo2`, or a trace naming another geo) as it refuses a second legend. `test_what_the_template_paints_is_what_these_tests_measure` asserts `layout.geo.bgcolor == "var(--page)"` and holds `subunitcolor` to `CHART_MARKS`.
- **Bin tokens (e), moved from #623 to #639.** There are six tokens, each a value in every palette block (owner, plan gate: new tokens rather than reusing `--chart-ec`, so a series change never moves a bin): `--chart-bin-ec-1`…`3` and `--chart-bin-pv-1`…`3`. Bin 1 is nearest the page. The values are (e)'s measured candidates (owner):
  - Light red `#d17e76`, `#c62f2f`, `#602d29`; Light blue `#6898cb`, `#486d95`, `#273e56`;
  - Dark red `#c6001d`, `#e8605a`, `#ffd9d4`; Dark blue `#406392`, `#3f86e3`, `#bacce5`.

  `CHART_BINS` (`test_dashboard_theme.py`) must equal `MAP_RAMPS`. Each bin is held to 3:1 on `--page` and on `MAP_BORDER`, and to ≥ 10 ΔE within its ramp under all four conditions. A further test holds each ramp's order away from the page, and another its decided values. No chart uses the tokens until #623.
- **`figure_texts`** (`test_dashboard_export.py`) reads each trace's colorbar `title` and `ticktext`.
- **Still #623's:** registering C11 with `map_bins=True`, its figure, the e2e checks, and the wording (`ba`). It also owns the colorbar's placement and size keys (above), and the reconciliation of `locations`: C11's test asserts that the set equals the companion table's states with a figure and is a subset of `usa_110m.json`'s roster. `map_problems` checks only that they are distinct strings; plotly drops an unknown code silently, and `charts.py` reads no file (code review round 1's scope ruling, owner).

**Guards (#639).**
- `TestMapBins` (`test_dashboard_charts.py`): the flag, `data[0]` only, a bar at `data[0]` getting no exception, every departure from the shape, the stops, the colorbar and its allow-list, the hand-written `MAP_TRACE_KEYS` and `MAP_COLORBAR_KEYS`, the geo refusals and `components.chart` reading the row.
- `TestRefusedColorKeys`: every case still refused under the flag, and `zmin`/`zmax` admitted end to end.
- `TestSlotKinds` and `TestTotality` with `MAP_BASE`; `TestTemplate.test_the_map_s_geo`.
- `TestChartColors`' bin tests (`test_dashboard_theme.py`) and `test_figure_texts_reads_the_colorbar`.

## D122: On a state's history page the headline figures open the card, above the Years filter; a filter sits directly above what it narrows

**Date:** 2026-11-24
**Amends:** D115(g) (where the state figures sit), D117(a) (the card's order), D119(c) as revised by its round-1 amendment (where the figures show), D119(d) (where the slider sits; the order of a range holding no election), D111(d) (the first children whose margin sets a card's top space) · **Builds on:** D097(g), D110(a), D111, D112(g), D115, D117, D119, D120 · **Issue:** #634 (the owner's request at #621's plan gate, a #620 follow-up); architect review on #634 (issue comment 7153061177); owner decisions at #634's plan gate, 2026-11-24

**Context.** Since #620 the Years slider opened the card that C7, C10 and their table share on `/state/<usps>`, and the headline figures sat below it, under C7's heading. But the figures are unfiltered (D112(g), D115(g), D119(c)), so a control sat above something it does not change. The owner declined the alternative of making the figures follow the filter.

**Decision.**
- **(a) The rule.** A filter sits directly above what it narrows and below what it does not. On `/elections/over-time` and a state's per-capita page the figures are narrowed, so they sit below the filters; on a state's history page they are not, so they sit above.
- **(b) The order (D115(g), D117(a), D119(c) and (d) amended).** The card holds, in order: the headline figures (`state-history-metrics`, with `labels.METRIC_ZERO_ALLOTMENT_NOTE` and, while a narrower range applies, `labels.METRIC_ALL_YEARS_NOTE`), the Years filter, C7's heading, C7, C10's heading, C10, then the shared table's heading, the table and its column-name list. The figures have no heading of their own (D111(a): one section, one card; the figures fall under the page's `H1`, the state, which is what they describe). They still go with C7's collapse (D119(c) as revised): where it was read they open the card, whether or not C7 was drawn and whatever the range; where it was not, the card opens with the filter as before. Every DOM id is unchanged (D097(g)).
- **(c) A range holding no election (D119(d) amended; owner).** The figures, the slider, then `labels.STATE_NO_ELECTIONS_IN_RANGE` in place of both charts and the table, with **no section heading** before it (D110(a)'s pattern: the note replaces the section whole; under C7's heading it would read as covering C7 alone).
- **(d) AC1's reading of the all-years note (owner, Q2).** While a narrower range applies, `labels.METRIC_ALL_YEARS_NOTE` shows inside the figures block, above the slider. It describes the filter and narrows nothing, so nothing shown above the filter, in the card or the page's text, changes with it; the section links above the card carry the range in their hrefs (D119(e)), which is not shown text. The note's wording names no position and is unchanged.
- **(e) The card's top space (D111(d) amended).** The figures block's wrapper (`state-history-metrics`) takes the class `figures`, and `.card > .figures:first-child { margin-top: 1rem }` gives it the 1rem a `.filters` box gives; without it the `dl`'s 0.5rem alone sits against the top rule, under the 12 px the e2e suite holds. The rule names the class (layout rules name classes, never ids, D111), so it reaches only a block that carries `figures`, which only this page's figures do.
- **(f) No wording changes** (`ba`, 0 keys). The glossary's *Elections in which a state appointed electors* (Shown as) and *No elections match* (Precise) state the new order.

**Accepted residual.** The candidate page's figures sit below a State control that does not narrow them (D115(g), `labels.METRIC_ALL_STATES_NOTE`), against (a). That predates #634 and is out of its scope.

**Rationale.** A reader who sees a control above a block expects the control to change it. Putting the unfiltered figures first makes the order say what the note says.

**Guards.** `TestCardOrder` (`tests/unit/test_dashboard_state.py`): the card's direct children pinned in order through the table's heading for the default, narrowed and C7-unreadable renders (with no filter or heading after it), and the empty range's whole card, each checking its branch; the default view also pins the wrapper's `figures` class and its `dl.metrics`; and `test_nothing_the_card_shows_above_the_filter_changes_with_it`, which compares the text the card shows above the filter under the default and a narrowed range, except the all-years note. `TestStateFigures.test_they_open_c7_s_card_above_the_filter` there. Updated: `TestWideLayout.test_the_history_is_the_section_links_then_c7_and_c10_s_one_card` and `TestYearsFilter.test_a_range_holding_no_election_shows_the_note` there (D119's Guards name the latter; its content now pins (c)); `TestLayoutRules`' `.card` rule list (`tests/unit/test_dashboard_theme.py`). In a browser (`tests/e2e/test_dashboard_e2e_history.py`): `test_the_state_history_shows_one_years_filter_and_no_t4` (the figures above the slider, the slider above C7's heading), `test_the_state_history_s_years_filter_sits_between_the_figures_and_c7` (the same order at 1280, 1850, 1100 and 390 px, the slider's own row at the measure from 1280 px) and `test_a_range_holding_no_election_shows_the_note` (no heading in the card); `test_space_separates_every_card` (`tests/e2e/test_dashboard_e2e_cards.py`) fails on `/state/GA` at every width without (e)'s rule.

## D123: `/states` reads N2 again for a per-state history table, through `state_view.states_history` (#641; amends D107, D116(a), D121(f))

**Date:** 2026-11-25

**Context.** #641 (a split child of #623, C11's map) adds a table on `/states` with each state's four history figures (D120): elections with electors appointed, the first election in this dataset, elections with a popular vote to choose electors, and the change in electors appointed. One response serves every state's rows per election, N2 (`/v1/elections/states`), which D107(d) retired when #562 removed its last reader: `api.ELECTION_STATES_PATH` was deleted and the D070(b) guard asserted that no request named N2 (`RETIRED_N2`). D120's #640 amendment named the path the table must take and left three residuals to #641: an equivalent of the page's row check before the collapse, a ruling on a third cell state for refused rows, and a spy on the `/states` render. The owner settled seven questions at the plan gate (2026-11-25) and the CSV form after it.

**Decision.**
- **(a) N2 returns as `/states`' read (amends D107(d)).** `api.ELECTION_STATES_PATH` is restored as a literal in `/states`' `on_miss`, filled on a miss (D074(ii)); D072's prefetch extent is unchanged. The page reads it in its own inner `try` after the roster (D096(d)'s pattern): an `ApiUnavailable` there sets it to `None`, so a failed or slow fill degrades only the history section. Two caveats: the fetch timeout is per socket operation, so a slow body can overrun the 2 s render deadline rather than degrade the section; and a failed visitor fill is not back-filled, so each cold visitor retries. **Flip condition:** N2 moves to the prefetch (amending D072) if the post-deploy D071(g) re-measure on `/states` (#641's AC5) exceeds D071(g), or the section degrades on a warm origin.
- **(b) The guard (replaces `RETIRED_N2`).** N2's recording joins the guard's `FIXTURE_FILES`; its fill is pinned to `/states`' render by the per-page slice `STATES_PAGE_MISSES` (and the full `SERVED` order, `STATES_MISSES` last, since `/states` renders after every `/state/GA…` page), and a registry pin asserts `/states` is the only page declaring it, so a second reader is a deliberate edit.
- **(c) One shared path, `state_view.states_history(body, roster_states, served, source)`.** It returns each roster state's `HistoryFigures`, or `None` for a state whose rows are refused, keyed by USPS code in roster order; `source` is passed in, since `state_view` names no `api` constant. **Body-level faults** raise `TypeError` and the whole section degrades: no non-empty list of rows, a row that is not a mapping, a row whose `state_usps` is no roster code (D006: the roster is the authority; this also catches a missing or non-text code), or every roster state refused (a fault of the whole response; owner). A missing `meta.provenance` degrades it at the page, which reads it. There is **no provenance-against-the-index check**: `View.get` already refuses a body of another snapshot version. **Per-state faults** read `None` for that state alone: `state_view.rows` raising `KeyError` or `TypeError` (an unserved year, a year of the wrong type, a state with no rows, since `rows` refuses an empty list), or `state_view.collapsed(state_view.electors, …)` returning `None` (a year's rows that disagree, a gap). Any other exception propagates.
- **(d) D120's residuals discharged.** (1) `state_view.rows` runs on each state's grouped rows before the collapse; its own `state_usps` check is a no-op after grouping, and the body-level roster check stands in for it. The table's state name and link come from the roster, never N2's own name field; a roster name with nothing in it shows the state's code instead (owner), on the table and the picker's list (`pages/states.py::link_text`). (2) The third cell state: a refused state reads `labels.UNAVAILABLE_CELL` in all four figure cells, the words its own page shows for the same fault, with a note under the table while any row shows it. (3) The spy is `TestStatesHistory.test_the_render_reads_the_shared_path`.
- **(e) One wording of a figure.** `state_view.history_cell(figures, key)` words each of the four `history_figures` figures as `(value, rest)` (the unrecognized and no-figure branches included); the state page's figures (`pages/state.py::_figures`) and the table's cells both call it, so the two pages cannot word a figure differently. A cell shows the value half, and the popular-vote cell its count and N (`labels.STATES_COUNT_OF`).
- **(f) C11's map (amends D121(f)).** A refused state (`None`) is left out of the map's `locations` as *No figure* and *Unrecognized value* are; its legend wording is #623's `ba` item.
- **(g) The CSV carries the figures (amends D116(a); owner).** The table's 51 rows keep D075's rule that the file holds the rows the table shows. The four figure columns are page-only, and the download carries their raw values as CSV-only `extra` columns under metric keys, not `/v1` fields: `state_elections_count`, `state_first_election`, `state_pv_elections_count`, `state_pv_elections_n` and `state_electors_change` (a fall as `-2`, never the page's minus sign). They join `export.EC_FIELDS`, since they are computed from `state_electoral_votes` and `pv_status`. A figure the page shows no number for is empty: no figure, an unrecognized value or a refused state, with both popular-vote columns empty together. Since that empty cell is no null, the table passes its own closing preamble line in place of `export.NULL_LINE` (owner), through a new `null_line` parameter of `components.table`, `export.csv_text` and `export.preamble`, defaulting to `NULL_LINE` for every other table. Option (a), downloading N2's per-state-year rows, was approved first and dropped: it breaks D075's one-row-list rule, and `TestEveryTable` refuses a file with another row count.
- **(h) Layout (owner).** Two cards, both direct children of the `states` success element: the history section first (its heading, intro, table, notes and column-name list, or its own unavailable sentence), then the list of states, so the table, and later the map, is not under 51 links on a phone. The lede no longer says "Open one…", which was false on the degraded page.

**Rationale.** The figures must be the state page's figures, and only a shared function makes that structural. The roster stays the authority on which states exist, and a fault in one state's rows should cost that state's row, not the table.

**Guards.** `tests/unit/test_dashboard_states.py`: `TestStatesTable` (51 rows; headers; AC2's GA and TX cells against the state pages' rendered figures; a refused state; the download's columns, raw values, notes and closing line; the column-name list; a blank roster name; the card order), `TestStatesTableDegraded` (an unread, failed or malformed N2 degrades the section alone), `TestStatesHistory` (body faults, per-state faults, propagation, the spy), `TestHistoryValues` and `TestHistoryCell` (including the state page's four figures through it). `TestN2Fixture.test_each_state_equals_its_state_history` (`test_dashboard_state.py`, GA and TX, year sets both ways). The D070(b) guard (`STATES_MISSES`, `STATES_PAGE_MISSES`, the registry pin, the download id). `test_dashboard_export.py`: the table in `TABLES`, N2 in `READS_BEFORE["/states"]`, the doctored N2 in `DOCTORED` and `UNRECOGNIZED_CELLS`, and `test_only_the_states_history_download_carries_figure_columns`. `CARD_COUNTS["/states"]` (`tests/unit/test_dashboard_cards.py`) and `CARD_PAGES["/states"]` (`tests/e2e/test_dashboard_e2e_cards.py`) are 2; the e2e layout check holds the table.

## D124: Chart C11, the `/states` map, shades each state on a continuous ramp of its own number, under the registry flag `map_ramp`, with a metric dropdown; its colorbar is horizontal with numbered ticks

**Date:** 2026-11-27
**Amends:** D121(a), (d), (d′), (e), (g) and (h), and D121's #639 amendment (its shape and stops bullets) · **Builds on:** D073, D088, D091, D095(f), D099, D100(b), D109, D111, D121, D122(a), D123 · **Issue:** #623 (chart C11, with the scope its issue comment added from #639); architect review (issue comment 7212484232) and re-review, 2026-11-26 and 2026-11-27; owner redirect at the plan gate, 2026-11-27 (a continuous ramp in place of three bins, a linear scale for every metric, the flag renamed); `ba` spec re-run, 2026-11-27, approved at the plan gate

**Context.** D121 designed the map as three flat bins per metric, with fixed per-metric breaks worded as ranges on the colorbar, and #639 built the rules for that shape under the flag `map_bins`. At #623's plan gate the owner replaced the bins with a continuous ramp: each state shaded by its own number, from the lowest number on the map to the highest, on a linear scale for every metric, the change in electors appointed included. Fixed breaks would also have clamped as counts grow with each election. The plan measured the spread over the recorded N2 (states per fifth of a linear ramp, low to high): elections 3·2·8·8·30; popular-vote elections 3·2·8·10·28; first election 30·8·7·3·3; change −11 to +50, 26·21·1·2·1, with 0 at 18% of the ramp and 33 states within ±5. The first three are the real shape (most states took part in every election since 1824); the change map compresses its sign, and the owner chose the linear scale for it anyway, to be checked by eye before merge.

**Decision.**
- **(a) The flag (amends D121(b) and the #639 amendment's flag bullet).** `Chart.map_bins` is renamed `map_ramp` everywhere it is read: `charts.py` (the registry, `registry_problems`, `_is_map`, `trace_type_problems`, `color_problems`, `figure_problems`), `components.chart`, `ISSUED` and the test class `TestMapRamp` (was `TestMapBins`). Only `True` admits, as before. `CHARTS["C11"] = Chart("/states", "states-history", map_ramp=True)` is its one live row. Decision entries that name `map_bins` stay as written.
- **(b) The shape (amends D121(a) and the #639 amendment's shape bullet).** `z` is the value itself: a non-empty list of numbers, one per location, never a bool. `zmin` and `zmax` are numbers, never bools, with `zmin < zmax`, and every `z` lies between them. C11 sets them to the lowest and highest drawn values, and where every drawn value is equal, `zmax = zmin + 1`, so the scale is never empty (owner, re-run `ba` question 3; the last tick then names a number no state holds). `charts.map_problems` checks each comparison only after it has checked the kind of both operands, so it stays total (D099). `MAP_BIN_COUNT` is removed.
- **(c) The stops (amends D121(e) and the #639 amendment's stops bullet).** `charts.map_colorscale(ramp)` returns three evenly spaced stops through the ramp's three tokens, `[[0.0, t1], [0.5, t2], [1.0, t3]]`, which plotly.js interpolates in RGB. `map_problems` keeps its one equality check against it, so no stop can be off a ramp's tokens or `var(--page)`, and #639's stepwise scale is refused. The six tokens and their values are unchanged.
- **(d) Direction (amends D121(e)).** For every metric the lowest value sits nearest the page (stop 1) and the highest farthest (stop 3): in Light the high end is darkest, in Dark the lightest. No page text says "darker" or "lighter" means more; the caption says "the more the color stands out from the page's background". The elections count, the first election and the change are red, the count of elections with a popular vote blue (D109). The colors between the stops are no token, so `TestChartColors` now samples each ramp's RGB interpolant, 64 points per segment (`RAMP_SAMPLES`), and holds every sample to 3:1 on `--page` and on `MAP_BORDER` in both palettes: the lowest sample of each ramp is its stop 1, at 3.02 to 3.05:1 (measured 2026-11-27). Contrast with the page never decreases along the sampled interpolant.
- **(e) The colorbar (amends D121(d) and (d′)).** Horizontal (`orientation: "h"`), with no title (F7). `tickmode` `"array"`; `tickvals` two or more numbers, strictly rising, the first `zmin` and the last `zmax`; `ticktext` one non-blank string per tick, no two alike. C11's ticks are `zmin` and `zmax`, plus 0 for the change where the scale spans it (the optional rounded middle is not used). The tick labels are numbers in the table's value format (`pages/states.py::tick_text`, `ba` rule): a bare count, a year with no separator ("1824"), the change signed ("+50", U+2212 "−11", an unsigned "0"), never a word and never the table's "{count} of {n}", since a tick is a point on the scale, not a state. D121(d′)'s fixed breaks are withdrawn.
- **(f) The colorbar's placement and size keys (the #639 amendment's open item).** `MAP_COLORBAR_KEYS` gains exactly two: `orientation`, which where set must be `"h"`, and `thickness`, which where set must be a number, never a bool, from 8 to 30 px (`charts.MAP_COLORBAR_THICKNESS`). Every other placement or size key (`len`, `lenmode`, `x`, `y`, anchors, `thicknessmode`, `xpad`, …) stays refused. C11 uses 12 px. **Evidence** (Chromium through Playwright, 2026-11-27, every metric at 390 and 360 px, `thickness` 8, 12 and 30 set on the drawn graph): the bar's drawn height equals the thickness (8, 12, 30); every tick label is drawn and inside the width (leftmost edge 26 px, rightmost 364 px at 390 and 334 px at 360); the geo frame stays inside the 330 px figure (its bottom at 304 px at 390 and 296 px at 360 with a 30 px bar); no sideways scroll. The same run found that with no side margin plotly.js hid an end label that would cross the figure's edge ("1824", "1964", "−11", "+50", each drawn 0 px wide), so C11 sets 16 px side margins (`C11_SIDE_PX`), after which every end label is drawn. `test_c11_is_readable_at_phone_width` holds these at 390 and 360 px for every metric.
- **(g) Height and width (amends D121(h)).** The figure's height is fixed at 330 px (`C11_HEIGHT_PX`), since the server does not know the width; at phone width the projection fits the width. `components.chart` gives a `map_ramp` chart's figure the class `chart-map`, and `style.css` caps `.chart-map .chart-graph` at 36rem, since a wider drawing adds only page color at its sides. The map is still drawn at every width, with no breakpoint that hides it.
- **(h) Non-color access (amends D121(g); WCAG 1.4.1).** Shades differ by color alone. A state's number reaches a reader without color through the companion table (every state and DC, every figure), the colorbar's numbered ticks, and on desktop the hover, which writes the state, the figure's header and the table's cell (`labels.C11_HOVER`, one `cell_text` shared with the table, D091, D123(e)). Hover is not a phone readout, and the page key says so (`labels.C11_PHONE_NOTE`).
- **(i) The query and the dropdown.** One query key, `metric`, a closed vocabulary (`state_view.HISTORY_KEYS`); `pages/states.py::parse_metric` keeps a known value other than the default, `state_elections_count`, which the query never names (D073). It is the page's `query=` parser, so `og:url` names the chosen figure. `components.dropdown_filter` gains keyword-only `clearable` (default `True`); `/states` passes `False`. Its options are `labels.STATES_HISTORY_HEADERS` in `HISTORY_KEYS` order (owner, `ba` question 5). A change of figure writes the normalized query (`no_update` when unchanged), and the router re-renders the page from the cache: no API request, and the table and its download are byte for byte the same. At 390 and 360 px the long change option already wraps in the open list, but the chosen value was cut with an ellipsis (its box 279 px wide at 360 px holding 498 px of text), so the control's box takes the class `wrapped-choice`, whose rule lets the chosen value wrap.
- **(j) The section and its degraded state (D095(f), D111).** One card: H2, intro, the dropdown, C11 (its page key inside its `figure`), the table, its notes and its column-name list. Everything read from N2 stays inside the table's `try`; the chart and the dropdown are built after it from the checked figures. A degraded N2 removes the map, the dropdown, the page's `dcc.Location` and `FILTER_SENTENCE` together, with the section's one sentence (`STATES_HISTORY_UNAVAILABLE`, reworded to name the map and table); the list, the H1 and the success marker stay. Where no state has a number for the chosen figure, `labels.C11_NO_FIGURES` stands in the chart's place.
- **(k) D122(a)'s reading on `/states`.** The dropdown sits directly above the map it changes and above the table it does not; the filter sentence says so ("the table always shows all four"), and the table and its download do not change with it. The rule's "below what it does not narrow" is read as satisfied by the sentence on a section whose one control chooses a chart's series: moving the table above the map would put the record between the control and what it changes.
- **(l) The page key and AC5's "legend" (D121(f)).** `components.chart` gains keyword-only `legend_key`, page text in a `chart-key` box inside the chart's `figure`, after the drawing and before the caption, in the drawn and the not-drawn render alike. C11's key holds `labels.C11_COLOR_NOTE`, then `labels.C11_NO_FIGURE_KEY` only when some state is left out, then `labels.C11_PHONE_NOTE` (owner). The colorbar is drawn by plotly.js and does not survive a blocked CDN, so AC5's "legend" surviving it is read as the page key.
- **(m) The caption and the Natural Earth credit.** The caption is `labels.C11_CAPTION`, `labels.C11_BASIS[metric]`, then `labels.C11_OUTLINES_CREDIT` ("State outlines are from Natural Earth, which is in the public domain."), and `components.chart` adds `labels.CHART_TABLE_POINTER` (owner, `ba` question 3 of the first run). The direction sentence is in the caption only (owner, re-run question 1).
- **(n) D100(b) for a map.** D100(b)'s "tick text equals the unfiltered render's for every chart" is about a rows or years axis, which no filter may change. The map has neither: its scale is its colorbar, whose ticks follow the figure `metric` chooses, the chart's series key (`SERIES_KEYS["c11"] = ("metric",)`, its first live use).
- **(o) `TestEveryChart`, narrowed as little as the map needs.** (i) An `absent` query whose keys are all series keys of the page's charts must be dropped by the parser (`parser(parse(q)) == []`), since a closed vocabulary drops an unknown value; every other query must still be kept. (ii) A `map_ramp` row is exempt from the `ROW_AXES` check, and its figure is asserted to carry no `xaxis`, `yaxis` or `geo`. (iii) A page with a `query=` parser must list a `FILTERED_TABLES` or a `SERIES_KEYS` entry (`FILTERED_TABLES.get(page, {})` where it reads the keys). And the whole-CSV equality of a companion table no filter reaches now runs on every page, not only on one with no parser.
- **(p) A blocked outline file.** Measured in Chromium: refusing `/assets/usa_110m.json` makes one request and three console errors, Chrome's resource error once and plotly.js's own `unexpected error while fetching topojson file at /assets/usa_110m.json` twice. D088's failure path names one, so the count differs and is recorded here; there is no loop, no state is drawn, and the title, caption, pointer, page key, dropdown and table stay. A load, a change of figure, back and forward make one loopback outline request in all.

**Rationale.** A state's own number, on a scale from the map's lowest to its highest, shows the pattern without a range the reader has to translate, and data-derived ends do not clamp as counts grow. The rules stay one flag, one shape and one builder, and every comparison they add is guarded by kind, so the map's exception costs no other chart a check. The table, the numbered ticks and the hover carry the numbers that color alone cannot.

**Action required.**
- **Owner, before merge:** look at each metric's map by eye, the change map above all (its sign compressed on a linear scale, and the third sentence of `C11_BASIS["state_electors_change"]`), and at the outlines of left-out states (D121(e), (f)).
- **Post-merge:** measure the outline file's transfer size through the front end and decide on a cache rule (D121(i)).

**Guards.** `tests/unit/test_dashboard_charts.py`: `TestMapRamp` (the refusal cases: `z` out of bounds, a bool or other non-number `z`, `zmin` or `zmax` not a number or a bool, `zmin ≥ zmax`, ticks not two or more, not rising or not ending at the bounds, a tick-label length mismatch, #639's stepwise scale, `orientation` other than `"h"`, `thickness` outside 8–30 px or a bool; the admitted forms; the hand-written `MAP_COLORBAR_KEYS` and `MAP_COLORBAR_THICKNESS`), `TestChartBuilder` (the page key in both branches, the `chart-map` class), `ISSUED` with C11, `TestTraceTypes` (C11's choropleth at `data[0]` only), `EXPECTED_KINDS` and `MAP_BASE` (the new shape, holding every key path C11 sets). `tests/unit/test_dashboard_theme.py`: `test_every_shade_a_ramp_draws_meets_3_to_1` and `test_each_ramp_runs_away_from_the_page` (the sampled interpolant). `tests/unit/test_dashboard_states.py`: `TestC11`, `TestC11Reconciliation` (GA's and TX's hover equal the table cell and the state page for every metric; for every metric `set(locations)` equals the states with a figure and is a subset of `usa_110m.json`'s ids; doctored unrecognized, refused and one-election states left out; the one-value rule; no state with a number), `TestMetricQuery` and `TestC11Degraded`. `tests/unit/test_dashboard_export.py`: `CHART_QUERIES["/states"]`, `SERIES_KEYS`, `SERVED_ROWS["C11"]`, `SECTION_UNAVAILABLE["C11"]`, `CALLBACK_OUTPUTS` and (o). `tests/unit/test_dashboard_ledes.py`: `BREAKS["pages.states"]`. `TestDropdownFilter.test_clearable_is_true_unless_a_caller_says_otherwise` (`test_dashboard_elections.py`). In a browser, `tests/e2e/test_dashboard_e2e_states.py`: at 390 and 360 px for every metric the map, colorbar, ticks and key inside the width (and (f)'s thickness evidence); the change option wrapping; a drag that does not pan and a touch swipe that scrolls; a hover and a click on TX; a change of figure with back and forward and one outline request; a document load of `?metric=`; a theme switch with TX's fill the RGB interpolation of the resolved tokens within 1 per channel, with no request; a blocked CDN and a blocked outline file.

**Amendment (#623, 2026-11-27; PR #652 code review round 1, architect scope ruling, owner "all as recommended").** (e): the change map's 0 tick is kept only when 0 sits at least `C11_ZERO_TICK_MIN_FRACTION` (0.1, in `pages/states.py`) of the bar's length from each end; otherwise its ticks are the two ends only. The owner's note: the data changes only every four years and each state's first count never changes, so the ends are unlikely to move for decades; the rule guards a near-zero end. Tests: `TestC11Reconciliation.test_the_zero_tick_s_least_share_is_a_tenth` and `test_the_change_keeps_its_zero_tick_only_a_tenth_from_each_end` (`test_dashboard_states.py`). (f): the 8–30 px thickness bounds are a dated hand measurement (2026-11-27), not an e2e check; the e2e holds C11's 12 px only, and an e2e of the bounds is #655. This corrects (f) and the Guards line, which said the e2e holds them. (i): the metric change's router re-render is the cost #641 deferred to its AC5 memoization trigger; #623 adds C11's figure to it. The page-specific `.wrapped-choice` stays here; the shared rule is #653. **Ramp-fill evidence:** the 3:1 unit tests (`test_every_shade_a_ramp_draws_meets_3_to_1`, `test_each_ramp_runs_away_from_the_page`) check a linear-RGB model of the colors plotly.js draws; the e2e (`test_c11_redraws_on_a_theme_switch_with_no_reload_or_request`) ties it to drawn fills at Texas and at each ramp's two ends, the lowest- and highest-valued drawn states equal to stops 1 and 3 within 1 per channel in both themes; sampling the interior in a browser is #654.

## D125: The dashboard's fetch chokepoint asks the API for gzip and decodes the body itself, under an 8 MiB cap

**Date:** 2026-11-27
**Amends:** D071(d) · **Builds on:** D070(b), D100(e), D123(a) · **Issue:** #494 (a #436 follow-up); architect review (Q1–Q9), 2026-11-27; owner decisions at the plan gate, 2026-11-27 (the cap, the log line, a new entry)

**Context.** `explore.api.fetch` sent no `Accept-Encoding`, so the API's edge sent every response uncompressed. N2 (`/v1/elections/states`), which `/states` fills on a miss (D123(a)), was 681,422 bytes on the wire where the edge sends 27,221 gzipped (measured 2026-11-27 on snapshot `b09807fa…`, `cf-cache-status: HIT`, a weak `ETag`). That fill shares a render's one 2.0 s `MAX_REQUEST_WAIT_S`, so a slow egress path pushes a cold render into its degraded state. D100(e) recorded the gap ("`api.fetch` sends no `Accept-Encoding`; #494"). Asking for gzip adds a decompression path to the one function D070(b) lets read the network, so the cap and the guard change with it.

**Decision.**
- **(a) gzip is requested at the chokepoint (amends D071(d)).** `fetch` sends `Accept-Encoding: gzip` beside `Accept` and `User-Agent`, on every request, the keep-warm ping included. Decoding happens in `fetch` through one private helper, `_decode_body(path, payload, encoding)`, called only from it, after the status check and outside the I/O `try`, so each refusal keeps its own message. `etag_version` already strips the `W/` Cloudflare adds when it compresses; it is unchanged.
- **(b) The cap: `MAX_BODY_BYTES` = 8 MiB, on the wire and decoded.** Derived from the F1 instance's headroom: it uses 119 to 139 MB of its 384 MB, a parsed body takes several times its byte size in memory, and two fills (the refresher's and a visitor's) can run at once. That is about 12 times N2. `fetch` and `_decode_body` read the module global at call time. `test_every_recorded_fixture_is_well_under_the_cap` is a tripwire: every file under `tests/fixtures/dashboard/` must be at most a quarter of the cap.
- **(c) Bounded reads.** `fetch` reads `raw.read(MAX_BODY_BYTES + 1)` whatever the coding, and refuses a body over the cap, so an oversized identity body is never read whole. Trade-off: a bounded read of a body shorter than its `Content-Length` returns short where the unbounded read raised `IncompleteRead`; such a body still fails, as invalid JSON or a truncated gzip stream. gzip goes through `zlib.decompressobj(wbits=31).decompress(payload, MAX_BODY_BYTES + 1)`, never `gzip.decompress`, which has no output bound. Output over the cap or a non-empty `unconsumed_tail` is refused, as are `not eof` (truncated), a non-empty `unused_data` (data after the stream, which also refuses a multi-member stream, on purpose) and `zlib.error` (corrupt). A gzip bomb of four times the cap peaks at about twice the cap in traced memory (zlib builds its output in blocks and joins them), against nearly ten times for an unbounded decompress (measured 2026-11-27).
- **(d) The encoding rule is closed.** The header values come from `headers.get_all("Content-Encoding")`, each stripped and lower-cased. Absent, empty and `identity` mean no coding; `gzip` and `x-gzip` mean gzip. A repeated header, a list (`gzip, identity`) and any other coding (`br`, `deflate`) are refused, naming what was sent, since the request asked for gzip alone. The spellings mirror the inbound table in `TestEncodedDispatch` (D089).
- **(e) The guard (builds on D070(b)).** The data-path lint in `test_dashboard_guards.py` bans `gzip`, `bz2`, `lzma`, `zipfile`, `tarfile`, `zipimport` and `codecs` from every runtime module. `CHOKEPOINT_ONLY = {"urllib": URLLIB_ANYWHERE, "zlib": frozenset()}` replaces the urllib special case: `zlib` may be imported only in `api.py`, only as a plain `import zlib` (`PLAIN_IMPORT_ONLY`), and a `zlib` name is allowed only inside `_decode_body` (`DECODER`). Accepted residual: the lint tracks only the innermost function's name, as the `fetch` rule does. The guard's fake transport answers a request that asks for gzip as the live edge does, with the gzipped fixture, `Content-Encoding: gzip` and a weak `ETag`, so the real `HTTPResponse`, header lookup, bounded read and decoding run in the clean interpreter; the success run asserts that every request asked.
- **(f) One new log line.** Each body `fetch` accepts logs `api body <path> <coding> <wire>-><decoded>` at INFO: the post-deploy evidence that fills arrive compressed (#494's AC4). Its prefix matches neither `api fetch` nor `api ping`, so the runbook's request counts are unchanged.
- **(g) D100(e)'s parenthetical is discharged.** `api.fetch` now sends `Accept-Encoding: gzip`.

**Rationale.** The edge already compresses, so the dashboard only had to ask, and decoding at the chokepoint keeps D070(b)'s rule that one function reads the network. A cap on both the wire and the decoded size bounds what any one response can cost the instance, whatever the edge sends, and a closed encoding rule refuses what the request did not ask for rather than guessing.

**Action required.** After deploy, re-measure D071(g) cold on `/elections` and `/states`, recording the fill times before and after, the `api body` lines and the instance's memory, in the runbook (#494's AC4).

**Guards.** `tests/unit/test_dashboard_app.py`: `TestFetch` (the request asks for gzip; a gzip body with a weak `ETag` reads the same body and version; every spelling of gzip and of identity; the read bounded at the cap plus one; the cap read at call time; every refusal with its message; the boundaries at the cap and one byte over for both codings; a gzip bomb at the real cap under a `tracemalloc` peak bound; the `api body` line), `TestDecodeBody` (each refusal directly, and what it keeps), `test_every_recorded_fixture_is_well_under_the_cap`. `tests/unit/test_dashboard_guards.py`: `BANNED_MODULES`, `CHOKEPOINT_ONLY`, `PLAIN_IMPORT_ONLY`, `DECODER`, the new rows of `test_the_lint_rules_flag_what_they_should`, the gzip answer in `test_the_fake_transport_answers_the_api_host_only`, and the success run's `ASKED_GZIP` assertion.

**Amendment (2026-11-27, PR #657 code review).** Changes from (c), (e), (f) and the Guards as first written:
- **(c)** `_decode_body` no longer checks `unconsumed_tail`. zlib leaves input unconsumed only when the output reaches `max_length`, which is the cap plus one, and the length check already refuses that output.
- **(e)** The lint now also flags `zlib` in three more forms:
  - a `zlib` attribute anywhere (`api.zlib`);
  - a `zlib` alias in a `from` import at any level, relative imports included;
  - the string `"zlib"` outside `api._decode_body`.

  What stays allowed: a plain `import zlib` in `api.py`, and the name `zlib` (or the string) inside `_decode_body`. Re-exported modules other than `zlib` (`from explore.api import urllib`) are #658's.
- **(e)** `test_only_fetch_calls_the_decoder` holds (a)'s claim that only `fetch` calls `_decode_body`.
- **(f)** The `api body` line is logged after the JSON object check, so it marks exactly the bodies `fetch` returns.
- **Guards.** The Guards above also gain three tests:
  - `test_a_body_refused_after_decoding_logs_no_api_body_line` (`test_dashboard_app.py`);
  - `test_every_banned_module_is_flagged_even_in_the_chokepoint` (`test_dashboard_guards.py`);
  - `test_the_decoder_call_site_rule_finds_what_it_should` (`test_dashboard_guards.py`).

  The refusal tests also match each message whole and assert that it was not re-wrapped.

---

## D126: The dashboard serves `/robots.txt` and a generated `/sitemap.xml`, and prefetches the state roster and the candidate index for it

**Date:** 2026-11-28
**Builds on:** D071(g), D073, D074 · **Amends:** D072 (the prefetch extent) ·
**Decided by:** the owner at #508's plan gate (2026-11-28), on the architect's review

**Context.** #508 asks the dashboard to tell search engines every real page. A page's server
HTML holds only its title and Open Graph tags (D071(a)); its links render after the routing
callback, so a crawler finds pages only by rendering them. The sitemap must be derived from
data the app already holds, never from literals and never fetched at request time (D071(g)).
Its three sources are the elections index, the state roster (`/v1/elections/{year_max}`) and
the candidate index (`/v1/candidates`). Under D072 only the index was prefetched: the roster
and the candidate index were filled on a visitor's miss, so on a quiet instance the sitemap
could lack every state and candidate page indefinitely.

**Decision.**
- **(a) Both crawler files are Flask routes, not static files.** `/robots.txt` is
  `text/plain; charset=utf-8`, `/sitemap.xml` `application/xml; charset=utf-8`, both
  `Cache-Control: public, max-age=3600`. The deploy-root allow-list is unchanged.
- **(b) The prefetch extent gains the roster and the candidate index (amends D072).** The
  three state pages and `/states` declare `ROSTER_PATH` in `prefetch=`, and the candidate
  history `CANDIDATES_PATH`; both leave `on_miss`. `Client.refresh` fills literal paths first,
  then resolves each template over `COVERAGE_VARS` from the **fresh** same-version index
  (`source_path(path, fresh.responses.__getitem__)`), on the refresher thread before the
  atomic swap. No request waits on the API, so D071(g)/D073 hold. A prefetched template may
  name coverage variables only, and only beside a prefetched index (`TestRegistryContracts`).
  This also closes D074's window in which an unserved `/state/ZZ` kept a canonical link
  until a render filled the roster.
- **(c) The failure surface widens, accepted.** A failing roster or candidate-index fetch, or
  a malformed `coverage.year_max`, now fails the whole refresh, as a failing index already
  did. A warm instance keeps its old snapshot; a cold one has none, so every page degrades
  rather than only the state and candidate pages. Fill cost: four per refresh, against
  `FILL_BURST` 10. #343's design treated warming the roster as a side effect of its backfill;
  that is done here, and #343 still owns anything filled after the swap.
- **(d) The URL set: the registry and the snapshot only.** `explore/crawl.py` lists every
  registered page but the custom 404: a static page as its path (so #505's and #519's pages
  join with no change), a templated one once per value of its variables, substituted by name
  (`year` from `elections_view.served_years`, `usps` from `state_view.roster`, `slug` from
  `candidate_view.listed`, the readings each page's judge uses). A template naming any other
  variable raises. `app.py` keeps a path only if `resolve` finds it with checked variables
  and a canonical URL equal to itself, and logs any other at error level. No `lastmod`.
- **(e) Not ready is 503, never a partial list.** No snapshot, or one missing a source, or a
  malformed one: 503, empty body, `Retry-After: 60`, `Cache-Control: no-store`, so no cache
  holds a cold instance's answer. A malformed candidate index names no slug (all or nothing),
  so the sitemap lists no candidate page, as the router then 404s them.
- **(f) `robots.txt` disallows nothing.** Not `/_dash-*`, not `/assets/`: a crawler must fetch
  Dash's layout, dependencies, component suites and update callback to render any page, and
  none of them is an HTML page a result could show.
- **(g) The canary checks `/robots.txt` is 200 and names the sitemap.** Submitting the
  sitemap to Google and Bing is the owner's, recorded in `docs/deploy-dashboard.md` §8.

**Rationale.** Prefetching makes the sitemap complete on every warm instance without a
request-time fetch, and #515 (E16's audit tool) reads it as "every page", so completeness is a
requirement rather than a nicety. Resolving through `resolve` ties every listed URL to D073's
own rule. A 503 is what crawlers retry; a partial list could be read as the whole site.

**Guards.** `tests/unit/test_dashboard_crawl.py` (`TestSitemap`, `TestCrawlModule`,
`TestRobots`, `TestRefresh`); `TestCache.test_the_process_client_prefetches_what_pages_register`
and `TestRegistryContracts` in `tests/unit/test_dashboard_app.py`; the success run's prefetch
order and crawler no-request check in `tests/unit/test_dashboard_guards.py`; `ROUTES` in
`tests/unit/test_dashboard_export.py`; the canary's robots tests in
`tests/unit/test_dashboard_canary.py`.

**Related:** D071, D072, D073, D074, #343, #505, #508, #515, #519.

**Amendment (2026-11-28, PR #663 code review; owner's ruling on the architect's scope ruling).** Changes from (d) and (e) as first written:
- **(d)** The values come from **the enumerator each page's judge is defined on**, one per path variable: `election_view.index_years` (the election pages' `served_year`), `state_view.roster_states` (`on_roster`, with its `coverage.year_max` check) and `candidate_view.index_slugs` (`on_index`, all or nothing). `crawl.READERS` maps each variable to its source and enumerator, and `crawl.SOURCES` is derived from it. The sitemap and the router therefore agree by construction. `app.sitemap_urls` still resolves every path, and **any path that is not found, not checked, or not its own canonical URL is a defect: one error log and a 503**, never a path left out. As first written, a refused path was logged and dropped, which could serve a partial list cached for an hour (the review reproduced it with a roster whose rows named another year than its coverage), and the years were read through `elections_view.served_years`, which needs `year_min` and refuses an out-of-span row, so an index the router served from could make the sitemap 503.
- **(e)** **Every malformed source is a 503**, the candidate index included: the carve-out that listed no candidate page and answered 200 is removed. The route catches only `KeyError` and `TypeError`, the data faults `api.coverage_vars` (for the elections index) and the enumerators raise; a `ValueError` (a template naming a variable with no reader) is a programming error and reaches Flask as a 500.
- **D123(c)'s signature:** `states_history`'s second parameter is renamed `roster_codes` (it was `roster_states`), since `state_view.roster_states` is now the roster's enumerator; behavior is unchanged.
- **Deferred:** building the sitemap once per snapshot rather than per request (#664), and merging the three `rows_of`-style accessors with `state_view.served_years` reusing `election_view.index_years` (#665).
- **Guards.** `tests/unit/test_dashboard_crawl.py` gains `test_a_cold_cache_answers_503_with_no_fetch_or_wait`, `test_a_malformed_source_answers_503_never_a_partial_list`, `test_an_index_the_router_serves_from_lists_every_page`, `test_any_path_that_does_not_resolve_to_itself_answers_503`, `test_a_template_with_no_reader_is_a_server_error_not_a_503`, `test_the_values_are_read_from_the_sources_alone` and `TestRefreshFromTheFreshIndex`.

## D127: The privacy page is a static page linked from a site footer on every page; the D070(b) guard gains a static branch and a source lint

**Date:** 2026-11-29
**Builds on:** D070(b), D086, D111, D126 · **Amends:** the D070(b) guard's contract (the
refused run no longer requires every non-404 page to degrade) ·
**Decided by:** the owner at #505's plan gate (2026-11-29), on the architect's review

**Context.** #505 adds a privacy page, live before #506's tracker, and a link to it on every
page, including the not-found and degraded states, which render without data. The provenance
footer is built from a response and shows only on success, and the site navigation holds at
most four entries (D086), so neither can carry the link. The D070(b) guard required every page
but the custom 404 page to render its success marker only from data and its degraded sentence
with the API refused; a page that reads no data has no degraded state.

**Decision.**
- **(a) The site footer.** `components.site_footer()`, an `html.Footer` holding one `dcc.Link`
  to `/privacy`, sits in `app.layout` after `html.Main(dash.page_container)`: outside the page
  container, so every page state shows it and Pages navigation never re-mounts it; outside
  `main` and any sectioning element, so it is the page's one `contentinfo` landmark (the
  provenance footer, inside `main`, maps to none). It is not navigation: D086's cap does not
  reach it and it carries no current-page mark. Dash's default index template wraps its
  scripts in a `<footer>`, an empty second `contentinfo` landmark, so the app's
  `index_string` uses a `div` there (`app.index_without_a_footer`; the import fails unless
  Dash's template has exactly one such wrapper). It shares the page column's width rule.
- **(b) A static page is derived, not declared.** `app.is_static_page(p)`: not the custom 404
  page, `prefetch == ()` and `on_miss == ()`. At import, such a page must declare a `success`
  marker and no `validate` or `query` (`app.static_page_problems`, run over the registry by
  `app.check_static_pages`; `test_the_static_page_check_refuses_a_page_out_of_contract` and
  `test_app_checks_the_static_pages_at_import`). A data page that forgot its
  declarations lands in this branch and fails it, since it degrades with the API refused; an
  undeclared read already fails `TestRegistryCoverage`.
- **(c) The guard's third branch.** The guard's `PAGES` excludes static pages and its
  `STATIC_PAGES` holds them. The **refused run** renders each and requires its marker and no
  degraded sentence; the **success run** requires the same and that its render requests nothing
  (`REQUESTED` unchanged). `STATIC_PAGES` is pinned to `["pages.privacy"]`, so the branch is
  shown to run and a page that stops reading data is a deliberate edit.
  `test_a_static_page_without_its_marker_offline_fails_the_refused_run` and
  `test_a_static_page_that_reads_the_api_fails_the_success_run` show each branch can fail.
- **(d) The source lint is the guard on what a static page may do.** The runs render layouts
  only, so a callback, or a read inside a layout `try` that still renders the marker, would pass
  them. `test_a_static_page_imports_no_api_and_registers_no_callback` reads each static page's
  module and fails any import of `explore.api` (absolute, `from explore import api`, relative),
  an `.api` attribute, `CLIENT`, `callback`, `clientside_callback`, `__import__` or
  `import_module`, by name or imported under any alias (`from dash import callback as cb`);
  `test_the_static_page_lint_catches_the_listed_ways` pins the shapes.
- **(e)** `coverage_problems` and `TestNotFoundTitle` are unchanged: a static page declares and
  renders its marker and has no `validate`. The e2e card test's painted set widens from
  `main *` to `main *, .site-footer, .site-footer *`, since on the privacy page the site footer,
  not a provenance footer, is what follows the last card, and `/privacy` joins the layout checks
  at every width (its text wraps anywhere, `#privacy-page p, #privacy-page li`, since it names
  hosts and a line of code with no break opportunity). `/privacy` is in the D126 sitemap by
  construction (`crawl.sitemap_paths` lists every registered page).
- **(f) Before #506.** The page describes Umami as the measurement the site "is set up to" use,
  and one sentence, `labels.PRIVACY_NOT_YET_ON`, says it is not turned on yet;
  `test_it_says_umami_is_not_on_yet` pins it. #506 deletes the constant and inverts that test
  (the note on #506).

**Rationale.** A footer in the shared layout is the one place every page state renders. Deriving
"static" from the declarations leaves no second statement of the same fact to disagree with
them, and the source lint closes the gap the runs cannot see. The pinned removable sentence keeps
the page from stating collection that is not happening, and makes #506's edit impossible to
forget.

**Residual.** The lint reads source, so a reach built at runtime (`getattr` on a string, `exec`,
`eval`) is not seen, as with the repo's other source lints. The contact address is a second copy
of the blog's (`labels.PRIVACY_CONTACT_EMAIL`), which changes only with it.

## D128: Dashboard analytics: Umami Cloud, shared with the blog's website, with a closed set of four events whose addresses carry no query

**Date:** 2026-11-29
**Builds on:** D070(b), D071, D087, D126, D127 · **Amends:** D127(f) (the "not yet on"
sentence is gone) ·
**Decided by:** the owner at #506's plan gate (2026-11-29), on #504's decision draft (on #506)
and the architect's review and follow-up ruling

**Context.** #503 put the dashboard at up to about 200 pageviews a month (ceiling about 950)
and the blog at about 257. Umami Cloud's Hobby plan allows one website and 100K events a month;
each pageview, each custom event and each stored event property counts as one event
(`docs/traffic.md` §10.1). #504 checked the tracker against the dashboard's single-page
routing: it wraps `history.pushState`, which Dash uses both for page changes and for filter
writes, so without a hook every filter change would be a pageview (§10.3).

**Decision.** The dashboard's one browser-side third-party script besides plotly.js (D087) is
Umami's tracker.
- **(a) Provider and website.** Umami Cloud, Hobby plan, on the blog's account (owner,
  2026-11-13). The dashboard's tag uses the blog's website id (`config.UMAMI_WEBSITE_ID`, read
  from the blog's published tag); reports read the dashboard alone with the console's Hostname
  filter (§10.2). Fallback if it stops fitting: Cloudflare Web Analytics.
- **(b) Hosts.** The script loads from `config.UMAMI_SCRIPT_HOST` (`cloud.umami.is`); the
  tracker sends to `config.UMAMI_COLLECT_HOST` (`gateway.umami.is`), its default with no
  `data-host-url`. A reader's browser makes both requests; the server makes neither (D070(b) is
  unaffected). Umami sets no cookie; the tracker's only use of browser storage is reading the
  opt-out key (its code as served, read 2026-11-29).
- **(c) The tag** (`app.ANALYTICS_TAG`), on every index response, once, with exactly these
  attributes, which `test_its_attributes_are_exactly_these` pins: `src`, `defer`,
  `data-website-id`, `data-before-send` (`__exploreBeforeSend`), and `data-domains` =
  `config.CANONICAL_HOST`. So **any host but the canonical one sends nothing**: local runs, the
  e2e server, App Engine version hosts. The probe's `other-host` scenario observes it with the
  real tracker on a local host (§10.5); after deploy, #506's last criterion checks the console's
  Hostname list (owner, PR #671 round 1, DQ3). No
  `data-performance` (no Web Vitals), no `data-exclude-search` (the landing keeps its campaign
  tags), no `data-tag`, no salt or distinct-id attributes, and no element on the site carries a
  `data-umami-*` attribute.
- **(d) The analytics head script** (`app.ANALYTICS_HEAD_SCRIPT`), inline, after the theme
  script and before the tag, built from constants:
  - the before-send hook. Its pageview branch is #504's reference hook: a pageview whose path
    equals the previous pageview's is dropped, so a filter change, and a Back or Forward to a
    same-path view, is no pageview. Its custom-event branch returns a copy whose `url`, and whose
    `referrer` when it is this site, keep their origin and path and lose their query and hash
    (another site's referrer is kept whole), so **no custom event records a filter's value**
    (option A, owner, on the architect's ruling; another site's referrer reconfirmed, PR #671
    round 1).
  - **Events, a closed set of four** (`app.ANALYTICS_EVENTS`):

    | Event | Property | Sent when |
    |---|---|---|
    | `csv-download` | `table`: the link id without `export.LINK_ID_SUFFIX` | a click on a CSV download link |
    | `theme-choice` | `theme`: `dark`, `auto` or `light` | a click on a theme button, the pressed one included |
    | `api-docs-link` | none | a click on the navigation's API docs link (a middle click is not counted) |
    | `filter-change` | `filter`: the names in `app.FILTER_EVENT_KEYS` of the keys that changed, sorted, comma-joined | a `pushState`/`replaceState` that keeps the path and changes an allow-listed query key |

    `filter-change` is **a same-path URL write that changes an allow-listed key; its property
    names the keys whose values changed** (owner, PR #671 round 1, DQ1, replacing "a reader's
    change through one of its controls"). Whatever made the write counts: a control, or a
    navigation link to the page already shown, which clears its filters. One write sends one
    event. Its keys are a closed table: `year_from`/`year_to` (sent as one value, `years`), `pv`, `state`,
    `candidate`, `pv_status`, `electoral_count_status`, and `metric` (C11's figure); a change to
    no allowed key (a landing's `utm_*` tags, click codes) sends nothing. It comes from the
    script's own `history` wrapper, not the hook, so Back and Forward (`popstate`) send none.
    Events are sent only on committed actions: clicks, and a slider's URL write, which happens on
    release (no slider sets `updatemode`: `test_no_slider_updates_while_dragging`).
  - one capture-phase click listener that never cancels a click, so a `data:` download link and
    the same-tab API docs link behave as without the script; Umami's own `data-umami-event`
    anchor handling was avoided because it can cancel and re-navigate a link (inferred from the
    tracker's code, not observed).
  - every send through one guard: with the tracker blocked (`window.umami` undefined) the page
    behaves exactly as without it
    (`test_with_umamis_script_blocked_every_control_still_works`).
- **(e) Our own traffic.** The owner's browsers set `localStorage` `umami.disabled`
  (`config.UMAMI_OPT_OUT_KEY`) on the dashboard's host. Every tool that drives a browser over
  the live site sets it in an init script before its first navigation:
  `scripts/measure_dashboard_cold_start.py` does (`configure_context`, unit-tested), and this is
  **binding on #515's audit tool**, which does not exist yet (a comment on #515 states it). The
  probe answers every send locally. Blocking the script is a fallback only for a tool that does
  not time the page. Copies of the key and hosts in `labels` and `scripts/` are cross-checked by
  `TestCopies` (`tests/unit/test_dashboard_analytics.py`).
- **(f) Verification.** `scripts/probe_umami_tracking.py --tagged` runs the real tracker on the
  tagged page (against a local server with `--local-origin`) and fails unless each step sends the
  expected pageviews and events, every event's address and same-site referrer has no query or
  hash, and opt-out, a blocked script and another host send nothing (`docs/traffic.md` §10.5).

**Rationale.** Combined volume is about 2% of the allowance at the planning figure and about
22% at the ceiling, `filter-change` included (§10.1: no filter rate is measured yet; the
ceiling takes ten filter changes per pageview), so one website suffices. The hook keeps a filter change from being a page change while the landing keeps its
query, so tagged links stay attributed. Stripping the query from events keeps AC5's "filter key,
never its value" true of the whole record: a sequence of `filter-change` events carrying full
addresses would record each value a reader set, in order. The page's addresses and referrers
still carry filters (the landing, a Back to a filtered view, a pageview's referrer), which the
privacy page discloses (`labels.PRIVACY_PAGEVIEW_ITEMS`, the referrer item re-specced at PR
#671 round 1, DQ2).

**Residual.**
- **No subresource integrity:** the tag carries no `integrity` attribute. The script's address
  is unversioned, so a pinned hash would break whenever Umami updates it; plotly.js has the same
  residual for its own reasons (D087, #455).
- **The reader's browser request** to two third-party hosts on every page.
- **Unversioned tracker:** a rename of the payload's `url` or `referrer`, or a change in when the
  before-send hook runs, would make the event strip a silent no-op; the protection is re-running
  the probe when the tracker changes.
- **`defer`:** a script host that stalls rather than refusing holds back `DOMContentLoaded`;
  `async` would not. Kept to match the blog's tag; the cold-start tool waits for `commit` only.
- **A future CSP** must allow `script-src https://cloud.umami.is` and
  `connect-src https://gateway.umami.is`, beside `https://cdn.plot.ly` (D087), and the hashes of
  `THEME_HEAD_SCRIPT`, `ANALYTICS_HEAD_SCRIPT` and Dash's own inline scripts (`app.csp_hashes()`
  covers only Dash's).
- **Overage** on Hobby is unresolved (§10.1); ask Umami before the combined count nears 50K a
  month.
- **A land-and-filter visit:** whether it counts as a bounce and gets a visit time is still
  Umami's to report (§10.3).

## D129: The accessibility audit runs axe-core from `axe-playwright-python`'s wheel, in a self-contained on-demand script that covers every registered page

**Date:** 2026-11-29
**Builds on:** D082, D126, D128(e) ·
**Decided by:** the owner at #515's plan gate (2026-11-29), on the plan's research and the
architect's review

**Context.** #515 needs axe-core in the Python Playwright setup with no fetch at run time. Two
ways were compared (the research is recorded on #515): the `axe-playwright-python` package
(0.1.9, MIT, maintained, its wheel vendoring axe-core 4.14.0 as `axe.min.js` and reading it from
disk), and injecting a pinned axe-core ourselves (4.14.1, MPL-2.0). Both support the `wcag22aa`
tag (axe-core 4.5.0 on).

**Decision.**
- (a) **axe comes from `axe-playwright-python==0.1.9`, pinned in the `dev` group.** No axe file
  is committed. A vendored copy would be an MPL-2.0 file in this repo, distributed by being
  public: it would keep its notice, need a pointer to its source (minified is Executable Form,
  MPL §3.2(a)) and an exception in `LICENSE`'s MIT scope. The package keeps that file in
  someone else's distribution, and `uv.lock` pins its hash. `Axe.from_file` keeps the other way
  open, should an axe newer than the package's be needed.
- (b) **The tool is `scripts/a11y_audit.py`, outside `dashboard/`**, so the deploy root's
  allow-list is untouched. It imports nothing from `dashboard/` or `tests/`: it audits the
  deployed site, whose truth is its own HTML and sitemap. Each fact it shares with the dashboard
  is a copy that `tests/unit/test_a11y_audit.py` (and `TestCopies` for the opt-out) checks.
- (c) **Its page table must cover every registered page.** `test_the_tool_covers_every_registered_page`
  fails a page added without the tool auditing it, and one retired while it is still listed.
  Each listed path must route to its page by Dash's router. On a live site, a sitemap path that
  matches none of the tool's templates is a run error. The owner asked for this so that a new
  page carries an accessibility audit with it.
- (d) **Every run attests its own preconditions**: the analytics opt-out read back from the page
  (D128(e)), the theme applied, the rendered state (data, degraded or not found), and a non-zero
  axe pass count. The e2e test asserts the opt-out's presence in every document; Umami's stand-in
  never sends, so "no send" would prove nothing.
- (e) **On demand, not in CI** (#520 may add a CI gate later). Loads are sequential, at least
  0.5 s apart start to start (default 1.0 s), below the 2.5 loads/s knee
  (`docs/deploy-dashboard.md` §12).

**Residual.**
- axe has no rule for a visible focus indicator (WCAG 2.4.7, 2.4.11): the `theme-toggle-focus`
  run audits the page with focus on the toggle, but a clean run does not show a focus ring is
  visible. That check is #517's.
- The audit's loads still reach App Engine's request log (`docs/traffic.md` §6.1); the opt-out
  keeps them out of the pageview and custom-event counts only.

## D130: The accessibility audit's run errors and its pacing claim (amends D129(d) and D129(e))

**Date:** 2026-11-30
**Amends:** D129(d), D129(e) ·
**Decided by:** the owner at PR #673's code-review stops (2026-11-30), on the architect's scope
ruling

**Context.** PR #673's review found that D129's tool recorded less than D129(d) promised, and that
D129(e) misread the runbook. `docs/deploy-dashboard.md` §12 measured 2.5 loads/s as healthy and
puts the knee between 2.5 and 5 loads/s; 2.5 is not the knee.

**Decision.**
- (a) **Amends D129(d).** Every run attests its own state by reading it back from the page, and a
  failed attestation is a run error (exit 1): the analytics opt-out, the applied theme, a
  non-zero axe pass count, for a dropdown run that dropdown's own menu open when axe runs, and
  for the toggle run keyboard focus on the toggle. A **representative** path must also render its
  expected state, data or (for the tool's not-found paths) not found, or the run is an error. A
  sampled sitemap path has no expected state. These are errors too: a page that fails to load or
  to be audited; a page's interaction runs failing as a whole; a failed sitemap fetch; a sitemap
  `<loc>` off the canonical host; and a sitemap path that matches no template. Violations, skipped
  runs and degraded sampled paths do not fail a run.
- (b) **Amends D129(e).** The default interval, 1 s (1 load/s), is well below the 2.5 loads/s that §12
  measured healthy. The floor, 0.5 s (2 loads/s), is below it. Neither is stated relative to
  "the knee".

**Residual.** Injecting axe once per document rather than once per run was deferred (client-side
cost only), to be revisited after #516's production run. The shared script loader is #674.

## D131: The manual accessibility checks are a sibling of the audit tool, and reach AT-SPI through the system Python

**Date:** 2026-11-30
**Builds on:** D129, D130 ·
**Decided by:** the owner at #678's plan gate (2026-11-30), on the architect's review

**Context.** #517 ran the checks axe cannot make (keyboard, the browsers' accessibility trees,
forced colors, reflow) with throwaway scripts that reached into `scripts/a11y_audit.py` by
`sys.path`. #678 commits them. D129(b) describes that tool as self-contained, and Firefox's tree
is read through AT-SPI, whose Python binding (`gi`) is not in `uv.lock`.

**Decision.**
- (a) **The checks are `scripts/a11y_manual.py`, a sibling script that imports `a11y_audit`**
  for the opted-out context, the pacer, the loader and the opt-out read-back. Like the audit it
  imports nothing from `dashboard/` or `tests/`; a fact it shares with the dashboard is read from
  the deployed page or kept as a copy a test pins (`TestDashboardCopies` in
  `tests/unit/test_a11y_manual.py`; Dash's own menu class is pinned by the e2e run, where a menu
  that does not open is the page's error). Its test pages (`TEST_PAGES`) must cover every
  template of `a11y_audit.TEMPLATES`, so D129(c)'s "every registered page" carries over.
- (b) **AT-SPI is reached only through `scripts/a11y_atspi_dump.py`, run as a subprocess under
  the system Python** (`--system-python`, default `/usr/bin/python3`, with `-I`). That helper
  imports only the standard library and `gi`, finds Firefox's document by its URL, and answers in
  JSON. A missing desktop session, `gi`, bus or Playwright browser, or Firefox not on the bus
  before any page's tree has been read, is one plain message and exit 2, never a traceback. After
  the preflight, every other helper failure is that page's error (exit 1). `gi` stays out of
  `uv.lock`.
- (c) **`a11y_audit.open_context` takes the Auto theme and context options** (`forced_colors`,
  `color_scheme`), and `opted_out(page)` is split out of `read_back`. It stays the one place a
  context opens, in both tools; the manual tool opens no context and loads no page except through
  it and `a11y_audit.load`, behind the pacer. `TestEveryPageIsOptedOutAndPaced` (an AST test)
  pins where contexts open and pages load, banning `new_context`, `launch_persistent_context`,
  `goto`, `reload`, `go_back`, `go_forward` and `set_content` elsewhere; a navigation a click
  causes is beyond an AST test, and
  the tool clicks only the theme toggle's buttons and the page's top-left corner before a Tab
  walk, neither of which navigates.
  `TestSession.test_every_load_waits_for_the_pacer` pins the pacer before each load (both in
  `tests/unit/test_a11y_manual.py`).

**Residual.** The `atspi` mode runs only on a Linux desktop and is not in CI, and nor is the
Firefox `forced` mode (CI installs Chromium only); both are driven offline against scripted pages
and a faked helper (`TestForcedMode`, `TestAtspiMode`). The two new test loaders add to the copies
#674 is to retire.

## D132: Maintainer notes stay out of the API's published text, and a test over `/openapi.json` keeps them out

**Date:** 2026-12-01
**Builds on:** the API Wording rules (`docs/glossary.md`, owner decision 2026-10-15, #374) ·
**Decided by:** the owner at #692's plan gate (2026-12-01), on the architect's review

**Context.** #379 rewrites the API's `/docs` text against the Wording rules, split by the owner
into #692–#699. The docstrings and descriptions in `src/usvote/api/` serve two audiences:
maintainers reading the code and API users reading `/docs` and `/redoc`. At #692's plan step, 33
places in `/openapi.json` named a decision id, an issue number, a story id, an internal table or
column, "EC"/"PV"/"EVs", or Python's `None`. The tree already had the answer twice: the
`AllElectionsSummaryResponse` comment (`models.py`, #431) and the `/v1/elections/summary` and
`/v1/elections/states` handlers (`routes.py`, #431, #428) keep their notes in `#` comments because
their docstrings publish.

**Decision.**
- (a) **Published text is written for API users only; maintainer notes go in `#` comments.** A
  model's notes go above its class; an endpoint's at the top of its function body, below the
  docstring; a field's or query parameter's on the line above it. A note about the route's
  *declaration* rather than the endpoint, such as Starlette's matching order, stays above the
  decorator, as at `routes.py` for `/v1/elections/summary` (#431). The module docstring is unpublished and may keep notes about the whole module.
  `ElectionResponse` is the reference (#692).
- (b) **Text reaches `/openapi.json` by these routes:** a class docstring; `Field(description=)`
  and `Query(description=)`; an endpoint's docstring and `summary=` (or FastAPI's summary from the
  function name); a response's `description` (FastAPI fills defaults such as "Successful
  Response"); `openapi_tags`; the `FastAPI(...)` info arguments, including the license block the
  live schema rewrites from the data's provenance; and `json_schema_extra`, which carries the
  examples. Pydantic's `use_attribute_docstrings` is off; turning it on would add a
  route.
- (c) **Rejected: FastAPI's `\f` cut.** FastAPI cuts both endpoint docstrings and component schema
  descriptions at `\f` (`fastapi/_compat/v2.py`), but not `Field`/`Query` descriptions, tags or
  the info text, and Pydantic's own `model_json_schema()` ignores it. It would cover two of the
  routes and still need a second rule, and it is an invisible control character, so a reviewer
  cannot see where the published text ends. **Rejected as the default: an explicit
  `json_schema_extra` description** — the text would live twice and the docstring would drift.
- (d) **The guard is `tests/unit/test_api_published_text.py`, and it is permanent.** It walks the
  served `/openapi.json` and the static fallback schema (`app.openapi()` before startup)
  generically (every `str` under `description` or `summary` at any depth, plus `info.title`,
  `info.contact.name` and `info.license.name`; never a `properties` map's keys; not examples), and
  fails on tracking references (`#N`, `DNNN`, `EN-SN`, "AC point N"), the abbreviations "EC",
  "PV(s)", "EV(s)", Python's `None` (not "None of"), and any identifier token containing an
  internal name (`dwh.`, `ec_pv`, `national_rollup`, `hybrid_summary`, `per_capita`,
  `president_`, `candidate_votes`, `total_electoral_votes`, `candidate_id`) or shaped
  `ec_…`/`pv_…` (per dot-separated segment), unless the token is a public name (a served field name, parameter name or enum
  value). Containment, not word boundaries: `_` is a word character, so `\bpresident_\b` misses
  `president_electoral_votes`. A test asserts no public name contains a banned internal name, so
  a switch to validation-mode schemas cannot quietly exempt the `validation_alias` columns. A
  canary schema shows the walk reports every location kind it recognizes, and a floor checks the
  real schema yields prose locations, so the guard cannot pass on an empty scan once the
  allow-list is gone. The scan enforces the notes' **absence** from published text; where they
  go instead is enforced by review, except that a source scan of `src/usvote/api/*.py` fails on
  any string containing `\f`, the cut (c) rejects, which the schema scan could not see.
- (e) **Its allow-list only shrinks.** It maps each location to the exact count of each match
  tolerated there, and a second test fails when a tolerated match no longer occurs, so each part
  (#693–#699) deletes the entries it rewrites. #699 deletes the dict, keeps the guard, and decides
  whether to add the Wording rules' other banned words ("snapshot" in prose, "counted once",
  "durable", …), which #692 leaves to each part's `ba` spec. #697 extends the walk to example
  prose.
- (f) **`/openapi.json`, `/docs` and `/redoc` are not edge-cached.** Measured 2026-12-01 on the
  live host: all three answer `cf-cache-status: DYNAMIC` with no `Cache-Control`, `ETag` or
  `Last-Modified`, because the Worker caches only GET paths starting with `/v1` (D035); FastAPI's
  in-process schema cache resets with each Cloud Run revision. A code-only deploy therefore
  updates `/docs` text at once. After a deploy's edge purge (`purge_everything`,
  `.github/workflows/deploy.yml`), `/v1` responses carry the new text too, but under the data
  version's unchanged ETag; a client that already holds a response keeps its old text through
  revalidation (304) until the next data version (owner, 2026-12-01, premise corrected at #692's
  review; #697 records it).

**Rationale.** One placement rule, matching the precedent, is one a reviewer can apply by eye; the
guard turns the rule's pattern-checkable half into a red test instead of a review finding, and its
shrink-only allow-list makes the seven-part rewrite's progress visible in one place.

## D133: The published-text guard also bans every column the API's models rename (amends D132(d))

**Date:** 2026-12-02
**Amends:** D132(d) ·
**Decided by:** the owner at #702's plan gate and at PR #705's code-review stop (2026-12-02), on
the architect's reviews

**Context.** D132(d)'s guard banned internal names through a hand-written list and the
`ec_…`/`pv_…` segment rule. Four snapshot columns the API renames through `validation_alias`
(`count_status`, `count_status_reason`, `state_total_votes`, `national_counted_electoral_votes`)
matched neither, so they could reach `/docs` unnoticed (#702).

**Decision.**
- (a) **A derived banned set.** `RENAMED_COLUMNS` is every `validation_alias` on the `BaseModel`
  subclasses defined in `usvote.api`'s top-level modules. The derivation raises on a
  non-string `validation_alias` and on any `serialization_alias`, and its known limits
  (computed fields, nested or dynamically created models, `Query`/`Path` aliases) are written in
  its docstring. A hand-written literal pins the set, as an oracle independent of the derivation.
- (b) **Per-segment containment, with a per-segment public exemption.** A dot-separated segment
  of a token that is not a public name and contains a renamed column is banned, so plurals and
  suffixed forms are caught. Unlike D132(d)'s list, a public name may contain a renamed column
  (`electoral_count_status` contains `count_status`); D132(d)'s test that no public name
  contains a banned internal name still covers the hand-written list, and a separate test
  asserts no renamed column is itself public.
- (c) **The hand-written list stays**, overlap included: it does not depend on the derivation.

**Deferred.** Deriving the set from the routes' response models instead of module namespaces
is #706; the second alias walk in `tests/unit/test_dashboard_elections.py` is #707.

**Rationale.** The models already decide which columns are renamed, so deriving the ban from them
keeps it complete as renames are added, while the pinned literal makes each new rename a
conscious edit.

## D134: The published-text guard reads the prose inside response examples (amends D132(d))

**Date:** 2026-12-04
**Amends:** D132(d) · D132(e)
**Decided by:** the owner at #697's implementation (extend the walk) and at PR #719's code-review
stop (2026-12-04), on the architect's scope ruling

**Context.** D132(d)'s walk skipped example subtrees ("not examples"), and D132(e) left #697 to
extend it to example prose without saying what counts as prose there. An example is mostly data:
served values such as an Electoral College count-status reason or a nominating-party note, which
the Wording rules leave alone. Two example strings are text the API writes for its users: an error
body's message and the provenance note.

**Decision.**
- (a) **Inside an `example` or `examples` subtree, only a `message` string and a
  `redistributable_note` string are prose**, at any depth, and the guard scans them like any other
  published text. Every other example value is data and is not scanned. `_EXAMPLE_PROSE_KEYS` in
  `tests/unit/test_api_published_text.py` holds the two keys, and the walk canary plants one of
  each beside data values that must not be reported.
- (b) **The messages the API serves are pinned where they are built.** The year, state and
  candidate 404 messages are pure functions in `src/usvote/api/models.py` that `routes.py` calls
  and the 404 example is built from, and a test calls each real route (and the 403) and compares
  the served message with the approved wording, written out by hand, and scans it. The schema scan
  sees only the example; the served bodies are built at request time.
- (c) **Known limit, held by a floor.** An OpenAPI Example Object map (a dict-valued `examples`,
  from `openapi_examples=` or a response's media type) carries a `summary` and `description` that
  `/docs` shows as prose, which (a) would skip. None exists; a test fails on the first one, and
  the walk is extended then (or at #699's close-out).

**Rationale.** Scanning every example value would flag served data the rules exempt; scanning none
leaves the two strings the API writes for users unguarded. Naming the two keys keeps the walk exact,
and the floor turns its one blind spot into a failing test instead of a silent gap.

## D135: The published-text guard has no allow-list, and bans the Wording rules' other words it can find (amends D132(d), (e))

**Date:** 2026-12-04
**Amends:** D132(d) (what the guard bans) and D132(e) (the allow-list, and the words #699 decides on);
records D134(c)'s close-out.
**Decided by:** the owner at #699's plan gate (2026-12-04), on the architect's review

**Context.** D132(e) left #699, the last part of #379, to delete the guard's allow-list and decide
whether `tests/unit/test_api_published_text.py` bans the Wording rules' other words ("snapshot" in
prose, "counted once", "durable", …). Hand-offs on #699 from #694, #695 and #696 added candidates:
"roll-up", "fact rows", "apportionment", "in force", "persons" in prose, "footprint", capitals for
emphasis, and maintainer-note markup (double backticks, Sphinx roles); and two gaps: no check that a
`github.com/.../blob/main/<path>` link names a real file, and no proof that a rewritten model is
still scanned once its allow-list entries are gone. A plan-time probe of both schemas found every
candidate absent outside `app.py`, which #699 rewrote, except capitals (served codes such as `NARA`
and `USGOV`, and acronyms) and "governing" (the public `governing_census_year`, and the
`governing-census.md` link).

**Decision.**
- (a) **The allow-list is deleted, mechanism and all** (`ALLOW_LIST`, `check_no_stale_entry` and
  its tests). The guard is `check_no_banned_form`: any banned match fails. The both-schemas test
  finds the guard's test, `test_no_banned_form_is_published`, by its `__name__`, so a rename
  cannot turn it into a skip.
- (b) **Added bans, by mechanism.** Words that can also be part of a public name ("snapshot…",
  "persons", "rollup", "apportion…"; "snapshot" and "apportion" as prefixes) are matched against non-public name segments, one
  `_`-separated part at a time, ignoring case, so `snapshot_version` and
  `persons_per_electoral_vote` stay legal through the existing public-name exemption and no public
  name is written into a pattern. Phrases ("counted once", "durable", "roll-up", "rolled-up",
  "fact rows", "in force", "footprint") are matched in the raw text, ignoring case. Maintainer-note markup (double
  backticks, any Sphinx role) joins the case-sensitive patterns. The `None` pattern exempts the
  HTTP header `If-None-Match` and nothing else hyphenated ("non-None" still fails). The
  "durable" rule is in the glossary's Say-instead table (owner decision, 2026-10-16, #379).
- (c) **Declined:** "roll up" as a verb or with a space (a ban would catch ordinary English);
  capitals for emphasis (any pattern would need an exemption list of served codes
  and acronyms; left to review) and "governing" (the `governing-census.md` link would trip any ban,
  and the public field name carries the word).
- (d) **Repository links resolve.** `provenance.REPO_URL` is the one copy of the repository URL
  (`provenance.py` is stdlib-only and imported by both `app.py` and `models.py`). A test reads the
  whole schema and fails on a GitHub link that is not this repository, not on `main`, or names a
  path that does not exist in the checkout under test (`blob/main/` a file, `tree/main/` a
  folder); anchors are not checked. It requires at least one file link, since the contact URL
  (the repository itself) is skipped. Checking the checkout rather than `main` is accepted: CI
  tests the PR head, which becomes `main` on merge.
- (e) **A floor derived from the schema** checks that the walk reports every described info
  field (title, summary, description, contact name, license name), tag, operation, parameter,
  response, component schema and top-level property, not a list of model names. Nested and
  `items` properties and example prose are left to the walk's canary and the real-schema floor;
  deriving them would re-implement the walk the floor checks.
- (f) **D134(c) closes with no change:** no Example Object map exists, so the walk is not extended,
  and the floor that fails if one appears stays.
- (g) **Known residue, not a gap:** component names (`SnapshotMetaResponse`) appear on `/docs` but are
  not scanned (written in prose, a name that starts with "Snapshot" fails; one with it mid-word
  does not); renaming one changes the schema code generators read. No tag was renamed ("Per
  capita" kept, owner, 2026-12-04).

**Rationale.** With every part of #379 merged, an exception list only hides regressions. Matching on
name segments reuses the exemption the guard already trusts instead of writing public names into
patterns, and each declined word is one a pattern cannot tell from a legal use.

## D136: The API sends `X-Robots-Tag: noindex` on every response except the docs page

**Date:** 2026-12-04
**Decided by:** the owner at #509's plan gate (2026-12-04), on the architect's review (#509, "Architect Review" comment)

**Context.** The owner's direction for #509: search engines should index the API's `/docs` page and
keep raw `/v1` JSON out of their results. A probe of the live API on 2026-12-04 found no
`X-Robots-Tag` on any response, and the host's `/robots.txt` was Cloudflare's managed
content-signals file: comment lines only, no `User-agent`, `Allow` or `Disallow` directive. So
every API address a crawler found could be indexed. `/docs` is FastAPI's Swagger UI page, whose only
server-rendered text is its `<title>`.

**Decision.**
- (a) **What is sent.** `X-Robots-Tag: noindex` (the value alone, the same value the
  dashboard's 404 puts in its robots meta tag, D073) on **every response except the docs page and the `/` that redirects to it**. Covered:
  every `/v1` response class (200, 304, the two kinds of 404, 422, the origin guard's 403, 405),
  `/openapi.json`, `/health`, `/redoc` (it repeats `/docs`), `/docs/oauth2-redirect`, and any route
  added later, which inherits it. `nofollow`/`none` add nothing on JSON.
- (b) **Where it is set.** One HTTP middleware in `usvote/api/app.py` (`_install_robots_header`),
  registered **after** `install_origin_guard`, so it is the outer of the two and the guard's 403
  carries the header. The exempt paths are built from `app.docs_url` and `/`, never a retyped
  `"/docs"`; an app built without docs exempts nothing. Pinned by `tests/unit/test_api_robots.py`.
- (c) **Not the Worker, not a Transform Rule.** Either would be a Cloudflare dashboard edit no test
  covers, and the Worker's code is not in this repository. The documented Worker builds
  `new Response(resp.body, resp)` and overrides only `Cache-Control`, so it copies the origin's
  headers into the `/v1` 200s it caches. Every deploy's `purge_everything` runs after cutover, so
  edge copies stored before the header existed are cleared by the first deploy of this change.
  Whether the deployed Worker matches the documented one is not visible from here. The live
  `/v1/meta` serves `max-age=14400` where the runbook's code sets 3600, which has two possible
  causes: a Worker that differs from the runbook, or the zone's Browser Cache TTL (Cloudflare's
  default is 4 hours, 14400 s, and it raises a lower origin `max-age`; inferred). #725 checks the
  Browser Cache TTL first. So the public-host checks are the evidence. The canary reads the header
  on `/v1/meta` and logs `cf-cache-status`; when that answer was not an edge `HIT` it asks once
  more, and warns if no cached copy was read. It also checks the header's absence on `/docs`. The
  deploy smoke step reads it on the canonical `/v1/meta`.
- (d) **robots.txt is left as it is.** A `Disallow: /v1` would stop crawlers fetching `/v1` and so
  stop them seeing `noindex`, leaving bare addresses indexable from links. No app-served
  `/robots.txt` either: the managed file has no directives, and Cloudflare may merge its content
  into an origin file rather than replace it (inferred). The managed robots.txt is a **zone**
  setting (inferred), so it will also cover the apex once #510 puts it behind Cloudflare.
  `explore.` is not proxied by Cloudflare and serves its own (#508).
- (e) **Known gaps, accepted.** Any response at `/docs` carries no header, whatever its status
  (a `POST /docs` answers 405 without it). An unhandled 500 is answered by Starlette's
  `ServerErrorMiddleware`, outside user middleware, and carries no header. The edge may answer an
  `If-None-Match` itself with a 304 that lacks it (inferred); search engines do not index a 304.
- (f) **No `/docs` meta description now.** It would need a custom docs route that forks Swagger
  UI's HTML and a second description that can drift from the OpenAPI text. Trigger to revisit: a
  poor search snippet for `/docs` once it is indexed. If built, its text comes from `API_SUMMARY`,
  `ba` writes it, and it must pass `tests/unit/test_api_published_text.py`.
- (g) **No other change to the public surface.** No `API_VERSION` bump, no snapshot or schema
  change, the ETag is unchanged (D132(f)), and nothing is added to the OpenAPI description, so no
  published text changes and no `ba` wording item arises.

**Rationale.** A header set by default in the app is tested offline, is copied into the edge's
cached `/v1` copies by the documented Worker (the public-host checks read what is actually
served), and covers routes not yet written; robots.txt cannot express
"crawl but do not index". The docs page is the one page written for people to find.

**Action required.** Deploy right after merging (a code-only `workflow_dispatch` run): the canary
checks `main`'s workflow against the live service, so it is red until the header is live.

## D137: The House Clerk's "Statistics" become the public popular-vote source for 1920–2024 (proposed)

**Date:** 2026-12-06
**Status:** Proposed — awaiting owner acceptance. Acceptance or rejection is recorded in a later,
separate entry; this one is not edited.
**Proposed by:** #727, on the evidence in `research-pv-source.md` §11 (#730) and §12 (#727).
**Amends (if accepted):** D014, D016, D017, D030, D048, D051.
**Affected, not amended:** D018, D047, D052, D053, D077.

**Context.** The public path serves popular vote for 1976–2024 from MIT's CC0 returns (D016), with
MIT preferred wherever it exists (D017); earlier popular vote is UCSB's and never reaches the public
path (D022, D030). MIT will not extend before 1976 (#565). The Clerk of the House has published
*Statistics of the Presidential and Congressional Election* for every election since 1920, and
clerk.house.gov hosts the editions. §11.1 and §12.1 find every edition from 1920 to 2024 a work of
the U.S. Government under 17 U.S.C. §105, compiled from official state returns, with no copyright
notice or non-federal content: redistributable. §11 compares the Clerk with MIT for nine of the thirteen elections from 1976 to 2024, the other four being #732 (and
finds MIT compiled 1976–2016 from these same reports); §12 compares seven editions from 1920–1972
with UCSB, locally. The owner decided on 2026-12-06 that the Clerk's figures are the source the
project adopts: they are the federal compilation of the states' returns, and the comparisons are
reported as disclosures of agreement with the other available sources, not as tests for adoption
(§12.4).

**How each amended decision changes.**
- **D014** (dual sources: MIT modern and redistributable, UCSB historical and analysis-only): the
  redistributable source becomes the Clerk for 1920–2024; MIT stays as a warehouse cross-check; UCSB
  stays analysis-only, and is the only popular vote before 1920.
- **D016** (MIT is the popular-vote source for 1976–2024): superseded on the public path by the
  Clerk; MIT is still loaded, with its provenance.
- **D017** (MIT preferred over UCSB, per candidate): the order becomes Clerk, then MIT, then UCSB,
  resolved per (year, state) (1).
- **D030** (the public surface is redistributable-only): unchanged in principle; what it carries
  becomes the Clerk's U.S.-public-domain figures for 1920–2024 instead of MIT's CC0 figures for
  1976–2024, and UCSB still never reaches it.
- **D048** (the pre-window popular-vote guard at a hand-set 1976): the floor becomes a hand-set 1920
  (5).
- **D051** (the overlap gates, MIT against UCSB): re-pointed as (4) sets out.

**Decision (proposed).**
- **(1) Source and precedence.** The Clerk becomes the public popular-vote source for 1920–2024.
  MIT stays in the warehouse with its provenance, for continuing cross-checks; it is not dropped.
  Precedence is resolved per **(year, state)**: one source supplies a state-year's candidate figures
  and its total, so sources never mix inside a state-year (D017's denominator rule needs that). A
  candidate the Clerk prints no figure for in that state is left absent, an honest gap (D005), not
  filled from another source (1948 Alabama's Truman line is the case in point). The current views resolve per
  `(year, state, candidate)` (`pv/views.py`), and `precedence_rank` is UNIQUE (`pv/source.py`), so
  adding the Clerk is a new source row and a re-ranking, plus a view change; the mechanism is the
  ingestion epic's (open question D-a). For 2020 and 2024, where §11.4 finds the Clerk and MIT
  differ in 13 and 9 states (MIT's 2020 figures come from state canvasses), the public path serves
  the Clerk's figures and the differences are disclosed.
- **(2) Which printing.** The source is each edition's **national table**, read in full, checked
  against its printed column totals and against its row totals where it prints them; the state
  section (and, from 1944, the state's recapitulation) is the second reading. A disagreement
  between printings is recorded as a Clerk-side finding with a correction constant that names
  which printing it follows, never resolved silently.
- **(3) What the figure means, and the denominator.** Every edition shows "the highest vote for
  presidential electors" of each party, and a party column can hold a fusion line, a slate or a
  different label by state (§12.2). That is not the same measure as D018's `candidate_votes`; the
  follow-on carries it as a qualified measure (wording via `ba`). Where an edition prints a state
  total, that total, as printed, is D017's denominator, with its definition (which ballots it
  counts) recorded per edition. Every edition's national table carries a state total except 1920's,
  and 1920 prints none in any printing (§12.2); its denominator is open question D-c.
- **(4) D051's overlap gates.** Clerk against MIT (1976–2024) keeps all three D051 gates, at D051's
  thresholds, **failing the build**: for 1976–2016 MIT copied the Clerk, so a difference there
  measures ingestion fidelity, which is what a broken Clerk parser would break, and the gates keep
  catching a coverage hole on either side. The gates compare the **Clerk's own rows** with MIT's,
  never the resolved public view: where precedence falls through to MIT, comparing the view with
  MIT would score a missing Clerk year as full agreement. Gate 2's relative-difference basis for
  this pair (which side is the denominator) is open question D-e. Clerk against UCSB is
  **reported** at D051's thresholds, not gated: UCSB is local only, and the measured agreement is
  already below them (§12.4); it runs over 1920–2024 on the hand-set floor of (5). Whether a
  non-regression ratchet guards it is open question D-b. The MIT-against-UCSB gating comparison
  that D051 runs today is retired. The Clerk side has its own regression guards: the column and
  row checksums, and a coverage guard like D052's for MIT: a hand-set lowest and newest year,
  checked against the Clerk's raw rows at its read seam, with every election year between them
  present.
- **(5) The 1976 floor.** The popular-vote window's floor, today `MIT_PV_YEAR_MIN` (1976) with
  D048's pre-window popular-vote guard, becomes a **hand-set constant** of 1920, never a value
  observed from the rows (D048: an observed floor is vacuous under the failure it exists to
  catch). Readers that follow the new floor: the snapshot's pre-window guards and its era split
  (`snapshot.py`), `assert_modern_years_are_popular_vote` (`snapshot.py`; every state from 1920 on
  has a popular vote, §12.5), and the reported Clerk-against-UCSB comparison (4). Readers that stay
  on `MIT_PV_YEAR_MIN` (1976) as MIT-scoped: `party_check.py` (MIT's party labels), and the
  Clerk-against-MIT overlap window in `pv/overlap.py` (gates 1 and 2) and `hybrid.py`
  (`assert_margin_agreement`, gate 3). `assert_mit_year_floor` (`pv/source.py`) does two jobs,
  which split: a check that no MIT row predates 1976 (one-directional; today it runs only in
  `build_snapshot`, on the redistributable view's years, so after the split it gains a call on
  MIT's own rows) and a check that no non-redistributable source leaked into the redistributable
  years (moves to the new floor). The
  test that pins `MIT_PV_YEAR_MIN == 1976` (`tests/unit/test_snapshot.py`) is re-pointed to the
  new floor where it guards the window. `pv/source.py`'s note that a per-source `year_min` column
  is the upgrade for a second redistributable source predating 1976 is the alternative to this
  constant; which one the epic builds is part of D-a (both are hand-set).
- **(6) The API boundary.** `EC_PV_COLUMNS` takes any new column at the end (append-only);
  `snapshot_schema.DATA_COLUMNS` stays an explicit list (D047 §3); `snapshot_meta`'s one
  popular-vote source and license pair changes value from MIT and CC0 to the Clerk and U.S.
  public domain (the Clerk's code is the epic's, with `ba`), and carries a pair per source only if
  the window is ever mixed; `pv_year_min` becomes 1920; the API's hard-coded fallback window
  (`_FALLBACK_PV_WINDOW` in `api/app.py`, scanned by the published-text test) moves with it, as
  do the `/docs` examples in `api/models.py` (`_COVERAGE_EXAMPLE`, which also builds
  `_ERROR_EXAMPLE`'s message pinned in `test_api_published_text.py`, and `_PROVENANCE_EXAMPLE`'s
  source and license pair and its `pv_year_min`), which are example data values outside `ba`'s
  remit;
  `redistributable_note` and the API text change through `ba`; `SNAPSHOT_SCHEMA_VERSION` is bumped
  with a joint cutover of the API and dashboard (D034). The glossary entries that name MIT or a
  1976 floor change through `ba` in the same epic.
- **(7) The 1976 seam.** With the Clerk preferred for every year and precedence per state-year (1),
  no state-year mixes sources. If precedence ever falls through to MIT for any state-year, that
  state-year's source is disclosed on every surface that shows it.
- **(8) `pv_status`** stays derived from the in-repo catalog (D048 §3). No 1920–1972 entry is
  needed (§12.5); candidate-level facts (a nominee missing from a ballot, a divided slate) are
  carried as notes, not as statuses.
- **(9) Parties.** The Clerk can serve as a D077 `USGOV` source for nominating parties, cited to
  the edition and page.

**Preconditions for acceptance.**
- **#732 is done**, and every difference it finds between the Clerk and MIT (1980, 1984, 1988,
  1996) is attributed: a project transcription error (corrected), an MIT figure, a later official
  revision, or unexplained (listed). No project transcription error is left uncorrected.
- **#735 is done**: every figure it lists has a recorded second reading or eye check, every
  recapitulation it lists is read, and its open items (the 1920 p. 3 footnote) are resolved or
  disclosed.
- **The open questions are settled:** D-a (the view mechanism and rank encoding for per-state-year
  precedence), D-b (whether a ratchet guards the UCSB comparison), D-c (the denominator for
  editions that print no state total), D-d (how the ingestion fetches the corpus: clerk.house.gov
  serves it, and its robots and crawl-delay terms are checked at the epic's plan gate), D-e (gate
  2's relative-difference basis for the Clerk-against-MIT pair).

**Follow-on (filed only after acceptance).** An ingestion epic: a `usvote/clerk/` subpackage
(D015) with a corpus and manifest (fetch settled under D-d), a transcription-and-checksum tool
rather than an OCR parser, correction constants for the editions' internal inconsistencies (e.g.
1960 New York and Florida, 1920 Florida, §12.2 and §12.4), load through `usvote/pv/load.py`, the
D077 `USGOV` registration, and the API, dashboard and glossary changes in (6) through `ba`.
**A gate on the epic, enforced by the snapshot build per edition:** no edition's figures reach the
public path until that edition has column checksums, row checksums where it prints row totals, and
a second reading of every figure from another printing where one exists (§11.7), with any figure
no second printing carries named a single reading (e.g. 1932's state totals). The owner moved this
from the acceptance preconditions on 2026-12-06: the transcription tool is the epic's own work, so
as a precondition it could never be met. The enforcement mechanism is the epic's.

**Rationale.** The Clerk's series is the one public-domain, U.S.-government, state-by-state record
that spans 1920–2024. Against UCSB, in the 344 state-years sampled from 1920–1972, it agrees on
which candidate leads every state's popular vote (§12.4); the tables of the seven editions read in
full add up, except 1960 New York and Florida (§12.4), and 1920 Florida's national table omits two
minor-party figures its state section prints (§12.2). Where the figures differ, the differences
are disclosed rather than resolved, because no public third figure settles them.

## D138: The Clerk's PDFs are fetched from clerk.house.gov and stay out of the tree; their transcriptions are committed under `data/clerk/` (settles D137's D-d)

**Date:** 2026-12-07
**Status:** Accepted by the owner on 2026-12-07, as a ruling on D137's open question D-d. It takes
effect with D137's acceptance (#742), and E17-S7 and E17-S8 build it.
**Evidence:** `research-pv-source.md` §13 (#737).

**Context.** D137 makes the House Clerk's *Statistics* the public popular-vote source for 1920–2024
(proposed). It leaves open how the ingestion gets the 27 editions (D-d), and, because the pipeline
reads transcriptions rather than PDFs (D137 Follow-on), where those transcriptions are kept.
history.house.gov's `robots.txt` disallows automated fetching, so the 1920–2012 editions #727 and
#730 read were the owner's browser downloads from it. The 2016–2024 editions were an automated
fetch from clerk.house.gov on 2026-12-05. On 2026-12-07, §13 found the following:
- clerk.house.gov's `robots.txt` returns 404, which under RFC 9309 sets no restrictions.
- The site's "Rights & Reproductions" terms permit distribution and copying "using the citation
  information provided on each page."
- All 27 editions resolve there without redirects, at `/member_info/electionInfo/<year>election.pdf`
  for 1920–2012 and `/member_info/electionInfo/<year>/statistics<year>.pdf` for 2016–2024.
- All 27 are byte-identical (sha256) to the owner's saved copies.

**Decision.**
- **(a) Acquisition per edition.** The committed manifest (d) records each edition's acquisition
  mode: `fetch` where the bytes clerk.house.gov serves match the pinned sha256, and `owner` (the
  owner's saved copy) where they do not. Today all 27 are `fetch`. The fetch command (`python -m
  usvote.clerk corpus`, named under D027 by E17-S7) builds on the Archives corpus pattern (#89),
  which gives it a truthful User-Agent, a delay between requests, a corpus directory named by an
  environment variable, a recorded sha256 per file, and a halt on any non-200 response. It adds
  what #89 does not have:
  - robots.txt re-read before fetching;
  - redirects not followed to another host;
  - a response accepted only if it is `application/pdf` and begins `%PDF-`;
  - every file verified against its committed pin.

  Any non-200 response, and any pin mismatch on a `fetch` edition, stops the run for a human ruling.
  That ruling may flip the edition to `owner` in the committed manifest.
- **(b) The PDFs are never committed.** They live in a corpus directory outside the repository,
  named by an environment variable (the name is E17-S7's choice). Anyone who wants the PDFs is
  pointed to clerk.house.gov, the site the project fetched them from. Every edition's URL is in the
  manifest.
- **(c) The site is credited.** Wherever the project names this source, it credits the Office of the
  Clerk, U.S. House of Representatives, and clerk.house.gov, with the edition's URL, as the site's
  terms ask:
  - the manifest's per-edition `source_url`;
  - the transcriptions' citations;
  - LICENSE's "On quoted material" paragraph, which E17-S8 extends;
  - on the public surfaces, the wording of the glossary's *Sources* entry (`docs/glossary.md`),
    which E17-S19 and S20 change through `ba`.
- **(d) The committed manifest is the sha256 pin: one catalog under `usvote/clerk/`.** Per edition it
  holds the year, URL, sha256, pages, acquisition mode and access date. Both the fetch stage and the
  verify stage read it, after the `usvote/census/sources.py` precedent. It binds each transcription
  to the bytes it was read from. A record a fetch run writes into the corpus directory is uncommitted
  and is checked against this catalog; it is never a second authority. The catalog is not test
  input, and it does not go in `tests/fixtures/`. Its form (a Python constant or JSON) is E17-S7's
  choice.
- **(e) The PDF corpus is a verification input, not a build input.** The pipeline, CI and `python
  -m usvote all` read transcriptions only. No warehouse-build step requires the PDFs, and nothing
  like the Archives' `assert_corpus_covers_years` guard runs over them in the build.
- **(f) Transcriptions are committed** as plain-text, delimited (TSV) grids, grouped by edition,
  under a top-level `data/clerk/`. That location is outside `src/`, so they stay out of the wheel
  (`packages = ["src/usvote"]`). They stay out of the API image (D028, D033) because the Dockerfile
  copies only `src/` (`COPY src ./src`); `data/` joins `.dockerignore` when the directory is
  created, only to keep the build context small. E17-S8 owns the file layout, the per-edition
  metadata, how second readings are carried, and how code locates the directory.
- **(g) D065's path split is unchanged; the license wording is E17-S8's.** `data/clerk/` is MIT by
  path. The Scope block's exception (b) reaches "quoted" third-party material. Whether it also
  covers wholesale transcriptions of U.S. Government tables (and the Archives HTML already committed
  in `tests/fixtures/`) is left to E17-S8. S8 settles it with the LICENSE edit it already owns,
  keeping LICENSE-prose.md's matching clause in step. In the same edit S8 names the House Clerk's
  *Statistics* in LICENSE's "On quoted material" paragraph. A README in `data/clerk/` may point to
  `LICENSE` but states no license of its own.

**Rationale.**
- **Why fetch rather than commit the PDFs.** Every edition is open to a polite automated fetch, and
  it is the same file #727 and #730 read. Committing the 27 PDFs would add 47 MB of scans that barely
  compress to a history that packs to about 11 MB, so every clone would become roughly five times
  larger, for files the pipeline never reads. A pinned hash gives the
  same assurance about which bytes were transcribed.
- **Why commit the transcriptions.** They are facts from U.S. Government works, so they can be
  committed. Committed, they let CI run every checksum and the publication gate on the real
  figures.
- **Why credit the site.** It is what the site's terms ask for, and it tells a reader where to find
  the source documents.

## D139: Popular-vote precedence resolves per (year, state), Clerk first; the floor stays a hand-set constant (settles D137's D-a)

**Date:** 2026-12-09
**Status:** Accepted by the owner on 2026-12-09, as a ruling on D137's open question D-a. It takes
effect with D137's acceptance (#742), and E17-S5, S8, S9–S16 and S19 build it.
**Evidence:** `research-pv-source.md` §14 (#738), the architect's design.
**Amends (when D137 takes effect):** D017 (§2's per-candidate resolution grain, and §4's MIT-only
public series).

**Context.** D137 (1) rules that one source supplies a state-year's candidate figures and its
total. Today `pv_preferred` and `pv_redistributable` resolve per (year, state, candidate)
(`pv/views.py:80–86`, `:106–113`), so two sources can mix inside one state-year. D137 (5) left
open whether the 1920 floor is a hand-set constant or a per-source `year_min` column. §14 sets out
ten forks; the owner accepted the recommendation on nine and chose option (ii), with a map, on the
Clerk's `party`.

**Decision.**
- **(1) Grain.** Both `pv_preferred` and `pv_redistributable` give each (year, state) to one
  source, the highest-ranked source with any row there, and return only that source's rows.
  `pv_redistributable` stays defined on its own (`WHERE redistributable`), never as a filter over
  `pv_preferred`. The pandas oracle changes grain the same way, and a state-year assert checks one
  `source` per (year, state) on the oracle and both live views.
- **(2) "Any row"** is any `dwh.pv_votes` row for (source, year, state); the views keep reading
  `pv_votes` only, never the roster.
- **(3) Ranks.** Clerk 1, MIT 2, UCSB 3, contiguous; `precedence_rank` stays `UNIQUE`.
- **(4) The Clerk's `party`.** The Clerk's rows store, in `party`, the party heading as printed for
  the line the row's votes come from. Where D018 sums several lines for one candidate in a state,
  it is the plurality line's heading, and the other headings stay in the committed transcription
  (E17-S8), which is the record as printed. `party` stays descriptive-only (D018, as amended by
  D077) and is never read as a party code. A hand-written, closed map from each (year, heading) to
  a set of codes in `usvote/party.py`'s vocabulary, each entry citing edition and page, checks the
  Clerk's rows at build time against `nominating_party`, which stays authoritative (D077). The
  check reads only the stored heading. Which printed lines are summed into a candidate is E17-S5's
  ruling, carried in the transcription's column-to-candidate mapping (E17-S8) and reviewed in each
  transcription story (E17-S9 to S13); the map does not check it. Where the national table's
  columns are candidates, not parties (1920–1952 per §12.2, and 1976 per §11.3; E17-S8's format
  records each edition's column type, and each transcription story confirms it), `party` holds
  the party the column heading prints with the candidate, or NULL where it prints none. A state
  section's heading is never read into `party` (D137 (2)), and a NULL `party` is not checked. A
  heading outside the map fails the build, and a disagreement is either a named (year, state,
  candidate) exception with a note or a build failure. The map's output is never stored or served.
  E17-S5 (#741) rules the map's key, its many-valued form and the cases it lists; each
  transcription story adds its edition's headings; E17-S14 builds the check, in a top-level module
  beside `party_check.py`. Where E17-S18 cites the Clerk for a nominating party, the check on that
  candidate-year confirms consistency only. No national roll-up reads the raw heading: from
  E17-S14, the hybrid's `party` resolution skips the Clerk's rows, so a candidate-year the Clerk
  alone serves has a NULL national `party`. Whether the public per-row and roll-up `party` fields
  stay, and where they come from, is E17-S19's decision, with `ba`.
- **(5) Denominator.** D017's rule is unchanged and now holds by construction: a resolved
  state-year carries one source's printed total, and the state-year assert checks one
  `state_total_votes` per (year, state). 1920's denominator is D-c's (#739).
- **(6) Floor.** Hand-set constants in `pv/source.py`, not a `year_min` column: `MIT_PV_YEAR_MIN`
  and `MIT_PV_YEAR_MAX` stay MIT-scoped, a Clerk pair (1920, 2024) is added for the coverage guard,
  and the public floor is a named alias of the Clerk floor (names are E17-S15's and S16's). D048 is
  amended only by D137 (5).
- **(7) Fall-through to MIT is designed out for 1920–2024, and `pv_redistributable` never falls
  through.** The D024 roster check (per state-year, given to the Clerk by E17-S14) and E17-S15's
  coverage guard (per year) together fail the build on any missing Clerk state-year rather than
  letting it fall through. Exemptions are allowed only before 1976. E17-S19's redistributable-only
  guard refuses any source other than the Clerk. No disclosure machinery for D137 (7) is built;
  each public row already carries its `source`. On `pv_preferred`, a pre-1976 exemption (1964 DC,
  #739) and the interim partial load before E17-S11 to S13 fall through to UCSB. Neither reaches
  the public surface, and neither mixes sources inside a state-year.
- **(8) Transition.** E17-S14 seeds the Clerk at rank 1 with `redistributable=false`, so the public
  surface and the snapshot stay MIT-only until E17-S19 sets the flag (the overlap gates move to raw
  rows in E17-S15), in the same PR that generalizes the MIT-literal guards and the provenance and
  adds the invariant that every redistributable source outranks every non-redistributable one. Until
  then `redistributable` means "published" as well as "licensed" for that one row, and E17-S14 runs
  `assert_db_pv_matches_ec` over both resolved views.
- **(9) Migration.** Both views are rebuilt with `CREATE OR REPLACE VIEW` (same output columns),
  no `DROP … CASCADE`; `pv_source` takes no DDL change and is re-seeded on each build.
- **(10) Roster.** `_resolve_roster` keeps agree-or-raise across all three sources.

**Rationale.**
- **Why per (year, state).** Election results are reported at the state level (owner, 2026-12-09).
  Taking different candidates in one state from different sources risks a state's results that
  are internally inconsistent: candidate figures from one source divided by another's total.
- **Why keep the printed heading.** It keeps the state-level party record as the Clerk printed it,
  which may be useful for future reporting, and the map is one-time work on historical data
  (owner, 2026-12-09). Checking the stored heading against `nominating_party` adds a
  cross-check from 1920 on, alongside MIT's party check from 1976.
- **Why constants over a column.** Every reader of the floor is a Python constant today, the
  per-source bounds belong at each source's read seam (D052), and only one redistributable source
  reaches the floor (§14.5).
- **Why seed the Clerk non-redistributable first.** It keeps `main` green and the public surface
  unchanged until the publication gate, the floor and the provenance land, and fits the single
  cutover (§14.7).

## D140: A Clerk figure's measure and each edition's denominator are recorded per edition; 1920's state total is the sum of its national-table row (settles D137's D-c)

**Date:** 2026-12-09
**Status:** Accepted by the owner on 2026-12-09, as a ruling on D137's open question D-c. It takes
effect with D137's acceptance (#742), and E17-S8, S9–S14, S19 and S20 build it.
**Evidence:** `research-pv-source.md` §15 (#739), the architect's design.
**Amends (when D137 takes effect):** D018 (`state_total_votes` "carried verbatim" gains 1920's
derived case), D024 (§4's gloss of `popular_vote`, "held and recorded in `pv_votes`", gains "unless
the source's prints-no-figure set lists the state-year"; §7's silent-drop guard gains a named
exemption for state-years an edition prints no figure for). D017's state-total rule is clarified,
not amended (5).

**Context.** D137 (3) says every Clerk edition shows "the highest vote for presidential electors" of
each party, a different measure from D018's `candidate_votes`, and that where an edition prints a
state total, that total is D017's denominator, with its definition recorded per edition. The 1920
edition prints no state total anywhere, and `state_total_votes` is `NOT NULL` (`pv/schema.py:134`).
The 1964 edition prints no popular-vote figure for the District of Columbia, which held a popular
vote. §15 sets out six forks; the owner accepted the recommendation on all six.

**Decision.**
- **(1) The measure qualifier is per edition.** Each edition's heading, quoted with its page, is
  part of the transcription's per-edition metadata (E17-S8). On the public surface it is stated in
  field text through `ba`, not in a column: no new column on `pv_votes` or `pv_source`, and no
  change to `SHARED_PV_COLUMNS`, `EC_PV_COLUMNS` or `DATA_COLUMNS`. The qualifier is not the
  `reliability` tag, and is never stored there. It and E17-S5's line-to-candidate mapping are two
  fields: the qualifier says what one printed figure is, the mapping which printed figures make up a
  candidate's.
- **(2) Each edition's denominator definition is per edition.** The same metadata holds the
  edition's own wording on what its totals count, quoted with page and note (or a statement that it
  prints none), and a closed kind: `printed` (the total is carried as printed) or `derived` (the
  edition prints none, and the total is computed by a stated rule). A state-specific printed note
  (1932 New York, "Void and scattering") is quoted against that state-year. A printed row that
  departs from its edition's own note (1960 New York), or whose printed total differs from the sum
  of its printed figures (1960 Florida), is handled by a correction constant (D137 (2)), not a
  second definition. The definitions are not served as data; they are published as one table
  (edition, wording quoted, page, kind) on a docs page, linked from the field text. A coded served
  column is the fallback if `ba` needs a machine-readable marker.
- **(3) 1920's state total** is the sum of every popular-vote cell the 1920 national table prints in
  that state's row (its electoral-vote cells are not added), recorded as kind `derived`. The state
  sections' lines are not added (1920 Florida's Socialist and Prohibitionist lines, which the
  national table leaves empty, are outside it), and no de-duplication rule for split Republican
  lines is needed. `state_total_votes` stays `NOT NULL`, D098 and the snapshot's null-together guard
  hold, and 1920 gets a real `pv_share` and `hybrid_score`. Once the column checksums pass, its sum
  over states equals the sum of the national table's printed popular-vote column totals. The Clerk
  transform refuses to derive a total in a `printed` edition, and refuses a blank total cell in a
  `printed` edition's row that prints at least one popular-vote figure. A row that prints no
  popular-vote figure, in either kind of edition, yields no rows, and (4)'s set governs it.
  Corrections (D137 (2)) apply to the transcribed cells before the kind dispatch: a corrected cell
  counts as printed, and a corrected total is the constant's stated figure, not a derivation. In
  1920 a correction follows the national table, so 1920 Florida's empty Debs and Watkins cells stay
  empty.
- **(4) 1964 District of Columbia.** The District stays `popular_vote` in the Clerk's roster and in
  the catalog-derived public status; no `pv_status` value or absence-catalog entry is added. A
  Clerk-scoped constant in `usvote/clerk/` lists the (year, state) pairs an edition prints no figure
  for, each citing edition and page, after the constant + test + `docs/corrections.md` pattern.
  `assert_roster_covers_facts` takes the set as a source-neutral parameter: D024's check that every
  `popular_vote` roster state has rows skips the listed pairs, a listed pair that has rows fails the
  build, and the set refuses any year from 1976 on (D139 (7)). On the public surfaces the District's
  1964 rows carry no popular vote and no total, and the 1964 national total does not include the
  District, while `pv_coverage` reads 1.0.
- **(5) D017 is clarified, not amended.** D017's reason for pinning the source's own state total is
  that a re-sum of candidate rows depends on D007's candidate filter. (3) sums every printed
  popular-vote cell before that filter, so it is not the re-sum D017 forbids; a sum of the loaded
  candidate rows would be.
- **(6) 1964 DC on `pv_preferred`.** D139 (7) stands: with no Clerk row for the state-year, the
  analysis view gives it to UCSB where UCSB is loaded. The public surfaces hold the gap.
- **(7) Evidence.** The owner checks the 1964 edition by eye for a District section before E17-S11;
  today the finding that it has none is from OCR only. If it finds a District section that prints
  figures, (4)'s entry is not added; the difference between the two printings is a D137 (2)
  correction in E17-S11, whose plan rules which printing it follows.

**Rationale.**
- **Why per edition.** Each edition states the measure and what its totals count once, in its
  heading and notes, and the wording changes between editions; nothing varies it row by row. On the
  public surface every row from 1920 is the Clerk's (D139 (7)), so the qualifier is constant over
  the served window, and a constant belongs in the field's description. This rests on D137 (3) for
  1976–2024, whose headings §11 does not record; E17-S9 and S10 record them, and a heading that
  reads differently returns (1) to the owner. The measure is not the Clerk's alone: MIT compiled
  1976–2016 from the same reports (D137), so a per-source label would describe identical figures two
  ways.
- **Why the national-table row sum for 1920.** It is arithmetic over figures the edition prints, so
  nothing is fabricated (D005), it uses the one printing D137 (2) makes primary, and it can be
  checked against the edition's printed column totals. The alternatives each cost more: a NULL total
  breaks D098 and empties 1920's hybrid; a different base gives `pv_share` a second meaning or a
  second roll-up derivation; UCSB's totals would mix sources inside a state-year and put UCSB on the
  public path (D030); and moving the floor to 1924 drops an edition that prints every candidate
  figure the project needs.
- **Why an exemption set, not a status.** The District held an election, so `pv_status` stays
  `popular_vote` (D024 §4 closes the enum at three values); the set records a fact about the
  edition, not the election, and is checked both ways so a stale entry is caught.

## D141: A Clerk figure goes to a candidate only where the national table's heading or the cell's own note says so; 1960 Alabama's Democratic figure goes to Kennedy whole (settles E17-S5)

**Date:** 2026-12-10
**Status:** Accepted by the owner on 2026-12-10, as the ruling E17-S5 (#741) adds to D137's
acceptance preconditions, with forks re-ruled the same day after code review (F2 to option (b);
F4 to the state's total with a path to cited exceptions; F6 widened to several electors and
candidates). It takes effect with D137's acceptance
(#742), and E17-S8, S9–S14, S19 and S20 build it.
**Evidence:** `research-pv-source.md` §16 (#741): the parent's case search over the fourteen
1920–1972 national tables, and the architect's design.
**Amends (when D137 takes effect):** D139 (4) (the stored heading for a figure summed over several
cells; exceptions checked both ways), D025 §3 (the definition of `EC_GETTERS_WITHOUT_POPULAR_VOTE`),
D018 (a cell the edition prints as one figure is taken as printed).
**Affected, not amended:** D077, D140 (3), D140 (4), D026.

**Context.** A party column in a Clerk national table maps to its nominee by default (§12.5). Where a
printed figure is not one candidate's (a fusion line inside a nominee's cell, a slate printed under
Others or another party's heading, a slate whose electors did not all vote for the column's
nominee), that default would answer a historical question without anyone deciding it. 1960 Alabama
is the sharpest case: the edition prints one Democratic figure, 324,050, for a slate on which five
electors voted for Kennedy and six voted for Byrd, and how much of it Kennedy is credited with
decides the 1960 national popular-vote winner (§16.3). D139 (4) left the Clerk heading map's key,
value and exception rule to this story. §16 sets out the cases and forks F0–F6; the owner accepted
every recommendation, with F1 option (1), and after code review re-ruled F2 and F4 and widened F6.

**Decision.**
- **(1) The rule (F0).** Figures come from national-table cells only: a state section or
  recapitulation never creates, splits or changes a figure, and a cell the edition prints as one
  figure (a fused or combined line) is taken whole, with no part subtracted. A cell goes to the spine
  candidate (D006) its column heading names; in a party-column edition, the nominee the edition's
  electoral-vote heading pairs with the party (§12.5). The cell's own note ties it to a candidate
  where the note says the votes were cast for that candidate or for "[party] candidates"; a note
  recording a commitment made after the vote does not tie it. A cell with no tie stays in the
  state's printed total, credited to no candidate. A cell the edition leaves empty is no cell. The
  spine's electoral votes never assign a figure; they detect a conflict, and a conflict is the
  owner's. D140 (3)'s 1920 total (the row's cells, summed before any mapping) is unaffected.
- **(2) 1960 Alabama (F1, option (1)).** The whole Democratic figure, 324,050, goes to Kennedy, with
  a served popular-vote figure note recording that six of the state's electors voted for Byrd
  (wording through `ba`). No apportioned figure is built. Under the Clerk's figures Kennedy is
  1960's popular-vote winner by 119,450 votes (the margin in percentage points waits on E17-S11's
  New York and Florida corrections; no option's winner depends on them, §16.3). That served result is
  on E17-S19's list of claims the owner checks before publication.
- **(3) 1964 Alabama (F2, option (b)).** The Democratic figure, 210,732, stays in the state's total,
  credited to no candidate, with a state-total note recording what the edition prints. The edition
  prints the line as "Democratic" with no note (p. 2; national table p. 53); the owner ruled on
  secondary sources that the May 5, 1964 Democratic primary chose an unpledged slate and that
  neither Johnson nor electors pledged to him were on the November ballot. This is an owner
  exception to (1)'s heading default, cited in the ruled-cells literal; an official public-domain
  record found later is added to its citation.
- **(4) 1960 Mississippi (F3).** The unpledged slate's 116,248 (Others, note 4) stays in the state's
  total: its note records a commitment made after the vote ((1)).
- **(5) Lines printed apart (F4).** 1936 New York American Labor; 1968 New York Liberal and Courage,
  Kansas Conservative; 1972 New York Liberal and Conservative, Alabama National Democrat; 1960
  Louisiana's 169,572 (§16.2 B4); and every other line §16.2 lists in group D: the state's total only.
  B3–B6, C2 and group D's named lines each take a served state-total note, whether or not the edition
  prints one; group D's other noted cells and state names (scattering, void, blank and minor-party
  lines) take a ruled-case
  entry with no served note. The editions' state sections print party labels only for these
  lines, so no printing ties them. A line may later be credited whole to a candidate where an
  official, public-domain record ties that line to him: an owner exception, approved line by line
  with its citation, added in the line's transcription story. The figure stays the Clerk's; only
  the tie comes from outside the edition.
- **(6) 1952 South Carolina (F5).** The petition slate's 158,289 (Others, note 16, "for Republican
  candidates") goes to Eisenhower with his own cell's 9,793.
- **(7) Electors voting otherwise (F6).** Where the column's nominee received most of a state's
  electoral votes and one or more other candidates received the rest (1948 Tennessee, 1956 Alabama,
  1960 Oklahoma, 1968 North Carolina, 1972 Virginia, and the same shape from 1976, including 2016
  Texas and Washington, two other candidates each), the figure goes to the column's nominee with a
  popular-vote figure note recording the other electoral votes; each other candidate has no figure
  in that state unless the edition prints one in a cell of his own.
- **(8) 1972 Libertarian, and the getters set.** The Libertarian column's figures (Colorado,
  Massachusetts, Washington) go to Hospers. `EC_GETTERS_WITHOUT_POPULAR_VOTE` is redefined as the
  electoral-vote recipients with no popular-vote figure in any state where they received electoral
  votes; every member satisfies it, Hospers included (his Virginia cell is empty). Its docstring,
  `assert_winners_have_pv`'s, and UCSB's stale-exemption predicate change to match in E17-S11.
- **(9) The heading map (D139 (4)).** Key: (year, column heading as transcribed); in a
  candidate-column edition, the party the candidate's heading prints. Value: a frozenset of single
  codes from `PARTY_COMPONENTS`, never `no_nomination`, empty for a heading that names no party in
  the vocabulary; a set of more than one code carries a cited note. Total and exact, checked both
  ways against the transcriptions' headings; every entry cites edition and page. Where a
  candidate's figure is summed from several cells, the stored `party` is the heading of the largest
  cell whose set is non-empty, or NULL if none is. Exceptions are keyed (year, state, candidate)
  with a note and checked both ways (an exception whose stored heading's set already holds the
  nominating party or a component is stale; a disagreement with none fails). The map lives in a
  stdlib-only top-level module that E17-S8 creates empty; §16.4's first entries land in the
  transcription story for their year.
- **(10) The ruled cells and the notes.** One closed, hand-written literal of ruled cases, keyed
  (year, state, locus), where the locus is one of three closed kinds: a cell (by its column
  heading), a note printed on the state's name, or a candidate who received electoral votes in the
  state and has no figure there. Each entry holds its outcome, one of a candidate, the state's total
  only, or no figure; its citation; and its note grain, one of a popular-vote figure note (year,
  state, candidate), a state-total note (year, state), or none. A locus of the third kind always takes
  the outcome no figure, and only it does; a no-figure entry carries no note of its own, and its
  (year, state) must have another entry whose note records the other electoral votes. It sits beside the heading map, created empty by E17-S8; entries
  land in each transcription story. A detector, a stdlib function given the state's electoral-vote
  recipients as an argument, flags every cell or state name carrying a note marker, every candidate
  who received electoral votes in the state and has no non-empty cell mapped to him (skipping D140
  (4)'s set), and every state whose electoral votes went to more than one candidate. Every flagged
  locus must have an entry, or the build fails (which is how a new kind of case stops for the
  owner); every entry must resolve to a transcribed locus. The "no figure" entries are covered by
  existing exemptions (`EC_GETTERS_WITHOUT_POPULAR_VOTE`, D140 (4)), so `assert_winners_have_pv`
  needs no new grain. Neither note is the *Nominating-party note* or goes in `nominating_party_note`;
  nothing is added to `pv_votes`. Both are served, derived in process by the snapshot and pinned by
  key both ways. No year's popular vote is served before its notes: E17-S14's pipeline runs the
  detector over every loaded edition with the spine's electoral votes and fails the build on any
  flagged locus with no entry; E17-S19 pins a hand-written set of every served note key (written from
  §16, E17-S9/S10's companion notes and each owner exception), so an entry
  the detector does not require cannot go missing silently. The field and the wording are
  E17-S19's and S20's, through `ba`.
- **(11) 1976–2024.** The same rule applies. Anything E17-S9/S10's detector flags that no class
  ruling here covers stops for the owner. §11.3's candidate-list ties are outside the detector: E17-S9
  and S10 list every line §11.3 tied to a nominee through the candidate list and put each line printed
  apart from its nominee's cell to the owner before merge.
- **(12) Served claims the owner checks.** Before a year's popular vote is served, the owner checks,
  under the editorial guardrail, each served result this ruling shapes, recorded in E17-S19's PR:
  the 1960 result and the 1960 Alabama note; 1964 Alabama in the state's total; Wallace's 1968
  national figure without the Kansas and New York lines; Humphrey's 1968 Alabama figure (two lines as
  printed); Nixon's and McGovern's 1972 New York figures without the Conservative and Liberal lines;
  and every served note.

**Rationale.**
- **Why keyed on the printing.** Every assignment it makes rests on what the edition prints or the
  spine records; a rule keyed on whom electors were pledged to would need a source outside the
  edition for each slate, and would depart from §11.3's rule for 1976–2024. The two owner
  exceptions it allows, 1964 Alabama and any cited tie under (5), are named, cited and checked.
- **Why 1960 Alabama whole to Kennedy.** It is the figure the edition prints, under the heading the
  edition pairs with Kennedy, and it equals the printed Democrat column total; an apportioned figure
  is printed nowhere and assumes voters divided a slate they voted for whole (D005). The served note
  keeps the six Byrd votes visible.
- **Why 1964 Alabama differs.** Crediting Johnson would serve votes for a candidate the owner finds
  was not on the state's ballot; the state's total keeps every printed vote.
- **Why not match commonly cited totals.** Those totals come from compilations that differ from the
  Clerk elsewhere, so matching them would replace the Clerk's figures (D137 (2), D005). A cited
  official tie (5) moves a whole printed figure and keeps the source intact.
- **Why no apportioning for electors voting otherwise.** Splitting off their share is the same unprinted
  arithmetic as 1960 Alabama's option (2).

## D142: The Clerk-vs-MIT overlap gate measures differences as a share of MIT's figure and lists every difference; the Clerk-vs-UCSB comparison is reported by §12.7's rule, with no ratchet (settles D137's D-e and D-b)

**Date:** 2026-12-10 **Status:** Accepted by the owner on 2026-12-10, as a ruling on D137's open
questions D-b and D-e (forks F1–F4, all option (a)). It takes effect with D137's acceptance (#742),
and E17-S15 and S21 build it. **Evidence:** `research-pv-source.md` §17 (#740), the architect's
design. **Amends (when D137 takes effect):** D051 (the gate-2 basis clause, for the Clerk-vs-MIT
pair). **Clarifies, not amends:** D137 (4) ("reported at D051's thresholds", for the Clerk-vs-UCSB
pair). **Affected, not amended:** D022, D030, D052, D141.

**Context.** D137 (4) keeps D051's three overlap gates for the Clerk against MIT over 1976–2024,
failing the build, and reports the Clerk against UCSB over 1920–2024, locally. It left open which
side D051 gate 2's relative difference is a share of for the Clerk-vs-MIT pair (D-e; D051 states
`|MIT − UCSB| ÷ UCSB`, asymmetric by decision), and whether a ratchet guards the Clerk-vs-UCSB
report (D-b). E17-S15 also asked whether `OverlapKey`'s rule against carrying a numeric field still
binds once both sides of a pair are public.

**Decision.**
- **(1) Gate 2's reference side for Clerk vs MIT (F1).** The relative difference is
  `|Clerk − MIT| ÷ max(MIT, 1) × 100`, at D051's 1% flag line and 15% fail line, both strict `>`.
  E17-S15 pins the reference side with a hand-written test in both directions: Clerk 850 against
  MIT 1,000 does not fail (15.0% is not above 15%); Clerk 1,160 against MIT 1,000 fails (16.0%).
- **(2) What each pair emits (F2).** The relative-difference basis does not decide whether a figure
  can be recovered: every basis inverts given an attributed cell and one side's figure. What a pair
  emits decides it.
  - **Clerk vs MIT.** Both sides are public (the Clerk's figures are U.S. Government works, their
    transcriptions committed under D138; MIT is CC0), so the rule against emitting a figure does
    not bind on this pair. The result gains a **difference list** over 1976–2024: every
    (year, state, candidate) cell whose two figures are unequal and every (year, state) whose two
    state totals are unequal, each with both figures, and every cell or state total only one side
    carries, with the absent side's figure empty (owner's clarification, 2026-12-10). It is
    reported, never raised on, and it is E17-S21's instrument. The figures travel in a new type
    that only this pair builds.
  - **`OverlapKey`** is unchanged and keeps no numeric field; its field-set test stays, and every
    site that states the reason (`research-pv-source.md` §17.4) is restated per pair.
  - **Clerk vs UCSB.** The rule binds exactly as it did for MIT against UCSB: with the Clerk's
    figures public, an attributed relative difference would let a reader recover a UCSB figure. The
    report emits rates, counts, kind codes and keys only, under `research-pv-overlap.md` §2 and the
    owner's 2026-12-06 carve-out for equality with a public Clerk figure. Its output type is
    distinct from the Clerk-vs-MIT result's and reaches no type that carries a figure.
- **(3) What the Clerk-vs-UCSB report computes (F3).** `research-pv-source.md` §12.7's rule on the
  loaded rows: the state-year tier (the Republican and Democratic nominee lines, and the state total
  where the Clerk prints one), the line tier, the kind codes, the count of state-years where the
  candidate with the most popular votes in the state differs, and the two-party margin. Its bars are
  §12.7's rules 13–14, already aligned with D051 gates 1 and 3; it computes no D051 gate 2, so the
  pair needs no basis. This is how D137 (4)'s "reported at D051's thresholds" is read. Whether
  `grouping_differs` reads the transcriptions through a seam or is dropped is E17-S15's plan.
- **(4) No ratchet (F4)** (a ratchet being a pinned per-year agreement count that a test checks
  each run against). The report is a printed measurement with no build or test consequence.
  Revisit only if some output comes to read UCSB's 1920–2024 rows beyond D139 (7)'s two
  fall-through cases.

**Rationale.**
- **Why MIT as the reference side.** The Clerk-vs-MIT gate measures this project's extraction of
  the Clerk's figures (D137 (4): a difference in 1976–2016 "measures ingestion fidelity"). The
  Clerk's rows change with every transcription story and correction; MIT's change only when its file
  does, under D052's guards. With MIT's figure as the basis, each cell's lines are fixed vote counts
  that no Clerk-side change can move. MIT is also the series the public API serves today, so the
  figure checked against stays the reference and the newly served side is the one measured. This is
  a choice of which side the check guards, not a judgment on either source's figures.
- **Why MIT and not the Clerk or a symmetric basis.** Every basis gives the same flag set (the seven
  New York cells of 1980–1992) and an empty fail set on §11's figures. They differ in headroom on
  the one shape near the fail line, MIT's New York figure including lines the Clerk prints apart:
  1992 New York Republican reads 13.00% on MIT's basis (47,038 votes from the line) and 14.94% on
  the Clerk's (1,126 votes). D051 set the fail line at 15% to keep it off live data.
- **Why a difference list.** Today's gates emit keys of one-sided cells and of cells above 1% only,
  and compare no state totals, so on §11's reading they would list none of the 22 state-years of
  2020 and 2024 E17-S21 shows. Both figures are public, and listing every difference adds
  transparency.
- **Why §12.7's rule.** It is the rule behind §12.4, the only published Clerk-vs-UCSB baseline, and
  it already yields the kind codes E17-S15 prints; D051's cell rule compares no totals and scores
  candidates UCSB prints no column for.
- **Why no ratchet.** Every regression class a ratchet could see has a Clerk-side guard in E17-S8's,
  S9 to S13's, S14's or S15's criteria, not yet built (checksums, the coverage guard, the roster
  check, the D141 (10) detector, the derived-total assert), except two. One is a transform or
  correction change that moves a loaded Clerk figure away from its transcription; a check that
  loaded rows reproduce each edition's printed column totals would see it everywhere, in CI (a
  suggestion for E17-S14's plan). The other is a change in UCSB's parsed figures: no guard pins a
  UCSB figure (none can be committed under D022), and E17-S15 retires the MIT–UCSB gate that sees
  one today. A ratchet would see either only on a machine holding UCSB and never in CI. Nothing
  public reads UCSB's 1920–2024 rows (D139 (7)), and the owner confirmed no ratchet on this
  rationale: UCSB is not re-scraped, any re-parse reads the local copy, and pulling UCSB's 2028
  figures is not planned.

**Limits** (`research-pv-source.md` §17.6). §11.4's tier only approximates gate 2's cells, and
E17-S9's national-table reading may add cells of the New York shape for 2000–2024; if one fails, the
build fails on a convention D141 has ruled, and E17-S9's and S15's plans say what follows. D051
gate 1's 2020 and 2024 margin above its per-year floor is estimated (95 and 98 of 102 cells exact,
93.1% and 96.1%: 13 and 16 cells above the 80% floor) but not measured at the loaded grain;
E17-S15's plan measures it. The no-ratchet rationale rests on Clerk-side guards E17-S8, S9 to S13,
S14 and S15 have not yet built, as their criteria are written today.

## D143: D137 is accepted: the House Clerk's "Statistics" become the public popular-vote source for 1920–2024, with D138–D142 in effect and D140 (7) amended

**Date:** 2026-12-11 **Status:** Accepted by the owner on 2026-12-11, on #742 (E17-S6). It records
D137's acceptance; D137 is not edited. **Evidence:** the precondition table below,
`research-pv-source.md` §11 (#730, #732) and §18 (#735), `research-pv-clerk-overlap.md`,
`research-pv-clerk-manual-check.md`, and D138–D142. **Amends:** D140 (7) ((4) below); D141 (11)
(it also puts to the owner the 1976–2024 lines printed apart that MIT credits to a nominee, and each
line it puts to the owner comes with a search for an official tie, (5) below). **Takes
effect with it:** D137 and D138–D142, as (2) lists. **Affected, not amended:** D141 (5) (kept as
written, (5) below); D140 (4) (how membership of its set is judged, (4) below).

**Context.** D137 (proposed 2026-12-06) makes the Clerk of the House's *Statistics of the
Presidential and Congressional Election* the public popular-vote source for 1920–2024, and states
that its acceptance is recorded in a later, separate entry once its preconditions hold: #732 done
with every Clerk-vs-MIT difference attributed, #735 done, and open questions D-a to D-e settled. On
2026-12-06 the owner added a further precondition, the slate-to-candidate mapping (E17-S5, OQ3 in
`backlog-pv-clerk.md`). Each of D138–D142 says it takes effect with D137's acceptance.

**Decision.**
- **(1) D137 is accepted.** Every precondition holds:

  | Precondition | Met by | Evidence |
  |---|---|---|
  | #732: every Clerk-vs-MIT difference in 1980, 1984, 1988 and 1996 attributed; no uncorrected project transcription error | #732 (PR #754) | `research-pv-source.md` §11.4, §11.5; `research-pv-clerk-overlap.md`'s 1980, 1984 and 1988 discrepancy notes. No transcription error was found; 1996 agrees in all 51 jurisdictions. The attributions are in the table after this one. |
  | #735: every listed figure has a second reading or eye check; every recapitulation read; the 1920 p. 3 footnote resolved or disclosed | #735 (PR #761) | `research-pv-source.md` §18.0; `research-pv-clerk-manual-check.md`. 74 of 75 named figures confirmed, three of them (1952 Colorado's, 1968 New York's and 1972 Idaho's totals) on a best reading of a digit not fully legible; 1972 Florida's Democratic figure ruled 718,117 by the owner; 1932's 48 state totals eye-checked from the same cell, since no second printing exists; 21 of 21 recapitulations agree; the footnote located on the Georgia heading and disclosed in research, its public disclosure ruled in (6). |
  | D-d: how the ingestion acquires the corpus | D138 | accepted 2026-12-07 |
  | D-a: per-(year, state) precedence and the floor's encoding | D139 | accepted 2026-12-09 |
  | D-c: the measure and each edition's denominator, 1920's included | D140 | accepted 2026-12-09 |
  | Slate-to-candidate mapping (E17-S5; added by the owner 2026-12-06) | D141 | accepted 2026-12-10 |
  | D-b and D-e: the Clerk-vs-UCSB ratchet and gate 2's basis for Clerk vs MIT | D142 | accepted 2026-12-10 |

  #732 sorted its differences by #730's categories; D137 names four attribution classes. Each
  difference, in both:

  | State-year | What differs | #730 category | D137 class |
  |---|---|---|---|
  | New York 1980 | MIT adds the Conservative line (256,131) to Reagan; the Clerk's national table counts it in Other. Carter's figure and the totals agree. | candidate grouped differently | an MIT figure |
  | New York 1984 | MIT, and FEC *Federal Elections 84*, add the Conservative line (288,244) to Reagan and the Liberal line (118,324) to Mondale; the Clerk counts both in Other Parties. Totals agree. | candidate grouped differently | an MIT figure |
  | New York 1988 | MIT, and FEC *Federal Elections 88*, add the Conservative line (243,457) to Bush and the Liberal line (92,395) to Dukakis; the Clerk counts both in Other Parties. Totals agree. | candidate grouped differently | an MIT figure |
  | New Mexico 1988 | The Clerk prints the Libertarian line (Paul) as 3,268 and the state total as 521,287, in its candidate list, recapitulation and national table; MIT has 3,368 and 521,387; FEC *Federal Elections 88* prints the Clerk's figures. Paul is not a spine candidate, so no nominee figure differs. | figures differ, origin not settled | unexplained (listed) |

  "An MIT figure" says what MIT's figure holds; it is not a judgment that either source is wrong.
  The New York differences persist after ingestion unless the owner approves an official tie for
  a line under (5) (D141 (5), (11)). The New Mexico
  difference is not researched further: the public path serves the Clerk's figures, and the
  difference is listed in D142 (2)'s difference list and disclosed on E17-S21's page ((6)).
- **(2) What takes effect.** D137's amendments of D014, D016, D017, D030, D048 and D051; D138 in
  full (it amends nothing); D139's amendment of D017 (its per-candidate resolution grain and
  MIT-only series); D140's amendments of D018 and D024 §4 and §7; D141's amendments of D139 (4),
  D025 §3 and D018; and D142's amendment of D051's gate-2 basis clause for the Clerk-vs-MIT pair.
  D018, which D137 lists as "affected, not amended", is amended by D140 and D141.
- **(3) What D138–D143 settle, narrow or clarify in D137.** None of D138–D142 amends D137 by its
  own header; this records what they do to it, so D137 is read with them.
  - *Settle* choices D137 left open: D139 (1)–(3) the precedence grain and ranks (D-a), and D139 (6) hand-set
    constants rather than a per-source `year_min` column (D137 (5)); D140 (1) carries D137 (3)'s
    qualified measure as per-edition metadata, with no new column.
  - *Narrow*: D139 (7) makes `pv_redistributable` Clerk-only for 1920–2024 and designs fall-through
    to MIT out, so D137's "Clerk, then MIT, then UCSB" order (its D017 bullet) holds on the analysis
    view only, D137 (7)'s disclosure is met by each public row's `source`, and D137 (6)'s provenance
    pair per source is not needed. D141 (1) and this entry narrow D137 (2): a correction sets a
    national-table cell or total only from that table's own cells, totals or notes (D141 (1)); its
    constant names the cell and what it disagreed with: another printing (candidate list,
    recapitulation or state section), or the national table's own cells, total or note. D137 (2)'s
    "names which printing it follows" would then always name the national table, so this entry
    replaces it with what the correction disagreed with.
  - *Clarify*: D142 clarifies D137 (4) ("reported at D051's thresholds" for Clerk vs UCSB means
    §12.7's rules) and adds the Clerk-vs-MIT difference list; D140 (5) clarifies D017's re-sum
    rule.
- **(4) D140 (7) is amended: D141 (1) governs 1964 District of Columbia.** The owner still checks
  the 1964 edition by eye for a District section before E17-S11, but the finding no longer changes
  the data path. (1964, District of Columbia) goes into D140 (4)'s "edition prints no figure" set
  either way: membership in D140 (4)'s set is judged on the national table (D141 (1)). If a
  District section prints figures, they are recorded as a Clerk-side finding (a
  correction constant that follows the national table, a test and a `docs/corrections.md` row) and
  disclosed in `research-pv-source.md` §12.4's "Inside the Clerk's editions" note. The cost,
  accepted by the owner: the public surfaces show no 1964 popular vote for the District even if
  the edition prints one in a state section. A named exception to D141 (1) was declined, because
  it would reopen the rule for every edition.
- **(5) Lines printed apart keep D141 (5); D141 (11) is amended.** A line the edition prints apart
  from a nominee's cell counts in the state's total only, unless an official, public-domain record
  ties it to a candidate: an owner exception, approved line by line with its citation. No class of
  lines is credited by default. D141 (11) has E17-S9 and S10 put to the owner every 1976–2024 line
  that §11.3 ties to a nominee through the candidate list and the national table prints apart. It
  is amended in two ways. First, it also puts to the owner each 1976–2024 line the national table
  prints apart that MIT credits to a nominee: lines §11.3 leaves out because the candidate list
  names no candidate for them (found so far by #730 and #732: New York's Conservative lines of
  1980–1992, its Liberal lines of 1984–1992 and its 1992 Right-To-Life line, and Maryland 2016's
  "Write-in (Republican)" and "Write-in (Democratic)" lines, which MIT gives Trump and Clinton;
  `research-pv-clerk-overlap.md`). MIT is read
  for this only after the slice's transcription passes its checksums. Second, each line put to the
  owner comes with a search for an official, public-domain tie, and the owner is told the tie
  found, or that none was found. The duty covers 1976–2024 only: the 1920–1972 lines D141 (5)
  rules to the state's total stay there (D141 (12) has the owner check their served results), and
  a tie found for one later is an owner exception under D141 (5). For E17-S10, the New York lines
  of #732 and #730 are lines of the second kind: FEC *Federal Elections 84* (p. 15) and *Federal
  Elections 88* (p. 17) are the candidate ties for 1984 and 1988, and FEC *Federal Elections 92*
  for 1992's Conservative, Right-To-Life and Liberal lines (MIT and FEC add the first two to Bush
  and Liberal to Clinton). 1980 has no FEC report. MIT credits only its Conservative line, to
  Reagan; the owner adds its Liberal (467,801) and Right-to-Life (24,159) lines by name, so the
  search covers all three and establishes which candidate, if any, an official record ties each
  to. A line tied to a candidate who is not a spine candidate stays in the state's total.
- **(6) Disclosures.**
  - **1920 Georgia.** The public path discloses that the 1920 edition's footnote "Statistics not
    furnished by State authorities" is printed on Georgia's heading, and that the page does not
    say which of Georgia's lines it covers. E17-S13 records it with the transcription; E17-S19
    and S20 carry the public wording, through `ba`.
  - **Clerk vs MIT, 1976–2024.** E17-S21's page lists every difference in D142 (2)'s list for
    1976–2024, not only 2020 and 2024, with both figures. The public path serves the Clerk's
    figures throughout, and no category on the page says which source is right.
- **(7) The backlog's open questions.** OQ1: one cutover. Snapshot, API and dashboard move to the
  Clerk together (E17-S22) once all 27 editions pass the publication gate. OQ4: #606 and #495 are
  not bundled into E17-S19's schema bump; they ship on their own. OQ2 and OQ3 were ruled on 2026-12-06,
  and OQ5's label (`epic:clerk-ingestion`) is in use (`backlog-pv-clerk.md`).
- **(8) The build stories are released.** Phases 1–4 of `backlog-pv-clerk.md` (E17-S7 to S22) are
  filed, each body citing the decisions it depends on. D142's check that the loaded rows reproduce
  each edition's printed column totals goes into E17-S14 as an Implementation Note, not an
  acceptance criterion. The loop config's `BACKLOG_SOURCE` row is the owner's edit, made between
  runs.

**Rationale.** Each precondition D137 set, and the one the owner added, is met by a closed issue
or an accepted decision, so the conditions D137 made for its own acceptance hold. Recording what
D138–D142 settle, narrow and clarify in one place keeps an append-only log readable: none of them
names D137 in an Amends line, and a reader of D137 alone would otherwise assume the fall-through
and correction rules it states. D141 (1)'s single rule, that figures come from national-table cells
only, covers every correction found so far (1960 New York, Florida and Louisiana, 1972 Florida,
1920 Florida), so it governs 1964 District of Columbia too instead of carrying one exception. The New
York lines keep the cited-tie rule because the Clerk does not print which candidate a line backed,
and every historical claim the project publishes is checked; the FEC reports are the ties
available for 1984, 1988 and 1992.

## D144: LICENSE's exception (b) reaches third-party material quoted, reproduced or transcribed, and names the House Clerk's "Statistics" (settles D138 (g); amends D065 (b))

**Date:** 2026-12-14 **Status:** Accepted by the owner on 2026-12-14, at #785's plan gate
(E17-S8d). **Amends:** D065 (b), the wording of the exclusion inside both grants. **Settles:**
D138 (g), and LICENSE's share of D138 (c)'s credit. **Affected, not amended:** D065 (a)'s path
split, (c)'s schematic rule for `docs/`, (e); D022 and D030.

**Context.** D065 put the same exclusion in both licenses: LICENSE's Scope block excepts "(b)
third-party material quoted anywhere in this repository", and LICENSE-prose.md's grant sentence
excepts "third-party material quoted within it". D138 (g) left to E17-S8 whether "quoted" also
covers wholesale transcriptions of U.S. Government tables and the Archives HTML committed in
`tests/fixtures/`. Read plainly, "quoted" means an excerpt for identification or commentary, and
the repository already holds more than excerpts: the National Archives pages saved whole
(`tests/fixtures/www_archives_gov_electoral_college_*.html`), two Census Bureau tables
(`census_*.xlsx`), two MIT Election Lab sample CSVs (`mit_*_sample.csv`), and the Natural Earth
source (`tests/fixtures/natural_earth/`, D121) with the outlines built from it under
`dashboard/explore/assets/`. E17-S8a (#764) commits the first Clerk transcription (its
real-edition fixture) and fixes the `data/clerk/` layout (D138 (f)); the transcription stories
after it commit the national tables of all 27 editions there.

**Decision.**
- **(1) Exception (b) widens to "quoted, reproduced or transcribed", in both files.** LICENSE:
  "third-party material quoted, reproduced or transcribed anywhere in this repository".
  LICENSE-prose.md: "third-party material quoted, reproduced or transcribed within it". The same
  three words in the same order, so the two exclusions match. D065 (b)'s guarantee that "the pair
  cannot leave a file claimed by both or by neither" assumed every file was the licensor's; it is
  restated on D065 (a)'s path axis: the licensor's own material in any file is under exactly one
  grant, and third-party material is under neither, now including files that are wholly
  third-party (the saved Archives pages and the Natural Earth source). LICENSE's Scope block says so in place of its former
  "worded to match … exactly" sentence, whose scope tails always differed. #785's AC phrase "so no
  file falls under both grants or under neither" is read on the same axis (owner ruling,
  2026-12-14). This amends D065 (b)'s wording; its reasoning (a closed grant with the exclusion
  inside the operative sentence) is unchanged.
- **(2) The exception states footing; it is not a permission to commit.** Whether a source's bytes
  may be committed is still D014, D022 and D030's question. UCSB pages stay out (D022), and
  LICENSE now says so beside the UCSB sentence.
- **(3) LICENSE's "On quoted material" paragraph names the sources (b) reaches most, and is not
  exhaustive.** Third-party material it does not name is excepted the same way, and a third-party
  asset copied into the dashboard carries its own notice in the file that ships it (D085; the
  paragraph points to the Tabler Icons in `dashboard/explore/assets/style.css`; the notice itself
  stays in that file). National Archives quoted text, and the Archives' own content in the pages
  saved whole, and the House Clerk's *Statistics of the Presidential and Congressional Election*
  are public domain, as a work of the U.S. Government (the `Sources` wording in
  `docs/glossary.md`); code the saved pages embed from other parties is not the Archives' and is
  excepted by (b). The Clerk is credited to the Office of the Clerk, U.S. House of
  Representatives, and clerk.house.gov, with each edition's URL as its `source_url` in
  `src/usvote/clerk/sources.py` (D138 (c), (d)). The Census Bureau tables are public domain, as a
  work of the U.S. Government; the Natural Earth data is public domain at the source; MIT Election
  Lab material, quoted or reproduced, is CC0 1.0 at the source. One general rule covers what the
  repository trims, adjusts, transcribes or builds from a source (the census and MIT samples, the
  Clerk transcriptions, the state outlines under `dashboard/explore/assets/`): what it adds is
  under MIT, and the source's material in the result is not. The paragraph keeps its heading,
  which D138 (g) and #785 name.
- **(4) `data/clerk/` is MIT by path (D138 (g)), and the Clerk's material in it is not.** The
  figures, headings and printed notes transcribed from an edition are third-party material under
  (b); what the repository adds is the licensor's, under MIT. LICENSE does not list what a
  transcription file adds, because #764 has not yet fixed the format; (3)'s general rule states
  it, and #764's plan confirms the rule fits the format it settles. LICENSE says the national
  tables "are transcribed here under `data/clerk/`", naming the path before #764 creates it, by
  owner ruling.
- **(5) LICENSE-prose.md** gains a House Clerk bullet under "Quoted material", so a post or doc
  that quotes a Clerk figure has its footing stated, and a `data/` pointer under "What this license
  does not cover". README's license note takes the same three words. `CLAUDE.md`'s sentence
  ("Quoted third-party material is excluded from both grants") stays true and is not edited.

**Rationale.**
- **Why change the word rather than read it wider.** A reuser reads LICENSE, not this log. Declaring
  in a paragraph that a whole-table transcription "counts as quoted" leans on a reading the word
  does not carry, and leaving (b) alone has MIT purport to grant public-domain and CC0 material the
  licensor does not own, the over-inclusion direction D065 (b) names as the dangerous one. The
  figures would stay public domain either way; the point is that the license says so.
- **Why name the Census Bureau and Natural Earth here.** Their files are already reproduced under
  `tests/fixtures/` (and Natural Earth's outlines ship with the dashboard), so once (b) reaches
  reproductions, a paragraph that names the sources it reaches would otherwise leave them out.
- **Why the paragraph is not exhaustive.** (b) is the operative exclusion; the paragraph only
  states footing. A closed list would go stale with every new fixture or copied asset, and a
  stale list reads as a claim that whatever it omits is the licensor's. The general rule in (3)
  covers each future trimmed fixture, built asset and Clerk transcription without another LICENSE
  edit.
- **Why credit the Clerk in LICENSE.** clerk.house.gov's terms permit distribution and copying
  "using the citation information provided on each page" (`research-pv-source.md` §11.1, §12.1), and
  D138 (c) lists LICENSE among the places the project credits the site.

## D145: The Clerk transcription format: five TSV files per edition, read by a top-level stdlib module (settles E17-S8a)

**Date:** 2026-12-14
**Status:** Accepted by the owner on 2026-12-14, on #764's plan (all rulings as recommended).
**Evidence:** #764's plan and the architect's review of it; `research-pv-source.md` §12.2, §12.5,
§13.4, §18.1, §18.6; the 1932 national table (pp. 42–43).
**Builds:** D138 (c), (d), (f); D139 (4); D140 (1), (2); D141 (1), (10); D143 (1); D144 (4).

**Context.** D138 (f) commits the Clerk transcriptions under `data/clerk/` as TSV grids and leaves
the layout, the per-edition metadata, how second readings are carried and how code locates the
directory to E17-S8. #764 (E17-S8a) settles them, with the questions §18.6 and D143 (1) left
open: two-figure cells, an owner-ruled disagreement between printings, a digit not fully legible,
a second reading that is a sum of printed lines, and what `eye_check` means. Four later stories
read the format: #786 (checksums and corrections), #787 (heading map, ruled cases, detector),
E17-S14 (load) and E17-S17 (the publication gate in the snapshot build).

**Decision.**
- **(1) Five files per edition** in `data/clerk/<year>/`: `edition.tsv` (key/value metadata),
  `columns.tsv`, `table.tsv`, `notes.tsv`, `readings.tsv`; tab-separated, UTF-8, unquoted, whole
  numbers with no separators. `data/clerk/README.md` documents every field.
- **(2) Metadata.** `edition.tsv` carries the pin the transcription was read from (`sha256`,
  `source_url`, each equal to the catalog's), a `citation` crediting the Office of the Clerk, U.S.
  House of Representatives, and clerk.house.gov and carrying the edition's `source_url` (D138
  (c)), the national table's title and pages,
  the column type (`candidate` or `party`), the measure heading quoted with its page (D140 (1)),
  and the denominator wording quoted with page and note, or a `denominator_none` statement, with
  the closed kind `printed` or `derived` and, for `derived` only, a one-sentence rule (D140 (2)).
  A state-year printed note (1932 New York, "Void and scattering") is a `notes.tsv` row on its
  cell. There is no per-row measure field and no `reliability` field.
- **(3) The grid and the cell address.** `table.tsv` holds one row per state and a `TOTAL` row;
  `state` is the state dimension's full name and the key in every file (`state_printed` keeps a
  differing printed label). `state`, `state_printed`, `page` and `total` are reserved. **A cell
  printing two figures holds both, `;`-separated in print order** (1932 Pennsylvania Scattering
  `725;34`), each a numbered part. One address names a figure: (year, state, `column_id`, part).
  #786's corrections and #787's heading-keyed loci resolve through it. **A cell's parts take one
  outcome**: #787's cell locus does not address a part, so a case needing split outcomes stops for
  the owner.
- **(4) Columns and the mapping (D141 (1), D139 (4)).** `columns.tsv` gives each printed column
  its heading as printed on one line (a line-end hyphen the printer added to break a word is
  dropped), its page, `vote_kind` (`popular` or `electoral`), the party its heading prints, and on
  a popular column the spine candidate it maps to, spelled as the Archives spell it (the form
  `party_catalog` keys use), or empty. In a party-column edition `ev_column_id` names the
  electoral-vote column whose heading pairs the party with its nominee. Popular-vote headings are
  unique within an edition. Per-cell departures from a column's mapping are #787's ruled cases
  only, never a second record here.
- **(5) Electoral-vote cells** are transcribed as printed, because AC1 asks for every national-table
  cell, and **are a record of the print, never an electoral-vote fact**: the spine supplies
  electoral votes (D006, D141 (1)). They take no reading status. See the clarification below on
  D024 §5.
- **(6) Notes** (`notes.tsv`): a marker on a cell (with a part where it marks one figure of a
  two-figure cell) or on a state's name, with its text as printed and the page that prints the
  text. A marker has one text on each page that prints it, so a footnote printed under both pages
  of a table, or markers that restart on each page, are transcribed as printed.
- **(7) Reading status** (`readings.tsv`), one row per popular-vote figure part in a state row,
  the `total` cell included; none for the `TOTAL` row (its printed column totals are confirmed by
  #786's checksums against the cells) and none for electoral-vote cells. The statuses:
  - `second_reading` names its printing (`candidate_list` or `recapitulation`) and page, and,
    where the second reading is a sum of printed lines (§18.1), the lines in `lines`;
  - `eye_check` is a re-read on the page where no second printing exists;
  - `single` is any other single reading.
  `eye_check` and `single` must say why in `reading_note`, and E17-S17's gate treats both as a
  named single reading, so `eye_check` lets nothing past the gate unnamed. A digit not fully
  legible takes `qualifier` `digit_unclear`, with the digit named in `reading_note`; it changes
  no status and blocks nothing. **There is no "printings disagree, owner ruled" status**: 1972
  Florida's Democratic figure takes the status of the printing that agrees with the national table
  (the recapitulation), and #786's correction constant records the candidate list's figure and the
  owner's ruling, so the fact has one record.
- **(8) The reader is top-level and stdlib-only.** `src/usvote/transcription.py` holds the
  vocabularies, the reader, the structural checks (`validate_transcription`) and the locator,
  because #787's checks, E17-S14 and E17-S17's gate in `usvote/snapshot.py` all read transcriptions,
  and no top-level module but the composition roots may import `usvote.clerk`. It imports no
  `usvote` module: **the catalog pins are passed in** (`Pin`, `pins_from_catalog`) by callers that
  may import `usvote.clerk.sources`. E17-S17's plan decides whether the snapshot build re-checks the
  pins or relies on CI and E17-S14.
- **(9) Locating the directory.** `clerk_data_dir()` resolves `data/clerk/` from the module's
  path in a checkout, with no environment override; readers take a `data_dir` argument. It is not in
  `usvote/clerk/config.py`, which only the corpus commands may import (D138 (e)).
  `python -m usvote.clerk check <year|path>` runs the checks with the catalog's pins.
- **(10) Validation in CI.** `TRANSCRIBED_YEARS`, a hand-set literal (empty until E17-S9), is checked
  both ways against the `data/clerk/<year>/` directories, and each listed edition is validated
  against its pin. Each transcription story adds its years in the same change.
- **(11) The real-edition fixture.** The 1932 national table in this format is
  `tests/fixtures/clerk/editions/1932/`, validated against the catalog pin; #786 reuses it.
  `data/clerk/` holds only its README until E17-S9, so #787's two-way checks never meet a year
  before its ruled cases. **E17-S13 moves the fixture to `data/clerk/1932/` with `git mv`**,
  confirms its reading statuses, and points the tests that read it there. The 1932 edition prints
  34 in Pennsylvania's electoral-vote cell, and the electoral column's cells sum to 529 against its
  printed total of 531. The fixture records the cell as printed; whether #786's checksums cover
  electoral columns, or a correction names the cell, is #786's ruling.
- **(12) D144 (4) fits the format.** The Clerk's material, under LICENSE's exception (b): the
  figures, the headings, the note text and the quoted metadata (title, measure heading,
  denominator wording). The repository's, under MIT: the column ids, `vote_kind`, the candidate
  mapping, the reading statuses and their notes, the page references, the canonical state key and
  the file structure.

**Rationale.**
- **Why parts rather than a summed cell.** The grid would otherwise hold a figure the edition does
  not print. Two parts keep every printed figure, let each carry its own note and reading, and still
  sum for the column checksum; D141 (1)'s "taken whole" governs a cell printed as one figure.
- **Why no owner-ruled status.** A status recording the ruling would be a second record of the
  correction constant's fact.
- **Why top-level.** The alternative, reading statuses from the warehouse, cannot serve the
  publication gate's "fails its validator", which needs the whole printed grid, electoral and
  non-spine cells included, and it would add a `dwh` table for build metadata.
- **Why a fixture rather than `data/clerk/1932/` now.** Committed under `data/clerk/`, 1932 would
  meet #787's two-way checks before E17-S13 adds its ruled cases.

**Clarified during #764's code review (owner-approved 2026-12-14).**
- **(5) and D024 §5.** D024 §5 keeps elector counts out of structured columns, because they
  would be a second source of electoral-vote truth. D145 keeps the Clerk's electoral-vote cells
  in `table.tsv`, which departs from D024 §5's letter read generally but not from its principle
  (D006): a record no module reads as a fact is not a source of truth. Three things keep it that
  way:
  - The reader holds the cells apart, in `Row.electoral_cells`. `Row.cells`, which every
    popular-vote reader uses, never holds one.
  - `tests/unit/test_layering.py::test_only_allowlisted_modules_read_electoral_cells` allows only
    `usvote/transcription.py` to name the field. A story that needs the cells adds itself with
    the ruling that lets it (#786, if its checksums cover the electoral columns).
  - The cells never reach `dwh`: E17-S14's derived total excludes the electoral-vote cell, and
    its acceptance criteria test that it does.
- **(2)** The citation also carries the edition's `source_url`, and the check requires it.
- **(4)** In a party-column edition, a popular column that names a candidate must carry
  `ev_column_id`: the mapping runs only through the electoral-vote heading (D141 (1)). Whether
  two popular columns may name the same electoral-vote column is #767's question.
- **(6)** A marker is keyed by its page: it has one text on each page that prints it.
- **(8)** A sentence giving a reason for the module's name was withdrawn: no import guard could
  have mistaken a `clerk_`-prefixed module for the subpackage.
- **(11)** The 1932 fixture's reading statuses are provisional until E17-S13 (#769). The OCR match
  that set most of them searched a window starting on the previous state's heading page, and two
  of its first hits fell in a neighboring state's race. E17-S13 checks every `second_reading`
  against the presidential-elector line in the state's own section. The 1932 edition's p. 1
  "IMPORTANT" notice (the figures reconciled with the governors' certificates, the grand totals
  corrected) concerns provenance, not what the totals count, so it is not in `denominator_none`.
  Whether the format needs a field for such a notice is #769's question.

**Clarified by D146 (#786, 2026-12-14).** D146 (7) clarifies (5): `usvote/transcription_checks.py`
reads the electoral-vote cells to add up their columns and to check the figure a correction
says a cell prints, and never supplies an electoral-vote figure. D146 (4) clarifies (3): a part
names a figure of a cell that prints two; a one-figure cell is addressed with no part.

## D146: Clerk editions are added up against their own printed totals; corrections are top-level constants of three kinds (settles E17-S8b)

**Date:** 2026-12-14
**Status:** Accepted by the owner on 2026-12-14, on #786's plan (Q1–Q6 as recommended); (2), (3),
(4), (5), (7), (8) and (9) amended on 2026-12-15 by the owner's ruling on the first code review.
**Evidence:** #786's plan and the architect's review of it; the 1932 national table (pp. 42–43),
whose popular-vote columns, total column and 48 row totals add up and whose electoral-vote column
sums to 529 against a printed 531.
**Builds:** D137 (2); D140 (2)–(4); D141 (1); D143 (3), (4); D145 (3), (5), (7), (8).

**Context.** D137 (2) checks each national table against its printed column totals, and against
its row totals where it prints them, and records a disagreement as a correction constant, never
resolved silently. D141 (1) and D143 (3) narrow it: a correction sets a national-table figure only
from that table's own cells, totals or notes, and names what it disagreed with. #786 (E17-S8b)
builds the checksums and the constants on D145's format, and moves #733's skill onto them. Its
issue left two questions open: how a correction that changes no figure is tied to the second
reading it records, and how the validator shows a correction drew only on the table's own figures.

**Decision.**
- **(1) Home.** The checksums and the constants (`CLERK_CORRECTIONS`) are in one top-level,
  stdlib-only module, `src/usvote/transcription_checks.py`, which imports only the standard
  library and `usvote.transcription` (`test_layering.py`). E17-S17's gate in `usvote/snapshot.py`
  must re-run the sums with the corrections, and no top-level module but the composition roots
  may import `usvote.clerk`; this extends D145 (8)'s reason to the corrections. D140 (4)'s "prints
  no figure" set stays in `usvote/clerk/`: the gate does not need it. The module is a sibling of
  `transcription.py` because reading the format and checking its arithmetic are separate jobs.
- **(2) The sums, keyed by the sum.** `column` (each popular-vote column, `total` where printed,
  and each electoral-vote column: the state rows' parts, an empty cell 0, against the `TOTAL` row's
  cell); `row` (where the edition prints row totals: a state's popular-vote parts against its
  `total`; never an electoral-vote cell); `national` (the `TOTAL` row's popular-vote cells against
  its `total`). A `derived` edition has column sums only. **An empty printed side:** a sum whose
  printed cell is empty while a summed cell prints a figure fails as printing no total, outside
  the residual, so no constant clears it; a sum with both sides empty ties. (The `TOTAL` row
  carries no reading status, D145 (7), so skipping such a sum would hide a total left out of the
  transcription. If a real edition prints an empty total, its transcription story stops for the
  owner.) **Residual model:** apply the `set`
  corrections; take each sum's residual (computed minus printed); subtract each
  `printed_mismatch`'s difference from every sum its cell is in, added where the cell is summed and
  taken away where it is the printed side; every residual must then be 0. The sums run once
  `columns.tsv` and `table.tsv` are well formed, before the rest of the edition is, applying only
  the corrections that are themselves valid.
- **(3) Three kinds.** `set` replaces a popular-vote figure for every reader (a corrected cell
  counts as printed, D140 (3)). `printed_mismatch` changes no figure: a sum does not tie as
  printed, and the constant pins the difference the page shows (the figure as printed minus the
  figure the table's other cells and totals imply), so a second error in the same sum still fails.
  `differs` changes no figure and touches no sum: another printing disagrees with the national
  table. What a constant disagreed with is checked against its kind: `differs` names another
  printing (`candidate_list`, `recapitulation`, `state_section`); `printed_mismatch` names the
  table's own cells or total; a `set`'s basis fixes it. Which of the two a `printed_mismatch`
  names is provenance and is not checked: a state's `total` cell and a `TOTAL`-row cell each
  sit in two sums on opposite sides, so the cell's position cannot decide it. The checked part
  is the `difference`.
- **(4) A `set` figure is recomputed.** Its `basis` is `row_sum` (a state's total corrected to its
  row's sum), `column_remainder` or `row_remainder` (a cell corrected to its column's or row's
  printed total less the other figures, and less the cell's other parts in a two-figure cell), or
  `note` (the figure the cell's own note prints, separators stripped). The validator recomputes it
  and refuses a constant whose figure the table does not yield: this is how it shows a correction
  drew only on the national table's own cells, totals or notes (D141 (1), D143 (3)). A `set` is
  refused on an electoral-vote cell (D145 (5)), on an empty cell or a missing part (D141 (1)), on
  the `TOTAL` row (nothing reads it as a figure; its mismatches are `printed_mismatch`), and with a
  row basis in an edition with no printed totals. A `printed_mismatch` is refused on an empty cell
  too: its difference would be a figure the page does not show. **A part names a figure of a
  two-figure cell** (D145 (3)): a constant or a note that gives a part to a cell printing one
  figure, or none, is refused, so one figure has one address. `readings.tsv` keys every figure
  by part, so a one-figure cell's reading is part 1, and the `differs` tie translates between
  the two.
- **(5) `differs` and the second reading.** On a cell with figures, the cell's `readings.tsv` row
  must be a `second_reading` from a printing other than the one the constant names, and the
  constant's `other_figure` must differ from the transcribed figure. On an empty cell (1920
  Florida's Debs and Watkins, D140 (3)) the cell must be empty. A state the national table has no
  row for (a 1964 District of Columbia section, D143 (4)) takes a row-level address, an empty
  `column_id`, which only a `differs` may use and which the validator accepts only when the table
  has no row for that state. That such a state is also in D140 (4)'s set, and that its name is a
  jurisdiction's, is checked by a test E17-S14 (#770) adds with the set: the set will live in
  `usvote/clerk/`, which this module may not import. **The limit:** the tie proves
  which printing the national table agrees with, consistent with D145 (7) (no owner-ruled status;
  the fact has one record). The other printing's own figure can be checked only against the page,
  offline, by the transcription story's second reading and E17-S13's re-check.
- **(6) Staleness.** Every constant's `printed` must equal the transcribed figure, whatever its
  kind; a `printed_mismatch` must name a sum that does not tie; a constant may be named only once;
  constants for other years are ignored. A test checks each constant against its edition (under
  `data/clerk/` once committed; 1932's against #764's fixture until E17-S13 moves it), checks that
  a figure-changing or sum-accounting constant is load-bearing, and checks `docs/corrections.md`
  against the constants both ways.
- **(7) Electoral-vote columns are added up** (clarifies D145 (5)). AC1 asks for any column, and
  D145's rationale gives E17-S17's gate the whole printed grid. The module reads
  `Row.electoral_cells` to add up the electoral-vote columns and to check the figure a
  correction says a cell prints, never to supply an electoral-vote figure, and is on
  `test_layering.py`'s allowlist. **1932 Pennsylvania** is the first constant: a
  `printed_mismatch` on its electoral-vote cell, printed 34, difference −2, against the column's
  printed total of 531. The table alone does not show which cell the difference sits in; the
  spine's 36 for Pennsylvania places it there, as D141 (1) lets the spine detect a conflict. No
  figure is set, since no module reads the cell as an electoral-vote figure.
- **(8) One entry point.** `load_checked_edition(path, *, pins, corrections)` validates the
  structure, the sums and the corrections, and returns the transcription with its `set`
  corrections applied; E17-S14 and E17-S17 read figures only through it.
  `test_layering.py::test_only_the_transcription_modules_read_an_edition_unchecked` keeps every
  other module under `usvote/` off `read_transcription` and `assert_transcription_valid`, which
  return figures with no sum checked and no correction applied. `corrections` is a
  required argument, as `pins` is: the synthetic test editions carry real years.
  `python -m usvote.clerk check` and the `TRANSCRIBED_YEARS` test pass `CLERK_CORRECTIONS`.
- **(9) The cross-check skill** (#733) reads whole editions in D145's format through
  `load_checked_edition`. Its `checksum` subcommand and `--accept-mismatch` flag are removed, so a
  printed table's disagreement has one record, the constant. What this gives up: the skill's
  regression check on #730's partial 1976 and 1992 grids waits until E17-S10 commits those
  editions, and the skill runs only on an edition being committed (E17-S9 to S13). `compare`
  discloses the edition's corrections of all three kinds, `differs` included, since another
  printing's disagreement is context a reader of the Clerk-vs-MIT comparison needs, and
  `render` marks a row whose figures have no second reading in the candidate list rather than
  leaving its candidate-list page out silently.

**Rationale.**
- **Why key the sums, not the cells.** A mismatch arises on a sum and a correction names a cell; a
  cell sits in up to two sums, and two errors in one column make one mismatch. The residual model
  gives one answer for every case.
- **Why recompute `set` figures.** A constant that merely states a figure would let any figure
  through; one the validator recomputes can only be one the national table yields.
- **Why `printed_mismatch` for 1932 Pennsylvania rather than `set`.** D145 (5) keeps the
  electoral-vote cells a record of the print; a corrected electoral figure would be a second
  record of electoral-vote truth.

## D147: The Clerk heading map and the ruled cases are two top-level literals, checked offline by `clerk check` and in full where the spine is (settles E17-S8c)

**Date:** 2026-12-15
**Status:** Accepted by the owner on 2026-12-15, on #787's plan with the architect's rulings
(Q1–Q7, the Q2 narrowing included) and Q8 option (a); (1), (3), (4), (5), (6), (8) and the
Context and Rationale corrected on 2026-12-16 by the owner's ruling on the first code review.
**Evidence:** #787's plan and the architect's review of it; `research-pv-source.md` §16.2,
§16.4, §16.5; the 1932 national table (8 party headings, 8 noted cells).
**Builds:** D139 (4); D141 (9), (10); D140 (4); D145 (3), (5), (8); D146 (8); D024 §5.

**Context.** D141 (9) and (10) put the Clerk heading map and one closed literal of ruled cases
in stdlib-only top-level modules that E17-S8 creates empty, with a detector, given each state's
electoral-vote recipients, that flags every locus needing a ruled case. #787 (E17-S8c) builds
them on D145's format. D141 (10) flags every noted cell, written before D145 kept the
electoral-vote cells apart; (4)(a) narrows it. D141 left open what "mapped to him" means once a
ruled cell changes a column's default, what locus a state whose electoral votes went to more
than one candidate flags, and where the checks run.

**Decision.**
- **(1) Homes and imports.** `src/usvote/transcription_headings.py` holds `CLERK_HEADING_MAP`
  and imports only `usvote.party` and `usvote.transcription`.
  `src/usvote/transcription_rulings.py` holds `CLERK_RULED_CASES`, the detector and the checks,
  and imports only `usvote.transcription` and `usvote.transcription_headings`
  (`test_layering.py::test_each_ruling_module_imports_only_its_allowed_modules` pins both sets).
  This supersedes §16.4's "imports only `usvote.party`", written before D145 made the reader a
  module of its own. Neither module imports an edition reader: callers pass a transcription
  returned by `load_checked_edition` (D146 (8)), which neither allowlist admits, and
  `read_transcription` is refused outside `transcription.py` and `transcription_checks.py`
  (`test_only_the_transcription_modules_read_an_edition_unchecked`). Neither names
  `Row.electoral_cells`. Both literals are created empty, run their shape checks at import, and
  every check re-runs them on the literals passed in.
- **(2) The heading map's key.** In a party-column edition, each popular-vote column's heading
  ("Others" included). In a candidate-column edition, each non-empty `party_printed`; a
  candidate column that prints no party (1932's Scattering) takes no key, since D139 (4) stores
  a NULL `party` there and checks none. Keys are a set: two columns printing one party take one
  entry. A value holds single codes of `PARTY_COMPONENTS`, never `no_nomination` or a joint
  code; more than one code needs a cited note; every entry has a citation.
- **(3) The ruled cases' shape** (beyond D141 (10)'s rules): a `candidate` outcome only on a
  popular-vote `cell` locus, never on the `total` cell or a state name (D141 (1): a cell goes to
  the candidate its heading names; the state's total is D017's denominator, D139 (5)); the
  `total` cell and a state-name locus take `state_total`; a `figure_note` only with outcome
  `candidate`, a `state_total_note` only with `state_total`. The `total` cell's locus is the
  reserved `total`, and a popular-vote heading `total` is refused. **D145 (3) is clarified:** a
  cell locus names its column by heading, which `columns.tsv` resolves to the cell address's
  `column_id`, with no part; the rulings do not use `CellAddress`.
- **(4) What the detector flags.** (a) Noted popular-vote and `total` cells in state rows; a
  note on one figure of a two-figure cell flags the cell (D145 (3)). **This narrows D141 (10)'s
  "every cell"**: notes on electoral-vote cells and on the `TOTAL` row are not flagged, because
  neither is ever a figure: an electoral-vote cell is a record of the print (D145 (5)), and the
  `TOTAL` row is only added up against, never read as a figure (D145 (7), D146 (2), (3)).
  `test_transcription_rulings.py::test_notes_on_electoral_vote_cells_and_the_total_row_are_not_flagged`
  pins the narrowing. (b) Noted state names. (c) Every recipient with no non-empty cell mapped
  to him in the state, D140 (4)'s pairs skipped. (d) In a state whose electoral votes went to
  more than one candidate, each recipient's mapped non-empty cells. A cell maps to its column's
  candidate unless a `cell` entry rules otherwise (`mapped_cells`): so a recipient credited only
  through a ruled cell is not flagged as having no figure, which a no-figure entry could never
  satisfy.
- **(5) The split-state cost and limit.** Under (4)(d) a split state's other recipient who has
  his own cell needs an entry (outcome `candidate`, grain `none`), as 1968 North Carolina's
  Wallace will in E17-S11 (#767) and 1948 Tennessee's Thurmond in E17-S12 (#768). The detector
  takes names, not counts, so it cannot require the nominee's entry to carry the figure note
  D141 (7) gives him; E17-S19's hand-written set of served note keys is the guard for that.
- **(6) Two checks.** `offline_ruling_problems` needs no electoral vote: the heading map both
  ways, the shapes, (4)(a) and (b) covered, and every cell and state-name entry resolving to a
  transcribed locus (a cell entry needs a non-empty cell). `python -m usvote.clerk check` and
  the committed-edition test (`test_transcription.py::test_every_committed_edition_is_valid`)
  run it. `load_checked_edition` is unchanged, so the cross-check skill's `compare` reads an
  edition once its structure and sums are clean, before its rulings exist. `clerk check` runs
  the offline check on any edition it is given, whatever its year: on an edition whose rulings
  are not yet written it lists the headings and noted figures to rule, the transcription story's
  work list. `ruling_problems` is the one full check: the offline one, plus (4)(c) and (d)
  covered, every no-figure entry naming a recipient with no figure, every `candidate` outcome
  naming a recipient of the year, and the recipients complete (every state row not in the skip
  set has at least one recipient, an empty collection counting as missing, and every entry names
  a row or a skipped pair of the edition's year), so a partial mapping cannot make (c) and (d)
  flag nothing.
- **(7) Who runs the full check (Q8 (a)).** Each transcription story (E17-S9 to S13) runs
  `ruling_problems` against the local warehouse, with recipients read from the spine, and
  records the run in its PR; E17-S14's pipeline runs it on every loaded edition and fails the
  build. Nothing new is committed: a committed per-state recipient witness would need a D006
  ruling, and can be filed if CI coverage is wanted before E17-S14.
- **(8) Year scope.**
  `test_transcription.py::test_every_ruling_literal_year_is_a_transcribed_year` pins every
  heading-map and ruled-case year to `TRANSCRIBED_YEARS` (as `party.py`'s constants are pinned
  to the ingest years), so an entry for an edition not committed under `data/clerk/` is stale,
  and `test_every_committed_edition_is_valid` checks no edition not yet transcribed (AC1's "no
  check fails on an edition not yet transcribed"). A transcription story commits its edition,
  its year in `TRANSCRIBED_YEARS` and its entries in one change.
- **(9) The 1932 fixture.** The tests that check the 1932 fixture patch test-local literals
  (`tests/clerk_test_rulings.py`: its 8 party headings, and its 8 noted cells in the state's
  total with no served note, group D's shape), marked as test input, not rulings. E17-S13 (#769)
  writes the real 1932 entries and deletes them, so there is never a second record.

**Rationale.**
- **Why two modules.** Their readers differ: E17-S14's party check reads the map, E17-S14's load
  runs the full ruling check over both, and E17-S19's snapshot reads the ruled cases.
- **Why the offline/full split.** The full check needs each state's electoral-vote recipients,
  which no offline test has for 1920–1972: the Archives pages for those years are not committed,
  and a committed per-state witness would need a D006 ruling ((7)). The offline half covers
  everything the edition alone decides, and the full check includes it so E17-S14 makes one
  call.
- **Why the override counts as mapping.** Every departure from a column's default is a cited
  entry, so the detector reads the mapping the load will use.

## D148: The Clerk's 2000–2024 national tables are transcribed, with the rulings their print needs (settles E17-S9)

**Date:** 2026-12-16
**Status:** Accepted by the owner on 2026-12-16, on #765's plan with the architect's rulings,
B2 option (i) and B3 as recommended; (1), (4), (5), (7), (8) corrected on 2026-12-16 by the
owner's ruling on the first code review (Q1–Q7). The lines printed apart (8) are put to the
owner before merge; the answer is recorded on #765's PR.
**Amends:** D141 (7) (narrowed by (5)); D145 (6) (by (2)); D146 (5) (by (3)).
**Evidence:** #765's plan and the architect's review of it; the seven editions' national tables
(2000 pp. 74–76, 2004 63–64, 2008 72–73, 2012 71–72, 2016 83–84, 2020 77–78, 2024 83–84,
PDF page index) and their state sections.
**Builds:** D137 (2), (3); D139 (4); D140 (1), (2); D141 (1), (5), (7), (10), (11); D143 (3),
(5); D145; D146; D147.

**Context.** E17-S9 commits the seven editions the Clerk publishes with a text layer, in D145's
format, with their heading-map and ruled-case entries. Their national tables are party-column
tables whose electoral-vote headings print the two nominees' names and no party; they print
notes on a column heading (2016–2024); and four of their figures disagree with another printing
of the same edition in a way no other printing resolves. D141, D145 and D146 did not settle
these.

**Decision.**
- **(1) Pairing a party column with its nominee.** Where the electoral-vote heading prints the
  nominee's name alone, the Democratic and Republican popular-vote columns name the nominee whose
  `candidate_party` row for the year is that party (D077), as §12.5 paired 1968's Wallace
  column and §16.8 B8 1972's Hospers column. The nominating party assigns the pairing, so
  electoral votes still only detect (D141 (1)). Every other popular-vote column names no
  candidate. `test_transcription.py::test_every_committed_party_column_names_the_nominee_d148_pairs_it_with`
  pins each pairing. The heading map's exception check against `nominating_party` catches a
  column paired against this rule; it runs in E17-S14's party check (#770), and it cannot catch
  an error in the rule itself, since the rule pairs through that same party.
- **(2) A note on a heading (amends D145 (6)).** `notes.tsv` takes a third locus, `heading`: no
  state, no part, and a popular-vote column that names no candidate. A heading note is a record
  of the print, not a detector locus. One on a column that names a candidate fails the check
  until an owner ruling says what it does to that candidate's figures.
- **(3) A disagreement no other printing resolves (amends D146 (5)).** A `differs` may stand on
  a cell whose reading is a named `single`, where no other printing agrees with the national
  table: it names one printing, and its explanation names the other. A `second_reading` from
  the printing it names is still refused. (Owner ruling B2 (i), 2026-12-16.)
- **(4) The records.** 2000: Colorado's Reform cell (10,461, against the 10,465 the candidate
  list, the recapitulation and the state's printed total imply) and the Reform column's printed
  total each take a `printed_mismatch` of −4, and the Republican column's printed total, 9,000
  over its cells, takes one of +9,000; every figure stands as printed. 2008: Indiana's Other
  cell, New York's Democratic and Other cells and North Carolina's empty Other cell each take a
  `differs`. A state total whose difference from another printing comes wholly from a cell
  already recorded takes no constant of its own (New York and North Carolina 2008, each against
  its candidate list's lines; North Carolina's recapitulation prints a total a further 62 under
  its own lines), so each fact has one record. **The 2000 Reform pair is a cycle, not two
  disagreements**: on the page the −4 shows in two sums, Colorado's row and the national sum
  (the grand total is the sum of the state totals, so it counts Colorado's Reform at 10,465),
  while the Reform column ties as printed. A cell's `printed_mismatch` counts in every sum the
  cell sits in (D146 (2)), so the Colorado constant's −4 also lands on the Reform column, and the
  constant on the column's printed total, against the grand total, cancels it there and carries
  it into the national sum. A transcription story that meets the same shape records it the same
  way. 2000 Nebraska's Republican figure, which no other printing of the edition
  prints, takes no constant: its reading is an `eye_check`.
- **(5) Ruled cases.** A noted cell on a nominee's column is his figure, with its note served
  (grain `figure_note`). Every other noted cell or state name stays in the state's total with no
  served note (D141 (5)'s scattering, void, blank and minor-party lines), 2008 Nebraska's note on
  the district system included, except a cell holding a line printed apart from a nominee, which
  takes a served state-total note ((8)). The electors who voted otherwise (2004 Minnesota; 2016 Hawaii,
  Texas, Washington) take D141 (7)'s pair: a figure note on the nominee's popular-vote cell and a
  no-figure entry for each other recipient. **This narrows D141 (7)** to electors who voted
  otherwise: its wording ("the column's nominee received most of a state's electoral votes and
  one or more other candidates received the rest") also reads on a district split (Maine
  2016–2024; Nebraska 2008, 2020, 2024), but there each recipient's own cell takes a `candidate`
  entry with no note (owner ruling B3, 2026-12-16; confirmed as an amendment 2026-12-16).
  Popular-vote figures are statewide, so a split changes none.
- **(6) Headings.** The Democratic, Republican and Libertarian headings map to their codes; every
  other heading, the 2004 Populist included, maps to the empty set, since no other code in the
  vocabulary names a party these editions print.
  `test_transcription_headings.py::test_the_2000_2024_heading_codes_follow_d148` pins the rule.
- **(7) Readings and metadata.** Figures are read from the editions' own text layers, not OCR,
  through `pdftotext -tsv` word boxes, which set the note markers apart by font size. A figure's
  second reading is a line, or a sum of lines, in its own state's presidential-elector block
  (candidate list, then recapitulation), each line used once. `eye_check` is used only where no
  other printing prints the figure, and a named `single` where the other printings disagree or
  print a sum of several cells (four 2008 states print one Independent line the national table
  splits). Where a national-table note says what a state's total counts or leaves out (2000
  Nevada's None Of These Candidates and No Vote Cast; 2008 Oklahoma's write-ins; 2012 Nevada's
  None of These Candidates Party), the edition's `denominator_none` points to it, as 1932's does
  (D140 (2)). Every title page reads "SHOWING THE HIGHEST VOTE FOR PRESIDENTIAL ELECTORS", D137
  (3)'s measure; no edition says what its totals count, so each records `denominator_none`
  with kind `printed`. 2000's `table_pages` is 74–76, since its notes run onto p. 76.
- **(8) Lines printed apart.** New York's minor-party lines that the candidate list labels as a
  nominee's are inside his cell, and noted, in 2000 and 2008, and in Other Parties in 2004,
  2012, 2016, 2020 and 2024; Maryland's 2016 "Write-in (Republican)" 259 and "Write-in
  (Democratic)" 78 are in its Write-in cell. Each Other Parties or Write-in cell holding such
  lines stays in the state's total with a served state-total note, and none is credited unless
  the owner rules otherwise (D141 (5), D143 (5)). **That note is served only where D141 (11) or
  D143 (5) require the line to be listed**: a line the candidate list labels as a nominee's, or
  one MIT credits to him. The other figures the national table's notes give to "the
  Democratic/Republican ticket in most other States" inside an Other or Write-in cell (2000
  Indiana; 2004 Indiana; 2008 Indiana; 2012 Arizona, California, Indiana, Maine, New Hampshire),
  and the other write-in lines labeled with a party (Maryland 2004 and 2024, Arizona 2016,
  Colorado 2024), are tied by neither, are not credited (a cell is taken whole, D141 (1)), and
  take no served note (owner ruling Q1, 2026-12-16).
- **(9) A recorded finding.** 2000 Iowa's Independent cell prints 37,459, the figure Kansas's
  Independent cell prints; Iowa's candidate list and recapitulation print it too, and Iowa's
  row ties. It is recorded for E17-S15's comparison with MIT, with no constant.

**Rationale.** (1) follows the precedent that already paired party columns without a party in
their electoral heading; (2) keeps the edition-wide `edition.tsv` keys closed; (3) gives every
disagreement between printings one kind of record, which the cross-check skill's `compare`
discloses. In (4) the table alone is symmetric between 10,461 and 10,465, so no `set` is taken
from another printing (D141 (1)). (5) keeps served notes to the ones a reader needs, as D141 (5)
did for 1920–1972.

## D149: New York's lines printed apart from its nominees, 2004–2024, are credited to them line by line; Maryland 2016's party write-ins are not (settles #804)

**Date:** 2026-12-16
**Status:** Accepted by the owner on 2026-12-16, on #804's plan with the architect's
rulings (Q1–Q6 as recommended); the Context and (1)–(4), (7), (8) and the Rationale
corrected on 2026-12-17 by the owner's ruling on the first code review.
**Amends:** D141 (1) (by (2)); D148 (8) (by (1)). **Clarifies:** D145 (3), D141 (11) and
D148 (8) (by (2), (6)). **Builds:** D141 (5), (10), (12); D143 (5); D147; D148 (1), (5).
**Evidence:** #804's plan, its source table (`research-pv-source.md` §11.9) and the
architect's review of it; the 2004–2024 editions' New York national-table notes and
candidate lists; the 1980–1992 editions' New York presidential-elector blocks.

**Context.** The Clerk's 2004, 2012, 2016, 2020 and 2024 national tables print New York's
Conservative, Working Families and (2016) Women's Equality lines in Other Parties, apart
from the nominees' cells, and their candidate lists label each line as a nominee's, e.g.
"Conservative (Republican Party Candidate)". The 1976, 1996, 2000 and 2008 editions print
the same kind of line inside the nominee's cell. D148 (8) left the 2004–2024 lines in the
state's total with a served note, and D143 (5) put each such line, and each line MIT
credits to a nominee, to the owner with a search for an official, public-domain tie. MIT,
which the API serves today, credits all of them; left uncredited, a New York nominee's
figure under the Clerk would be 3–11% lower than MIT's, and the nominee's national share
0.11–0.24 points lower. Among the electoral-vote recipients, MIT credits several lines to
one candidate only for New York's nominees, 1976–2024, and Maryland 2016's write-in rows:
as separate rows through 2016, as one combined-label row in 2024, and in 2020 as one row
labeled with the nominee's own party whose figure already includes the lines.

**Decision.**
- **(1) New York 2004–2024: eleven owner exceptions, line by line (D141 (5), D143 (5)).**
  Each line below is credited whole to the nominee its candidate-list label names. The
  official, public-domain tie is the edition's own candidate list (page index); no class
  of lines is credited, so D143 (5) stands as written. Each figure is the Clerk's.
  - 2004 (national-table note 24, p. 64; candidate list p. 38): Conservative 155,574,
    Bush; Working Families 133,525, Kerry.
  - 2012 (note 28, p. 72; candidate list p. 43): Conservative 262,035, Romney; Working
    Families 147,643, Obama.
  - 2016 (candidate list p. 52): Conservative 292,392, Trump; Working Families 140,041 and
    Women's Equality 36,294, Clinton.
  - 2020 (candidate list p. 49): Conservative 295,657, Trump; Working Families 386,010,
    Biden.
  - 2024 (candidate list p. 48): Conservative 321,733, Trump; Working Families 277,820,
    Harris.

  With them, each nominee's New York figure equals MIT's in all five years. Each nominee
  takes a popular-vote figure note recording the lines the figure includes (wording at
  E17-S19/S20 through `ba`); whatever else each Other Parties cell holds (2004's
  Independence and Peace and Justice lines; 2016's Independence, blank, void and
  scattering lines; 2020's Independence, blank and void lines; 2024's blank and void
  lines; nothing in 2012; D141 (5)'s group D) stays in the state's total with no served
  note. **This amends D148 (8)** for these five cells.
- **(2) A line printed inside another cell (amends D141 (1); clarifies D145 (3)).** A line
  tied to a candidate, by the edition's candidate-list label or by an owner exception
  under D141 (5) / D143 (5), and printed inside another national-table cell, is credited
  with the figure the edition prints for that line: the cell's own national-table note
  where it prints one (2004, 2012), otherwise the line in the state's section. (This
  amends D141 (1)'s "figures come from national-table cells only" and "never creates,
  splits or changes a figure": a tied line's figure may come from its cell's own note or
  the state's section, and is credited out of the cell that holds it; the cell's printed
  figure and the state's total are unchanged.) Nothing else changes: a state section or
  recapitulation still never creates, splits or changes a national-table cell or a
  state's total, and supplies no figure but a tied line's. The cell stays as printed in
  the grid (no `set`, no new part): a credited line is not a part of it (D145 (3)). The
  cell's printed figure still includes its credited lines, so a sum that counts the cell
  never also counts its credited lines. A line printed in its own national-table column
  is credited whole by a ruled case (outcome `candidate`, a `figure_note`, its citation),
  as D141 (5) already allows.
- **(3) The record.** `CLERK_CREDITED_LINES` in `src/usvote/transcription_rulings.py`
  holds each line inside another cell: (year, state, the cell's heading, the line's label,
  its figure, the candidate, the tie, `candidate_list` or `cited`, and the citation). The
  offline check refuses a line whose cell is not a one-figure cell, or maps to a
  candidate; whose cell's reading is not a second reading listing `<label> <figure>` as
  one of its ` + `-separated lines (and, where every line carries a figure, adding up to
  the cell); whose cell's own note does not print the figure, as a whole number, and the
  line's party; whose credited lines exceed the cell; or whose candidate heads no
  popular-vote column of the edition (for a `candidate_list` tie, none printing the party
  whose candidate the label names). It pairs each credited candidate with a `figure_note`
  entry on that candidate's own cell, and each `figure_note` entry on a cell with no note
  of its own with a credited line, unless it is one of D141 (7)'s pair. **This narrows
  what D147 leaves open**, and what
  `test_transcription_rulings.py::test_an_entry_the_detector_does_not_require_is_allowed`
  pins, for a `figure_note` on an un-noted cell: it needs its reason.
- **(4) New York 1980–1992 (E17-S10, #766).** The candidate lists label no candidate for
  these lines (§11.3, #732). The tie search D143 (5) requires found:
  - 1984 Conservative 288,244 (Reagan) and Liberal 118,324 (Mondale); 1988 Conservative
    243,457 (Bush) and Liberal 92,395 (Dukakis); 1992 Conservative 177,000 and
    Right-To-Life 127,959 (Bush) and Liberal 97,556 (Clinton): FEC *Federal Elections 84*
    p. 15, *88* p. 17 and *92* p. 29 list each line under the nominee's name and add it
    into the nominee's "Combined Parties" total. Each is credited as an owner exception
    with that citation, entered by #766 with its edition: a `CreditedLine` (tie `cited`)
    where the line sits inside another cell, which needs that cell's reading to be a
    `second_reading` listing its lines (`transcription.py` refuses `lines` on any other
    reading), or a ruled case where it has its own column.
  - 1980 Conservative 256,131, Liberal 467,801 and Right-to-Life 24,159: no official record
    found names a candidate on any of them (FEC's series starts with 1982; the Clerk prints
    party labels only). Each stays in the state's total. MIT credits the Conservative line
    to Reagan, so it is a decided drop ((5)), which needs a second reading in New York's
    row listing the line ((8)); MIT credits the other two to no spine candidate. A record
    found later reopens it as an owner exception.
  - 1988 Right-to-Life 20,497: FEC prints it under Marra, who is not a spine candidate.
    The other 1980–1992 lines (Libertarian, Citizens, Communist, Alliance, Workers World,
    New Alliance, Socialist Workers, Natural Law, Perot's 1992 Independent line, other,
    write-in and scattering) are tied to no spine candidate and change nothing.
- **(5) Maryland 2016, and the other party write-ins.** "Write-in (Republican)" 259 and
  "Write-in (Democratic)" 78 are not credited: the Maryland State Board of Elections'
  official results name nine filed write-in candidates of those parties for them, and no
  write-in for Trump or Clinton. MIT credits them to Trump and Clinton, so each is a decided
  drop. The cell's served state-total note stays (D148 (8)). Maryland 2004 and 2024,
  Arizona 2016 and Colorado 2024 stay as D148 (8) left them.
- **(6) Definitions.** "Nominee" in D141 (11) and D148 (8) means a spine candidate (D006):
  2004 Nader's Independence and Peace and Justice lines and 2016 Johnson's Independence
  line take no note. A credited line's reading status is the reading status of the cell
  that holds it, so E17-S17's gate needs no new status.
- **(7) Which figure.** The Clerk's. The FEC and New York's own Statement of Canvass print
  figures for some of these lines that differ from the Clerk's (MIT's equal it); the
  source table records each with its citation, and no served note repeats them.
- **(8) MIT's credits and #770 (AC4).** Every line MIT credits to a spine candidate is
  credited here, already inside the nominee's cell (1976, 1996, 2000, 2008), credited by an
  exception in #766 (1984–1992), or a decided drop: `CLERK_MIT_DECIDED_DROPS`, beside the
  credited lines, holds each drop's line label, figure and decision (Maryland 2016 now;
  1980 New York's Conservative line with #766, since each literal's years are pinned to
  `TRANSCRIBED_YEARS`). The offline check requires each drop's `<line> <figure>` in a
  second reading of its state's row, so a drop names a line the edition prints. E17-S14
  (#770) checks a key set that is the union of every (year, state, nominee) MIT shows as
  several lines (more than one raw row, or a row with a combined party label), every one
  with an entry in `CLERK_CREDITED_LINES`, and every one named in
  `CLERK_MIT_DECIDED_DROPS`. A key passes if the Clerk's figure (cell plus credited lines)
  equals MIT's, or if MIT's figure less the Clerk's equals the sum of the key's drop
  figures; otherwise the build fails, and a drop matching no key fails as stale. The
  MIT-row part of the key set is taken from MIT's rows before they are summed, by the
  composition root, and passed in as data. E17-S15's Clerk-vs-MIT comparison shares it.
  D142's gate alone would not catch these: Maryland's 259 is far under its 1% flag.
  **The blind spot:** a key MIT prints as one row under a plain label whose figure
  already includes lines (as 2020 New York does), with no credited line and no drop, is
  in no part of the key set; only D142's 1% flag and 15% gate see it.
- **(9) Served claims and note keys.** New York's 2004–2024 nominee figures and Maryland
  2016 join D141 (12)'s served claims the owner checks before publication. E17-S19's
  hand-written set of served note keys loses New York's five state-total keys (2004–2024)
  and gains its ten nominee figure-note keys.

**Rationale.**
- **Why line by line, not a class rule.** D143 (5) says no class of lines is credited by
  default. A class rule keyed on the candidate-list label would credit exactly these
  eleven lines and nothing more (the 1976, 1996, 2000 and 2008 editions print such lines
  inside the nominee's cell, and the 1980–1992 candidate lists label none), so it would
  reopen D143 (5) for no gain; any later edition's line is put to the owner by D141 (11)
  anyway.
- **Why the Clerk's figure.** It keeps one source (D137 (2)), it is the figure §11.3's
  owner-frozen matching rule already counted, and New York's own canvass equals it in 2020
  and 2024.
- **Why crediting a line out of a cell is narrow enough.** The edition prints each line's
  figure, in the national table's note or in the state section, so nothing is computed;
  the cell and the state's total stay as printed.

## D150: The Clerk's 1976 and 1980 national tables are transcribed, and scanned editions are read by a set procedure (settles E17-S10a)

**Date:** 2026-12-19
**Status:** Accepted by the owner on 2026-12-19, on #766's plan with the architect's review
(O1 the reading procedure, O2 the prior readings, O3 an owner spot-check, O4 New York 1980's
served note). The lines printed apart (8), the measure headings (9), the spot-check and the
D147 (7) run were put to the owner on #766's PR and answered there (2026-12-20): the
spot-check confirmed all 14 figures; no objection on the lines printed apart; the measure
headings ok; the D147 (7) run found no problem in either year. The Context, Builds and (1),
(5)–(9) as corrected after the first code review (owner ruling, 2026-12-20).
**Evidence:** #766's plan and the architect's review of it; the 1976 national table (PDF
pp. 56–57) and state sections (pp. 2–55); the 1980 national table (pp. 73–74) and state
sections (pp. 2–72).
**Builds:** D137 (3); D139 (4); D140 (1), (2); D141 (1), (5), (7), (10), (11); D143 (3), (5);
D146 (5); D147; D148 (1), (5), (8); D149 (4), (5), (8).

**Context.** E17-S10a commits the first two of the 20 editions that have no text layer, so
every figure is read by eye from page images. E17-S10 was split three ways by the owner's
ruling on #766 (2026-12-17): S10a (#766, 1976 and 1980), S10b (#807) and S10c (#808).
The owner ruled (2026-12-17) that #730's and #732's hand readings of the Democratic,
Republican and Total columns count as one of a figure's two readings, and asked the plan to
set out how such a reading is recorded and how a scanned edition is read.

**Decision.**
- **(1) Reading a scanned edition (binds S10b, S10c and S11–S13).**
  - The national table is rendered at 300 dpi, rotated upright and **deskewed**, then read by
    eye row by row. A machine OCR of the same pages is compared with that reading as a
    cross-check; it is not a recorded reading.
  - **Every row and every column is added up against its printed total before any second
    reading.** A sum that fails is re-read on the image first.
  - **The second reading is in the state's own section,** by blind readers: subagents given
    the state and its page images only, never a transcribed figure (the method of #735). They
    transcribe the state's "For Presidential Electors" block and its recapitulation's
    "Presidential electors" row, with any note on either. A table figure is a `second_reading`
    where a line of that state, whose label agrees with the figure's column, prints the same
    figure (the candidate list first, then the recapitulation); where several agreeing lines
    add up to it (`lines` lists them); or where the figure is printed in a note of that
    printing (1976 Wisconsin's recapitulation note: "... 749 votes for Communist Party, and
    738 votes for U.S. Labor Party"), which counts as a line of the printing the note sits in.
    A state's own label for a candidate's line (1976 California's "Peace and Freedom" for
    Wright) agrees where the figure is printed once in the block, and the reading's note names
    the label.
  - **Lines that sum to a candidate column.** In a candidate-column edition (D139 (4)), lines
    agree with a candidate's column when one of them carries the candidate's own party label,
    they sum exactly to the cell, and `research-pv-source.md` §11.3 records that the edition's
    candidate columns include fusion lines; the reading's note names the other lines (1976 New
    York: Carter is the Democratic and Liberal lines, Ford the Republican and Conservative).
  - **Where every listed line carries a figure, the lines must add up to the cell,** after its
    `set` corrections. `usvote.transcription_checks.lines_problems` checks it in every edition
    (`validate_edition`), and a decided drop must stand on such a reading, with any note on its
    cell printing the dropped figure and the line's party (`decided_drop_problems`).
  - A figure printed nowhere in the edition but the national table (a state section that
    prints it only inside a lumped line) takes `eye_check`, after a second blind reader
    re-reads it on the national table.
  - A printing that disagrees with the national table is recorded by a `differs` constant
    (D146 (5)); the reading comes from the printing that agrees.
  - OCR matching of the state sections, which the plan proposed, is not used for these scans:
    their OCR separates labels from figures and loses blocks across pages, so it agreed on
    about half of 1976's figures (197 of 391). Blind reading replaced it for every block.
  - The owner spot-checks a sample (O3).
- **(2) The prior hand readings (owner ruling, 2026-12-17).** #730's 1976 and #732's 1980 hand
  readings of the Democratic, Republican and Total columns (kept outside the repository:
  `clerk_work/hand_1976.tsv` and `clerk_work/732/hand_1980.tsv`) are reading 1 for those
  cells; this story's eye reading of the table checks them, and all 309 agree. Every figure
  still takes a second reading in another printing, as (1) says, so `readings.tsv` records no
  new status. Recording the hand reading as the second reading was rejected: it reads the same
  printing, and it would have passed 1976 Colorado's, Indiana's and Iowa's other printings
  unchecked.
- **(3) Skew, not a shifted print.** On 1980's p. 74 several columns looked a line below their
  state. Deskewing the scan (0.79°) aligned every row, so it was the scan, not the print.
  Readers of later editions deskew before reading; a row's sum still catches a figure read on
  the wrong row.
- **(4) Columns and headings.** 1976 prints candidate columns, as D139 (4) says: Carter's and
  Ford's columns name those spine candidates, no other popular-vote column names one, and no
  heading prints a party, so 1976 takes no heading-map key. Reagan has an electoral-vote
  column and no popular-vote column. 1980 prints party columns; its Democrat and Republican
  columns are paired with Carter and Reagan by D148 (1). 1980's headings map as 2000–2024's
  do, with Democrat, Republican and Libertarian to their codes and every other heading to the
  empty set. That includes "American" and "American Independent": the vocabulary's
  `american` is the 1856 party and `american_independent` the 1968 one, and nothing cited ties
  a 1980 party of either name to them.
- **(5) The records (1976; 1980 needs none).**
  - Colorado's printed total, 1,081,439, is one under its cells. The candidate list prints the
    same lines and the recapitulation the same total. A `printed_mismatch` of −1 on Colorado's
    total, and one on the TOTAL row's total, which carries it into the national sum.
  - Arkansas's 389 is printed under Maddox, and the candidate list and recapitulation label it
    American Independent, his line. The Anderson and Maddox column totals count it under
    Anderson: `printed_mismatch` +389 and −389 on those two TOTAL-row cells. The figure stands
    where it is printed.
  - `differs`, the recapitulation agreeing with the table: Indiana Ford (the candidate list
    prints 1,183,958); ten Iowa cells (Carter, Ford, MacBride, McCarthy, Camejo, Hall,
    Anderson, Levin, Zeidler, Other; the candidate list's lines sum to 1,279,309 against
    1,279,306); Mississippi MacBride (2,606); Washington Anderson (1,046, where the
    recapitulation's note gives 5,046). `differs`, the candidate list agreeing: Nebraska Ford
    and MacBride (the recapitulation prints 359,217 and 1,146 but a total that only the
    candidate list's lines add up to).
  - Each `differs` constant's `other_figure` is one blind reader's reading of the other
    printing, and no test checks it against the page (the `docs/corrections.md` catalog test
    checks only that its row repeats it): as D146 (5) says, the other printing's own figure
    can be checked only against the page, offline, by the transcription story's second
    reading and E17-S13's re-check.
  - Groupings are not disagreements. A recapitulation column that lumps several lines (1976
    Wisconsin's Independent 35,886, McCarthy's 34,943 and Wright's 943; the footnoted
    "Independent" and "Other" cells of both years) takes no constant.
- **(6) Readings.** 1976: 391 figures, 315 `second_reading` from the candidate list, 69 from the
  recapitulation, 7 `eye_check` (Massachusetts Bubar, Wright and Other, inside its Scattering
  1,401; Washington Wright and Zeidler; Wisconsin Wright; Wyoming Other). 1980: 410 figures,
  360 from the candidate list, 50 from the recapitulation. No digit is `digit_unclear`. The
  blind readers' transcriptions, and the reader prompt, are kept outside the repository in
  `clerk_work/766/` (beside (2)'s hand readings). Every `second_reading` status and every
  `differs` `other_figure` rests on them, and no test checks a status against them; the sums
  are the only automated check on a figure.
- **(7) Ruled cases.** Every noted cell in both years is an Other cell, ruled `state_total`
  with grain `none` (D148 (5)), except 1980 New York's. That cell's note says it includes the
  Liberal (467,801), Conservative (256,131) and Right-to-Life (24,159) lines; it is ruled
  `state_total` with grain `state_total_note`, as Maryland 2016's is (D149 (5)), because MIT
  credits the Conservative line to Reagan (D148 (8)). E17-S19's served state-total note keys
  gain (1980, New York). 1976 Washington's elector for Reagan is a no-figure entry, paired with
  a `figure_note` entry on Ford's Washington cell (D141 (7)). The 1976 and 1980 entries are
  pinned by a hand-written literal,
  `test_transcription_rulings.py::test_the_1976_1980_ruled_cases_are_pinned_both_ways`, and
  `test_transcription.py::test_every_committed_party_column_names_the_nominee_d148_pairs_it_with`
  now pins 1976's two candidate columns as well.
- **(8) Lines printed apart (D141 (11), D143 (5), D149 (4)).** 1976: the candidate list prints
  New York's Liberal and Conservative lines under party labels only; the national table's
  Carter and Ford candidate columns include them (§11.3; each cell is the sum of its two lines,
  as MIT's figures are), so no line is printed apart. Those cells carry no note, so no served
  note says they include the lines.
  1980: New York's Conservative line is the decided drop D149 (4) set; MIT's Reagan figure
  exceeds the Clerk's by exactly 256,131, so D149 (8)'s equation holds. MIT credits no other
  line printed apart to a nominee in either year. Its other differences are 1976's. Colorado's
  total: MIT's 1,081,440 is the sum of the cells, against the printed 1,081,439 ((5)).
  Indiana's Republican figure and total follow the candidate list (1,183,958; 2,220,362).
  Iowa's Republican figure follows the candidate list (632,864); its total, MIT's 1,279,303,
  matches neither the table's 1,279,306 nor the sum of the candidate list's lines, 1,279,309.
  The split moves D149 (4)'s 1984–1992 entries to S10b (#807) and S10c (#808).
- **(9) Measure and denominator (D140 (1), (2)).** Both title pages print "Showing the highest
  vote for presidential electors", D137 (3)'s wording (the 1976 title page drops the "ss" of
  "Congress" at the end of its line; `edition.tsv`'s `measure_heading` restores the letters
  in square brackets). Neither edition defines its totals; both print them.
- **(10) Calibration for S10b and S10c.** 801 popular-vote figures (391 and 410), 22 notes,
  12 blind readers of about nine states each, and one blind re-read of seven table cells.

**Rationale.** A row and a column total catch any single misread in the table, and a blind
reading in another printing catches a misread total or a figure on the wrong row. Neither
reader sees the other's figure, so their agreement is evidence; where printings disagree, the
constant records it and the table's figure stands (D141 (1)).

## D151: Scanned editions' second readings are matched by `python -m usvote.clerk match`, through a second, sums-only entry point (settles #796)

**Date:** 2026-12-21
**Status:** Accepted by the owner on 2026-12-21, on #796's plan with the architect's review
(approve with changes; Q1 the alias file carries 1976's whole party map; Q6 a note's
printing by page only). (1), (2) and (4) corrected on 2026-12-21 by the owner's ruling on
the first code review (the architect's fix set), and (4) on 2026-12-22 by the ruling on the
second; the Rationale rechecked against the replay rerun after the first, unchanged.
**Amends:** D146 (8) (by (1)). **Clarifies:** D138 (e) (by (3)). **Builds:** D145 (7);
D146 (5); D149 (2), (4); D150 (1).
**Evidence:** #796's plan and the architect's review of it; #766's blind readers'
transcriptions of 1976 and 1980 (kept outside the repository, D150 (6)) and the replay of
them recorded in #796's PR.

**Context.** D150 (1) set how a scanned edition gets its second readings, and #766 matched
its blind readers' output to the 1976 and 1980 tables with a one-off comparator. Eighteen
more scanned editions follow (#807, #808, #767–#769). #796 makes the matching package code,
so every `second_reading` and every candidate `differs` rests on one tested set of rules. Its
part (b), the imaging and reader skill, is #819.

**Decision.**
- **(1) A second, sums-only entry point.** `usvote.transcription_checks.load_summed_edition(
  path, *, corrections)` checks the grid (`grid_problems`) and the sums (`sum_problems`, with
  `validate_edition`'s corrections filter, `_valid_corrections`), and returns the
  transcription with its `set` corrections applied and its readings as they stand, together
  with the `set` constants it applied. Every file must still read; the structural checks of
  the metadata, notes and readings are not run. Its one caller in the package is
  `usvote/clerk/match.py`: `test_layering.py::test_only_the_matcher_calls_the_sums_only_loader`
  pins that caller within `usvote/`, as the D146 (8) guard scans `usvote/`, and
  `test_only_the_clerk_command_imports_the_matcher` keeps the matcher one hop from
  `python -m usvote.clerk`. `load_checked_edition` stays the one entry point for every
  other reader that uses the figures;
  `test_only_the_transcription_modules_read_an_edition_unchecked` is unchanged. `match`
  returns no transcription.
- **(2) The reader-file format, the contract with #819.** Tab-separated, header
  `state printing page label figure unclear` (`match.READER_HEADER`). `printing` is
  `candidate_list`, `recapitulation` or `footnote`. A figure row carries the label as printed
  and its figure, digits only; a blank figure is a heading the printing prints with no
  figure, reported and unused (1980 Virginia's recapitulation Write-in); a non-blank
  `unclear` flags a doubtful digit, so a reader's remark that is not about a digit belongs
  elsewhere. A `footnote` row carries the marker as its label, a blank figure, and the note's
  text in `unclear`, at most 2,000 characters. Pages and figures are ASCII digits, at most
  nine. A problem in any file refuses the whole run, every problem listed and nothing
  written; `match.read_reader_files`' docstring is the complete list of what is refused.
- **(3) The reading aid and the corpus (D138 (e)).** D138 (e) governs the build, CI and the
  package's import graph. A local transcription aid (#819) may read a PDF whose sha256
  matches its catalog pin, by a path given as an argument; it never reads
  `USVOTE_CLERK_CORPUS_DIR` and runs in no CI job. `match` reads no PDF.
- **(4) The matching rules beyond D150 (1).**
  - *Labels.* Compared after `norm_label`: NFKC, curly quotes straightened, every hyphen
    between two letters removed with one following space if present (line-break hyphens and
    "Right-to-Life" alike), a trailing note marker (after a space or a closing parenthesis)
    and full stop removed, whitespace collapsed, case folded. A label resolves by its whole
    text, then by the one parenthetical that ends it, never by the text before it; two
    answers that differ leave the line unresolved: it supports no cell and is listed. A
    figure nothing supports goes to review as "unresolved label" where its state has such a
    line, else "no line". A label is refused, or a note made unparseable, if in the form
    written into `lines` it holds " + " or any character of Unicode category C (control,
    format, surrogate, private use, unassigned).
  - *The label map.* Each popular-vote column's heading and printed party, then the alias
    file. A candidate-column edition whose headings print no party (1976, D150 (4)) has no
    party label in `columns.tsv`, so its alias file carries the whole party map (owner
    ruling Q1). An alias file is TSV `state label column_id`, kept outside
    the repository: a blank state is edition-wide, a state row overrides it for that state, a
    `column_id` may be `total`, and two rows of one scope and label, or an alias colliding
    with a column's own label, are refused. An alias agrees for a match, the `total` cell's
    included, only where its figure is printed once in that printing. The report gives the file's sha256 and every row used.
  - *Catch-alls.* A popular-vote column with no printed party and no candidate whose heading
    is in `CATCH_ALL_HEADINGS` (Other, Others, Other Parties, Scattering, All Others,
    Write-in, Write-ins). The edition's one catch-all not headed Write-in is the residual: a
    line no label resolves agrees with it, and the report lists every such label. With no
    residual, or two, the line is unresolved.
  - *Notes.* A note's figures are read by one grammar: a figure (`1,234` or `1234`) not
    preceded by a digit and a comma or full stop, then " vote" or " votes" (a note can
    record one vote), an optional " for" and
    " the", then a label ending at " party", a comma, a semicolon, " and ", a full stop
    before "(", or the end. A broken thousands group ("35, 490", "1.619") makes the whole
    note unparseable and none of its figures is used. A note's printing is the one printing
    of its state with lines on its page; otherwise its figures are unused and reported (owner
    ruling Q6: this costs 1976 Washington Anderson; #819's prompt is to record a note's
    printing).
  - *Supports.* In the first printing that offers any support, exactly one: one agreeing
    line, or two or more agreeing lines that sum to the figure, or a note figure; more than
    one is ambiguous and goes to review, its reason showing the count and the first five. A
    line supports one popular-vote cell only: a support
    sharing a line with another cell's candidate supports goes to review with that cell, the
    `total` cell excepted. A `total` cell agrees with a printing's total line, or, where the
    state prints no recapitulation, the sum of every line of the candidate list. Fusion
    (`--fusion`, candidate-column editions only) lets lines that resolve to a catch-all sum
    with the candidate's own line.
  - *Ruling literals.* A `CreditedLine` applies to its heading's column, a `DecidedDrop` to
    any cell of its state-year. A line whose figure is the literal's is written in `lines` as
    the literal spells it, alone or in a sum; a label that differs sends the cell to review;
    a literal that no written row and no existing row's `lines` carries is reported.
  - *Differs.* Every line whose label names a cell's column (an alias whether or not
    printed once, never by the residual) and whose figure differs is listed, the `total`
    cell's included and the cell's own support excepted; lines naming a column whose cell is
    empty are listed apart. A two-part cell is excepted: both its parts go to review, and
    its lines are not listed.
  - *Writes.* `lines` terms are ordered by page, then figure (largest first), then label, and
    `printing_page` is the lowest page among them. Only figures with no row are written; an
    existing row is never changed, and one that differs from what `match` would write
    (status, printing, page, the figures in `lines`) is reported. An edition whose
    `readings.tsv` `match` would not write back byte for byte (a repeated key, rows out of
    table order, CRLF, a leading zero) is refused. The file is written only when a row is
    added, through a temporary file given the target's permissions and renamed over it. No
    `eye_check`, `single` or correction constant is written. The same inputs give the same
    bytes.

**Rationale.** Matching scoped by state, label and printing, with every doubt sent to a
person, keeps a second reading what D150 (1) says it is: a reader who never saw the table's
figure printing the same figure for the same line. On #766's readers, with the alias files
#796's PR records, the rules reproduce
every 1980 reading and 381 of 1976's 384 `second_reading`s, contradict none, and list every
1976 `differs` constant; the three they miss go to review.

## D152: The Clerk's 1984 and 1988 national tables are transcribed, and `match` learns a listing catch-all (settles E17-S10b)

**Date:** 2026-12-27
**Status:** Accepted by the owner on 2026-12-26, on #807's plan with the architect's review (O1 the
listing catch-all rule, O2 New York's grain, O3 an owner spot-check), and on the rulings taken
during the reading: the bare "Other" head word (on the architect's follow-up), Pennsylvania's and
South Carolina's later reads, New Jersey's two recapitulation readings. The spot-check confirmed
all 12 figures (2026-12-27). The lines printed apart (7) were put to the owner and approved
(2026-12-27), the four New York lines as credited, and the owner's D147 (7) run found no problem
in either year; both are recorded on #807's PR (#830).
**Amends:** D151 (4) (by (1)). **Builds:** D141 (5), (7), (11); D143 (1), (5); D148 (5); D149 (3),
(4), (8); D150 (1), (2), (4).
**Evidence:** #807's plan and the architect's reviews of it; the 1984 national table (PDF
pp. 69–70) and state sections (pp. 2–67); the 1988 national table (pp. 57–58) and state sections
(pp. 2–56); FEC, *Federal Elections 84*, p. 15, and *Federal Elections 88*, p. 17.

**Context.** E17-S10b commits the second pair of scanned editions, the first read end to end with
#819's skill and #796's `match`. Both editions head an "Other Parties" column and an "Other
(Scattering, Write-ins, etc.)" column, as 2000–2012 do, and `match` took Other Parties as the
residual and gave it every catch-all word.

**Decision.**
- **(1) A listing catch-all (amends D151 (4)).** A popular-vote column with no printed party and
  no candidate whose heading is "Other (<list>)", every item of the list a catch-all heading
  (a last "etc." aside), is a listing catch-all: never the residual. The catch-all headings its
  list names, both write-in spellings where it names either, and its head word, a bare "Other",
  resolve to it ahead of the residual; "Others" and "All others" stay with the residual, and an
  edition that also prints a plain "Other" column is refused (`match.listed_catch_alls`,
  `LISTING_HEAD_WORD`). Every 1984 state section prints its scattering line as a bare "Other",
  equal to that state's scattering cell (20 of 20 states). D151 (4)'s wording is also corrected
  to the code's: an alias is refused where its label is already in the label map for another
  column, a catch-all default included, not only where it collides with a column's own label.
- **(2) Columns and headings.** Both editions print party columns (§11.3). Democratic and
  Republican are paired with Mondale and Reagan (1984), Dukakis and Bush (1988), by D148 (1).
  The heading map follows D150 (4): Democratic, Republican and Libertarian to their codes, every
  other heading to the empty set, Populist (the vocabulary's is the 1890s party) and American
  (1856) included; the two catch-alls take an entry to the empty set.
- **(3) Readings.** 1984: 373 figures, 323 `second_reading` from the candidate list, 50 from the
  recapitulation. 1988: 318 figures, 266 and 52. No `eye_check`, `single` or `digit_unclear`, no
  correction constant and no `differs` in either edition; every row and column adds up on the
  first pass. #732's hand readings of the Democratic, Republican and Total columns
  (`clerk_work/732/hand_1984.tsv`, `hand_1988.tsv`, outside the repository) are reading 1 for
  those cells, as D150 (2) set, and agree with this story's reading, 306 of 306. New Jersey 1988's
  Libertarian (8,421) and New Alliance (5,139) are read from the recapitulation, p. 33 (owner
  ruling): on the page image the candidate list's figure (p. 31) has a smudged digit, and two
  blind readers read the recapitulation clearly. The blind readers' files are kept outside the
  repository in the story's work directory.
- **(4) Ruled cases.** Every noted Other Parties cell is ruled `state_total` with grain `none`
  (D148 (5)): 1984 Arkansas, Iowa, Kentucky and New York; 1988's nineteen. 1988 West Virginia's
  elector for Bentsen is a no-figure entry, paired with a `figure_note` entry on Dukakis's
  Democratic cell (D141 (7)); its note (p. 58, note 1) sits on Dukakis's electoral-vote cell, the
  2004 Minnesota shape.
- **(5) New York's credited lines (D149 (3), (4)).** The national table counts New York's
  Conservative and Liberal lines in Other Parties (1984 note 4, 1988 note 10); the candidate
  lists print them under party labels only. *Federal Elections* gives them to the nominees:
  1984 Conservative 288,244 to Reagan and Liberal 118,324 to Mondale (p. 15); 1988 Conservative
  243,457 to Bush and Liberal 92,395 to Dukakis (p. 17). Each is a `CreditedLine` with tie
  `cited`, an owner exception (D141 (5)); the Other Parties cell keeps grain `none`, as
  2004–2024 New York's do, and each nominee's cell takes a `figure_note`. 1988's Right-to-Life
  20,497 (Marra) and Workers World 4,179 stay in the state's total as the national table prints
  them.
- **(6) Measure and denominator (D140 (1), (2)).** Both title pages print "Showing the highest
  vote for Presidential electors", D137 (3)'s wording; neither edition defines its totals.
- **(7) Lines printed apart (D141 (11), D143 (5)).** No candidate-list label ties a line to a
  nominee in either edition. MIT credits a nominee with a line printed apart only in New York,
  the four lines of (5), and D149 (8)'s equation holds for each: the Clerk's cell plus the
  credited line equals MIT's figure. The cross-check rerun reproduces §11.4 (1984 50 of 51,
  1988 49 of 51; New Mexico's Libertarian 3,268 against MIT's 3,368).
- **(8) Calibration for S10c.** 691 figures (373 and 318), 24 notes.tsv rows (4 and 20); six
  blind readers per edition, of about nine states each. Re-reads: 1984, five states read again
  after a user-side secrets hook blocked the readers' page reads (a pattern match in the
  image's base64, since fixed outside the repository), Pennsylvania and South Carolina taking
  the later read by owner ruling; 1988, New Jersey read again for two doubted digits. No re-read followed a reader's
  miss, which bears on #826. Rendering: 1984 needed the turn set by eye on 34 of 67 pages and
  1988 on 4 of 56; 1984's p. 47 (House races only, not read) was set upside down unflagged.

**Rationale.** The listing rule puts in one tested place a fact the print repeats across at least
six editions, where an alias would sit, unchecked, outside the repository once per edition.
Everything else follows D150 and D151 unchanged.

## D153: The Clerk's 1992 national table is transcribed, and an edition's own label wins over its parenthetical in `match` (settles E17-S10c's 1992 edition; 1996 moves to #833)

**Date:** 2026-12-27
**Status:** Accepted by the owner on 2026-12-27, on #808's plan with the architect's review (O1
the split, O2 the `match` rule, O3 an owner spot-check), and on the three state aliases taken
during the reading (4). The spot-check confirmed all 12 figures (2026-12-27). The lines printed
apart (7) were put to the owner and approved (2026-12-27), New York's three lines as credited,
and the owner's D147 (7) run found no problem; both are recorded on #808's PR (#834).
**Amends:** D151 (4) (by (1)). **Builds:** D007; D137 (3); D140 (1), (2); D141 (5), (11);
D143 (1), (5); D148 (1), (5); D149 (3), (4), (6), (8); D150 (1), (2), (4), (5); D152.
**Evidence:** #808's plan and the architect's review of it; the 1992 national table (PDF
pp. 83–84) and state sections (pp. 2–81); FEC, *Federal Elections 92*, p. 29.

**Context.** E17-S10c was to commit the last pair of scanned editions in the 1976–1996 run. The
owner's 2026-12-17 ruling let it split at plan without a further ruling, and #808's plan took the
split: 1992 and 1996 together are about 860 figures and 51 notes, and 1996 prints note kinds no
scanned edition has had (Independent cells holding several candidates' votes, as the 2000, 2004
and 2012 text editions print; New York's fusion lines inside the nominees' own cells, as 2000 and
2008 print). 1996 is #833 (E17-S10d). The owner's #806 question on a New York line in a column of
its own does not arise in 1992 (its lines sit inside Other Parties) and moves to #833, re-framed
there: 1996's lines sit inside the nominees' own cells.

**Decision.**
- **(1) An edition's own label wins over its parenthetical (amends D151 (4)).** A reader's whole
  label, normalized, that the edition's own labels hold (a column's heading or printed party,
  a listing catch-all's words and head word, the catch-all headings, or the total label), and not
  through an alias, resolves to
  that column, and the text in its closing parenthetical is not read. A whole label resolved
  through an alias still meets its parenthetical, and two answers that differ still leave the
  line unresolved. 1992 heads one column "Perot (Independent)" beside a plain "Independent";
  without the rule every state's "Perot (Independent)" line named two columns and supported none.
  No committed edition's readings change.
- **(2) Columns and headings.** The edition prints party columns (§11.3). Democratic and
  Republican are paired with Clinton and Bush by D148 (1). The column the 1992 edition heads
  "Perot (Independent)" (p. 83) is recorded with no candidate and no printed party: Perot
  received no electoral votes in 1992 and is not a spine candidate (D007; D149 (6)), so its
  figures stay in each state's total, and a printed party "Independent" would give two columns
  one label, which `match` refuses. The heading map follows D150 (4): Democratic, Republican and
  Libertarian to their codes, every other heading to the empty set, "Perot (Independent)",
  Populist (the vocabulary's is the 1890s party) and American (1856) included; the two
  catch-alls take an entry to the empty set.
- **(3) Readings.** 403 figures: 353 `second_reading` from the candidate list, 50 from the
  recapitulation. No `eye_check`, `single` or `digit_unclear`, no correction constant and no
  `differs`; every row and column adds up on the first pass. #730's hand reading of the
  Democratic, Republican and Total columns (`clerk_work/hand_1992.tsv`, outside the repository)
  is reading 1 for those cells, as D150 (2) set, and agrees with this story's reading, 153 of
  153. The blind readers' files are kept outside the repository in the story's work directory.
- **(4) Three state aliases (owner ruling, 2026-12-27).** Three states print all or part of
  their Other (Scattering, Write-ins, etc.) cell under a label of their own, and the lines add up
  to the cell in both printings: Colorado "Unaffiliated" 20; Iowa "Nominated by Petition" 1,753
  and "Scattering" 741 (2,494); Oregon "Miscellaneous" 2,609 and "Write-in" 1,565 (4,174). Each
  state's own label (Unaffiliated, Nominated by Petition, Miscellaneous) is aliased to that column
  for its state; Iowa's "Scattering" and Oregon's "Write-in" resolve to it as D152 (1) sets. The
  recapitulation's separate lines for Iowa and Oregon are a grouping the table prints as one cell
  (D150 (5)), not a `differs`.
- **(5) Ruled cases.** The sixteen noted Other Parties cells other than New York's are ruled
  `state_total` with grain `none` (D148 (5)).
- **(6) New York's credited lines (D149 (3), (4)).** The national table counts New York's
  Conservative, Right-To-Life and Liberal lines in Other Parties (note 11); the candidate list
  (p. 52) prints them under party labels only. *Federal Elections 92* (p. 29) gives Conservative
  177,000 and Right-To-Life 127,959 to Bush and Liberal 97,556 to Clinton. Each is a
  `CreditedLine` with tie `cited`, an owner exception (D141 (5)); the Other Parties cell keeps
  grain `none` and each nominee's cell takes a `figure_note`. The three lines are the whole
  cell, 402,515, so nothing of it is left uncredited: E17-S14 (#770) must not assume a credited
  cell keeps a positive remainder.
- **(7) Lines printed apart (D141 (11), D143 (5)).** No candidate-list label ties a line to a
  nominee. MIT credits a nominee with a line printed apart only in New York, the three lines of
  (6), and D149 (8)'s equation holds for each nominee: the Clerk's cell plus its credited lines
  equals MIT's figure (Bush 2,041,690 + 304,959 = 2,346,649; Clinton 3,346,894 + 97,556 =
  3,444,450). The cross-check rerun reproduces §11.4, 47 of 51 (Florida, New York, Virginia and
  Wisconsin differ).
- **(8) Measure and denominator (D140 (1), (2)).** The title page prints "Showing the highest
  vote for Presidential electors", D137 (3)'s wording; the edition does not define its totals.
- **(9) Calibration for #833.** 403 figures, 17 notes.tsv rows; six blind readers of about nine
  states each, with no re-read (none for a reader's miss, a doubted digit or a tool failure),
  which bears on #826. Rendering: 34 of the 84 pages rendered (pp. 1–84 of 88) set upright
  unaided, p. 84 the one page turned by the script on its own (270°, upright); 50 set by eye, 29
  at 0° and 21 at 270° (p. 83, the national table, and 20 sideways recapitulations), and 14 of
  the 50 also tilted 1.5° to 2.4°.

**Rationale.** The whole-label rule reads a label the way the edition prints it: a heading is a
column's name, and its parenthetical is part of that name, not a second label. Everything else
follows D150, D151 and D152 unchanged.

## D154: The Clerk's 1996 national table is transcribed, and `match` reads the party name inside a "(X candidate)" parenthetical (settles E17-S10d)

**Date:** 2026-12-29
**Status:** Accepted by the owner on 2026-12-29 on #833's plan with the architect's review (O1
the `match` rule, O2 the own-column question kept open, O3 an owner spot-check), and on the
rulings taken during the reading: the three state aliases, no row for two note figures, and no
`differs` for the recapitulation's part lines (4). The spot-check, the lines printed apart (7)
and the owner's D147 (7) run are put to the owner on #833's PR and recorded there.
**Amends:** D151 (4) (by (1)). **Builds:** D007; D137 (3); D140 (1), (2); D141 (1), (5),
(11); D143 (5); D148 (1), (5), (7), (8); D149 (2), (6), (8); D150 (2), (4), (5); D152; D153.
**Evidence:** #833's plan and the architect's review of it; the 1996 national table (PDF
pp. 79–80) and state sections (pp. 2–77).

**Context.** E17-S10d is the 1996 half of E17-S10c, split at #808's plan (D153). It is the last
scanned edition in the 1976–1996 run, so with it every Clerk edition MIT also covers, 1976–2024,
is committed. 1996's state sections print a label convention no scanned edition had shown
`match`: their headnote (p. 2) reads "Since party names for Presidential Electors for the same
candidate vary from state to state, the most commonly used name is listed in parentheses", and a
line reads, for example, "Liberal (Democratic candidate)". `match` looked the whole parenthetical
up as a label, which no column holds, so such a line fell to the residual catch-all. The 2000–2024
editions print the same form, "(X Party candidate)", but were read from their text layers
(#765), not by `match`.

**Decision.**
- **(1) The parenthetical's text before " candidate" (amends D151 (4)).** A parenthetical is
  looked up whole first, as before: the edition's labels, then a state alias, then an edition
  alias. Only where that resolves nothing and the normalized parenthetical ends in
  " candidate", the parenthetical's text before " candidate", with one trailing " party"
  removed, is looked up the same way. So a line labeled "Liberal (Democratic candidate)" is
  matched to the Democratic column, and "Freedom (Reform Party candidate)" to the Reform column.
  D153's rule still comes first (an edition's own label is not read past), the text before the
  parenthetical is still never read, an alias still agrees only where its figure is printed
  once, and a whole label resolved through an alias still meets its parenthetical. Where a state
  prints such a line under another column than its parenthetical names, the remedy is a state
  alias on the parenthetical's whole text, an owner stop as before. The rule is not limited to
  1996. Replaying `match` with and without it over the kept 1976–1992 reader files gives
  byte-identical output; none of their labels carries the form.
- **(2) Columns and headings.** The edition prints party columns (§11.3). Democratic and
  Republican are paired with Clinton and Dole by D148 (1); Perot (Reform) and Nader (Green)
  received no electoral votes and are not spine candidates (D007; D149 (6)), so no other column
  names a candidate. The heading printed "U.S. Tax-payers/ Taxpayers" is recorded as
  "U.S. Taxpayers/Taxpayers", as 2000's "Constitution/al", with edition aliases for the two names
  it prints. The heading map follows D150 (4): Democratic, Republican and Libertarian to their
  codes, every other heading to the empty set (American: the vocabulary's is the 1856 party); the
  two catch-alls take an entry to the empty set.
- **(3) Readings.** 411 figures, every one `second_reading`: 361 from the candidate list and 50
  from the recapitulation. No `eye_check`, `single` or `digit_unclear`, no correction constant
  and no `differs`; every row and column adds up on the first pass. #732's hand reading of the
  Democratic, Republican and Total columns (`clerk_work/732/hand_1996.tsv`, outside the
  repository) is reading 1 for those cells, as D150 (2) set, and agrees with this story's
  reading, 156 of 156. The blind readers' files are kept outside the repository in the story's
  work directory.
- **(4) Owner rulings during the reading (2026-12-29).** Three states print their Other
  (Scattering, Write-ins, etc.) figure in both printings under a label of their own: Arkansas
  "Unaffiliated" 823, New York "Blank/Scattering" 123,000 and Oregon "Miscellaneous" 2,329; each
  label is aliased to that column for its state. The note marked 1 under Mississippi's
  recapitulation (52,222, the figure the table's note 14 gives) and the note marked 1 under
  Washington's (60,322, note 32's) each give part of an Independent cell that the candidate list
  already supports whole; no row is written for either. The
  recapitulation prints Arizona's and Massachusetts's Other (Scattering, Write-ins, etc.) cells,
  New York's Democratic and Republican cells and South Carolina's Reform cell as separate lines;
  each is a grouping the table prints as one cell (D150 (5)), not a `differs`.
- **(5) Ruled cases.** 34 noted cells. The 31 off a nominee's column are ruled `state_total`
  with grain `none` (D148 (5)): Independent cells that include votes for several candidates
  (notes 1, 10, 14, 16, 25, 26, 32, 33), relabeled lines (for example note 19, New York's
  Reform cell, "Candidate appeared in this State on the Independence Party ticket"), and Other
  Parties cells naming minor parties. Four of the Independent cells' "Includes" notes give
  figures that add to less than their cell (Kansas note 10, 4,974 of 5,174; Mississippi note 14, 52,222 of 53,427; Tennessee note
  26, 119,819 of 121,239; Washington note 32, 60,322 of 62,696); none says its figures are the
  whole, so none is a correction. Minnesota's relabeled Democratic cell (note
  12, Democratic-Farmer-Labor) is ruled `candidate` with a `figure_note`, as 2000's notes 20 and
  36.
- **(6) New York.** The edition prints New York's fusion lines inside the nominees' own cells:
  the Democratic cell's note 17 reads "Includes 106,547 votes for candidate appearing on Liberal
  Party ticket", and the Republican cell's note 18 names the Conservative (183,392) and Freedom
  (11,393) lines. Each cell is ruled `candidate` with a `figure_note` on its own note, as 2000's
  notes 30 and 31 and 2008's notes 22 and 23; nothing is credited out of another cell, so 1996
  takes no `CreditedLine`. D149 (8)'s equation holds on the cell alone: Clinton 3,649,630 +
  106,547 = 3,756,177, and Dole 1,738,707 + 183,392 + 11,393 = 1,933,492, MIT's figures.
- **(7) Lines printed apart (D141 (11), D143 (5)).** Every candidate-list line labeled as a
  nominee's ("(Democratic candidate)", "(Republican candidate)") sits in that nominee's cell:
  Minnesota's Democratic-Farmer-Labor line and New York's three. MIT lists more than one line
  for a nominee only in New York, all inside the nominees' cells (6). No line is printed apart.
  The cross-check rerun reproduces §11.4, 51 of 51.
- **(8) Measure and denominator (D140 (1), (2)).** The title page prints "Showing the highest
  vote for Presidential electors", D137 (3)'s wording; the edition does not define its totals.
- **(9) The own-column question stays open (#806 D-b; owner, 2026-12-29).** 1996 prints its New
  York fusion lines inside the nominees' own cells (D149 (8)), so the own-column path does not
  arise. It is met first in 1968 New York (Liberal 311,622 in its own column,
  `research-pv-source.md` §16) if the owner grants §16.8 F4 (b) there, and what that path needs
  is settled at that story's plan (#767).
- **(10) Calibration.** 411 figures, 34 notes.tsv rows; six blind readers of up to nine states
  each, with no re-read (none for a reader's miss, a doubted digit or a tool failure), which
  bears on #826. Rendering: of the 79 pages rendered (pp. 2–80 of 84), 53 were set by the script
  on its own, 48 at 0° and five turned: pp. 34, 56, 74 and 80 by 270°, upright, and p. 46 by
  180°, upside down (a New York page of House races only, in no batch; rendered again at 0° by
  the owner's ruling, and evidence for #831). The other 26 were set by eye, 11 at 0° and 15 at
  270° (p. 79, the national table, and 14 sideways recapitulations). No page was tilted beyond
  0.4°.

**Rationale.** The edition says what its parentheses hold, the party name most commonly used for
the same candidate, so matching the name before " candidate" in "(X candidate)" to the column of
that name reads the label as the edition prints it, in one place, `_candidate_party` and its
call in `_Edition.resolve` in `usvote/clerk/match.py`, tested in `tests/unit/test_clerk_match.py`, rather than in about twenty
aliases kept outside the repository.
Falling back to it only where the whole parenthetical resolves nothing keeps every earlier rule
and remedy as it was. Everything else follows D148, D150, D152 and D153 unchanged.

## D155: A ruled case's outcome is checked against its column, and an un-noted cell on a column naming no candidate takes no entry that serves no note (settles #802)

**Date:** 2026-12-30
**Status:** Accepted by the owner on 2026-12-30 on #802's plan with the architect's review (Q1
option B, Q2 the resolving-entries scope, Q3 this entry).
**Amends:** D147 (6) (by (1)). **Builds:** D141 (1), (5), (7); D147 (4); D148 (8); D149 (1)–(3).
**Evidence:** #802 (deferred from #765's code review, PR #801, round 1, findings
guard-efficacy .2 and .3; owner ruling 2026-12-16); #802's plan and the architect's review of it;
#804's commit 841849f, which re-graded New York's 2004–2024 Other Parties entries from
`state_total_note` to `none`.

**Context.** `offline_ruling_problems` checked a ruled case's shape and that it resolves to a
transcribed locus, and `ruling_problems` that a `candidate` outcome names one of the year's
recipients. Two kinds of wrong entry passed both: a `candidate` outcome on a candidate's column
naming another recipient, which `mapped_cells` would credit to him, and a `state_total`/`none`
entry on any non-empty cell, which silently takes that cell's figure out of a candidate's column.
No 2000–2024 entry was wrong (#801's review re-derived them independently), and every entry
committed since passes the rules but the three (3) deletes; the guard is for E17-S11 to S13's
(#767–#769), and must hold before E17-S14 (#770) loads anything.
Applied as #802 first worded them, the rules failed three committed entries: New York's
Other Parties cell in 2016, 2020 and 2024, `state_total`/`none` on cells no note marks. They
were written under D148 (8) as `state_total_note` entries for lines printed apart; D149 (1)
credited those lines to the nominees from the candidate list and left the rest of the cell in
the state's total with no served note, so #804 re-graded them to `none`, and they stood only
for their citation.

**Decision.**
- **(1) Four rules in the offline check (amends D147 (6)).** `outcome_problems` in
  `src/usvote/transcription_rulings.py`, run by `offline_ruling_problems` (so by
  `python -m usvote.clerk check`, `test_every_committed_edition_is_valid` and the full check),
  reads each cell or state-name entry of the edition's year that resolves to a transcribed
  locus. A cell's column either names a candidate (`columns.tsv`'s `candidate`) or names none:
  - **R1.** A `candidate` outcome on a column that names a candidate names that candidate
    (D141 (1)).
  - **R2.** A `candidate` outcome on a column that names none carries `figure_note`, so it
    enters E17-S19's hand-pinned set of served note keys (owner ruling 2026-12-16; it decides
    1952 South Carolina's grain in E17-S12, #768).
  - **R3 (b), the safety rule.** A `state_total` outcome on a column that names a candidate
    carries `state_total_note`, noted or not (as 1964 Alabama will), so no figure leaves a
    candidate's column without a served note.
  - **R3 (a), the stray-entry rule.** A `state_total` outcome with grain `none` on a column
    that names no candidate, on the `total` cell or on a state name stands only on a noted
    locus (`note_loci`). It does not read a candidate's column, which (b) owns, so each defect
    has one message. A state-name entry resolves only when the name is noted, so it always
    passes.

  D148 (8)'s lines printed apart (`state_total_note`, some on un-noted cells) stay allowed:
  (a) reads grain `none` only.
- **(2) Scope.** An entry that resolves to no locus keeps its one existing problem, and a
  no-figure entry is left, by its kind, to the shape rules and the full check.
  `test_every_ruling_literal_year_is_a_transcribed_year` keeps every entry's year under
  `test_every_committed_edition_is_valid`, so every committed cell and state-name entry is
  either read by the rules or fails the resolution check.
- **(3) The three New York entries are deleted.** `Other Parties` names no candidate, so
  `mapped_cells` maps the cell to no candidate with or without them, and
  `credited_line_problems` reads them only through `mapped_cells` (its D141 (7) pair set and
  bare-figure-note rule read no `state_total` entry), so it finds the cell mapped to no
  candidate either way. Each `CreditedLine` for 2016–2024 keeps its citation to the candidate
  list (D149). One way to write the fact remains: a `state_total`/`none` entry where a note is
  printed, none otherwise (a line printed apart keeps its `state_total_note` entry, D148 (8)).
  Every other committed entry, 1976–2024, passes all four rules unchanged.
- **(4) R1 has no exception.** A real case breaking it, a column whose figure belongs to
  someone other than the candidate it names, stops for the owner and needs an amending
  D-entry, never a looser check. The shapes to watch in E17-S11 and S12 (#767, #768) are
  1948's States' Rights slates and 1960's and 1964's unpledged slates.
- **(5) A line credited from its own column is not yet possible.** D149 (2)'s last sentence
  credits a line printed in its own national-table column by a `candidate`/`figure_note`
  ruled case. On a cell no note marks, D149 (3)'s rule then asks for a credited line of that
  candidate in the state (the line in its own column cannot be one: its cell maps to him, so
  it would count twice; another credited line of his in the state would do) or for what the
  check takes as D141 (7)'s pair (another recipient's no-figure entry, or another candidate's
  `candidate` entry that is not a bare figure note); with none of these, the edition fails
  `clerk check`. R2 removes only the `none`-grain alternative; the conflict is D149 (3)'s.
  Such a credit (in #767 or any tie search before 1976) stops for that story's ruling.

**Rationale.** The column already says whose figure a cell is, so an entry that disagrees with
it is either a deliberate ruling, which must carry the note that serves it, or a mistake. Only
`columns.tsv` and `notes.tsv` are needed, so the rules belong in the offline check, which every
transcription story runs before any electoral vote is read. Splitting R3 into a safety rule and
a stray-entry rule gives each defect one message and keeps the literal to one spelling per
fact.
