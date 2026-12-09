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

## 11. House Clerk "Statistics" — the MIT overlap, 1976–2024 (#730, #732)

**Date:** 2026-12-05 · **Issue:** #730, split from #727 · **Per-state tables:**
[`research-pv-clerk-overlap.md`](research-pv-clerk-overlap.md)

**Question.** Do the Clerk of the House's *Statistics of the Presidential and Congressional
Election* tables agree with MIT's CC0 state returns, state by state, where both cover the same
election? And may the Clerk's figures be published with `redistributable=true` (D014, D030)? This
is the evidence #727's proposed D137 needs before it can recommend the Clerk as the public
popular-vote source.

**Scope as amended by the owner** (on #730, 2026-12-05): a full comparison for the seven text
editions (2000–2024), and a sample of two of the six scanned editions (1976 and 1992). The other
four (1980, 1984, 1988, 1996) are #732, which compared them by the same method on 2026-12-08
(§11.4). Licensing covers all 13 editions.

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
  either source. They are 1976's Reagan, 1988's Bentsen, 2004's Edwards, and 2016's Kasich, Paul,
  Sanders, Powell and Spotted Eagle, all recipients of faithless electors' votes. They are listed as having no
  popular-vote line, not as discrepancies.
- **Other candidates** are informational and not scored.

**Applying the rule to 1980–1996 (#732).** The rule above was not changed. Before each year's MIT
figures were read, that edition's national table and New York candidate list were checked against
it. The 1980, 1984 and 1988 tables have party columns, and their New York candidate lists name no
candidate for the Conservative and Liberal lines, so those lines are not added, as in 1992. The
1996 table's party columns already include New York's Liberal, Conservative and Freedom lines (its
footnotes 17 and 18, p. 80).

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
| 1980 | 50 | 1 | scan, hand-transcribed national table | the Clerk |
| 1984 | 50 | 1 | scan, hand-transcribed national table | the Clerk |
| 1988 | 49 | 2 | scan, hand-transcribed national table | the Clerk |
| 1992 | 47 | 4 | scan, hand-transcribed national table | the Clerk |
| 1996 | 51 | 0 | scan, hand-transcribed national table | the Clerk |
| 2000 | 49 | 2 | text layer | the Clerk |
| 2004 | 50 | 1 | text layer | the Clerk |
| 2008 | 49 | 2 | text layer | the Clerk |
| 2012 | 51 | 0 | text layer | the Clerk |
| 2016 | 50 | 1 | text layer | the Clerk |
| 2020 | 38 | 13 | text layer | state canvasses |
| 2024 | 42 | 9 | text layer | not stated |

Across the 39 differing state-years, the causes (one state-year can have two, so they sum to 41):

| What each figure holds | Count |
|---|--:|
| Includes write-ins one source prints and the other does not | 7 |
| Figures differ, origin not settled (each note says which figure FEC prints, where it gives one) | 15 |
| The candidate list and the national table differ (§11.5) | 6 |
| A candidate printed by one source only | 4 |
| Includes blank and over votes | 2 |
| A candidate grouped differently (fusion or party-labeled write-in lines) | 5 |
| A candidate's votes placed in a different state | 2 |

Each one is described, with the figures and the evidence, under its year in the companion file.
The categories say what each figure holds. None says which source is right: where two figures
differ and no line explains it, the category is "figures differ, origin not settled".
Where the two figures differ, FEC's *Federal Elections* series (1984, 1988, 1992, 2004, 2020 and
2024 editions) gave a third figure where it prints one. It agrees with the Clerk in
some cases and with MIT in others, and in Florida 1992 all three figures differ. (In New York 2024 FEC's total differs from both
because it leaves out blank and void ballots.)

### 11.5 What the comparison shows

**Three printings.** Each edition prints a state's presidential vote in up to three places: the
state's *candidate list* (its "For Presidential Electors" lines, which print no state total), the
state's *recapitulation* table, and the edition's *national table*. The comparison takes nominee
figures from the candidate list (2000–2024) or the national table (1976–1996), and totals from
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
- **The extraction, scanned editions (1976–1996).**
  - **Order.** The Democratic, Republican and Total columns were transcribed by hand from the
    national table. Each column tied exactly to the table's printed column total on the first
    pass, and each year's transcription was finished before any MIT figure for that year was read.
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
  - **1980, 1984, 1988 and 1996 (#732).** Each year's three columns were transcribed by hand and
    tied exactly to the table's printed column totals on the first pass, before any of that year's
    MIT figures was read. No row-wise check was done. Every differing row (New York
    1980, 1984 and 1988; New Mexico 1988) was read by eye on its candidate list.
  - **Why MIT is an independent check here.** For the scanned years, MIT compiled its returns
    from the same editions (from the candidate list or the national table, though in New York 1980,
    1984, 1988 and 1992 it adds lines that neither printing credits to a nominee, and in Virginia
    1992 it counts a 464-vote write-in row the Clerk does not print; see the cases above), so the
    comparison is an independent second reading of every row. A row shift in the transcription
    would show as at least two mismatched states, unless MIT had made the identical shift. That
    argument holds only because the transcription was finished first.

### 11.6 Limits

- For 1980, 1984, 1988 and 1996, each candidate list's page citation was found by OCR (tesseract)
  of the state sections' headings and checked against the pages whose OCR text prints that state's
  Democratic or Republican figure. Where the two disagreed, the OCR text around each heading
  settled it. Only the differing states' candidate lists were read by eye.
- For 1976 and 1980 there is no third figure. FEC's *Federal Elections* series begins with its 1982
  edition, which covers congressional elections only (its preface, PDF p. 2, hopes it "will be the
  first in a series"; *Federal Elections 84*, PDF p. 4, calls itself "the second in a series"), so
  1984 is its first presidential year.
- Page citations are PDF page numbers, not printed folios.
- The scanned-edition transcriptions (1976–1996) were checked by column totals, the state sections
  and MIT, not by a row-wise check; a row shift that MIT reproduced would go unseen (§11.5).
- The recapitulation tables were read only where cited; they were not compared for every state.
- The plan's spot-check that an edition held on both hosts is the same file was not done. No
  edition was fetched from both. (Closed by §13.2, 2026-12-07: all 27 editions on clerk.house.gov are
  byte-identical to the saved copies.)

### 11.7 For #727

- **Licensing.** The verdict above covers 1976–2024; #727 extends it to the 1920–1972 editions.
- **Circularity.** Through 2016, agreement with MIT tests MIT's copy of the Clerk, not the
  figures. The independent checks on the Clerk's figures are 2020's state canvasses and FEC's
  series. #727's local UCSB sample (4b) should be sized with that in mind.
- **The Clerk's own printings.** The candidate list, the recapitulation and the national table can
  differ inside one edition, so a pipeline taking the Clerk as its source has to choose among them
  and say which. If #727 uses scanned editions as a source rather than a check, its plan should
  include a row-wise check or a second reading.

### 11.8 Rerunning the comparison (#733)

The procedure above is now a committed tool and a project skill: `scripts/clerk_crosscheck.py`
(`checksum`, `compare`, `linediff`, `render`) and `.claude/skills/clerk-crosscheck/SKILL.md`, which
holds the steps between the commands. It implements the national-table reading used for the scanned
editions: all three Clerk figures come from the national table, so it does not reproduce the text
editions (2000–2024), whose nominee figures came from the candidate lists (§11.5), nor add a fusion
line the candidate list labels as a nominee's where the table prints party columns (#752; the skill
stops for the owner then). `compare` applies §11.3's rule on the MIT side through the package's own
MIT path (`transform_mit` → `reconcile_mit`), so the nominees come from the D020 name map rather than
a list. Run on #730's 1976 and 1992 hand tables, it reproduces §11.4's counts and discrepant states
(48 of 51; 47 of 51). #732 is its first user.

## 12. House Clerk "Statistics" — 1920–1972, and the proposed decision (#727)

**Date:** 2026-12-06 · **Issue:** #727 (scope as amended on #727, 2026-12-05: the MIT overlap is §11
and #732) · **Decision proposed:** D137

**Question.** May the Clerk's editions for the fourteen elections from 1920 to 1972 carry
`redistributable=true`, what do they print, how hard are they to extract, and how do they compare
with the only other state-level source the project holds for those years? With §11, this is the
evidence for D137.

**Corpus.** All fourteen editions, from history.house.gov
(`/Institution/Election-Statistics/<year>election/`), saved by the owner through a browser on
2026-12-05 (the site's `robots.txt` disallows all but named search crawlers). clerk.house.gov also
hosts the editions, at `/member_info/electionInfo/<year>election.pdf` (HTTP 200 for 1920 and 1972,
2026-12-06; the repo already cites the 1960 edition there, `src/usvote/party_catalog.py`). The two
copies were not compared byte for byte here (§13.2 later found them identical); each saved
edition's title or heading was read and names the right election. Every edition is an image scan with no text layer. Page citations below are
PDF page numbers.

### 12.1 Licensing: yes, extended to 1920–1972

- **Author and publisher.** Every edition says it was compiled "from official sources" by, or under
  the direction of, the Clerk of the House:
  - 1920, 1924, 1928: William Tyler Page, Clerk (heading on p. 1; there is no title page before
    1944).
  - 1932: George D. Ellis under the direction of South Trimble, Clerk. 1936 and 1940: Leroy D.
    Brandon under the direction of South Trimble. 1940 adds "from Information Furnished by the
    Secretaries of State of the Several States".
  - From 1944, a title page: 1944 William Graf under the direction of South Trimble; 1948 William
    Graf under the direction of Ralph R. Roberts; 1952 Earl Rockwood under the direction of Lyle O.
    Snader; 1956 under the direction of Ralph R. Roberts; 1960 and 1964 Benjamin J. Guthrie under
    the direction of Ralph R. Roberts; 1968 and 1972 Benjamin J. Guthrie under the direction of W.
    Pat Jennings.
  - Imprints: Government Printing Office, Washington, 1921 (1920 edition), 1925, 1929, 1936, 1945,
    1949, 1958 (1956 edition), 1961, 1965, 1969 and 1973, read from the title page or the foot of
    the last page. The 1952 title page names the Government Printing Office; no imprint was found
    in the 1932 and 1940 editions.
  - The 1928 edition and every edition from 1936 state the date they are corrected to, e.g. "Corrected to March 1, 1949"
    (1948) and "Corrected to September 15, 1958" (1956).
- **Copyright and third-party content.** A text search of all 653 pages (OCR) found no copyright
  notice, no reprint or courtesy credit, and no content credited to a non-federal body. The only
  sources named are official ones: the 1940 heading above, and a notice in the 1924, 1928 and 1932
  editions that earlier printings' figures were compared with "the certificates of such vote
  transmitted by the governors of each State to the Secretary of State of the United States" and
  that the discrepancies "in this, the final edition, have been reconciled" (1924, p. 1).
- **Site terms.** As §11.1: clerk.house.gov's "Rights & Reproductions" (re-read 2026-12-06): "The
  information on this site is considered public information and may be distributed or copied
  unless otherwise specified, using the citation information provided on each page." Since
  clerk.house.gov hosts these editions, that statement applies to them directly. The
  history.house.gov pages §11.1 cites reach the House Collection's images, not these PDFs.
- **Conclusion.** Works of the U.S. Government under 17 U.S.C. §105, compiled from official state
  returns, with no copyright notice and no non-federal content. Under D014 and D030 they may carry
  `redistributable=true`, cited to the edition and page.

### 12.2 Coverage

- **Every presidential year from 1920 to 1972 has an edition.** Each prints the vote state by state
  twice: in the state's section ("For Presidential Electors", by party line), and in a national
  table, "Electoral and popular vote for President and Vice President", which ends with a national
  total. National tables: 1920 p. 21; 1924 p. 23; 1928 pp. 37–38; 1932 pp. 42–43; 1936 pp. 42–43;
  1940 pp. 37–38; 1944 pp. 51–52; 1948 pp. 49–50; 1952 pp. 53–54; 1956 pp. 51–52; 1960 pp. 51–52;
  1964 pp. 53–54; 1968 pp. 53–54; 1972 pp. 52–53.
- **What the figure is.** Every edition's heading says it shows the highest vote for presidential
  elector(s) of each party ("Showing the Highest Vote for Presidential Elector of Each Political
  Party", 1920–1940; "Showing the highest vote for presidential electors", 1944–1972).
- **By candidate or by party.** The national table's columns are candidates from 1920 to 1952
  (1920, 1924, 1928, 1932, 1936, 1940, 1944, 1948, 1952) and parties from 1956 to 1972 (1956, 1960,
  1964, 1968, 1972); for the seven editions not read in full this is from their table headings,
  read on 2026-12-06. A party column holds
  that party's line in each state, so one candidate can appear under different labels in different
  states (below).
- **State totals.** Every national table except 1920's has a state-total column (the seven
  editions not read in full: from their table headings). 1920 prints no state total anywhere: its
  national table has none, and the state sections before 1944 print party lines without one. From
  1944, each state section also
  ends with a recapitulation whose "Presidential electors" row carries a total.
- **District of Columbia.** The 1964 national table lists the District with its 3 electoral votes
  but prints no popular-vote figure for it (p. 53, every popular-vote cell empty), and OCR of the
  1964 edition finds no District section. The District's popular vote is printed from 1968 (1968
  p. 54, 1972 p. 53). Alaska and Hawaii are in from 1960.
- **Irregular state-years**, as the Clerk prints them:
  - **1920–1932, split Republican lines.** Some state sections print more than one Republican
    line. 1920 Florida (p. 3) prints "Republican and White Republican (one candidate)" 44,853,
    "Republican" 37,409 and "Republican (White)" 10,118, and the national table carries 44,853 for
    Harding. OCR finds "White" Republican lines on further pages of the 1920 (pp. 6, 7, 13), 1924
    (pp. 7–9, 13, 14, 21), 1928 (pp. 3, 11, 18, 26, 33) and 1932 (pp. 2, 4, 8, 16–18, 26, 28)
    editions; those were not read state by state.
  - **1920 Florida, minor parties.** The state section prints Socialist 5,189 and Prohibitionist
    5,124; the national table's Debs and Watkins cells for Florida are empty.
  - **1920 p. 3, an open footnote:** "Statistics not furnished by State authorities", whose
    referent was not identified (#735).
  - **1944 Texas:** a "Texas Regulars" line (p. 43).
  - **1948:** in Alabama the line is "States' Rights Democrats (Democratic)" and the national table
    prints no Truman figure for the state (p. 2; national table p. 49). Mississippi prints
    "Mississippi Democratic (States' Rights)" (p. 22). Louisiana and South Carolina print a States'
    Rights line beside the Democratic one.
  - **1956 Alabama:** an "Independent" line (p. 2).
  - **1960:** Alabama prints a single "Democratic" figure, 324,050, for a slate whose electors voted
    5 for Kennedy and 6 for Byrd; the edition does not divide it (p. 2; national table p. 51).
    Mississippi's unpledged slate, 116,248, is in the Others column: "Unpledged Democratic elector
    vote, who later agreed to support Senator Byrd" (p. 52, note 4). Louisiana's 169,572 is also in
    Others.
  - **1964 Alabama:** the section prints "Democratic" and "Republican" lines only (p. 2).
  - **1968:** Alabama's Democratic figure is the "Total vote for the Democratic and National
    Democratic Parties" (p. 54, note 1). In Kansas the third-party figure is under Conservative and
    in New York under Others (note 9, "Courage Party"), not under American Independent.
  - **1972:** the American Independent cell is empty for New York and Pennsylvania (Pennsylvania's
    Others: note 7, "Constitutional Party").
  - **Fusion:** some editions fold a second party's line into a nominee's figure (1948 New York,
    Truman "Includes 222,562 Liberal Party votes", p. 50, note 7; 1952 New York, Stevenson
    "Includes 416,711 Liberal Party votes", p. 54); others print it as its own column (1968 New York,
    Liberal 311,622). 1952 South Carolina prints Eisenhower's petition slate under Others:
    "Separate set of electors, by petition, for Republican candidates" (p. 54, note 16).
- **Write-ins and scattering.** Earlier tables fold them into Others or a Scattering column; from
  1960 there are separate Write-in, Scattering and Blank-and-void columns. The 1952 and 1960 tables
  note that blank and void ballots are "excluded from all totals"; the 1932 New York figure is
  "Void and scattering" and is counted.

### 12.3 Format and effort

- **Every edition 1920–1972 is a scan** ("HP Network ScanJet 5", no text layer). National tables
  are portrait in 1920 and landscape from 1928, set in small type; from 1968 in a smaller sans
  face, with rows that do not always align across columns.
- **OCR trial.** Automated OCR of the national tables failed: columns bled into each other and
  digits were misread. Hand transcription from 300-dpi crops, checked against the table's printed
  column totals and, where printed, each row's total, worked: seven editions read in full (§12.4)
  came out exact on every column total and on every row total, apart from two places where the
  edition's own figures do not add up (1960, below).
- **Effort: large.** Fourteen editions, about 48–51 rows by 4–14 columns each; footnotes that
  change what a cell means; party columns whose meaning differs by state. The checksums make the
  work verifiable rather than fast: a parser here is a transcription-and-checksum tool, not an
  OCR pipeline.
- **Machine-readable derivatives from an authoritative public body: none found.** The Census
  Bureau's *Statistical Abstract* prints state tables for recent elections only, as scans, and its
  sources are the Clerk (1960–1972), a copyrighted commercial title (1948) and the Census
  *Congressional District Data Book* (1952–56) (1973 edition, Table 592's source line). *Historical
  Statistics of the United States* (Millennial edition, Eb208–259) is Cambridge University Press
  copyright and draws on academic ICPSR data. The ICPSR studies (1, 8611, 19) are academic and
  member-access. The National Archives publishes electoral votes only. Commercial titles (CQ's
  *Guide to U.S. Elections*, *America Votes*) and single-researcher sources are excluded by the
  criterion.

### 12.4 Comparison with the other available source (local only)

**What was compared.** The Clerk's national tables for seven years, one or more per layout era:
1920, 1932, 1948, 1952, 1960, 1968, 1972 — every state, 344 state-years. Each was transcribed and
checked against its own printed totals before any figure from the American Presidency Project
(UCSB) was opened. A second reading of each figure from the edition's state sections confirmed
1,598 of the 1,721 figures long enough to test (all of 1920's); the other 123 pass every checksum
that covers them and are listed for a manual check (#735). The UCSB corpus is local only (D022,
D030). What is published here follows `research-pv-overlap.md` §2's test (*does this figure let a
reader reconstruct an individual record they would otherwise have to get from UCSB?*): rates,
margins and kind codes. A kind code can show that a UCSB figure equals a Clerk figure, or a sum or
difference of Clerk figures; the owner ruled on 2026-12-06 that §2's carve-out for equality with a
public value covers those, since every Clerk figure is public.

**The rule**, frozen before the comparison, is in full in §12.7; in short: a state-year's
lines are the candidates both sources print as columns that year (UCSB prints two or three), plus
the state total where the Clerk prints one; "differs" means unequal integers; each difference
carries a kind from a closed list (`total_differs`, `candidate_differs`,
`candidate_absent_one_side`, `grouping_differs`, `state_absent_one_side`). Two amendments were made
after the freeze and before any UCSB figure was opened, both from reading the editions or UCSB's
column names: compare the total wherever the Clerk prints one (1932 does), and do not score a
Clerk candidate UCSB prints no column for. The table's third column counts state-years where the
Republican and Democratic nominees' lines, and the state total where the Clerk prints one, are
equal (the rule's primary tier); a difference only on a third candidate (1968 Kansas) does not
count against it.

| year | state-years | R and D nominees (and total) agree | every compared line agrees | state popular-vote leader differs |
|---|---|---|---|---|
| 1920 | 48 | 32 | 76.0% of 96 | 0 |
| 1932 | 48 | 34 | 86.8% of 144 | 0 |
| 1948 | 48 | 36 | 90.6% of 192 | 0 |
| 1952 | 48 | 40 | 91.7% of 144 | 0 |
| 1960 | 50 | 39 | 90.7% of 150 | 0 |
| 1968 | 51 | 34 | 84.8% of 204 | 0 |
| 1972 | 51 | 38 | 85.6% of 153 | 0 |

- **Pooled:** the nominees (and total) agree in 253 of 344 state-years (73.5%); 87.2% of 1,083
  compared lines agree. In no state-year do the two sources differ on which candidate leads the
  state's popular vote. The two-party margin over the sampled states differs by less than 0.05
  percentage points in six years and by 0.49 in 1968.
- **Where they differ.** Most differences are in the state total: 74 state-years in the six years
  where the Clerk prints one. A mechanical test accounts for 4 of them (the two totals differ by
  exactly the Clerk's non-candidate lines, or one equals a subset of candidate lines); the rest are
  not explained by a test that uses the Clerk's figures alone. In 1920, where no total is
  compared, 16 states differ on a candidate figure; in every one the Clerk's national table and its
  state section agree with each other.
- **States that differ**, by year (kinds in parentheses: T total, C candidate, G grouping):
  - 1920: AL, AZ, GA, ID, IA, LA, MS, MO, MT, NC, ND, OK, SC, TN, TX, WV (C).
  - 1932: AL, CT, FL, KY, MI, NY, NC, PA, TX, UT, WI (T); AR, OH, TN (C, T).
  - 1948: LA, MA, NE, NM, NY, PA, UT (T); GA, IN, MD, RI, WA (C, T).
  - 1952: ID, IN, PA, VT (T); GA, NJ, NY, WY (C, T).
  - 1960: CO, CT, DE, FL, MD, NY, OR, RI, VT (T); TX, WY (C, T).
  - 1968: AL, IN, MI, MN, NH, NM, OR, RI, TX, VT (T); AR, CA, CO, GA, PA, VA (C, T); KS (G); NY
    (G, T).
  - 1972: AZ, IL, MO, NM, PA, RI (T); AR, CA, MN, VT (C, T); AL, NY (G, T); SC (G).
  Every other sampled state-year agrees on every compared line (agreement with a public figure,
  `research-pv-overlap.md` §2). Descriptions stay at this level because a more specific one,
  read against the public Clerk edition, could let a reader reconstruct a UCSB figure.
- **Causes.** Where an edition states a "Corrected to" date (1928, and every edition from 1936),
  its figures are stated as of that date, and the 1924–1932 editions say they were reconciled to the governors' certificates; a later official
  revision is one possible cause of a difference, and conventions are another (fusion lines,
  slates, which ballots a total counts, and the highest-elector figure each edition prints). No
  public third figure for these years was found to settle individual cases (§12.3), so beyond the
  four mechanical cases the causes are reported as not settled. UCSB states no source for its
  figures.
- **Inside the Clerk's editions.** In 1960 New York's row total includes its blank-and-void
  figure, 88,996, although the table's note excludes blank and void ballots from all totals, and
  the printed national total does exclude it; Florida's row total is 4 more than its two printed
  figures (p. 51). For the states that differ from UCSB in 1948–1972, the national-table total also
  appears in 41 of the 62 states' own recapitulations; the other 21 could not be read by OCR and
  are on the manual-check list.
- **The threshold.** The rule set three bars in advance, aligned with D051 (§12.7, rule 13–14):
  - (a′) R and D nominees (and total) agree in ≥ 90% of state-years pooled and ≥ 80% in each year:
    **not met** pooled (73.5%); per year only 1952 (83.3%) meets it.
  - (a″) every compared line, ≥ 90% pooled and ≥ 80% in each year: **not met** pooled (87.2%);
    per year met in every year but 1920 (76.0%).
  - (b) no state-year where the state's popular-vote leader differs, and the two-party margin over the sampled states
    within 0.25 percentage points each year: **met** in every year but 1968 (0.49).

  The owner decided on 2026-12-06 that the Clerk's figures are the source the
  project adopts regardless, as the federal compilation of the states' returns, and that this
  comparison is reported as what it shows about agreement with the other available source, not as
  a test for adoption.

### 12.5 Reconciliation fit

- **Candidates to the spine (D006).** Candidate-column editions name each candidate in the column
  heading ("Harding (Rep.)" and "Cox (Dem.)" in 1920; "Thurmond (States' Rights Democrat)" in
  1948); the surname and year match the spine's candidate for every Electoral College recipient
  read. Party-column editions (1960–1972) name candidates only in the electoral-vote columns
  (1960: "John F. Kennedy (Democrat)", "Richard M. Nixon (Republican)", "Harry F. Byrd of
  Virginia"; 1968: "George C. Wallace", whose party column is American Independent), so a party column maps to its nominee through that
  heading, state by state where the label differs (1968 Kansas, New York).
- **Parties to the vocabulary (`usvote/party.py`).** Every spine candidate of 1920–1972 has a code
  in the closed vocabulary: `republican`, `democratic`, `progressive_1924`,
  `states_rights_democratic`, `american_independent`, `libertarian` (John Hospers, 1972), and
  `no_nomination` for Walter B. Jones (1956) and Harry F. Byrd (1960). There is no code for an unpledged slate; its figure belongs to no spine
  candidate. The editions are a cited U.S.-government work and print each candidate's party, so
  they could serve as a D077 `USGOV` source, with the state-level labels above noted.
- **States and absences.** States are named in full and map to the state dimension. The absence
  catalog (`usvote/pv/absences.py`) has no entry after 1900, and every state in every edition has a
  popular vote, so the two agree. The catalog's grain is the state-year; a nominee missing from one
  state's ballot (1948 Alabama) or a divided slate (1960 Alabama) is a candidate-level fact the
  catalog does not model.

### 12.6 Limits

- Seven of fourteen editions were read in full; for the other seven, §12.2's statements come from
  their headings, their national tables' column headings, and their state sections (OCR).
- The comparison is with one source whose provenance is unstated, so agreement or difference says
  nothing about which figure is right.
- 1920's national table prints no state total, and 1920 is compared on the two nominees only.
- 123 figures have a single reading (48 of them 1932's state totals, which its state sections do
  not print), and 21 state recapitulations could not be read by OCR; both are on the manual-check
  list (#735).
- No public third figure was obtained; the Census *Congressional District Data Book* (1963), the
  one federal candidate for 1952–1956, was not found in an online full-view copy.
- Order of work: the 1920 and 1948 national tables were transcribed before the comparison rule was
  frozen. No UCSB figure had been opened.

### 12.7 The comparison rule, as frozen

Frozen on 2026-12-05 before any UCSB figure was opened, from a draft the architect reviewed;
copied here from the working ledger, where the freeze is recorded (the ledger is not in the
repository, so the freeze is attested there, not by git history). The 1920 and 1948 national
tables had been transcribed before the freeze, Clerk side only.

**A. The Clerk reading.**
1. The compared printing is the edition's national table, every column as printed. The second
   reading is the state section or recapitulation.
2. Column labels are candidates in some editions and parties in others; a party column maps to
   that party's nominee.
3. Clerk-side checks: every column sums to its printed total; every row sums to its printed Total
   where one is printed. A failure is re-read from the image, never adjusted. A figure with neither
   a second reading nor an eye check goes to the manual-check list.
4. A disagreement inside an edition (national table against state section) is a Clerk-side
   finding, never a kind code; the national table is what is compared.

**B. What is compared.**
5. Scored lines: each column for a candidate both sources print that year. Not scored: Others,
   Write-in, Blank-and-void and Scattering columns (the Total covers them); a candidate either
   source prints no column for that year (reported once per year as a coverage difference).
6. The state total is compared wherever the Clerk prints one.
7. Names map from the Clerk side (surname and year, through the spine for Electoral College
   recipients); a name that does not map goes to the manual-check list, never to a code.
8. "Differs" means unequal integers. A state-year agrees on the primary tier when the Republican
   and Democratic nominee lines (and the total where compared) are equal, and on every line when
   all scored lines and the total are equal.

**C. Kind codes** (closed; no magnitude, no direction).
9. `total_differs`; `candidate_differs` (both print the candidate, unequal);
   `candidate_absent_one_side` (a candidate both print as a column, one side has no figure for the
   state); `grouping_differs`, by a mechanical test only: the UCSB figure equals a Clerk figure, or
   an exact sum of Clerk figures, in another column; `state_absent_one_side`.
10. A state-year carries all its codes, unordered.
11. Conventions named in advance (1948 Alabama, nominee not on the ballot; 1948 Louisiana,
    Mississippi and South Carolina, States' Rights on the Democratic line; 1960 Alabama, a mixed
    slate; 1960 Mississippi, an unpledged slate; fusion; a total that counts blank or void
    ballots) take whatever code rule 9 gives, with the convention attached.
12. Everything published passes `research-pv-overlap.md` §2's test; a convention that would pin a
    UCSB figure is reported only in aggregate.

**D. Bars** (aligned with D051; set before any comparison).
13. (a′) primary tier ≥ 90% of state-years pooled and ≥ 80% in each year; (a″) every scored line ≥
    90% pooled and ≥ 80% in each year.
14. (b) no state-year where the state's popular-vote leader differs, and per year the two-party
    margin over the sampled states within 0.25 percentage points (D051 gate 3).
15. Causes, a closed list: extraction or transcription; later official revision (with a public
    revision document cited); total definition; fusion or grouping; nominee not on the ballot,
    unpledged or mixed slate; unexplained. Unexplained is reported, not gated.
16. As frozen: a year failing a bar is left out of the adoption recommendation or needs correction
    constants, and a pooled failure means recommending against adoption for the window.

**E. Sample.** 1920 and 1932 (the editions before 1944); 1948, 1952, 1960, 1968, 1972. 1952
rather than 1956 because it is an ordinary year with a possible federal third figure.

**Amendments, both before any UCSB figure was opened.** (v2.1) Rule 6 originally compared totals
from 1944 only; the 1932 national table prints one, so totals are compared wherever printed.
(v2.2) After reading UCSB's column *names* (no figures): UCSB prints two or three candidate
columns a year, so a Clerk candidate it prints no column for is not scored (rule 5's last clause).

**Owner decisions after the comparison (2026-12-06).** Rule 16's consequence is set aside: the
Clerk's figures are adopted regardless, and the bars are reported as a disclosure (§12.4). §2's
carve-out covers a UCSB figure equal to a sum or difference of public Clerk figures (§12.4).

## 13. House Clerk "Statistics" — corpus access and transcription storage (#737)

**Date:** 2026-12-07 · **Issue:** #737 (E17-S1) · **Settles:** D137's open question D-d, on the
owner's ruling (recorded as D138)

**Question.** Can the ingestion fetch every edition of the Clerk's *Statistics* from
clerk.house.gov, under that site's robots rules and terms? Are those files the same bytes the owner
saved for #727 and #730? And where do the hand transcriptions the pipeline reads live?

There are **27** editions, one per presidential election from 1920 to 2024.

### 13.1 Access terms, read on 2026-12-07

Every request in this section sent the project's User-Agent (`usvote.config.USER_AGENT`,
`us-presidential-vote-analysis-research/0.1 (personal academic research)`). Requests were spaced 10
seconds apart. That spacing is a courtesy: clerk.house.gov publishes no `Crawl-delay`.

- **`https://clerk.house.gov/robots.txt`: HTTP 404.** The body is the server's generic "404 - File
  or directory not found." page. Under RFC 9309 (§2.3.1.3), a 4xx response to robots.txt means no
  crawl restrictions. robots.txt applies to a whole host, so this one response covers both edition
  paths: `/member_info/electionInfo/<year>election.pdf` and
  `/member_info/electionInfo/<year>/statistics<year>.pdf`. The owner's corpus manifest
  (`clerk_raw/manifest.json`) recorded the same 404 on 2026-12-05.
- **Terms: `https://clerk.house.gov/PrivacyPolicy` returned HTTP 200.** Its "Rights &
  Reproductions" section reads, in full on the points that bear on these PDFs: "The Office of the
  Clerk provides this website as a public service. The information on this site is considered
  public information and may be distributed or copied unless otherwise specified, using the citation
  information provided on each page." The section's other paragraphs cover images from the House
  Collection and the use of recordings of House proceedings, not these tables. A search of the page
  for "automat", "crawl", "robot", "scrap" and "bot" found only the page's own note that a browser
  "automatically sends us" request information. Nothing on the page restricts automated access.

history.house.gov was not fetched, because its robots.txt disallows automated fetching (§12
"Corpus"). The owner's browser downloads from it stand in for it, as they did in #727 and #730.

### 13.2 Every edition, fetched and compared

Each URL got one GET with redirects **not** followed, so a redirect to another host would have been
recorded rather than fetched. A response counted as an edition only if its Content-Type was
`application/pdf` and its body began with `%PDF-`. The run would have halted on a 403 or 429; none
occurred. Every fetched file was compared by sha256 with the owner's saved copy in
`clerk_raw/manifest.json`. That copy came from history.house.gov for 1920–2012 and from
clerk.house.gov for 2016–2024.

| Editions | URL on clerk.house.gov | Result |
|---|---|---|
| 1920–2012 (24) | `/member_info/electionInfo/<year>election.pdf` | HTTP 200, `application/pdf`, no redirect. **All 24 byte-identical to the owner's history.house.gov copies.** |
| 2016, 2020, 2024 | `/member_info/electionInfo/<year>election.pdf` | HTTP 404 (`text/html`) |
| 2016, 2020, 2024 | `/member_info/electionInfo/<year>/statistics<year>.pdf` | HTTP 200, `application/pdf`, no redirect. **All 3 byte-identical to the owner's copies.** |

- **All 27 editions resolve on clerk.house.gov, and all 27 match the owner's files.** The 24
  editions from 1920 to 2012 are a cross-host comparison, which closes §11.6's open item: the two
  hosts serve the same files. The three from 2016 to 2024 were fetched from the same host on
  2026-12-05, so their match shows only that the files have not changed since then.
- **Two path patterns.** The `<year>election.pdf` pattern serves 1920–2012 and returns HTTP 404
  for 2016–2024. The `<year>/statistics<year>.pdf` pattern serves 2016–2024; it was not tried for
  1920–2012.
- **Stability headers.** The server sends `ETag` and `Last-Modified` with every edition.
  `Last-Modified` is 25 January 2011 for 1920–2008, 11 March 2013 for 2012, 6 July 2018 for 2016,
  9 March 2021 for 2020, and 19 March 2025 for 2024.
- The fetched files and a manifest of this run (status, headers, bytes, sha256, verdict per URL)
  are kept outside the repository with the owner's corpus.

### 13.3 How the ingestion gets the PDFs: the options

- **(a) A `python -m usvote.clerk corpus` command fetching from clerk.house.gov.** This builds on the
  Archives corpus pattern (#89, `python -m usvote corpus`): a truthful User-Agent, a delay between
  requests, a corpus directory named by an environment variable outside the repository, a recorded
  sha256 per file, and a halt on any non-200 response. It adds what #89 does not have: robots.txt
  re-read before fetching, no redirect followed to another host, a response accepted only if it is a
  PDF, and every file verified against a committed sha256. It is open on every edition. robots.txt sets no
  restriction, the terms permit distribution with citation, and §13.2 shows the files it would fetch
  are the bytes #727 and #730 read. The run is 27 requests, under five minutes at 10 seconds apart.
- **(b) Owner browser download plus a committed manifest.** This is the path #727 and #730 used
  for history.house.gov, whose robots.txt disallows automated fetching. (The issue's acceptance
  criterion called it "the D023 UCSB pattern"; D023 is an automated fetch, so the label does not
  fit.) clerk.house.gov needs nothing like it. It stays the fallback for any edition whose served
  bytes ever stop matching the pinned hash. In that case the transcription is still bound to
  the bytes it was read from, and only the owner's saved copy holds them.
- **(c) Committing the PDFs.** As U.S. Government works they could be committed. The cost is
  **47,446,159 bytes (about 47 MB)** for the 27 files as served, and scanned PDFs barely compress
  (about 44 MB gzipped). The repository's full history packs to about 11 MB, so this would make every
  clone roughly five times larger. A re-issued file would add its full size again. The pipeline never reads the PDFs (D137
  Follow-on), so committing them buys nothing a pinned hash does not already give.

### 13.4 Where the transcriptions live

- **Committed in the repository.** The figures are U.S. Government works and facts (§11.1, §12.1),
  so they can be committed. Committed, they let CI run every column and row checksum, the coverage
  guard and the publication gate (D137 (4) and Follow-on) against the real data on every build,
  with no corpus present.
- **Format: delimited plain text (TSV) for each table's grid of figures.** It is diffable,
  reviewable line by line, and readable by the standard library. The layout is not settled here:
  per-edition metadata (column-to-candidate mapping, measure qualifier, denominator definition,
  page per row) and how second readings are carried are E17-S8's, whose acceptance criteria define
  them.
- **Location: a top-level `data/clerk/` directory, grouped by edition, outside `src/`.** The wheel
  is built with `packages = ["src/usvote"]` (`pyproject.toml`), and the API image copies `src/` and
  installs the package (`Dockerfile`). Files under `src/usvote/` would therefore ship in the API
  image, which never reads them: the API reads only the snapshot (D028, D033). A top-level `data/`
  stays out of the image because the Dockerfile copies only `src/` (`COPY src ./src`). Every reader
  of the transcriptions (load, guards, the snapshot build's gate, the tests) runs from a checkout.
  `data/` joins `.dockerignore` when the directory is created, only to keep the build context
  small.
- **The sha256 pin is not a transcription.** It records which bytes each transcription was read
  from, so it lives with the code that fetches and verifies. The committed manifest is the pin: one
  catalog under `usvote/clerk/` (year, URL, sha256, pages, acquisition mode, access date per
  edition), read by both stages. A record a fetch run writes into the corpus directory is
  uncommitted and is checked against it. `usvote/census/sources.py` is the precedent for a single dependency-free
  catalog read by a fetch stage and a pure stage. It is not test input, so it does not go in
  `tests/fixtures/`.
- **The PDFs verify; they do not build.** The pipeline, CI and `python -m usvote all` read
  transcriptions only. No build step requires the PDF corpus to be present, so nothing like the
  Archives' `assert_corpus_covers_years` runs over the PDFs in the warehouse build. The corpus is
  read when a transcription is made or re-checked.
- **License path under D065.** Under D065, `posts/` and `docs/` are CC-BY-4.0 and everything else
  is MIT, so `data/clerk/` falls under MIT by path. The Scope block's exception (b) excludes
  "quoted" third-party material from both grants. A full table transcribed into TSV is a
  reproduction rather than a quotation, so whether exception (b) covers it is an open question. The
  Archives HTML already committed in `tests/fixtures/` raises the same question. D065's path split
  needs no change. The LICENSE wording is left to E17-S8, the first change that commits Clerk
  figures to the tree, which keeps LICENSE-prose.md's matching clause in step. In the same edit S8
  names the House Clerk's *Statistics* in `LICENSE`'s "On quoted material" paragraph, beside the
  National Archives, MIT and UCSB. A README in `data/clerk/` may point to `LICENSE` but must not
  state a license of its own.

### 13.5 Recommendation

1. **Acquisition per edition, recorded in the committed manifest:** `fetch` (option (a)) where
   clerk.house.gov's bytes match the pinned sha256, and `owner` (option (b)) where they do not.
   Today all 27 editions are `fetch`.
2. **The PDFs stay out of the tree.** The corpus directory is named by an environment variable;
   the name is E17-S7's choice.
3. **The committed manifest is the sha256 pin**, one catalog under `usvote/clerk/` read by the
   fetch and verify stages. Its form (a Python constant or JSON) is E17-S7's choice.
4. **The PDF corpus is a verification input, not a build input.**
5. **Transcriptions are committed** as plain-text TSV grids, grouped by edition, under `data/clerk/`.
   The layout is E17-S8's.
6. **No D065 change; the LICENSE wording is E17-S8's.** S8 settles whether the Scope block's
   exception (b) covers wholesale transcriptions, and names the Clerk in `LICENSE`'s "On quoted
   material" paragraph.

### 13.6 Limits

- The access terms are as read on 2026-12-07. robots.txt and the terms can change, so a fetcher
  re-reads robots.txt before it fetches.
- The match shows that the files were identical on the dates fetched: 2026-12-05 for the owner's
  copies (from history.house.gov for 1920–2012, from clerk.house.gov for 2016–2024), and 2026-12-07
  for clerk.house.gov. It says nothing about the figures themselves.
- No URL beyond the two patterns in §13.2 was tried, and the `<year>/statistics<year>.pdf`
  pattern was not tried for 1920–2012.

## 14. Popular-vote precedence per (year, state), and the floor's encoding (#738, D-a)

**Date:** 2026-12-09 · **Issue:** #738 (E17-S2) · **Settles:** D137's open question D-a, on the
owner's ruling (recorded as a new D-entry) · **Author:** the `architect` agent; the owner rules

**Question.** Once the Clerk joins MIT and UCSB, how do `pv_preferred` and `pv_redistributable`
give each (year, state) to one source, how are the sources ranked, what becomes of D017's
denominator rule, and is the 1920 floor a hand-set constant or a per-source `year_min` column?
This section is design only; it proposes no code. Each part names the story that builds it.
Points worked out rather than read from the tree are marked INFERRED.

### Recommendations

Numbered as the forks in 14.10 and in D139 (1)–(10).

1. **Grain.** Both `pv_preferred` and `pv_redistributable` give each (year, state) to one source: the
   highest-ranked source with any row there. They return that source's rows only.
   `pv_redistributable` stays defined on its own, not as a filter over `pv_preferred`.
2. **"Any row".** Any `dwh.pv_votes` row for (source, year, state), not a roster row. The views
   keep reading `pv_votes` only.
3. **Ranks.** Clerk 1, MIT 2, UCSB 3: contiguous, with `UNIQUE` kept.
4. **The Clerk's `party`.** Recommended: NULL, with the heading the Clerk prints for a line kept as a
   row note under S5 and D137 (8). *Owner ruling (D139 (4)): option (ii) with a heading map
   instead; see the note at the end of 14.3.*
5. **D017's denominator rule** stays as it is and becomes enforceable: a resolved state-year carries
   one source's printed total. S14 adds a check that the total is constant per state-year. 1920
   goes to #739 (D-c).
6. **Floor.** Hand-set **constants** in `pv/source.py`, not a `year_min` column. The MIT pair stays
   MIT-scoped, a Clerk pair is added, and the public floor is a named alias of the Clerk floor.
7. **Fall-through.** Fall-through to MIT is impossible by construction from 1920 to 2024 once S14
   (D024 roster for the Clerk) and S15 (per-year coverage guard) are in, and `pv_redistributable`
   never falls through. On `pv_preferred`, a pre-1976 exemption and the interim partial load fall
   through to UCSB (14.6). D137 (7)'s disclosure is not built. S19's snapshot refuses any non-Clerk
   `source`. Exemptions are allowed only before 1976.
8. **Transition.** Option **(a)**: S14 seeds the Clerk with `redistributable=false`. S19 sets it to
   true, in the same PR that generalizes the MIT-literal guards and the provenance.
9. **Migration.** `CREATE OR REPLACE VIEW` for both views, since the columns don't change; no
   `DROP … CASCADE`. `pv_source` is re-seeded on each build.
10. **Roster.** `_resolve_roster` keeps agree-or-raise across all three sources.

Not a fork: **`party_check.py` stays on MIT**, unchanged.

### 14.1 The grain change (candidate → state-year), both views

**Today.** `pv_preferred` is `DISTINCT ON (year, state, candidate) … ORDER BY …, s.precedence_rank`
(`pv/views.py:80–86`). `pv_redistributable` is the same with `WHERE s.redistributable`
(`pv/views.py:106–113`). The resolution key is `RESOLVED_KEY = ("year", "state", "candidate")`
(`pv/views.py:53`). Per-key resolution can fill one candidate from one source and another
candidate in the same state-year from a different source. D137 (1) rules that out: one source
supplies a state-year's candidate figures and its total.

**Proposed.** Pick a source per (year, state) first, then return that source's rows. Sketch SQL
(S14 writes the real builder):

```sql
-- pv_preferred (sketch)
WITH assigned AS (
  SELECT DISTINCT ON (v.year, v.state) v.year, v.state, v.source
  FROM dwh.pv_votes v JOIN dwh.pv_source s USING (source)
  ORDER BY v.year, v.state, s.precedence_rank
)
SELECT v.source, v.year, v.state, v.candidate, v.party,
       v.candidate_votes, v.state_total_votes, v.reliability
FROM dwh.pv_votes v
JOIN assigned a ON a.year = v.year AND a.state = v.state AND a.source = v.source;

-- pv_redistributable (sketch): the same, with `WHERE s.redistributable` inside `assigned`.
-- Still defined on its own (D017 §4), never as a filter over pv_preferred.
```

A window form (`min(precedence_rank) OVER (PARTITION BY year, state)`, keeping rows that match it)
is equivalent; S14 picks one. Both forms output exactly `SHARED_PV_COLUMNS` (`pv/schema.py:36–45`)
from `v.*`, so names, order and types match today's views (see 14.9).

**One row per (year, state, candidate) still holds,** as a consequence. A state-year carries one
source, and `pv_votes` is `UNIQUE` on (source, year, state, candidate) (`pv/schema.py:47–51`). So
`assert_single_row_per_key` (`pv/views.py:147–157`) stays true and stays useful, but it no longer
expresses the new rule. **S14 adds a state-year assert** beside it (name is S14's), run on the
oracle's output and on both live views read back, as `test_pv_union.py:116–118` does today for
`pv_preferred`:
- one distinct `source` per (year, state);
- one distinct `state_total_votes` per (year, state). This is the view-level half of D017's
  denominator rule; the roll-up check is optional (14.4).

**The pandas oracle** `resolve_preferred` (`pv/views.py:181–203`) changes grain the same way:
1. Merge `precedence_rank` (and `redistributable`) from `pv_source`.
2. Stable-sort on (year, state, precedence_rank).
3. `drop_duplicates(["year", "state"])` gives the assigned (year, state, source).
4. Inner-merge back onto the union.

There is no pandas oracle for `pv_redistributable` today. S14 should add one, either a
`redistributable_only` switch on the same function or a sibling, so both views have an oracle.
`assert_provenance_coverage` (`pv/views.py:160–178`) runs first, as it does now.

### 14.2 State-year assignment, and 1948 Alabama

**Rule.** A (year, state) goes to the highest-ranked (lowest `precedence_rank`) source with **any
row** there. In `pv_redistributable`, only redistributable sources compete.

**"Any row"** means any `dwh.pv_votes` row for (source, year, state). A roster row with
`pv_status='popular_vote'` was considered and rejected:
- The views read `pv_votes` only, never `pv_state_status`, so the roster's UCSB `note` prose
  cannot leak through them (`pv/views.py:25–27`). Reading the roster to pick a source would break
  that.
- The two definitions agree wherever it matters. D024's two-way assert requires every
  `popular_vote` roster state to have at least one `pv_votes` row of that source, in each year the
  source loaded (`pv/status.py:387`, check 1). So "has a fact row" and "is `popular_vote` in that
  source's roster" coincide for any source that passed its own load.

**1948 Alabama.** The Clerk's 1948 national table has no Truman figure for Alabama. The state's
line is "States' Rights Democrats (Democratic)" (§12.2). The Clerk still has rows there for other
spine candidates, so the state-year goes to the Clerk, and Truman has no Alabama row in either
view. That is the honest gap D137 (1) requires; no other source's Truman figure fills it. Downstream:
- The EC-left join leaves Truman's Alabama `candidate_votes` NULL (`join.py:242`).
- His national popular-vote sum leaves Alabama out (`hybrid.py:387`, `min_count=1`).
- `assert_winners_have_pv` (`join.py:460–511`) is not triggered: Truman won no Alabama electoral
  votes, and that guard looks only at state winners (`join.py:497–500`).

E17-S14's per-state-year AC (its test of a Clerk state-year lacking a candidate MIT has) is this
case.

### 14.3 Rank encoding, and the Clerk's `party`

**Ranks: Clerk 1, MIT 2, UCSB 3,** contiguous, with `precedence_rank` `UNIQUE` kept
(`pv/source.py:207`) and `assert_pv_source_shape` still refusing a duplicate
(`pv/source.py:228–233`).

Gapped ranks (10/20/30) were rejected. `pv_source` is re-seeded from `PV_SOURCE_ROWS` on every
build (14.5), so re-ranking is already a one-row data edit, and gaps would only make the pinned
literals harder to read.

**One invariant worth adding later (S19, not S14):** every redistributable source outranks every
non-redistributable one. That is what makes `pv_redistributable` equal to `pv_preferred` restricted
to state-years given to a redistributable source. It is also the premise behind running
`assert_db_pv_matches_ec` against `pv_preferred` alone ("`pv_redistributable` is a subset",
`join.py:264–265`, `:289`). Option (a) in 14.7 breaks the invariant on purpose between S14 and
S19. So S14 runs the anti-join over **both** views, and S19 adds the invariant to
`assert_pv_source_shape` when it sets the Clerk's flag.

**`party`.** `party` is nullable (`pv/schema.py:53–55`, not in `REQUIRED_NON_NULL`). The hybrid
resolves it by `min(party COLLATE "C")` per (year, candidate_id) (`hybrid.py:805`, `:1376`).
D077 makes `nominating_party` authoritative, and the join carries it from `dwh.candidate_party`
(`join.py:121–125`, `:244–245`). Options for the Clerk's rows:

- **(i) NULL. Recommended.** `min` skips NULLs (`hybrid.py:787–789`), so a candidate-year served
  only by the Clerk gets a NULL national `party`. Readers have `nominating_party` beside it. The
  heading the Clerk prints for a line (fusion, slate, a state's own name for the party) is a
  candidate-level fact, carried as a row note under S5 (#741) and D137 (8).
- **(ii) The heading as printed.** This is a faithful per-row value. But headings differ by state
  (1948: "States' Rights Democrats (Democratic)" in Alabama, "Mississippi Democratic (States'
  Rights)" in Mississippi, §12.2). `min` across states would then make one state's heading the
  candidate's national `party`, which is stable but misleading on a public surface.
- **(iii) A copy of the D077 code.** Rejected: a second copy of `nominating_party`, and D077
  (amending D018) says MIT's `party` is never its source.

With fall-through designed out (14.6), the public surface from 1920 to 2024 is all Clerk, so
`party` mixes no spellings there. On `pv_preferred`, mixed spellings still occur across states:
UCSB before 1920, and any interim UCSB state-years. So `min` stays. S19 decides, with `ba`,
whether `party` stays in `DATA_COLUMNS` (`snapshot_schema.py:130`). That list is explicit (D047
§3), so dropping it there leaves `EC_PV_COLUMNS` unchanged. The glossary's MIT-tied "Popular-vote
source's party" term is already on `ba`'s list for S19/S20.

**Owner ruling (2026-12-09, D139 (4)).** The owner chose (ii), with a map: the Clerk's rows keep
the heading as printed (the plurality line's, where D018 sums several lines), and a hand-written
(year, heading) → set-of-codes map checks them at build time against `nominating_party`. To keep
any roll-up off the raw headings, S14 makes the hybrid's `party` resolution skip the Clerk's rows.
The check reads only the stored heading. Which printed lines are summed into a candidate is
E17-S5's ruling, carried in the transcription's column-to-candidate mapping (E17-S8) and reviewed
in each transcription story (E17-S9 to S13); the map does not check it. Where the national table's
columns are candidates (1920–1952 per §12.2, and 1976 per §11.3; E17-S8 records each edition's
column type), `party` holds the party the column heading prints, or NULL. Under that rule the 1948
state-section headings cited in (ii) are not stored. D139 (4) is the ruling; this section's
recommendation of (i) stands as the proposal it answered.

### 14.4 D017's denominator rule

D017 pins the margin denominator to each source's own state-total column, never a re-sum of
candidate rows (`decisions.md`, D017 "Benign-seam scope boundary"). Today the roll-up takes the
per-(year, state) `max` of `state_total_votes` before the year sum (`hybrid.py:389`; SQL
`hybrid.py:1358–1360`). If two sources mixed inside a state-year, that `max` would quietly take
one source's total while candidate figures came from both.

Per-state-year assignment makes each state's total the assigned source's own printed figure, and
makes every candidate's part of the state's total use that same figure. **The rule is unchanged in
principle and now holds by construction.** S14's state-year assert (14.1) checks it. Optionally,
`roll_up_national` could refuse a non-constant total per (year, state), mirroring
`ec_denominator_by_year`'s `nunique` check (`hybrid.py:534–543`). That is S14's call.

**1920 is deferred to #739 (E17-S3, D-c).** The 1920 edition prints no state total anywhere
(§12.2), and `state_total_votes` is required non-null (`pv/schema.py:57–64`). #739's options and
their effect on `pv_share`, `hybrid_score` and `pv_coverage` are its own. Nothing here depends on
which it picks, as long as each 1920 state-year still gets one source. 1964 DC is also #739's; see
14.6 for how it touches fall-through.

### 14.5 Floor encoding: constant or a `year_min` column

**Today.** `MIT_PV_YEAR_MIN = 1976` is a hand-set constant (`pv/source.py:59`). Its comment names a
`year_min` column on `pv_source` as the upgrade "if a second *redistributable* source ever predates
1976" (`pv/source.py:52–54`), and D137 (5) leaves the choice to D-a. Both options are hand-set; D048
forbids only an *observed* floor (`pv/source.py:42–48`).

**How `pv_source` lives.**
- `load_pv_source` creates the table with `CREATE TABLE IF NOT EXISTS` and inserts the seed
  (`pv/load.py:244–248`; `db.py:223–228`).
- `build_pv_union` passes its `replace`, default `False` (`pv/load.py:329`, `:358`), and
  `rebuild_views` calls it with no argument (`warehouse.py:186`).
- A second seed on an existing table raises a unique violation on `source`
  (`pv/load.py:235–237`).
- A successful build therefore starts from a schema that `run_warehouse(replace=True)` dropped
  (`DROP SCHEMA dwh CASCADE`; `src/usvote/CLAUDE.md`, `warehouse.py`).

INFERRED: `pv_source` is in effect recreated on every build, so adding a column costs no
migration. That removes a cost from the column option, but not the reasons below.

**Recommended: constants.** In `pv/source.py`:
- `MIT_PV_YEAR_MIN` and `MIT_PV_YEAR_MAX` stay MIT-scoped (D137 (5)).
- A Clerk pair (1920 and 2024) is added. The S15 coverage guard reads it at the Clerk's read seam
  (the D052 pattern; `mit/validate.py:45`).
- The public popular-vote floor gets its own name, defined as an alias of the Clerk floor. That
  separates D137 (5)'s two jobs by name and keeps one value. Names are S15's and S16's.

Reasons:
1. **Every reader is a Python constant today:** f-string SQL filters (`pv/overlap.py:503`,
   `party_check.py:104`, `:125`), frame filters (`snapshot.py:499`, `:673`, `:1055`;
   `hybrid.py:468–469`) and messages. A column would make each one read `pv_source`, from the
   database or from `build_pv_source_frame()`, for a value that changes once a decade.
2. **The bounds that are really per source are the coverage-guard bounds,** and they belong at the
   source's read seam (D052). A `year_min` column would either duplicate the Clerk guard's
   constant (two sources of truth) or make the guard read a `pv/` table for its own bound.
3. **Only one redistributable source reaches the floor.** MIT (1976) sits above the Clerk (1920),
   so "lowest floor among redistributable sources" always equals the Clerk floor. The generality
   the column offers is the generality `pv/source.py:52–54` says nothing needs.

The column becomes the better choice only if a second redistributable source ever reaches below
the Clerk's floor. Under this choice D048 is amended only by D137 (5), and the new D-entry doesn't
list it.

### 14.6 Fall-through and D137 (7)

**The two guards together make fall-through to MIT impossible from 1920 to 2024, and
`pv_redistributable` never falls through.** (On `pv_preferred`, the exemptions and the interim
load below fall through to UCSB.)
- **S15's guard is per year:** hand-set lowest and newest Clerk years, every election year between
  present (E17-S15's coverage-guard AC).
- **D024's assert is per state-year:** E17-S14's first AC gives the Clerk the D024 roster through
  `pv/status.py`. `assert_roster_covers_facts` then needs at least one Clerk `pv_votes` row for every `popular_vote` roster state in every year the Clerk loaded
  (`pv/status.py:387`, `:433–441`).
- In-scope years come from the rows a source loaded, as MIT's do (`mit/pipeline.py:151`). So D024
  alone misses a missing year, and S15 alone misses a missing state.
- From 1920 on every state held a popular vote (§12.5; the absence catalog has nothing after
  1900). So, apart from an exempted state-year (1964 DC) and the interim partial load, every spine
  state-year from 1920 to 2024 has a Clerk row, and the Clerk is the highest-ranked source with a
  row. Neither view falls through to MIT, and `pv_redistributable` never falls through. (Until
  E17-S19, `pv_redistributable` serves MIT because the Clerk is seeded non-redistributable (14.7);
  that is the transition, not fall-through.)

**A total with no spine-candidate line** (an unpledged or divided slate, or a transcription gap).
`pv_votes` holds spine-candidate rows only, with `candidate` non-null (`pv/schema.py:36–64`), and
there is no row for a total alone. A state-year where the Clerk prints a total but nothing mapped
to a spine candidate has zero Clerk rows. D024 check 1 then **raises**: the build fails loudly
instead of falling through. The known cases still have spine lines, for example 1960 Mississippi
(Kennedy's and Nixon's lines, with the unpledged slate in Others) and 1948 Alabama (Thurmond's and
Dewey's). S5 (#741) rules each mapping, and a mapping that left a state-year with no spine line
would surface at load.

**Exemptions.** The case where the Clerk prints no figure at all is 1964 DC (§12.2, #739). To pass
D024 check 1 it needs an exemption mechanism, which is S3's or S14's to design. Any exemption makes
that state-year fall through on `pv_preferred` (to UCSB for 1964). It can never fall through on
`pv_redistributable`, because no other redistributable source reaches before 1976
(`pv/source.py:59`). **Rule: exemptions only before 1976.** A 1976–2024 exemption would reopen
fall-through to MIT on the public surface. INFERRED from §11, not re-read state by state: the Clerk
prints every state from 1976 on.

**Per-row `source` on the public surface.** It is already there. `source` is in `EC_PV_COLUMNS`
(`join.py:136`), projected by `DATA_COLUMNS` (`snapshot_schema.py:129`), and served per row
(`api/models.py:506–513`, whose description names 'MIT' as the example; `ba` rewords it in S19). So
if fall-through ever happened, the row would show its source anyway. **Recommendation:** build none
of D137 (7)'s disclosure machinery. Make S19's generalized `assert_redistributable_only`
(`snapshot.py:337–364`) refuse any source other than the Clerk, which is the "build refuses" branch
E17-S19's first AC names. The window then stays unmixed, with one provenance pair (OQ1,
`backlog-pv-clerk.md`'s open questions for the owner).

**The interim UCSB fall-through.** S14 may load a partial Clerk set: 1976–2024 first, earlier eras
in progress (E17-S14's implementation notes, and the spec's "Keep main green" ordering note).
Until those eras arrive, `pv_preferred` gives 1920–1972 state-years to UCSB, the only source with rows there. Sources still don't mix
inside a state-year, so this meets D137 (1). `pv_redistributable` has nothing before 1976, as
today.

### 14.7 Transition states: keeping `main` green from S14

If S14 registered the Clerk as redistributable and rank 1, `pv_redistributable` and the snapshot
would serve the Clerk's 1976–2024 figures ahead of S17's publication gate, S16's floor and S19's
provenance. Five MIT-literal checks would also fail or change meaning:
- `snapshot.py:358` and `hybrid.py:1616` refuse any non-MIT source on the redistributable surface.
- `snapshot.py:333–334` reads MIT's license as the popular-vote license, and `snapshot.py:1625`
  stamps `source=SOURCE_MIT`.
- `pv/overlap.py:504` reads `pv_redistributable` as "MIT" and would start comparing the Clerk with
  UCSB. D137 (4) says that comparison sits below D051's thresholds and is reported, not gated.

Options:
- **(a) Recommended.** S14 seeds the Clerk at rank 1 with `redistributable=false`.
  - `pv_redistributable`, the snapshot and the API stay exactly as they are (MIT-only), so every
    MIT-literal check keeps passing with its present meaning (the overlap gates move to raw rows in
    E17-S15).
  - `pv_preferred` and `hybrid_preferred` (analysis) switch to the Clerk at once, which is what
    E17-S14's `test_hybrid_views.py` AC needs to test.
  - S15 re-points the gates to raw Clerk and MIT rows, independent of the flag.
  - S16 moves the floor; it passes trivially while the public view is MIT-only.
  - **S19**, which lands after S16 and S17, sets the Clerk to `true` in the same PR that
    generalizes `snapshot.py:334`, `:358`, `:1625` and `hybrid.py:1616`, and adds the rank-prefix
    invariant (14.3). This fits OQ1's single cutover.
  - Costs: (1) `redistributable` briefly means "published", not only "licensed", for one row. The
    seed's comment and S19's AC should say so. (2) The rank-prefix invariant is broken until S19,
    so S14 runs `assert_db_pv_matches_ec` over both views (`join.py:289` checks only
    `pv_preferred`).
- **(b)** S14 and S15 land together, with the guards generalized in S14. This puts Clerk figures on
  the public surface with MIT's provenance label, or makes the snapshot refuse to build on `main`
  until S19. It is also one large PR across three architect triggers. Rejected.
- **(c)** A separate `published` column on `pv_source`. It names the staging state honestly, but
  adds DDL and a second switch next to `redistributable` for a state that lasts a few stories.
  Rejected as the simpler (a) covers it; it is the fallback if the owner rejects (a)'s temporary
  reuse of the flag.

### 14.8 Impact list

| File | What changes | Story |
|---|---|---|
| `pv/views.py:71–113` | Both builders give each (year, state) one source (14.1); docstrings `:1–34`, `:72–78`, `:90–104` | S14 |
| `pv/views.py:147–203` | `assert_single_row_per_key` unchanged; new state-year assert; `resolve_preferred` at state-year grain; an oracle for redistributable | S14 |
| `pv/source.py:118–137` | `PV_SOURCE_ROWS` gains the Clerk (rank 1, `redistributable=false` per 14.7(a)); MIT 2, UCSB 3; license string with `ba`; docstrings `:1–22` | S14 (flag set in S19) |
| `pv/source.py:213–233` | `assert_pv_source_shape`: duplicate-rank refusal unchanged; rank-prefix invariant added | S19 |
| `pv/source.py:39–59`, `:151–188` | `MIT_PV_YEAR_MIN` re-described as MIT-scoped; Clerk bounds; public-floor alias; `assert_mit_year_floor` split | S15 (bounds), S16 (split, floor) |
| `pv/load.py:224–230`, `:263–264` | Docstrings ("two rows", "MIT-preferred"); view creation `:275–286` unchanged in mechanism | S14 |
| `pv/__init__.py:56–63` | "MIT-preferred single row per key" → per state-year | S14 |
| `pv/status.py:305`, `:374` | Unchanged; the Clerk roster uses them, and they carry 14.6's per-state-year guard | S14 |
| `pv/overlap.py:27`, `:339–340`, `:477–505` | `read_overlap_frames` reads raw Clerk and MIT rows, not `pv_redistributable`; MIT-vs-UCSB gate retired | S15 |
| `join.py:185–247` | `build_ec_pv_join_sql` unchanged | none |
| `join.py:264–265`, `:289` | Anti-join over both resolved views (14.3, 14.7) | S14 |
| `hybrid.py:283–289`, `:773–805`, `:1376` | `_resolved_party` and the SQL `min` skip the Clerk's rows (D139 (4)); "per key" wording → per state-year | S14 |
| `party_check.py` sibling (new, top level) | The Clerk heading map and its build-time check against `nominating_party` (D139 (4)) | S5 (policy), S9–S13 (entries), S14 (check) |
| `hybrid.py:389`, `:1358–1360` | Optional constancy check on the state total (14.4) | S14 |
| `hybrid.py:468–469`, `:498–513` | Gate 3 → Clerk vs MIT, staying on `MIT_PV_YEAR_MIN` | S15 |
| `hybrid.py:554–583`, `:1172–1193`, `:1337–1342` | Agree-or-raise kept with the Clerk as a third roster; the scoped-roster SQL is unchanged | none (S14 tests it) |
| `hybrid.py:1586–1622` | `assert_redistributable_only_source`: MIT literal → Clerk | S19 |
| `snapshot.py:326–364`, `:1625–1626` | License, redistributable-only guard and `meta.source` → Clerk | S19 |
| `snapshot.py:483–505`, `:551`, `:618–679`, `:1041–1069`, `:1564–1571`, `:2028–2035` | Pre-window guards, modern-years status, floor call, era split → new floor | S16 |
| `snapshot_schema.py:118–133` | `source` already projected; whether `party` stays (14.3) | S19 |
| `party_check.py:85`, `:104–106`, `:125` | **Unchanged**: filters `source = 'MIT'` on raw `pv_votes`, MIT-scoped (D137 (5)) | none |
| `warehouse.py:186–189`, `run_warehouse` | View order unchanged; `run_clerk_pipeline` called; `sources_loaded` tag (`:83`, `:318`) gains the Clerk | S14 |
| `api/models.py:506–513` | `source` description's 'MIT' example, via `ba` | S19 |
| `docs/pv-coverage.md:32–43`, `:397–421` | Pre-1976 NULL row and the 1976 seam caveat move to the new floor and the Clerk/UCSB seam | S16 |
| `src/usvote/CLAUDE.md`, `src/usvote/pv/CLAUDE.md` | Resolution described per state-year | S14 (its `CLAUDE.md` AC) |

Tests that pin rank values or the old grain:

| Test | Pin | Story |
|---|---|---|
| `tests/unit/test_pv_source.py:86`, `:92`, `:103` | MIT rank 1, UCSB rank 2, ranks unique | S14 |
| `tests/unit/test_pv_source.py:133–144` | Duplicate rank refused (still valid) | none |
| `tests/unit/test_pv_views.py:51–57`, `:71–79` | SQL ends `ORDER BY v.year, v.state, v.candidate, s.precedence_rank` | S14 |
| `tests/unit/test_pv_views.py:126–142` | Per-key oracle fixture | S14 |
| `tests/unit/test_pv_load.py:379–380` | Seeded sources = {MIT, UCSB}; two rows | S14 |
| `tests/unit/test_pv_source.py:80` | `len(frame) == 2` (the seed row count) | S14 |
| `tests/unit/test_hybrid.py:2482–2493` | SQL party resolution pinned as `min(party COLLATE "C")` | S14 |
| `tests/integration/test_pv_union.py:107`, `:128–148` | `n_src == 2`; per-key outcomes | S14 |
| `tests/integration/test_hybrid_views.py:175–293` | Its UCSB state has no MIT row (`:239–243`), so it still holds per state-year; S14 adds a Clerk source (its `test_hybrid_views.py` AC) | S14 |
| `tests/unit/test_snapshot.py:612–625` | `MIT_PV_YEAR_MIN == 1976` guards the window | S16 |
| `tests/unit/test_pv_overlap.py`; `tests/unit/test_hybrid.py:3367–3449` | MIT-vs-UCSB gates | S15 |
| `tests/unit/test_warehouse.py:154`, `:322` | `sources_loaded` sets | S14 |
| `tests/unit/test_mit_validate.py:25–28` | MIT-scoped; unchanged | none |

### 14.9 Migration

**Views: `CREATE OR REPLACE`, no `DROP … CASCADE`.**
- `DBC.create_view(replace=True)` emits `CREATE OR REPLACE VIEW`, which needs the same column
  names, order and types, and leaves dependent views intact (`db.py:240–250`). The new bodies
  select the same `SHARED_PV_COLUMNS` from `v.*` (14.1), so the columns don't change.
- `ec_pv_*` read the PV views by column (`join.py:229`, `p.source, p.party, …`), and `hybrid_*`
  read `ec_pv_*` (`hybrid.py:1330–1383`, over `{src}`). With the output columns unchanged, nothing
  downstream needs recreating.
- `rebuild_views` keeps owning the order (`warehouse.py:186–189`). If S14's builder ever changed an
  output column, that would become a `DROP … CASCADE` migration owned by `rebuild_views`
  (E17-S14's implementation notes). This design doesn't.

**`pv_source`: no DDL change** under 14.5's choice. Only the seed rows change. INFERRED from the
facts in 14.5: a warehouse built before S14 gets the new rows on its next `replace=True` build, and
a bare `rebuild_views` against an existing warehouse already raises on the re-seed
(`pv/load.py:235–237`). That last point is at odds with `warehouse.py:167–169`, which calls the
chain idempotent. The mismatch predates this design; it is noted here, not fixed.

### 14.10 Options put to the owner

1. **Grain.** (A) Per (year, state) for both views, `pv_redistributable` defined independently.
   **Recommended.** (B) Keep per-candidate plus a guard; rejected, because it can't stop
   within-state mixing where the top source lacks a candidate (1948 Alabama).
2. **"Any row".** (A) Any `pv_votes` row. **Recommended.** (B) A `popular_vote` roster row.
3. **Ranks.** (A) Clerk 1, MIT 2, UCSB 3, contiguous. **Recommended.** (B) Gapped.
4. **Clerk `party`.** (i) NULL, heading as a row note. **Recommended.** (ii) The printed heading.
   (iii) A copy of the D077 code.
5. **Denominator.** D017's rule unchanged and enforced per state-year; 1920 to #739.
   **Recommended** (no real alternative).
6. **Floor.** (A) Hand-set constants (MIT pair, Clerk pair, public-floor alias). **Recommended.**
   (B) `year_min` column on `pv_source`.
7. **Fall-through.** (A) Fall-through to MIT impossible by construction, and none on
   `pv_redistributable` (D024 per state-year + S15 per year); pre-1976 UCSB fall-through on
   `pv_preferred` only;
   exemptions only before 1976; S19 refuses any non-Clerk source; no D137 (7) machinery.
   **Recommended.** (B) Allow it and build per-state-year disclosure.
8. **Transition.** (a) Clerk seeded non-redistributable until S19. **Recommended.** (b) S14+S15
   together. (c) A `published` column.
9. **Migration.** `CREATE OR REPLACE` views; re-seed `pv_source`. **Recommended.**
10. **Roster.** Keep agree-or-raise across the three sources. **Recommended.** Alternative: follow
    the assigned source.

The D-entry lists "Amends (when D137 takes effect): D017 (§2's per-candidate resolution grain,
and §4's MIT-only public series)". It adds D048
only if 6(B) is chosen. If the owner rejects every option on a fork, §14 goes back to a fresh
architect pass.

### 14.11 Limits

- The design was read from the code, not run. Nothing was built against a warehouse. The three
  INFERRED points are: every build starting from a fresh schema (14.5, 14.9), `rebuild_views` not
  being idempotent on an existing warehouse (14.9), and Clerk coverage of every state from 1976 on
  (14.6).
- "Fall-through to MIT is impossible" assumes S14 gives the Clerk the D024 roster, as its first
  AC states, and that S3's 1964 DC mechanism stays before 1976. If either changes, 14.6's argument
  has to be re-made.
- Slate mappings (S5, #741) and 1920's denominator (S3, #739) are taken as given inputs. A mapping
  that leaves a state-year with no spine line makes the build fail, by design (14.6). It is not a
  case this design resolves.
- Names (the Clerk's source code, constant names, the new assert's name) are left to S14, S15, S16
  and S19, with `ba` where the name is published.
