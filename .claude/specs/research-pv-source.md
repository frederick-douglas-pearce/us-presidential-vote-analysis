# Research: Popular-Vote Data Source Determination

> **Status: COMPLETE.** This is the E3 (issue #13) research deliverable. It characterizes the
> two chosen PV sources — MIT Election Lab (E3-S1, #15) and UCSB / American Presidency Project
> (E3-S2, #16) — scans the fallbacks, and consolidates them into the source-determination
> recommendation and licensing finding (E3-S3, #20) that gates the public-API stretch goal
> (D002) and unblocks E5 (MIT ingestion) / E6 (join) scoping. The dual-source direction was
> already decided — see [`decisions.md`](decisions.md) **D014**; this doc is the evidence
> behind it plus the now-resolved licensing verdict.

**Date started:** 2026-07-06 · **UCSB section added:** 2026-07-13 · **Consolidated (E3-S3):** 2026-07-13

---

## 1. Recommendation

**Adopt a dual-source PV strategy (confirms D014, refines D008):**

- **MIT Election Lab** — the **modern, API-eligible core (1976–2024).** Clean state-level
  per-candidate CSV at exactly the fact-table grain, and — the key new finding below —
  released under **CC0 1.0**, so it is **cleared for public-API redistribution** with no
  permission needed. This is the redistributable half D008 was reaching for.
- **UCSB / American Presidency Project** — the **historical-breadth source (1789–2024),
  analysis-only.** The only source in hand that reaches the ~1824 MVP comparison floor (D009)
  and covers the decisive pre-1976 EC/PV splits (1876, 1888) and the 1824 contingent election.
  Treated as **non-redistributable** pending permission, so its rows never touch the public
  API surface.

The two are **complementary, not redundant** (D014): MIT alone cannot reach the MVP window;
UCSB alone cannot be redistributed. Both reconcile onto the EC canonical keys (D006 / #30,
#38), which remain the source-of-truth spine.

**The headline change since D014:** the MIT **licensing gate is now resolved** — CC0 clears
the public API for the modern core. MIT outreach is therefore **no longer required for
licensing**; the only remaining (optional) reason to contact the lab is a possible pre-1976
coverage extension (§6). This is significant enough to warrant a new decision entry (D016,
recorded alongside this synthesis).

## 2. Source comparison (head-to-head)

| Axis | **MIT Election Lab** | **UCSB / American Presidency Project** | ICPSR Study 1 (+79) *(fallback)* |
|---|---|---|---|
| **Coverage** | 1976–2024 (13 elections) | **1789–2024 (60 elections)** — full MVP span | 1824–1968 (+ 1788–1823 via Study 79) |
| **Reaches ~1824 floor (D009)?** | ✗ starts 1976 | ✓ | ✓ |
| **Covers modern EC/PV splits (2000, 2016)?** | ✓ | ✓ | ✗ (ends 1968) |
| **Covers historical splits (1876, 1888)?** | ✗ | ✓ | ✓ |
| **Grain** | one row per (year, state, candidate) — long | one row per (year, state), candidates in columns — **wide, melt required** | county-level, roll up to state |
| **Format** | single clean CSV | per-year HTML tables, `colspan`/`rowspan`, era-drifting layout | structured data files |
| **Effort to ingest** | low (CSV read) | high (era-generic HTML parse, E4/#35) | medium (structured, but access-gated) |
| **License** | **CC0 1.0 (public domain)** | UCSB Terms of Use — no reuse grant | free to ICPSR-member institutions; not an open license |
| **Public-API redistributable? (D002 gate)** | **YES** | **NO — needs permission** (`policy@ucsb.edu`) | **NO — member-access only** |
| **Role (D014)** | modern API-eligible core | historical analysis-only | insurance policy if UCSB parsing stalls |

## 3. Licensing finding (the D002 gate)

The D002 stretch goal — a fully public / third-party-developer API — is gated on PV data
permitting redistribution. Per-source verdict:

| Source | License (verbatim) | Redistributable via public API? | Basis |
|---|---|---|---|
| **MIT Election Lab** | **CC0 1.0 Universal** — URI `http://creativecommons.org/publicdomain/zero/1.0` (Harvard Dataverse dataset `doi:10.7910/DVN/42MVDX`; no custom `termsOfUse` attached) | **YES — cleared.** CC0 is a public-domain dedication: redistribution, commercial use, and derivatives are all permitted with no attribution or permission required. | Harvard Dataverse dataset metadata (license object), verified 2026-07-13 |
| **UCSB / American Presidency Project** | UCSB Terms of Use: *"Other materials accessible within UCSB Web space, without explicit permission, may not be copied, reproduced, republished, uploaded, posted, transmitted, or distributed in any way,"* with only a *"personal non-commercial home use"* exception. APP's About page carries only `Copyright © The American Presidency Project` and defers to these general terms — **no data-specific open license.** | **NO — needs permission** (`policy@ucsb.edu`). Consistent with D008's note of no licensing reply to date. | UCSB Terms of Use + APP About page |
| **ICPSR Study 1 / 79** | Free to ICPSR-member institutions; not an open public-redistribution license | **NO — member access only** | ICPSR study terms |
| **Dave Leip's Atlas** | Proprietary, paywalled; explicitly not for redistribution | **NO** | uselectionatlas.org terms |
| **Wikipedia per-election articles** | CC BY-SA | **YES, with attribution + share-alike** — but provenance below citation bar | Wikimedia licensing |

**Net:** exactly one in-hand source — **MIT (CC0)** — is publicly redistributable, and it is
the modern core. That is enough to ship the public API for 1976–2024. Every pre-1976 (UCSB)
row is tagged `source=UCSB`, `redistributable=false` (E4 / #37) and excluded from the public
surface (D014). No outreach is required to unblock the API.

## 4. MIT Election Lab — data characterization (E3-S1)

**Source file examined:** `~/Documents/Projects/data/presidential_vote_analysis/1976-2024-president.csv`
(downloaded by Fred; lives outside the repo, under the shared external data directory).
**Upstream:** Harvard Dataverse `doi:10.7910/DVN/42MVDX` (MEDSL "U.S. President 1976–…").

| Property | Value |
|---|---|
| Rows | 4,822 |
| Elections covered | **13 — 1976, 1980, …, 2024** (every 4 years) |
| Earliest year | **1976** (the coverage constraint) |
| Jurisdictions | 51 (50 states + DC) |
| Office | US President only |
| Grain | one row per **(year, state, candidate)** |
| Vote fields | `candidatevotes` (candidate's votes in that state), `totalvotes` (state total across all candidates) |
| Candidate metadata | `candidate`, `party_detailed`, `party_simplified`, `writein` (bool) |
| Geo metadata | `state_po` (USPS), `state_fips`, `state_cen`, `state_ic` |
| Housekeeping | `version`, `notes` |
| **License** | **CC0 1.0** (public-domain dedication; no custom terms) — see §3 |

**Strengths**
- State-level candidate totals are exactly the grain the fact table needs; national PV is a
  trivial roll-up (`sum(candidatevotes)` by year, or `sum` of state `totalvotes`).
- 50 states + DC aligns cleanly with the EC state dimension (DC has had electoral votes
  since 1964, so the modern-era join is 1:1 on geography).
- Covers both **modern EC/PV splits — 2000 and 2016** — so the headline modern flip analysis
  is fully supported by MIT alone.
- `writein` + party fields make it easy to filter to the MVP candidate scope (D007: only
  candidates who received electoral votes) and drop the minor-candidate long tail.
- **CC0** means the modern core is public-API-eligible with zero licensing friction.

**Frictions to handle downstream**
- **Name format differs from the EC source.** MIT uses `"BIDEN, JOSEPH R. JR"`,
  `"TRUMP, DONALD J."`; the National Archives EC data uses `"Donald Trump"`. Reconciliation
  is the job of the canonical candidate key (D006 / issue #30, E2-S9).
- **Long tail grows steeply in recent cycles** — distinct candidate names per year run from
  16 (1976) to **167 (2024)**, mostly write-ins. Not a problem under D007 (filter to
  EC-getting candidates), but worth noting for anyone loading the raw file wholesale.

## 5. UCSB / American Presidency Project — data characterization (E3-S2)

**Source examined:** the APP election-statistics pages at
`https://www.presidency.ucsb.edu/statistics/elections/{year}` (index at
`/statistics/elections`). Raw HTML for **all 60 election years is already snapshotted
locally** at `~/Documents/Projects/data/presidential_vote_analysis/ucsb_raw/` (one
`{year}.html` per election 1789–2024, plus the index page). This pre-satisfies the E4
snapshot story (#34) — the parse/transform work builds on files already on disk, no live
scrape needed.

| Property | Value |
|---|---|
| Elections covered | **60 — every election 1789–2024** (the full MVP span and then some) |
| Earliest year | **1789** (reaches the entire ~1824 window and the pre-12th-Amendment era) |
| Jurisdictions | per-**state** rows (one row per state), plus a national total row |
| Office | US President |
| Grain | one row per **(year, state)** with candidate votes spread **across columns**, not one row per (year, state, candidate) as MIT is — melting required |
| Vote fields | per state: `TOTAL VOTE`; per candidate group: `Votes`, `%`, `EV` (electoral votes) |
| Candidate metadata | candidate name + party in the per-year header band; party also encoded by cell `bgcolor` |
| Format | one `<table class="table table-responsive">` per year; candidate column-groups built with `colspan`/`rowspan` multi-row headers; **the number of candidate groups drifts year to year** (e.g. 2 in 1876, 4 in 1824) |
| **License** | UCSB Terms of Use — **no reuse grant**, `redistributable=false` — see §3 |

**Strengths**
- **Coverage is the whole point.** 1789–2024 per state covers every pre-1976 election MIT
  cannot — including the decisive EC/PV splits of **1876 and 1888** and the **1824**
  contingent election. This is the historical-breadth half of D014 and the only source in
  hand reaching the ~1824 MVP floor (D009).
- Per-state grain with candidate `Votes` + `%` + `EV` is rich enough to roll up national PV
  and to cross-check against the EC spine's electoral counts.
- Already snapshotted locally, so ingestion is a pure parse/transform problem with no network
  fragility.

**Frictions to handle downstream (this is why E4 mirrors the EC scrape, not a CSV read)**
- **Wide, not long.** Candidates live in columns, so parsing must melt (year, state) × N
  candidate groups into per-(year, state, candidate) records — the same melt shape as the EC
  `votes_by_state` matrix.
- **Heavy era drift.** The count and layout of candidate column-groups changes every era; the
  `colspan`/`rowspan` header structure must be parsed generically, not by fixed column index.
  This is the core risk #35 calls out.
- **Missing popular vote by design.** Early elections mark states whose electors were **chosen
  by the legislature** (1824: Delaware, Georgia, Louisiana, New York, South Carolina, Vermont),
  with no PV — these must be flagged with provenance, **not** coerced to zero (D005/D014).
- **Name format differs from the Archives** (and from MIT), so UCSB names also reconcile via
  the canonical candidate/state keys (#30, #38).
- **Footnote/annotation rows** appear at table bottom (e.g. 1824's "elected by the House of
  Representatives") — parsing must not mistake them for data rows.

## 6. Other PV sources scanned (fallback context, not a second deep dive)

Lightweight per D008 — the point is a defensible comparison and a known fallback, not to
re-open the dual-source decision.

| Source | Coverage / grain | Format | License posture | One-line viability |
|---|---|---|---|---|
| **ICPSR Study 1 — US Historical Election Returns, 1824–1968** ([link](https://www.icpsr.umich.edu/web/ICPSR/studies/1)) | **county-level**, 1824–1968, all parties | structured data files (curated) | free **to ICPSR-member institutions**; not an open public-redistribution license | **Strongest fallback** if UCSB parsing stalls — cleaner structured returns reaching 1824, and Fred's MIT-affiliation may confer member access; finer (county) grain than we need, roll up to state. A companion study (ICPSR 79) covers **1788–1823**. |
| **Dave Leip's Atlas of U.S. Presidential Elections** ([uselectionatlas.org](https://uselectionatlas.org)) | state (and county) level, 1789–present | web / paid data downloads | **proprietary, paywalled**; explicitly not for redistribution | Authoritative and complete but commercial — usable as a **validation cross-check**, not a redistributable source. |
| **Wikipedia per-election articles** | state-level, 1789–present | HTML infobox/tables | **CC BY-SA** (redistributable *with* attribution + share-alike) | The only clearly **redistributable** historical option, but crowd-sourced provenance is below our citation bar; possible tie-breaker/gap-filler, not a primary. |
| **CQ Press — *Guide to U.S. Elections*** | state-level, comprehensive | print / licensed database | commercial license | Gold-standard reference; licensing cost + no bulk data feed make it impractical here. |

**Best fallback if the MIT path stalls or UCSB parsing proves intractable:** **ICPSR Study 1
(+ Study 79 for 1788–1823)** — structured, academically authoritative, reaches 1824 (and
earlier), and access is plausibly available through Fred's institutional affiliation. It
would not change the redistributability picture (still analysis-only, not an open license),
but it de-risks the *parsing* effort that is E4's main cost. UCSB remains the primary
historical source because its data is already snapshotted and its per-state grain matches the
spine; ICPSR is the insurance policy.

## 7. The coverage gap and why dual-source is required

MIT: **1976–2024** (13 elections). The MVP comparison window starts **~1824** (D009). Every
pre-1976 election in scope — including the historically decisive EC/PV splits of **1876 and
1888**, and the contingent election of **1824** — is outside MIT's range. UCSB / American
Presidency Project is (per Fred) the most complete PV dataset available and reaches back to
the early republic, but only as **raw HTML** requiring a scrape, and under a **restrictive
usage license** (analysis-only). Hence D014: use both, with clearly separated roles and
per-source provenance. Where PV is unavailable by design (legislature-chosen electors) it is
flagged with provenance, never fabricated (D005).

## 8. MIT outreach — now optional (licensing resolved)

The E3 recommendation originally carried two open questions for MIT outreach. Their status:

1. **Usage license — does MIT's license permit public-API redistribution?**
   **RESOLVED (§3): CC0 1.0 — yes.** No outreach needed. The D002 gate is cleared for the
   modern core.
2. **Coverage extension — any plans to extend the dataset before 1976?**
   **Still open, but optional.** Even partial pre-1976 backfill would shift the MIT-vs-UCSB
   division of labor (letting more of the historical window ride on the redistributable
   source). This is the *only* remaining reason to reach out, and it is a nice-to-have, not a
   gate. Per epic #13, outreach stays deferred until analysis back to at least 1976 is in hand.

### Outreach contacts (documented for when/if the coverage question is pursued)

- **Zayne Sember** — https://www.linkedin.com/in/zaynesember/ — published the most recent MIT
  Election Lab dataset (the 1976–2024 president file); lead contact.
- **Sean Greene** — https://www.linkedin.com/in/sean-greene-a467097/ — additional contact.

## 9. What this unblocks

- **MIT PV ingestion (E5)** can be scoped against a known schema/grain (§4) — a clean CSV
  load, distinct from and much simpler than the UCSB scrape epic — and its output is
  **public-API-eligible** (CC0), so E5 rows carry `source=MIT`, `redistributable=true`.
- **The public API (D002 stretch goal)** is un-gated for 1976–2024: no licensing blocker
  remains for the modern core.
- **The EC+PV join (E6)** can assume a two-source fact table where every row carries `source`
  + a `redistributable` flag (extends D005), the public surface filtering to
  `redistributable=true`.
- **Canonical-key reconciliation (#30, #38)** has a concrete second- and third-source name
  format (MIT `"LAST, FIRST M."`; UCSB header-band names) to design against.
- **The UCSB scrape epic (E4)** is confirmed necessary and un-deferred (D014) — only it
  reaches the pre-1976 span — and confirmed analysis-only (§3).
- **Decision recorded — D016 (source determination finalized):** records that E3 confirms
  the D014 dual-source split *and* resolves the D008/D002 licensing gate (MIT = CC0, publicly
  redistributable; UCSB = analysis-only pending permission). See
  [`decisions.md`](decisions.md) **D016**.

## 10. Story checklist

- [x] E3-S1 (#15) — characterize MIT Election Lab (coverage, grain, format, **license: CC0**).
      **Done (§4, §3).**
- [x] E3-S2 (#16) — characterize UCSB / American Presidency Project (coverage, grain, HTML
      structure across eras, license status) + note other alternatives. **Done (§5–§6).**
- [x] E3-S3 (#20) — consolidate into the final recommendation (§1), with the explicit MIT
      licensing finding (§3) and a per-source coverage/redistributability comparison (§2).
      **Done — closes E3.**

## 11. House Clerk "Statistics" — the MIT overlap, 1976–2024 (#730)

**Date:** 2026-12-05 · **Issue:** #730, split from #727 · **Per-state tables:**
[`research-pv-clerk-overlap.md`](research-pv-clerk-overlap.md)

**Question.** Do the Clerk of the House's *Statistics of the Presidential and Congressional
Election* tables agree with MIT's CC0 state returns, state by state, where both cover the same
election? And may the Clerk's figures be published with `redistributable=true` (D014, D030)? This
is the evidence #727's proposed D137 needs before it can recommend the Clerk as the public
popular-vote source.

**Scope as amended by the owner** (on #730, 2026-12-05): a full comparison for the seven text
editions (2000–2024), and a sample of two of the six scanned editions (1976 and 1992). The other
four (1980, 1984, 1988, 1996) are #732. Licensing covers all 13 editions.

### 11.1 Licensing: yes

The Clerk's figures may carry `redistributable=true`.

- **An edition exists for every presidential year from 1976 to 2024**; none is missing. 1976–2012
  are on history.house.gov (`/Institution/Election-Statistics/<year>election/`) and 2016–2024 on
  clerk.house.gov (`/member_info/electionInfo/<year>/statistics<year>.pdf`), all accessed
  2026-12-05.
- **Author and publisher.** Every edition's title page states that it was compiled "from
  official sources" by, or under the direction of, the Clerk of the House:

  | Edition | Compiled by | Imprint |
  |---|---|---|
  | 1976 | Benjamin J. Guthrie, under Edmund L. Henshaw, Jr., Clerk | U.S. Government Printing Office, Washington 1977 (corrected to April 15, 1977) |
  | 1980 | Thomas E. Ladd, under Edmund L. Henshaw, Jr., Clerk | U.S. Government Printing Office, 1981 (April 15, 1981) |
  | 1984 | Thomas E. Ladd, under Benjamin J. Guthrie, Clerk | U.S. Government Printing Office, 1985 (corrected to May 1, 1985) |
  | 1988 | Dallas L. Dendy, Jr., under Donnald K. Anderson, Clerk | U.S. Government Printing Office, 1989 (corrected to April 20, 1989) |
  | 1992 | Dallas L. Dendy, Jr., under Donnald K. Anderson, Clerk | U.S. Government Printing Office, 1993 (corrected to May 31, 1993) |
  | 1996 | Robin H. Carle, Clerk | Washington 1997 (corrected to July 29, 1997) |
  | 2000 | Jeff Trandahl, Clerk | Washington 2001 (corrected to June 21, 2001) |
  | 2004 | Jeff Trandahl, Clerk | Washington 2005 (corrected to June 7, 2005) |
  | 2008 | Lorraine C. Miller, Clerk | Washington 2009 (corrected to July 10, 2009) |
  | 2012 | Karen L. Haas, Clerk | Washington 2013 (corrected to February 28, 2013) |
  | 2016 | Office of the Clerk, Karen L. Haas | Washington 2017 (published February 22, 2017) |
  | 2020 | Office of the Clerk, Cheryl L. Johnson | Washington 2021 (published February 26, 2021) |
  | 2024 | Office of the Clerk, Kevin F. McCumber | Washington 2025 (published March 10, 2025) |

  Each is from the edition's PDF page 1. The 1976–1996 title pages were read by OCR; the rest
  from the text layer.
- **Copyright notices and third-party content.** No edition carries a copyright notice. The text
  of the seven text editions, and OCR of every page of the six scanned ones, were searched for
  copyright, ©, "all rights", reprint, courtesy, permission, "provided by" and "source:". (Every
  "©" hit was OCR noise.) The scans' sideways table pages OCR poorly, so their footnotes were read
  from the page images for all six scanned editions: 1976 pp. 56–57, 1980 pp. 73–74, 1984 pp.
  69–70, 1988 pp. 57–58, 1992 pp. 83–84 and 1996 pp. 79–80. They describe parties, ballot lines
  and fusion-line breakdowns, and credit no outside source. The only
  credit to another body is footnote 18 of the 2008 national table (PDF p. 73), "[SOURCE: Office of
  the Federal Register, U.S. National Archives and Records Administration]". That office is federal,
  so its content is also a §105 work. The vote figures themselves are each state's official
  returns, and facts are not copyrightable (*Feist Publications v. Rural Telephone Service*, 1991).
- **Terms of use.** clerk.house.gov, under "Rights & Reproductions" on its privacy page
  (`https://clerk.house.gov/PrivacyPolicy`, accessed 2026-12-05), says: "The information on this
  site is considered public information and may be distributed or copied unless otherwise
  specified, using the citation information provided on each page." The same page reserves rights
  in some images and limits political or commercial use of House proceedings and recordings;
  neither reaches these tables. history.house.gov's "Rights and Reproductions" page
  (`https://history.house.gov/About/Rights-and-Reproduction/`, saved by the owner 2026-12-05,
  because the site's robots.txt does not allow automated fetching) covers images from the House
  Collection only. Its "Security and Privacy Notice" sets no reproduction terms.
- **Conclusion.** These are works of the U.S. Government under 17 U.S.C. §105, compiled from
  official state returns, with no copyright notice, no non-federal third-party content, and site
  terms that permit distribution with citation. Under D014 and D030 they may carry
  `redistributable=true`, cited to the edition. #727 extends this finding to the 1920–1972
  editions.

### 11.2 MIT's provenance: the overlap is partly circular

MIT's codebook (`codebook-us-president-1976-2016.md`, line 3; the 1976–2020 codebook on Dataverse
repeats it) says: "The data source is the document 'Statistics of the Congressional Election'
(http://history.house.gov/Institution/Election-Statistics/Election-Statistics/), published
biennially by the Clerk of the U.S. House of Representatives." Its column notes (lines 45 and 51)
say candidate names and parties are as they appear in the House Clerk report.

- **1976–2016:** MIT compiled its returns from these same reports. Agreement in these years tests
  MIT's copy of the Clerk's figures, not the figures themselves.
- **2020:** MIT's Dataverse sources file (`sources-president.tab`) lists each state's official
  canvass, so 2020 is an independent comparison.
- **2024:** the Dataverse record (version 10.1, released 2026-09-04) states no source for 2024.

### 11.3 Matching rule

Frozen with the owner before any MIT figure was read:

- **Primary tier:** the state total, and the Republican and Democratic nominees' votes, each summed
  across every line that is theirs. MIT's candidate rows are summed across party lines, write-in
  rows included.
- **Clerk side:**
  - A nominee's figure is the party line, plus any line the candidate list labels as that party's
    candidate, such as "Conservative (Republican Party Candidate)".
  - The 1976 national table's candidate columns already include fusion lines. The 1992 table has
    party columns, and its New York candidate list names no candidate for the fusion lines, so
    they are not added.
  - The state total is the national table's printed Total.
- **Other Electoral College candidates:** in the compared years, none has a popular-vote line in
  either source. They are 1976's Reagan, 2004's Edwards, and 2016's Kasich, Paul, Sanders, Powell
  and Spotted Eagle, all recipients of faithless electors' votes. They are listed as having no
  popular-vote line, not as discrepancies.
- **Other candidates** are informational and not scored.

**One change, made after the first comparison run:**

- **What changed.** The first run counted the Clerk's "Write-in (Republican)" and "Write-in
  (Democratic)" lines toward the nominee. MIT names who those votes went to: other write-in
  candidates in four cases (Maryland 2004, Arizona 2016, Colorado 2024, Maryland 2024), and the
  nominees in one (Maryland 2016). The Clerk's label never names the candidate.
- **The change.** These lines are now left out of the Clerk's nominee figure. The first run showed
  four such differences (Maryland 2004, Arizona 2016, Colorado 2024, Maryland 2024); this one shows
  one, Maryland 2016. Either way they fall in the same
  category, "candidate grouped differently".

### 11.4 Results

States matching on all three primary-tier figures (51 jurisdictions each year):

| Year | Matching | Differing | Clerk read from | MIT's source |
|---|--:|--:|---|---|
| 1976 | 48 | 3 | scan, hand-transcribed national table | the Clerk |
| 1992 | 47 | 4 | scan, hand-transcribed national table | the Clerk |
| 2000 | 49 | 2 | text layer | the Clerk |
| 2004 | 50 | 1 | text layer | the Clerk |
| 2008 | 49 | 2 | text layer | the Clerk |
| 2012 | 51 | 0 | text layer | the Clerk |
| 2016 | 50 | 1 | text layer | the Clerk |
| 2020 | 38 | 13 | text layer | state canvasses |
| 2024 | 42 | 9 | text layer | not stated |

Across the 35 differing state-years, the causes (one state-year can have two, so they sum to 37):

| What each figure holds | Count |
|---|--:|
| Includes write-ins one source prints and the other does not | 7 |
| Figures differ, origin not settled (each note says which figure FEC prints, where it gives one) | 14 |
| The candidate list and the national table differ (§11.5) | 6 |
| A candidate printed by one source only | 4 |
| Includes blank and over votes | 2 |
| A candidate grouped differently (fusion or party-labeled write-in lines) | 2 |
| A candidate's votes placed in a different state | 2 |

Each one is described, with the figures and the evidence, under its year in the companion file.
The categories say what each figure holds. None says which source is right: where two figures
differ and no line explains it, the category is "figures differ, origin not settled".
Where both sources print the same line with different numbers, FEC's *Federal Elections* series
(1992, 2004, 2020 and 2024 editions) gave a third figure. It agrees with the Clerk in some cases
and with MIT in others, and in Florida 1992 all three figures differ. (In New York 2024 FEC's total differs from both
because it leaves out blank and void ballots.)

### 11.5 What the comparison shows

**Three printings.** Each edition prints a state's presidential vote in up to three places: the
state's *candidate list* (its "For Presidential Electors" lines, which print no state total), the
state's *recapitulation* table, and the edition's *national table*. The comparison takes nominee
figures from the candidate list (2000–2024) or the national table (1976, 1992), and totals from
the national table (§11.3).

- **1976–2016.** MIT reproduces the Clerk with up to four differences a year.
  - **Candidate list against national table.** Six differences come from those two printings
    differing: Colorado, Indiana and Iowa 1976, Nebraska 2000, and New York and North Carolina
    2008. MIT follows the candidate list in Colorado and Indiana 1976 and New York and North
    Carolina 2008. It follows the national table in Nebraska 2000, whose candidate list has no
    Republican line. In Iowa 1976 it follows the national table for one figure and the candidate
    list for another. Indiana 2008's two printings also differ, without changing the result: the
    candidate list prints Write-in 11,201 (PDF p. 23) and the national table 1,201 (p. 72), and
    MIT's total equals the table's, which is the one compared.
  - **Recapitulations.** These were not compared systematically; where read, they can add a
    further figure. The Colorado (p. 8), Indiana (p. 16) and Iowa (p. 17) 1976 recapitulations
    print the national table's figures. The New York 2008 recapitulation (p. 50) prints
    Democratic 4,645,322 and a total of 7,722,009. North Carolina 2008's (p. 52) prints a total of
    4,310,789, though its own row sums to 4,310,851. In those two states the candidate list's
    lines, the recapitulation and the national table give three different state totals.
  - Most of the rest of the differences are write-in or grouping choices.
- **2020 and 2024.** In 2020 MIT took its returns from state canvasses; for 2024 it states no
  source. The two sources differ more (13 and 9 states). Many of the differences are which minor
  candidates, write-ins, blank votes and over votes each source prints and counts in the state
  total. The nominee figures differ in six states: Georgia, Mississippi, North Carolina and
  Wisconsin in 2020, and Maine and Virginia in 2024. FEC's figure equals MIT's in five of them and
  the Clerk's in North Carolina.
- **The extraction, text editions.** In every year, the state totals in the national table sum to
  its national Total. Each state's candidate-list lines sum to that state's national-table Total
  except in Nebraska 2000 and Indiana, New York and North Carolina 2008, the cases above. That
  check shows no line was dropped or duplicated. It does not show which nominee a line was
  credited to; attribution was checked only against MIT, and against FEC where consulted.
- **The extraction, scanned editions (1976, 1992).**
  - **Order.** The Democratic, Republican and Total columns were transcribed by hand from the
    national table. Each column tied exactly to the table's printed column total on the first
    pass, and all of this was finished before any MIT figure for those years was read.
  - **What the column check misses.** A column total does not catch a correct figure entered on
    the wrong state's row, or any set of errors that sum to zero within a column. No row-wise check
    (each state's columns summing to its Total) was done.
  - **Second readings.** In 1976, all three figures for 36 states were also found in OCR of the
    state sections (candidate list and recapitulation). New York, Pennsylvania and Wisconsin's nominee
    figures were confirmed from their candidate lists' OCR text, and the District of Columbia and
    Oklahoma's by eye from the candidate-list images. Colorado, Indiana and Iowa were confirmed
    from the OCR of their recapitulations, which print the transcribed figures; their candidate
    lists, read by eye, differ (above). In 1992, four states
    (Florida, New York, Virginia and Wisconsin) were read by eye on their candidate lists. Every
    differing row in both years was checked by eye against its candidate list.
  - **Why MIT is an independent check here.** For 1976 and 1992, MIT compiled its returns from the
    same editions (from the candidate list or the national table; see the cases above), so the
    comparison is an independent second reading of every row. A row shift in the transcription
    would show as at least two mismatched states, unless MIT had made the identical shift. That
    argument holds only because the transcription was finished first.

### 11.6 Limits

- 1980, 1984, 1988 and 1996 are not compared (#732).
- For 1976 there was no third figure; FEC's *Federal Elections* series begins in the 1980s.
- Page citations are PDF page numbers, not printed folios.
- The 1976 and 1992 transcriptions were checked by column totals, the state sections and MIT, not
  by a row-wise check; a row shift that MIT reproduced would go unseen (§11.5).
- The recapitulation tables were read only where cited; they were not compared for every state.
- The plan's spot-check that an edition held on both hosts is the same file was not done. No
  edition was fetched from both.

### 11.7 For #727

- **Licensing.** The verdict above covers 1976–2024; #727 extends it to the 1920–1972 editions.
- **Circularity.** Through 2016, agreement with MIT tests MIT's copy of the Clerk, not the
  figures. The independent checks on the Clerk's figures are 2020's state canvasses and FEC's
  series. #727's local UCSB sample (4b) should be sized with that in mind.
- **The Clerk's own printings.** The candidate list, the recapitulation and the national table can
  differ inside one edition, so a pipeline taking the Clerk as its source has to choose among them
  and say which. If #727 uses scanned editions as a source rather than a check, its plan should
  include a row-wise check or a second reading.
