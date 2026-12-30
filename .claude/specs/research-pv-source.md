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
  and MIT, not by a row-wise check; a row shift that MIT reproduced would go unseen (§11.5). The
  committed 1976–1996 editions (#766, #807, #808, #833) are checked row-wise as well: every row is
  added up against its printed total (`python -m usvote.clerk check`), and the two that do not
  add up as printed, 1976 Colorado's (one under its cells) and the 1976 TOTAL row's, which
  carries it into the national sum, are `printed_mismatch` constants (D150 (5)).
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
(`compare`, `linediff`, `render`; its `checksum` was replaced by the package's validator,
`python -m usvote.clerk check`, in #786) and `.claude/skills/clerk-crosscheck/SKILL.md`, which
holds the steps between the commands. It implements the national-table reading used for the scanned
editions: all three Clerk figures come from the national table, so it does not reproduce the text
editions (2000–2024), whose nominee figures came from the candidate lists (§11.5), nor add a fusion
line the candidate list labels as a nominee's where the table prints party columns (#752; the skill
stops for the owner then). `compare` applies §11.3's rule on the MIT side through the package's own
MIT path (`transform_mit` → `reconcile_mit`), so the nominees come from the D020 name map rather than
a list. Run on #730's 1976 and 1992 hand tables before #786, it reproduced §11.4's counts and
discrepant states (48 of 51; 47 of 51); the tool now reads only whole editions in the package's
format. Rerun on the 1976 and 1980 editions #766 committed (2026-12-19), it reproduces §11.4's
counts and discrepant states (48 of 51; 50 of 51). Rerun on the 1984 and 1988 editions #807
committed (2026-12-27), it reproduces them again (50 of 51, New York; 49 of 51, New Mexico
and New York). Rerun on the 1992 edition #808 committed (2026-12-27), it reproduces them again
(47 of 51: Florida, New York, Virginia and Wisconsin). Rerun on the 1996 edition #833
committed (2026-12-29), it reproduces them again (51 of 51). #732 is its first user.

### 11.9 Lines printed apart from a nominee: each source's figure (#804)

For D149. Each figure is as the source prints it; read 2026-12-16. "—" means the source
prints no figure for the line on its own. FEC is the Federal Election Commission's
*Federal Elections* (PDF page, then printed folio): 2004 `fec.gov/documents/1627/2004pres.pdf`
p. 11 (35); 2012 `fec.gov/documents/1683/2012pres.pdf` p. 19 (36); 2016
`fec.gov/documents/1889/federalelections2016.pdf` p. 42 (37); 2020
`fec.gov/documents/4227/federalelections2020.pdf` p. 39 (34); 2024 official results
`fec.gov/documents/5644/2024presgeresults.pdf` pp. 3–8, which print one figure per candidate
("Donald J. Trump (R, C)", "Kamala D. Harris (D, DFL, DNL, WF)"); 1984
`fec.gov/documents/1548/federalelections84.pdf` p. 15 (10); 1988
`fec.gov/documents/1550/federalelections88.pdf` p. 17 (10); 1992
`fec.gov/documents/1552/federalelections92.pdf` p. 29 (24). FEC lists each line under the
nominee's name: 2004–2020 repeat the name on the line; 1984–1992 print it once, with each line
beneath it and a "Combined Parties" total. NY canvass is the New York State Board of Canvassers' Statement of Canvass on the
state's Certificate of Ascertainment (`archives.gov/files/electoral-college/<year>/ascertainment-new-york.pdf`;
2012 pp. 2–3, 2016 pp. 3–4, 2020 pp. 5–6, 2024 pp. 3–4), which prints the votes on each line for
one slate of electors and no nominee's name; no 2004 certificate was found at that address, and
the State Board of Elections' results site was not reachable by the fetch used. MIT is
`1976-2024-president.csv`; for 2020 and 2024 it prints one row per nominee, which equals the
Clerk's cell plus its lines.

| Year | Line (nominee) | Clerk (where) | MIT | FEC | NY canvass |
|---|---|---|---|---|---|
| 2004 | Conservative (Bush) | 155,574 (note 24, p. 64; candidate list p. 38) | 155,574 | 155,574 | — |
| 2004 | Working Families (Kerry) | 133,525 (same) | 133,525 | 133,525 | — |
| 2012 | Conservative (Romney) | 262,035 (note 28, p. 72; candidate list p. 43) | 262,035 | 262,371 | 256,171 |
| 2012 | Working Families (Obama) | 147,643 (same) | 147,643 | 148,119 | 141,056 |
| 2016 | Conservative (Trump) | 292,392 (candidate list p. 52) | 292,392 | 292,392 | 288,873 |
| 2016 | Working Families (Clinton) | 140,041 (same) | 140,041 | 140,043 | 138,843 |
| 2016 | Women's Equality (Clinton) | 36,294 (same) | 36,294 | 36,292 | 35,706 |
| 2020 | Conservative (Trump) | 295,657 (candidate list p. 49) | in 3,244,798 | 296,335 | 295,657 |
| 2020 | Working Families (Biden) | 386,010 (same) | in 5,230,985 | 386,613 | 386,010 |
| 2024 | Conservative (Trump) | 321,733 (candidate list p. 48) | in 3,578,899 | — (3,578,899 in all) | 321,733 |
| 2024 | Working Families (Harris) | 277,820 (same) | in 4,619,195 | — (4,619,195 in all) | 277,820 |
| 1980 | Conservative (none named) | 256,131 (elector block p. 41) | 256,131, Reagan | no publication | — |
| 1984 | Conservative (Reagan) | 288,244 (p. 38) | 288,244 | 288,244 | — |
| 1984 | Liberal (Mondale) | 118,324 (p. 38) | 118,324 | 118,324 | — |
| 1988 | Conservative (Bush) | 243,457 (p. 34) | 243,457 | 243,457 | — |
| 1988 | Liberal (Dukakis) | 92,395 (p. 34) | 92,395 | 92,395 | — |
| 1992 | Conservative (Bush) | 177,000 (p. 52) | 177,000 | 177,000 | — |
| 1992 | Right-To-Life (Bush) | 127,959 (p. 52) | 127,959 | 127,959 | — |
| 1992 | Liberal (Clinton) | 97,556 (p. 52) | 97,556 | 97,556 | — |

The 1980–1992 Clerk pages are the editions' New York presidential-elector blocks (page index),
which print party labels only; which national-table cell holds each line is E17-S10's (#766).
1980's Liberal (467,801) and Right-to-Life (24,159) lines have no official record naming a
candidate; MIT gives them to Anderson and McCormack, neither a spine candidate. The 1992 page
prints each figure one line below its label (its Senate block too), and the 1988 page drifts
less; the 1988 and 1992 figures here are read in order, as FEC and MIT pair them. The NY canvass
gives 2012's and 2016's lines figures of its own; the FEC gives its own to 2012's lines, 2016's
Working Families and Women's Equality lines, and 2020's lines; neither says why.

**Maryland 2016.** The Clerk's candidate list (p. 29) prints "Write-in (Republican)" 259 and
"Write-in (Democratic)" 78 inside the Write-in cell. The Maryland State Board of Elections'
official results (`elections.maryland.gov/elections/archive/2016/results/general/gen_results_2016_4_001-.html`)
print them by candidate: Republican, Paij Boring 53, Joann Breivogel 20, Jacqueline Gates 36,
Stephen McCarthy 97, Janet L. Reid 53; Democratic, Paul Adams 44, Cathy Johnson Pendleton 17,
Doug Terry 1, Mary E. Thomas 16. Its 2016 candidate list records each as a filed write-in
candidate of that party. Trump and Clinton appear on their ballot lines only (943,169;
1,677,928). FEC (p. 37 (32)) lists the same nine by name. MIT gives the 259 to Trump and the
78 to Clinton.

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
  - **1920 p. 3, a footnote:** "Statistics not furnished by State authorities". #727 did not
    identify its referent; §18 (#735) located it on the Georgia heading, and the page does not say
    which of Georgia's lines it covers.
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
(UCSB) was opened. A second reading of each figure from the edition's state sections confirmed 1,598
of the 1,721 figures long enough to test (all of 1920's); the other 123 pass every checksum that
covers them and are listed for a manual check (#735, §18: 74 of the 75 named figures confirmed from
the state sections, 1972 Florida's Democratic figure unresolved and ruled by the owner, and 1932's
48 totals re-read from the same national-table cell). The UCSB corpus is local only (D022, D030).
What is published here follows `research-pv-overlap.md` §2's test (*does this figure let a reader
reconstruct an individual record they would otherwise have to get from UCSB?*): rates, margins and
kind codes. A kind code can show that a UCSB figure equals a Clerk figure, or a sum or difference of
Clerk figures; the owner ruled on 2026-12-06 that §2's carve-out for equality with a public value
covers those, since every Clerk figure is public.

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
  figures (p. 51). In 1972, Florida's candidate list prints Democratic 2,718,117 where its
  recapitulation and the national table print 718,117 (p. 10; §18.2). For the states that differ
  from UCSB in 1948–1972, the national-table total also appears in 41 of the 62 states' own
  recapitulations; the other 21 could not be read by OCR and are on the manual-check list (all 21
  agree, §18).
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
  list (#735). §18 records the check: 74 of the 75 named figures confirmed from the state
  sections and one unresolved (owner-ruled), 1932's 48 totals re-read from the same cell, and
  every recapitulation agrees.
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

## 15. What a Clerk figure means in the record: its measure, each edition's denominator, and 1920's (#739, D-c)

**Date:** 2026-12-09 · **Issue:** #739 (E17-S3) · **Settles:** D137's open question D-c, on the
owner's ruling (recorded as a new D-entry) · **Author:** the `architect` agent; the owner rules

**Question.** D137 (3) says every Clerk edition shows "the highest vote for presidential electors"
of each party, which is not the same measure as D018's `candidate_votes`. It also says that where an
edition prints a state total, that total is D017's denominator, "with its definition (which ballots
it counts) recorded per edition" (`decisions.md:8628–8634`). This section answers four questions.
Where does that measure qualifier live? Where does each edition's denominator definition live, and
is it served? What is 1920's denominator, given that the 1920 edition prints no state total and
`state_total_votes` is `NOT NULL`? How is 1964 District of Columbia handled, given that the District
voted but the edition prints no figure for it? This is design only and proposes no code. Points
worked out rather than read from the tree are marked INFERRED.

### 15.0 Verdict

Numbered as the forks in 15.7. **Owner ruling (2026-12-09, D140):** all six as recommended; D017 is
clarified, not amended (D140 (5)).

1. **Measure qualifier.** It belongs to the edition. Each edition's heading goes, quoted, into the
   transcription's per-edition metadata (E17-S8). On the public surface it goes in field text, not
   in a column. No `pv_votes` column, no `pv_source` column, and no change to `EC_PV_COLUMNS` or
   `DATA_COLUMNS`.
2. **Denominator definition.** Each edition's own wording, quoted with its page, goes in the same
   per-edition metadata, with a closed kind, `printed` or `derived`. A row that departs from its
   edition's wording is a correction constant (E17-S8's mechanism), not a second definition. It is
   not served as data. One published table of the definitions is linked from the field text.
3. **1920's denominator.** Option **(a1)**: each state's total is the sum of every popular-vote cell
   the 1920 national table prints in that state's row, recorded as kind `derived`. It is not the
   re-sum D017 forbids (15.3). It amends D018's "carried verbatim".
4. **1964 DC mechanism.** The Clerk's roster keeps the District as `popular_vote`. A cited,
   Clerk-scoped set of "(year, state) the edition prints no figure for" in `usvote/clerk/` exempts
   that state-year from D024 check 1, and only before 1976. This amends D024.
5. **1964 DC on `pv_preferred`.** Keep D139 (7): it falls through to UCSB on the analysis view. The
   gap holds on `pv_redistributable`, `hybrid_redistributable`, the snapshot and the API.
6. **1964 DC evidence.** The owner eye-checks the 1964 edition for a District section before
   E17-S11. Today's evidence for "no District section" is OCR only.

### 15.1 The measure qualifier

**What the editions print.** Every edition from 1920 to 1972 says in its heading what the figure is.
The 1920–1940 editions say "Showing the Highest Vote for Presidential Elector of Each Political
Party", and the 1944–1972 editions say "Showing the highest vote for presidential electors"
(`research-pv-source.md:566–568`). D137 (3) extends this to every edition
(`decisions.md:8628–8630`). §11 does not record the heading wording of the 1976–2024 editions, so
the claim for those years rests on D137 (3), not on a reading recorded in §11 (15.8).

**Is the measure Clerk-specific?** No, not for 1976–2016. D137 records that MIT compiled 1976–2016
from these same reports (`decisions.md:8589–8590`). For those years, MIT's `candidatevotes` are
therefore the Clerk's highest-elector figures under another name. That is INFERRED from D137's
statement; MIT's own documentation was not re-read here. For 2020, MIT's figures come from state
canvasses (`decisions.md:8620–8621`); for 2024 MIT states no source (`research-pv-source.md:424`).
UCSB states no source (`research-pv-source.md:712–713`). So the measure follows the (source, year)
pair, not the source alone.

**Row, edition or source?** The qualifier is stated once per edition, and its wording changes
between editions (1940 to 1944). No edition states it per row. What does vary per row is which
printed lines make up a candidate's figure: fusion, slates, split lines. That is E17-S5's ruling,
carried in the transcription's column-to-candidate mapping (D139 (4), `decisions.md:8835–8837`),
with candidate-level facts carried as notes (D137 (8), `decisions.md:8682–8684`). **The qualifier
and S5's mapping are two fields, not one.** The qualifier says what one printed figure is. The
mapping says which printed figures were added up for a candidate. Merging them would put an
edition-level constant on every row.

**Options.**

- **(A) Per edition, in the transcription metadata, and in field text. Recommended.** E17-S8's
  per-edition metadata AC holds the heading quoted verbatim, with its page. On the public surface,
  every row from 1920 to 2024 is the Clerk's after E17-S19, because S19's guard refuses any other
  source (D139 (7), `decisions.md:8858–8863`). The qualifier is then constant over the whole served
  popular-vote window, and a constant belongs in the field's description. Here those are
  `EcPvRow.popular_votes` (`api/models.py:525–537`) and `NationalSummaryRow.national_pv_votes`
  (`api/models.py:740–752`), reworded through `ba` (15.6). Schema consequence: none.
  `SHARED_PV_COLUMNS` (`pv/schema.py:36–45`), `EC_PV_COLUMNS` (`join.py:126–150`) and `DATA_COLUMNS`
  (`snapshot_schema.py:118–160`) are unchanged. `SNAPSHOT_SCHEMA_VERSION` (`snapshot_schema.py:63`)
  is bumped by S19 for D137 (6)'s reasons (`decisions.md:8666–8677`), and this adds nothing to that
  bump. S19's served-column AC records that no column is added (D140 (1)).
- **(B) A per-source attribute on `pv_source`.** A text column beside `source`, `precedence_rank`,
  `redistributable` and `license` (`pv/source.py:105–110`). Rejected for three reasons. It would
  describe MIT as a different measure, which is untrue for 1976–2016 (above). It is per source,
  while the wording is per edition. And no view projects `pv_source` text to a reader, so it would
  still need the field text of (A). It also contradicts D139 (9), "`pv_source` takes no DDL change"
  (`decisions.md:8872–8873`).
- **(C) A per-row column on `pv_votes`.** The full chain:
  1. `SHARED_PV_COLUMNS` gains a trailing column (`pv/schema.py:36–45`) and the DDL gains it
     (`pv/schema.py:126–142`).
  2. `assert_pv_shape` requires the exact column list (`pv/schema.py:164–168`), so **every**
     source's transform must emit it, MIT and UCSB included. Neither can state the value from its
     own data. That is a D018 amendment.
  3. The resolution views output `SHARED_PV_COLUMNS` (§14.1), so they gain a trailing column, which
     `CREATE OR REPLACE VIEW` allows only at the end.
  4. `EC_PV_COLUMNS` gets an append (`join.py:114–119`, `:126–150`).
  5. `DATA_COLUMNS` gets an explicit append (D047 §3; `snapshot_schema.py:118–160`).
  6. `SNAPSHOT_SCHEMA_VERSION` is bumped (folded into S19's cutover).
  7. A new `EcPvRow` field and its text go through `ba`.

Rejected. The value is constant per (source, year), so it would denormalize an edition-level fact
onto every candidate row. D024 rejected that same shape for a (year, state) fact
(`decisions.md:969–972`). It would also serve one value on every row of the window.
- **Never `reliability`.** `reliability` is D018's closed enum `exact`/`estimated`/`unreliable`
  (`pv/schema.py:74–77`, `:121–125`; `decisions.md:536`), and the glossary's *Popular-vote
  reliability tag* is a separate term whose meaning is still with the owner
  (`docs/glossary.md:2094–2106`). Neither the qualifier nor 15.3's derived-total marker goes there.
  Which `reliability` value the Clerk's rows carry is E17-S14's to set, and its field text is
  flagged in 15.6.

### 15.2 Each edition's denominator definition

**What the editions print.** From §12.2 (`research-pv-source.md:575–579`, `:617–620`):

- Every national table except 1920's has a state-total column. From 1944, each state section ends
  with a recapitulation whose "Presidential electors" row carries a total.
- The 1952 and 1960 tables say that blank and void ballots are "excluded from all totals".
- The 1932 New York figure is "Void and scattering", and it is counted.
- From 1960 there are separate Write-in, Scattering and Blank-and-void columns. Earlier tables fold
  write-ins and scattering into Others or a Scattering column.
- In 1960 New York, the row total includes its blank-and-void figure, 88,996, while the table's note
  excludes blank and void from all totals and the printed national total excludes it. Florida's 1960
  row total is 4 more than its two printed figures (`research-pv-source.md:714–716`).
- Where a row total is printed, the seven editions read in full came out exact on every row total,
  apart from those two 1960 places (`research-pv-source.md:628–632`). INFERRED from that: in those
  editions the printed state total equals the sum of the row's printed vote cells, other than any
  column the edition excludes from totals (1952 and 1960 say so in a note: blank and void, "excluded
  from all totals"). §12 does not record whether the 1968 and 1972 totals count their separate
  Blank-and-void column (`research-pv-source.md:618–621`); E17-S11's transcription records it in
  each edition's metadata.

**Where it lives. Recommended:** in E17-S8's per-edition metadata, the same record as 15.1. Per
edition it holds:

- the edition's own wording on what its totals count, quoted verbatim with its page and note number
  (for example, 1952 and 1960 "excluded from all totals"), or a statement that the edition prints
  none;
- a closed **kind**: `printed` (the edition prints a state total, the figure is carried as printed)
  or `derived` (the edition prints none, and the total is computed by a stated rule). Only 1920 is
  `derived` under 15.3's recommendation;
- for `derived`, the rule in one sentence (15.3).

A printed row that departs from its edition's own note (1960 New York), or whose printed total
differs from the sum of its printed figures (1960 Florida), is **not** a second definition; it is
handled by S8's correction constant, which names the cell and the printing it follows (D137 (2),
`decisions.md:8623–8627`; E17-S8's correction-mechanism AC). A state-specific printed note, such as
1932 New York's "Void and scattering", is quoted against that state-year in the same metadata.

**The transform reads the kind, and fails on a mismatch.** INFERRED design for E17-S14: the Clerk
transform refuses to derive a total for an edition of kind `printed`, and refuses a blank total cell
in a `printed` edition's row that prints at least one popular-vote figure. A row that prints no
popular-vote figure, in either kind of edition, yields no rows, and 15.4's set governs it.
Corrections (D137 (2)) apply to the transcribed cells before this dispatch: a corrected cell counts
as printed, and a corrected total is the constant's stated figure, not a derivation. A derived
figure therefore cannot slip into a printing edition, and an edition cannot be relabeled without a
reviewed metadata edit.

**Served or not.**

- **(A) Not served as data. Recommended.** The definitions are published as one table (edition,
  wording quoted, page, kind), on a docs page E17-S19 names. `EcPvRow.state_popular_total`
  (`api/models.py:539–557`) and `NationalSummaryRow.national_pv_denominator`
  (`api/models.py:756–767`) link to it through `ba`. No schema change.
- **(B) Served as a coded per-row column**, for example `state_total_basis` in {`printed`,
  `derived`}, derived in-process by the snapshot from an in-repo catalog, the way `pv_status` is
  (`snapshot_schema.py:134–142`). The catalog could not live in `usvote/clerk/`, because
  `snapshot.py` is a top-level module and may not import a source subpackage (root `CLAUDE.md`,
  *Cross-cutting invariants*, Layering). It would sit under `usvote/pv/` or at the top level. Cost:
  an `EC_PV_COLUMNS` and `DATA_COLUMNS` append, a published field, and a schema-version line. This
  is the fallback if `ba` at S19/S20 needs a machine-readable per-year marker, for example so the
  dashboard can footnote 1920 without writing the year as a literal.
- **(C) A per-row column on `pv_votes`.** Rejected for 15.1 (C)'s reasons.

Under (A), a surface sentence that names 1920 carries the year as a literal. That is a small second
source of truth, and it is the trade (B) removes.

### 15.3 1920's denominator

**Facts.**

- The 1920 edition prints no state total anywhere. Its national table has no state-total column, and
  before 1944 the state sections print party lines without one (`research-pv-source.md:575–578`).
- The national table's columns are candidates (`research-pv-source.md:569–571`). It prints at least
  Harding, Cox, Debs and Watkins: §12.2 names the Debs and Watkins cells for Florida. The full
  column list, and whether 1920 has an Others or Scattering column, is E17-S13's transcription
  (15.8).
- The table prints column totals and ends with a national total (`research-pv-source.md:562–563`,
  `:628–629`), and every 1920 column summed to its printed total (`:627–631`).
- 1920 Florida's state section prints "Republican and White Republican (one candidate)" 44,853,
  "Republican" 37,409 and "Republican (White)" 10,118. The national table carries 44,853 for
  Harding. The state section prints Socialist 5,189 and Prohibitionist 5,124, and the national
  table's Debs and Watkins cells for Florida are empty (`research-pv-source.md:585–592`).
- `state_total_votes` is `NOT NULL` in the DDL (`pv/schema.py:134`) and in `REQUIRED_NON_NULL`
  (`pv/schema.py:57–64`), which `assert_pv_shape` enforces (`pv/schema.py:169–173`).

**The D017 question.** D017's rule is to "pin the margin denominator to each source's own provided
state-total column rather than re-summing candidate rows". Its stated reason is that re-summing
"would make margins sensitive to each source's minor-candidate coverage — D007 scopes candidates to
EC-getters" (`decisions.md:451–454`). D018 carries the total "verbatim" for the same reason
(`decisions.md:534`). Read that way:

- **(a3) is the re-sum D017 forbids.** It sums the loaded rows, which are D007-scoped.
- **(a1) is not.** It sums every popular-vote cell the edition prints, before any D007 filter, so
  the hazard D017 names does not arise. It does depart from the *letter* of D017 ("provided
  state-total column") and of D018 ("carried verbatim"). The owner rules whether that is a D017
  clarification (recommended reading) or an amendment (15.7, fork 3).
- **(a2) is not either**, but it reads the state section as a primary printing, which D137 (2)
  reserves for the second reading (`decisions.md:8623–8627`).

**Options.**

- **(a1) Sum of every popular-vote cell in the state's 1920 national-table row (its electoral-vote
  cells are not added). Recommended.**
  - It is arithmetic over figures the edition prints, not an estimate, so D005's "no fabricated
    values" (`decisions.md:96–99`) is met. It is recorded as kind `derived` through 15.2.
  - It reproduces, for 1920, the relation the printed row totals satisfy in the editions read in
    full (15.2, INFERRED).
  - Once the column checksums pass, its sum over states equals the sum of the 1920 national table's
    printed popular-vote column totals. That is an arithmetic identity, so the national denominator
    can be checked against printed figures.
  - It needs no de-duplication rule, because the national table prints one Harding figure for
    Florida.
  - Florida's total covers only the popular-vote cells the national table prints, so the state
    section's Socialist and Prohibitionist lines are not in it. The published definition says so. A
    correction in 1920 follows the national table, so Florida's empty Debs and Watkins cells stay
    empty (D140 (3)).
  - No schema change; `NOT NULL` holds.
  - D139 (5)'s one-total-per-state-year assert holds (`decisions.md:8851–8853`).
  - The D098 snapshot guard holds (`snapshot.py:592–614`).
  - `assert_totals_not_exceeded` holds by construction (`pv/validate.py:93–97`).
  - Cost: the glossary's "not a sum of the source's candidate figures" line for *State's total
    popular vote* (`docs/glossary.md:2526–2527`) and the matching API text (`api/models.py:544–546`)
    become untrue for 1920, and `ba` must reword them (15.6).
- **(a2) Sum of the state section's lines, with a de-duplication rule for split Republican lines.**
  For Florida, the two separate Republican lines sum to 47,527, not 44,853, so the rule is an
  interpretation the edition does not state. "White" Republican lines appear on further pages of the
  1920 edition (`research-pv-source.md:588–590`). It departs from D137 (2) and needs D018's
  amendment as (a1) does. Rejected: it adds an unstated rule and a second primary printing for no
  gain over (a1).
- **(a3) Sum of the loaded spine-candidate rows.** If Harding and Cox are 1920's only electoral-vote
  recipients (INFERRED, the spine was not read here), their `pv_share`s sum to 1.0. So `pv_share`
  becomes a two-party share under the national name. It also contradicts the published "includes
  votes for candidates who are not in this dataset" (`api/models.py:546–547`). It amends D017 and
  D018. Rejected.
- **(b) NULL, with `NOT NULL` relaxed for the Clerk's 1920 rows.**
  - Schema: the DDL loses `not null` on `state_total_votes`, and `REQUIRED_NON_NULL` becomes source-
    and year-aware. That puts knowledge of one source-year into the shared boundary guard
    (`pv/schema.py:57–64`, `:169–173`). D024 rejected relaxing a shipped shared constraint for one
    source's case (`decisions.md:969–972`).
  - Roll-up: every 1920 state's `max` is NULL, so the year's `sum(min_count=1)` is NULL
    (`hybrid.py:389–394`; SQL `:1358–1363`). `pv_share` is NULL (`hybrid.py:766`, SQL `:1422`),
    `hybrid_score` is NULL (`hybrid.py:871`), and the PV and hybrid winners, flips and margins are
    NULL. `national_pv_votes` stays real.
  - `assert_totals_not_exceeded` passes vacuously for 1920, because a comparison against NaN is
    false (`pv/validate.py:93–97`, INFERRED from pandas semantics).
  - The snapshot's null-together guard raises on every 1920 row (`snapshot.py:605–614`). D098 (b)
    says "`state_total_votes` and `candidate_votes` are null on the same rows"
    (`decisions.md:6657–6661`), so D098 (b) and the guard need a 1920 carve-out.
  - Rejected. It costs a shared-contract change and a D098 amendment, and it leaves the 1920 hybrid
    empty, while (a1) gives a figure derived from printed cells and labeled as derived.
- **(c) A different base for 1920 shares.**
  - (c1) The national base is the sum of the 1920 column totals, with state totals NULL. That is
    numerically (a1)'s national figure, with (b)'s costs on top. It also needs a second derivation
    of `national_pv_denominator` outside `roll_up_national`, which the project keeps single
    (`snapshot.py:878–880`). And the published "a year's values ... add up to that year's
    `national_pv_denominator`" (`api/models.py:552–553`) would fail for 1920.
  - (c2) A two-party base gives `pv_share` a second meaning for 1920, which would need a qualified
    term (`ba`'s note).
  - Rejected: (c1) is dominated by (a1), and (c2) changes what the published field means.
- **(d) UCSB's 1920 state totals beside the Clerk's candidate figures.** Two sources inside one
  state-year breaks D137 (1) (`decisions.md:8612–8617`) and D139 (1) and (5). On the public surface,
  a UCSB figure would be served as `state_popular_total`, which D022 and D030 forbid. Rejected.
- **(e) 1920 left out of the Clerk window (floor 1924).** On `pv_preferred`, 1920 falls through to
  UCSB, which D139 (7) allows before 1976 (`decisions.md:8863–8865`). On the public surface, 1920
  becomes a pre-window year. It amends D137 (5) (`decisions.md:8649–8652`), D137's 1920–2024 span,
  and D139 (6)'s Clerk pair (`decisions.md:8854–8857`). Rejected. The edition prints every candidate
  figure the project needs, and only the total is in question, which (a1) settles without moving the
  floor.

**Effects, per surface.** This assumes E17-S13, S14, S16 and S19 have landed: the Clerk is rank 1,
redistributable, and the floor is 1920 (1924 under (e)). Before S19, `hybrid_redistributable` and
the snapshot carry no 1920 popular vote (§14.7). D098 and the null-together guard belong to the
snapshot, so only the Snapshot / API column reports them. `pv_coverage` comes from the merged roster
on `hybrid_preferred` (`hybrid.py:586–640`), from the roster scoped to the view's sources on
`hybrid_redistributable` (`hybrid.py:1337–1342`), and from the in-repo catalog in the snapshot
(`docs/pv-coverage.md:32–36`).

| Option | `pv_preferred` / `hybrid_preferred` | `hybrid_redistributable` | Snapshot / API |
|---|---|---|---|
| a1 | `pv_share` real, base Σ(a1); `hybrid_score` real; `pv_coverage` 1.0 | Same values; `pv_coverage` 1.0 (Clerk roster) | `pv_share`, `hybrid_score` real; `pv_coverage` 1.0; D098 and guard **hold**; reader told: the edition prints no state total, and the total is the sum of the popular-vote figures its national table prints for the state |
| a2 | `pv_share` real, base Σ(state-section lines after the de-duplication rule); `hybrid_score` real; `pv_coverage` 1.0 | Same | Real; `pv_coverage` 1.0; D098 and guard **hold**; reader told: the sum of the state section's lines under the project's rule for split Republican lines |
| a3 | `pv_share` real, but the spine candidates sum to 1.0 (INFERRED: two candidates); `hybrid_score` real, on that share; `pv_coverage` 1.0 | Same | Same values; D098 and guard **hold**; reader told: a share of the votes for this dataset's candidates only, which contradicts the field's published text |
| b | `pv_share` NULL; `hybrid_score` NULL; winners, flips and margins NULL; `pv_coverage` 1.0 | Same | `pv_share`, `hybrid_score` NULL; `pv_coverage` 1.0; at-most-one-total **holds**, null-together **fails** (needs a D098 (b) amendment); reader told: votes shown, no state or national total and no share, because the edition prints no state total |
| c (c1) | `pv_share` real, base Σ column totals; `hybrid_score` real; `pv_coverage` 1.0 | Same | Real; state totals NULL, so null-together **fails** as in (b); "values add up to the national total" untrue for 1920; reader told: shares over the edition's national column totals, no state totals |
| d | Mixed sources inside each state-year: D139 (1)/(5) assert **fails** | UCSB total on the public view | D030 broken; the build must refuse it |
| e | 1920 from UCSB (fall-through): real values; `pv_coverage` 1.0 | No 1920 rows: `pv_share`, `hybrid_score` NULL; `pv_coverage` NULL (no Clerk roster year, `hybrid.py:604–606`, `:638–639`) | 1920 before the window: `pv_share`, `hybrid_score` NULL; `pv_coverage` 1.0 (catalog); D098 and guard **hold**; reader told: before the popular-vote window |

**A further 1920 case.** When this section was written, the 1920 p. 3 footnote, "Statistics not
furnished by State authorities", had no identified referent (#735; `research-pv-source.md:593–595`).
§18 (#735) later located it on the Georgia heading, whose national-table row prints both nominees'
figures, so the case below does not arise for it. As written: if it marks a state whose
national-table row prints no figure at all, that state-year has no Clerk row, and D024 check 1
raises (§14.6, `research-pv-source.md:1246–1253`). It would then need 15.4's mechanism. Under (a1),
a row with some empty cells is summed over the cells it prints.

### 15.4 1964 DC: the gap, the exemption mechanism, and the effect on both views

**Facts.** The 1964 national table lists the District with its 3 electoral votes and prints no
popular-vote figure for it (p. 53, every popular-vote cell empty). OCR of the edition finds no
District section. The District's popular vote is printed from 1968
(`research-pv-source.md:580–583`). The District held a popular vote in 1964, and the absence catalog
has no entry after 1900 (`research-pv-source.md:750–754`).

**The status stays `popular_vote`.** The District held an election. D024 §4 glosses `popular_vote`
as "held and recorded in `pv_votes`" (`decisions.md:981`), so this exemption amends that gloss for
listed pairs; the public field already describes the election, not the dataset
(`api/models.py:1235`). The public status is derived from the catalog (D048 §3,
`decisions.md:2442–2445`), and D137 (8) needs no 1920–1972 entry (`decisions.md:8682–8684`). This is
the 1860 New York shape: `popular_vote` with a null popular vote (`decisions.md:2437–2441`). The
difference is that it sits inside the window, so its reader-facing reason is "no figure in this
dataset", not "before the window".

**The mechanism (S3 rules it, S14 builds it).** D024 check 1 needs at least one Clerk row for every
`popular_vote` roster state in every year the Clerk loaded (`pv/status.py:387`, `:433–441`).
Options:

- **(A) Recommended.** The Clerk's roster marks the District `popular_vote`. A Clerk-scoped constant
  in `usvote/clerk/` lists the (year, state) pairs the edition prints no figure for, each with
  edition, page and a note, after the constant + test + `docs/corrections.md` pattern (filed in that
  file's non-correction section, as the absence catalog is). `assert_roster_covers_facts`
  (`pv/status.py:374–382`) gains a source-neutral parameter for such a set: check 1 skips those
  pairs, and **raises if a listed pair has rows**, so a stale entry is caught. The set refuses any
  year from 1976 on, which is D139 (7)'s rule (`decisions.md:8861`). `pv/status.py` stays free of
  `usvote` imports, because the set is passed in.
- **(B) A fourth `pv_status`.** Rejected. D024 §4 closes the enum at three values and rules out an
  `unknown` bucket (`decisions.md:981–986`). It would also make the warehouse roster disagree with
  the public, catalog-derived status.
- **(C) An entry in `pv/absences.py`.** Rejected. The catalog records elections with no popular
  vote. The District held one.
- **(D) Leave the District out of the Clerk's roster.** Rejected. The roster is complete by design
  (D024 §3, `decisions.md:976–980`).

**Effect on both views and the snapshot.**

- **`pv_preferred` / `hybrid_preferred`.** The Clerk has no row for (1964, DC), so under "any row"
  (D139 (2), `decisions.md:8825–8826`) the state-year goes to UCSB where UCSB is loaded, as D139 (7)
  states (`decisions.md:8863–8865`). 1964's national denominator includes UCSB's District total.
  `pv_coverage` is 1.0, and `_resolve_roster` agrees, because both rosters that reach 1964, the
  Clerk's and UCSB's, say `popular_vote`.
- **`pv_redistributable` / `hybrid_redistributable` (from S19).** No District rows. The District's
  electoral votes stay in `ec_denominator`, while the 1964 `national_pv_denominator` is the sum of
  the 50 states' printed totals, without the District. `pv_coverage` reads 1.0 from the Clerk's
  roster.
- **Snapshot / API.**
  - The District's rows carry NULL `candidate_votes` and NULL `state_total_votes`, so null-together
    and at-most-one-total **hold** (`snapshot.py:592–614`).
  - `pv_status` is `popular_vote`, and `assert_modern_years_are_popular_vote` is unaffected
    (`snapshot.py:499–500`).
  - `pv_coverage` reads 1.0 (catalog), while the national total does not include the District. The
    `pv_share` numerator and denominator both leave the District out, so the share is consistent.
    `ba`'s note applies: say that coverage reads 100% though the national total does not include the
    District.
  - The dashboard's existing null wording covers the shape: `NO_FIGURE`
    (`dashboard/explore/labels.py:171`) and `NO_STATE_TOTAL` (`:175`).
- **`assert_winners_have_pv`.** Lyndon Johnson won the District's electoral votes in 1964 (INFERRED,
  the spine was not read). Over `ec_pv_redistributable` from S19 he is an in-window winner with no
  popular vote in the District (`join.py:496–500`). The guard runs only in tests today
  (`tests/integration/test_ec_pv_join.py:278`, `:290`, `:400`), and its exemptions are keyed (year,
  candidate) (`join.py:483–487`, `getters.py:46–65`), so exempting (1964, Johnson) would exempt him
  in every state. Any run over a view carrying the Clerk needs a (year, state) exemption, read from
  15.4 (A)'s set; E17-S14 holds it as an AC.

**Keep D139 (7), or hold the gap on `pv_preferred` too?**

- **(α) Keep it. Recommended.** The analysis view fills the District from UCSB; the public surfaces
  hold the gap. No source mixes inside a state-year. The cost is a 1964 national-denominator
  difference between the analysis and public surfaces, which is D139 (7)'s known divergence.
- **(β) Hold the gap on both views.** `pv_preferred` would have to give a zero-row state-year to the
  Clerk. That needs the views to read the exemption set or the roster, which D139 (2) rules out
  ("the views keep reading `pv_votes` only"). Removing UCSB's District row at load would change the
  `pv_ucsb` control series (D017 §5, `decisions.md:440–443`). Amends D139 (2) and (7).

So AC4's "an honest gap" holds on the public surfaces, and on `pv_preferred` it falls through as
D139 (7) ruled.

### 15.5 Impact list

| File | What changes | Story |
|---|---|---|
| `data/clerk/` per-edition metadata (format: E17-S8) | Heading quoted (15.1); denominator wording quoted, page, kind `printed`/`derived`, 1920's rule (15.2, 15.3); state-year notes (1932 NY) | S8 (format), S9–S13 (entries) |
| `usvote/clerk/` transform (new) | 1920 total as the row sum of every printed national-table popular-vote cell, before the D007 filter, with corrections applied first; the derived-total identity check; refuse to derive in a `printed` edition; refuse a blank total cell in a `printed` row that prints a popular-vote figure; a row that prints none yields no rows | S14 |
| `usvote/clerk/` constant (new) | The "edition prints no figure" set: empty until S11, then (1964, District of Columbia), cited; refuses any pair from `MIT_PV_YEAR_MIN` on | S14 (set, check, tests), S11 (entry) |
| `pv/status.py:374–441` | `assert_roster_covers_facts` takes the set; check 1 skips listed pairs; a listed pair with rows raises | S14 |
| `pv/status.py:50–58` | `PV_STATUS_POPULAR_VOTE` comment names the exemption | S14 |
| `pv/schema.py:36–64`, `:126–142` | **Unchanged** under 15.1 (A) and 15.3 (a1) | none |
| `join.py:126–150`; `snapshot_schema.py:118–160` | **Unchanged** under 15.1 (A) and 15.2 (A) | none |
| `snapshot.py:567–614` | **Unchanged** under (a1); a 1920 carve-out only under (b) or (c) | none (S19 if (b)) |
| `api/models.py:525–537`, `:539–557`, `:559–565`, `:740–752`, `:756–767`, `:784–793`, `:810–822`, `:998`, `:1210–1228` | Field text through `ba` (15.6) | S19 |
| `docs/glossary.md:1646`, `:2077–2092`, `:2094–2106`, `:2108–2118`, `:2268`, `:2514–2544`, `:2724–2743` | Term text through `ba` (15.6) | S20 |
| `dashboard/explore/labels.py:171`, `:175`, `:1416` | `NO_FIGURE` and `NO_STATE_TOTAL` for the 1964 District; `C5_BASIS` (#704) | S20 |
| `docs/pv-coverage.md:32–36` | The `hybrid_redistributable` row's pre-1976 NULL becomes real values from 1920 once the Clerk's roster is on the view (INFERRED from `hybrid.py:1337–1342`); add the 1964 District sentence | S16/S19 |
| Published definitions table (new docs page) | Per edition: wording, page, kind; generated from the per-edition metadata or tested row for row against it | S19 |
| `tests/integration/test_ec_pv_join.py:278–405` | Any winner-has-PV run over a view carrying the Clerk takes the (year, state) exemption | S14 |
| `backlog-pv-clerk.md`: E17-S8 (metadata, correction and validator ACs); S9–S13 (shared metadata AC; S11 and S13 bodies); S14 (transform and set ACs); S19 (served-column, text and rulings ACs); S20 (the §15.6 AC) | Updated for the ruling | this story |

### 15.6 Public sentences flagged for `ba` (S19/S20)

These are **flags, not approved wording**. `ba` writes the spec at S19/S20, and the owner approves
it.

1. `EcPvRow.popular_votes` (`api/models.py:525–537`), `NationalSummaryRow.national_pv_votes`
   (`:740–752`) and the glossary's *Popular votes* (`docs/glossary.md:2077–2092`): the figure is the
   highest vote for a party's presidential electors, as the Clerk prints it.
2. `EcPvRow.state_popular_total` (`api/models.py:539–557`), `ElectionStateRow.state_popular_total`
   (`api/models.py:1210–1228`) and *State's total popular vote* (`docs/glossary.md:2514–2544`): "not
   a sum of candidates' figures" is untrue for 1920 under (a1); which ballots a total counts varies
   by edition (link to the definitions table).
3. `national_pv_denominator` (`api/models.py:756–767`) and *Total popular vote (nation)*
   (`docs/glossary.md:2724–2743`): its 1920 basis; its 1964 basis, which does not include the
   District.
4. `NationalSummaryRow.pv_share` (`api/models.py:784–793`) and *Popular-vote share*
   (`docs/glossary.md:2108–2118`), whose "÷ total votes cast nationally" should be checked against
   the editions' own definitions (1952 and 1960: blank and void ballots "excluded from all totals";
   1932 New York: "Void and scattering", counted; 1968 and 1972: as E17-S11 records).
5. `NationalSummaryRow.pv_coverage` and `ElectionSummary.pv_coverage` (`api/models.py:810–822`,
   `:998`; glossary *Share of electors from popular-vote states*, `docs/glossary.md:2268`): 1964
   reads 100% while the national total does not include the District.
6. `reliability` (`api/models.py:559–565`) and *Popular-vote reliability tag*
   (`docs/glossary.md:2094–2106`): what the Clerk's value tells an API user. Never the measure
   qualifier.
7. `source` (`api/models.py:506–514`): its 'MIT' example, already on S19's list.
8. Dashboard: whether `NO_FIGURE` ("for this candidate in this state", `labels.py:171`) and
   `NO_STATE_TOTAL` (`:175`) read correctly for the 1964 District.
9. #704 (`labels.C5_BASIS`, "for every candidate"; `docs/glossary.md:2542–2544`, `:2740–2743`): add
   1952 and 1960 (blank and void "excluded from all totals") and 1932 New York ("Void and
   scattering", counted).
10. Only if (b): D098's published sentence that a NULL total means a candidate with no figure
    (`api/models.py:548–551`) and the in-window `NO_NATIONAL_TOTAL` and `C2_NO_FIGURE`
    (`labels.py:178`, `:687`). Only if (e): every 1920 window sentence moves to 1924.
11. *No popular-vote figure in this dataset (inside the window)* (`docs/glossary.md:1646`): the 1964
    District.

### 15.7 Options put to the owner

1. **Measure qualifier.** (A) Per edition in the transcription metadata, plus field text.
   **Recommended.** Amends: none (D137 (3) satisfied). (B) A `pv_source` column. Amends: D139 (9).
   (C) A `pv_votes` column. Amends: D018 (shape), D021 (DDL; not read here, INFERRED), D139 (9)
   (view output columns).
2. **Denominator definition.** (A) Per-edition metadata with kind `printed`/`derived`; departures
   are S8 correction constants; not served, one published table. **Recommended.** Amends: none. (B)
   (A) plus a served coded column from an in-repo catalog. Amends: none (it follows D047 §3; S19
   schema line). (C) A `pv_votes` column. Amends: D018.
3. **1920's denominator.**
   - (a1) **Recommended.** Amends: D018 (`state_total_votes` "carried verbatim" gains the 1920
     `derived` case); D017's benign-seam rule clarified, or amended if the owner reads it literally.
   - (a2) Amends: D018, D137 (2).
   - (a3) Amends: D017, D018.
   - (b) Amends: D018, D021 (INFERRED), D098 (b).
   - (c) Amends: D018, D098 (b), and the single roll-up derivation (D037/F; D037 not read here).
   - (d) Amends: D137 (1), D139 (1) and (5), D030.
   - (e) Amends: D137 (5) and its 1920–2024 span, D139 (6).
4. **1964 DC mechanism.** (A) A Clerk-scoped, cited "prints no figure" set; check 1 skips it;
   pre-1976 only. **Recommended.** Amends: D024 (§4's gloss; §7, check 1 gains a named exemption).
   (B) A fourth status. Amends: D024 §4, D048 §3. (C) An absences entry. Amends: D137 (8). (D) Leave
   it out of the roster. Amends: D024 §3.
5. **1964 DC on `pv_preferred`.** (α) Keep D139 (7)'s UCSB fall-through. **Recommended.** Amends:
   none. (β) Hold the gap on both views. Amends: D139 (2) and (7).
6. **1964 DC evidence.** (A) The owner eye-checks the 1964 edition for a District section before
   E17-S11. **Recommended.** (B) Accept the OCR finding. Amends: none either way.

If the owner rejects every option on a fork, §15 goes back to a fresh architect pass.

### 15.8 Limits

- Designed from the code and the record, not run.
- 1964 DC: "no District section" is an OCR finding only (`research-pv-source.md:581–582`). The empty
  national-table cells were read (p. 53). Fork 6 closes this.
- When this section was written, the 1920 p. 3 footnote's referent was open (#735); §18 later
  located it on the Georgia heading, whose row prints both nominees' figures, so 15.4's mechanism
  is not needed for it (15.3).
- The 1920 national table's full column list, including any Others or Scattering column, is not
  recorded in §12.2. (a1) sums whatever popular-vote columns it prints.
- "Every edition shows the highest vote" for 1976–2024 rests on D137 (3). §11 does not record those
  editions' headings.
- That MIT's 1976–2016 figures are the same measure is INFERRED from D137's "compiled from these
  same reports".
- That the printed state total equals the sum of the row's printed vote cells, other than any column
  the edition excludes from totals, in the editions read in full, is INFERRED from §12.3's row
  checksums; whether the 1968 and 1972 totals count their Blank-and-void column is E17-S11's to
  record (15.2).
- INFERRED points marked inline: Harding and Cox as 1920's only electoral-vote recipients; Johnson
  winning the District in 1964; (b)'s vacuous `assert_totals_not_exceeded`; D021's role; the
  `docs/pv-coverage.md` row change.

## 16. How the Clerk's slate, fusion and relabeled lines map to candidates (#741)

**Date:** 2026-12-10 · **Issue:** #741 (E17-S5), added to D137's acceptance preconditions by the
owner on 2026-12-06 · **Settles:** the column-to-candidate mapping and the Clerk heading map's policy
(D139 (4)), on the owner's ruling (recorded as a new D-entry) · **Authors:** the parent wrote the
evidence (16.1–16.3); the `architect` agent drafted the design (16.0, 16.4–16.6, 16.8); the owner
rules

**Question.** A party column in a Clerk national table maps to its nominee by default (§12.5). Where
a printed figure is not one candidate's, that default answers a historical question without anyone
deciding it. Which candidate, if any, does each such figure go to? And what is the Clerk heading
map's key, value and exception rule (D139 (4))? "Column-to-candidate mapping" here means which
printed cells make up a candidate's figure (D140 (1) calls it the line-to-candidate mapping). The
"heading map" is D139 (4)'s build check from a printed heading to party codes. They are separate
artifacts: an entry `{democratic}` in the heading map does not say the figure is the Democratic
nominee's. Design only; no code. Points worked out rather than read are marked INFERRED; a statement
about whose electors a line carried that neither the edition nor the spine makes is marked **[HC]**,
a historical claim for the owner's check.

### 16.0 Verdict

Numbered as the forks in 16.8. **Owner ruling (2026-12-10, D141):** every recommendation accepted, with
F1 option (1); after code review the same day, F2 re-ruled to option (b), F4 to the state's total
with a path to cited exceptions, and F6 widened to several electors and candidates (16.8). The items below state the ruling.

0. **The principle: keyed on what the edition prints.** A national-table cell goes to the candidate
   its column heading names; in a party-column edition, the nominee the edition's electoral-vote
   heading pairs with the party (§12.5). The cell's own note ties it to a candidate where it says the
   votes were cast for that candidate or for "[party] candidates"; a note recording a commitment made
   after the vote does not. A cell with no tie stays in the state's total, credited to no candidate.
   Figures come from national-table cells only, whole; a cell the edition leaves empty is no cell. The spine's electoral votes (D006) never assign a figure; they only
   detect a conflict, and a conflict is the owner's. Rejected: a rule keyed on whom each slate's
   electors were pledged to, since every assignment beyond the Clerk's notes would need a source
   outside the edition, and it would depart from the rule §11.3 froze for 1976–2024.
1. **1960 Alabama:** the whole figure to Kennedy, with a served popular-vote figure note (16.3, F1
   option (1)). Never an apportioned figure.
2. **1964 Alabama:** the state's total only, with a note on what the edition prints (F2 option (b),
   an owner exception on secondary sources; 16.8).
3. **1960 Mississippi's unpledged slate:** the state's total only (F3).
4. **Lines printed apart from a nominee's figure** (1936, 1968, 1972 New York; 1968 Kansas; 1972
   Alabama): the state's total only, with a note; a line may later be credited whole where an
   official public-domain record ties it to a candidate, as an owner exception (F4).
5. **1952 South Carolina's petition slate:** to Eisenhower, on the edition's note (F5).
6. **Electors of a state voting for other candidates** (1948 Tennessee, 1956 Alabama, 1960
   Oklahoma, 1968 North Carolina, 1972 Virginia; from 1976, 2016 Texas and Washington among others):
   the column's nominee, with a note (F6).
7. **Every other case follows from the rule** (16.2), including 1972's Libertarian figures to Hospers.
8. **Two closed, hand-written literals** in a stdlib-only top-level module family: the heading map
   (16.4) and the ruled cases (16.5), which carry the notes. E17-S14 checks that the ruled cases'
   "no figure" outcomes are covered by existing exemptions; no new exemption grain is added. Both
   literals are checked both ways against the transcriptions. A mapping applies to national-table
   cells only, so D140 (3)'s 1920 total is unaffected.

### 16.1 What counts as a case, and the search

**Definition** (approved with the plan, 2026-12-09). A case is a **national-table cell whose column
heading alone does not settle the candidate**: (a) a cell carrying a note; (b) an Others, Scattering
or Write-in cell, or another party's cell, belonging to a slate for a candidate with electoral
votes; (c) a nominee's empty cell where his party's line is printed elsewhere; (d) a cell on a line
whose electors did not all vote for the column's nominee. The national table is the only printing a
mapping applies to (D137 (2), D139 (4), D140 (3)); a state section or recapitulation explains a
flagged cell and creates none.

**Search.** All fourteen national tables, 1920–1972 (the pages in §12.2), were rendered at 300 dpi
and read on the page image: every note, every cell carrying a note marker, every nominee's empty
cell, every Others, Scattering and Write-in cell, and the electoral-vote columns. Three readers each
took one era (1920–1936, 1940–1952, 1956–1972), and the parent then read each case's row on the page
image itself. Fourteen of the twenty-four cases below were read twice that way; the other ten
are listed with their readings in 16.9. OCR was used only to find candidates, never as evidence that
a table holds no case. The list is closed against that search; a noted cell it missed fails its
transcription story's build, because the detector requires an entry for every noted cell (16.5). The 1920–1940 tables print no electoral votes by candidate (1920–1932 print one electoral
column per state; 1936 and 1940 print none), so for those years each candidate's electoral votes
are the spine's.

**What the search found that the issue did not list:** fusion lines in 1940, 1944 and 1960 New York;
1944 Minnesota; 1924's combined La Follette lines; 1928 Mississippi; 1952 Mississippi; 1972's
Libertarian figures; the one-elector cases; and footnoted minor-party cells (group D). **What it did
not bear out:** 1948 Louisiana, Mississippi and South Carolina, whose States' Rights lines the
national table prints in Thurmond's own column (group E); the 1920–1932 split
Republican lines are state-section lines; the national cells carry no note (1920's table prints no
notes at all), so only 1928 Mississippi is a case. 1960 Louisiana's 169,572 is printed under
"National States Rights" with no note, and the edition does not call it unpledged (16.2, B4).

### 16.2 The cases

Page numbers are PDF pages; from 1944 the printed folio is one lower. "Read": E, the parent on the
page image; R, a reader on the page image; T, #727's transcription. Notes are quoted as printed.

**A. A fusion or combined line inside one candidate's cell.**

| # | Year, state | Column | Figure | Note | Page | Read | Proposed |
|---|---|---|---|---|---|---|---|
| A1 | 1924: California, Colorado, Connecticut, Missouri, Montana, New York, North Dakota, Oklahoma, Pennsylvania, West Virginia | La Follette (Ind. Prog.) | e.g. New York 467,293 | e.g. "Socialist and Progressive vote combined." (New York); "Farmer-Labor and Progressive vote combined." (Montana); "Socialist and Liberal vote combined." (Missouri) | 23 | R; notes also OCR | La Follette |
| A2 | 1928 Mississippi | Hoover (Republican) | 27,153 | "Includes 809 votes for electors headed by Ligon and Rogers." | 37 | E, R | Hoover |
| A3 | 1940 New York | Roosevelt (Democrat) | 3,251,918 | "Includes 417,418 American Labor." | 38 | E, R | Roosevelt |
| A4 | 1944 New York | Roosevelt (Democrat) | 3,304,238 | "Includes 496,405 American Labor Party votes and 329,235 Liberal Party votes." | 51–52 | E, R | Roosevelt |
| A5 | 1944 Minnesota | Roosevelt (Democrat) | 589,864 | "Democratic-Farmer-Labor Party." | 51–52 | R | Roosevelt |
| A6 | 1948 New York | Truman (Democrat) | 2,780,204 | "Includes 222,562 Liberal Party votes." | 49–50 | R, T | Truman |
| A7 | 1952 New York | Stevenson (Democrat) | 3,104,601 | "Includes 416,711 Liberal Party votes." | 53–54 | E, R, T | Stevenson |
| A8 | 1952 Mississippi | Eisenhower (Republican) | 112,966 | "For Independent electors pledged to Republican candidates." | 53–54 | E, R | Eisenhower |
| A9 | 1960 New York | Democrat | 3,830,085 | "Includes 406,176 vote for Liberal Party." | 51–52 | E, R | Kennedy |
| A10 | 1968 Alabama | Democrat | 196,579 | "Total vote for the Democratic and National Democratic Parties." | 53–54 | E, R | Humphrey; which line carried which candidate is [HC] |

The Clerk prints each A-figure as one cell, so the mapping takes it as printed (D018 sums lines for a
candidate; here the edition has already summed them). Subtracting a fused line would be arithmetic on
a printed figure that no printing carries. The A1 markers for Colorado, Connecticut and Missouri are
small and hard to read (² against ³; ⁵); every one of their notes names parties only, so the
mapping does not turn on which.

**B. A line for a candidate with electoral votes printed outside his own cell, or not at all.**

| # | Year, state | Where printed | Figure | Note | Electoral votes in the state | Page | Read | Proposed |
|---|---|---|---|---|---|---|---|---|
| B1 | 1948 Alabama | Truman's cell empty; States' Rights Democrat 171,443 | — | none | Thurmond 11 | 49 | E, R | Thurmond's cell to Thurmond; Truman absent (D137 (1), §14.2) |
| B2 | 1952 South Carolina | Others | 158,289 | "Separate set of electors, by petition, for Republican candidates." | Stevenson 8 | 53–54 | E, R | Eisenhower: Others 158,289 plus his own cell 9,793 (F5) |
| B3 | 1960 Mississippi | Others | 116,248 | "Unpledged Democratic elector vote, who later agreed to support Senator Byrd." | Byrd 8 | 51–52 | E, T | the state's total only (F3) |
| B4 | 1960 Louisiana | under "National States Rights", no note; #727 places it in Others because only there do the printed column totals add up | 169,572 | none | Kennedy 10 | 51 | E, T | the state's total only; the column placement is a printing difference for E17-S11's correction |
| B5 | 1968 Kansas | Conservative; the American Independent cell is empty | 88,921 | none | Nixon 7 | 53 | E, R | the state's total only (F4) |
| B6 | 1968 New York | Others; the American Independent cell is empty | 358,864 | "Courage Party." | Humphrey 43 | 54 | E, R | the state's total only (F4) |
| B8 | 1972 Colorado 1,111, Massachusetts 43, Washington 1,537 | Libertarian (column total 2,691) | — | none | Hospers' one vote is Virginia's, where the Libertarian cell is empty | 52–53 | R, T | Hospers (16.8, B8 note) |

**C. A nominee's cell holding a slate whose electors did not all vote for him.**

| # | Year, state | Column and figure | Electoral votes in the state | Page | Read | Proposed |
|---|---|---|---|---|---|---|
| C1 | 1960 Alabama | Democrat 324,050 | Kennedy 5; six voted for Byrd | 51 | E, R | Kennedy, whole, with a note (F1 option (1)) |
| C2 | 1964 Alabama | Democrat 210,732 | Goldwater 10 | 53 | E | the state's total only, with a note (F2 option (b), an owner exception) |
| C3 | 1948 Tennessee | Truman 270,402 | Truman 11, Thurmond 1 | 50 | R | Truman, with a note (F6) |
| C4 | 1956 Alabama | Democrat 280,844 | Stevenson 10, Walter B. Jones 1 | 51 | E, R | Stevenson, with a note (F6) |
| C5 | 1960 Oklahoma | Republican | Nixon 7, Byrd 1 | 51 | R | Nixon, with a note (F6) |
| C6 | 1968 North Carolina | Republican 627,192 | Nixon 12, Wallace 1 | 54 | E, R | Nixon, with a note (F6) |
| C7 | 1972 Virginia | Republican | Nixon 11, Hospers 1 | 53 | R | Nixon, with a note (F6) |

C1 differs in kind from C3–C7. In C3–C7 the column's nominee also received most of the state's
electoral votes, so the column heading and the spine agree; in C1 they do not (Kennedy 5 of 11). In
C2 the spine cannot detect a conflict, because the Democratic line's electors cast no electoral
votes. The edition does not say whose electors they were: the national table prints "Democrat" with
no note, and the state section (p. 2) prints "Democratic" and "Republican" lines only. The owner
ruled F2 (b) on secondary sources that the May 5, 1964 Democratic primary chose an unpledged slate
and that neither Johnson nor electors pledged to him were on the November ballot (16.8). Thurmond (1948 Tennessee,
73,815) and Wallace (1968 North Carolina, 496,188) each have a figure of their own in those states.

**D. Lines tied by the edition to no candidate with electoral votes (the state's total only).**
Listed so the search is visible. Each named line below (every bullet but the last) takes a served
state-total note, whether or not the edition prints a note; the last bullet's cells and state-name notes take a
ruled-case entry with no served note (16.5).
- 1956: Alabama "Independent" 20,323, no note (not tied to Walter B. Jones on the page); South
  Carolina Others 88,509, "By petition."; Louisiana Others 44,520 and Kentucky 2,657, "States' Rights
  votes."; Virginia Others 43,408, "Includes 42,964 votes for States' Rights Party and 444 votes for
  Virginia Social Democratic Party."; Mississippi Others 4,313, "Mississippi Black and Tan Grand Old
  Party votes."; Tennessee Others 19,820, no marker.
- 1944: Mississippi Others 17,823, "Regular Democrats 9,964 votes and Independent Republicans 7,859
  votes."; South Carolina Others 7,862, "Southern Democrats 7,799 votes and Republican (Tolbert
  Faction) 63 votes."; Texas Others 135,689, "Texas Regulars 135,439 votes and America First 250
  votes."
- 1936 New York Other 274,924, "American Labor Party." (printed apart; 1940 and 1944 print the same
  party's line inside Roosevelt's cell, A3, A4).
- 1968 Alabama Others 10,960, "Alabama Independent Party."; 1968 New York Liberal 311,622 (its own
  column).
- 1972 Alabama Others 37,815, "National Democrat Party."; New York Others 183,128, "Liberal Party.",
  and Conservative 368,136; Pennsylvania Others 70,593, "Constitutional Party." (the American
  Independent cell is empty; no 1972 candidate with electoral votes is named; E, R).
- 1928 Georgia and South Carolina: "Anti-Smith votes" (35,871; 2,670) in notes on the state's name,
  "included in grand total"; no cell.
- The state sections of 1936 (New York), 1968 (Kansas, New York) and 1972 (New York) print these
  lines under party labels only ("American Labor", "Conservative", "Liberal", "Courage"), with no
  candidate's name (#727's OCR of the state sections), so no printing in the edition ties them to a
  candidate (D141 (5)).
- Every other noted cell, each a minor-party, write-in, scattering or blank line that its note ties
  to no candidate with electoral votes (R; a reader's page-image reading, with the parent's check of
  1960's against #727's transcription):
  - 1924: notes on the names of Iowa, New Jersey, Pennsylvania (scattering "included in grand
    total").
  - 1928: notes on the names of California, Connecticut, Florida, Iowa, Louisiana, Maine,
    Massachusetts, New York, Pennsylvania, Rhode Island, Vermont, Wisconsin, Wyoming (scattering,
    void, defective or blank ballots "included in grand total"); Foster in California (216), Kansas
    (320), Pennsylvania (4,726); Reynolds in Maryland (906), Minnesota (1,921), Pennsylvania (380).
  - 1932: Scattering in Indiana, Louisiana, Minnesota, New York (65,084, "Void and scattering"),
    Pennsylvania, Texas; Reynolds in Pennsylvania; Foster in Wisconsin.
  - 1936: Lemke in Michigan, Pennsylvania, South Dakota.
  - 1944: Others in California, Georgia, Louisiana, Massachusetts, Michigan, Vermont; Thomas and
    Teichert in California; Teichert in Minnesota, New York, Pennsylvania.
  - 1948: Others in California, Illinois, Massachusetts, Michigan, Missouri, New York (97,318,
    "Blanks, void, and scattering."), Pennsylvania, Vermont.
  - 1952: Others in Arkansas, California, Colorado, Connecticut, Florida, Georgia, Illinois, Iowa,
    Maine, Massachusetts, Michigan, Missouri, New Jersey, New Mexico, New York (178), North Dakota,
    Oregon, Pennsylvania, Tennessee, Texas, Virginia, Washington; the minor candidates' cells in
    California, Minnesota, New Mexico, New York, Pennsylvania, Wisconsin.
  - 1956: Others in Arizona, Minnesota, New Jersey, New Mexico, North Dakota, Pennsylvania;
    Scattering in California and New York; Constitution in Iowa; a note on Kentucky's name.
  - 1960: Others in Alabama (1,485, "Independent Afro-American Party."), Michigan (2,306), Minnesota
    (962, "Industrial Government Party."), Texas (18,169) and Washington (1,401, "Constitution
    Party.").
  - 1964: Others in California, Illinois, Minnesota, Oregon, Pennsylvania, South Carolina,
    Tennessee, Texas.
  - 1968: Others in Arizona, Colorado, Iowa, Michigan, Minnesota, Montana, New Hampshire, New
    Mexico, North Dakota, Ohio, Vermont, Washington.
  - 1972: Others in Iowa, Kentucky, Minnesota, New Jersey, South Carolina, Vermont, Washington
    (2,644), Wisconsin; Socialist Labor in Minnesota.

**E. Not cases.** 1948 Louisiana (204,290), Mississippi (167,538) and South Carolina (102,607): the
national table prints Thurmond's figure in his own column, with no note (pp. 49–50; R, T); the
States' Rights line on or beside the Democratic one is state-section printing (§12.2). The
1920–1932 split Republican lines (state sections only; 16.1). 1964 District of
Columbia (every popular-vote cell empty; D140 (4)). 1920 Virginia's two bracketed Prohibition
figures, 774 over 857 (a transcription matter for E17-S13).

**The getters set** (`EC_GETTERS_WITHOUT_POPULAR_VOTE`, `getters.py:46`). For its three 1920–1972
members: the 1956 table prints no column for Walter B. Jones; the 1960 table prints none for Byrd,
and B3 is the one figure a note ties to him; the 1972 table prints a Libertarian column (B8). B3 and
B8 are where the set meets a printed figure.

### 16.3 1960 Alabama: the options and what each gives

From the 1960 national table, checked against its printed column totals (#727): Kennedy 34,227,096
and Nixon 34,107,646 nationally. The denominator is `roll_up_national`'s sum of the loaded state
totals (`hybrid.py:389–395`; the candidates' sums are at `:387`). The fifty printed state totals sum
to 68,925,385; less New York's blank-and-void 88,996 (which its row total includes though the
table's note excludes it) and Florida's 4 (§12.4), they come to 68,836,385, the printed national
total. The table below assumes E17-S11's corrections follow the printed national total, which S11
has not yet decided (INFERRED from §15.2); on the printed row totals, 68,925,385, `pv_margin` reads
0.1733, 0.0831 and 0.2968 and `hybrid_margin` 7.9079, 7.7797 and 7.6728, and no winner changes. The
denominator is the same under every option.
Electoral votes: 537 appointed; Kennedy 303, Nixon 219, Byrd 15. `pv_margin` and `hybrid_margin` are
in percentage points (`hybrid.py:914`); `hybrid_score` is the mean of the electoral and popular-vote
shares (`hybrid.py:871`).

| Option | Kennedy | Nixon | Byrd | Raw vote gap | `pv_winner` | `pv_margin` | `pv_flip` | `hybrid_winner` | `hybrid_margin` |
|---|---|---|---|---|---|---|---|---|---|
| (1) The whole figure to Kennedy | 34,227,096 | 34,107,646 | none | Kennedy +119,450 | Kennedy | 0.1735 | false | Kennedy | 7.9080 |
| (2a) 5/11 to Kennedy, 6/11 in the total only | 34,050,341 (rounded) | 34,107,646 | none | Nixon +57,305 | Nixon | 0.0832 | true | Kennedy | 7.7796 |
| (2b) 5/11 to Kennedy, 6/11 to Byrd | 34,050,341 (rounded) | 34,107,646 | 176,755 (rounded) | Nixon +57,305 | Nixon | 0.0832 | true | Kennedy | 7.7796 |
| (3) None to any candidate | 33,903,046 | 34,107,646 | none | Nixon +204,600 | Nixon | 0.2972 | true | Kennedy | 7.6726 |

Mississippi (B3) and Louisiana (B4) move only Byrd, under any option (+116,248 and +169,572 if they
were credited to him). The figures and the arithmetic are the Clerk's; which candidate won 1960's
popular vote is a historical claim, and a served `pv_flip=true` is one too (16.7). What each option
costs in guards and contracts is in 16.8. The owner ruled option (1) (D141 (2)).

### 16.4 The heading map

- **Home.** A stdlib-only top-level module that imports only `usvote.party`, after
  `party_catalog.py`'s pattern. Not under `usvote/clerk/`: E17-S14's check is top-level and may not
  import a source subpackage (E17-S14's heading-check AC in `backlog-pv-clerk.md`). E17-S8 creates it
  empty, with tests on synthetic editions; each transcription story (S9–S13) adds its year's entries
  in the same PR that makes them checkable, so no check fails on an edition not yet transcribed.
- **Key.** (year, the column heading as transcribed by E17-S8). In a candidate-column edition, the
  party the candidate's heading prints (D139 (4)).
- **Value.** A frozenset of single codes from `PARTY_COMPONENTS` (`party.py:60–81`), never a code
  standing for two parties and never `no_nomination` (`party.py:54`). The set is empty for a heading
  that names no party in the vocabulary (Others, Conservative, National States Rights, Liberal). A set
  with more than one code carries a cited note saying why; none of the first entries needs one, because
  a note on a cell (A1, A5, A10) never enters the map (the key is the column heading).
- **Total and exact, checked both ways** over the transcribed editions, as `TABLE1_TOKEN_MAP` is: a
  heading with no entry fails the build, and an entry whose heading is never printed fails as stale.
  Every entry cites edition and page.
- **Stored heading for a candidate summed over several cells** (amends D139 (4)'s "plurality line"):
  the heading of the largest cell whose set is non-empty; NULL if none is (a NULL `party` is not
  checked). B2's figure is summed from Others and the Republican cell, so it stores the Republican
  heading.
- **Exceptions.** (year, state, candidate) → note and citation, checked both ways: an exception whose
  stored heading's set already contains `nominating_party` or one of its components is stale. None
  is needed under the recommended options; (2b) would need (1960, Alabama, Byrd), since "Democrat"
  maps to `{democratic}` and his nominating party is `no_nomination` (`party_catalog.py:754`).
- **Pinned** by hand-written literal tests, as `tests/unit/test_party.py:37` and `:167` pin
  `PARTY_COMPONENTS` and the Greeley correction.
- **First entries** (AC5: the national-table headings the cases put on a loaded row). The strings are
  E17-S8's transcriptions of the headings in 16.2; each is confirmed on the page when transcribed.

| Key | Set | Case |
|---|---|---|
| (1924, La Follette's printed party, "Ind. Prog.") | {progressive_1924} | A1 |
| (1928, "Republican") | {republican} | A2 |
| (1940, "Democrat"), (1944, "Democrat") | {democratic} | A3–A5 |
| (1948, "Democrat") | {democratic} | A6, C3 |
| (1948, "States' Rights Democrat") | {states_rights_democratic} | B1 |
| (1952, "Democrat") | {democratic} | A7 |
| (1952, "Republican") | {republican} | A8, B2 |
| (1952, "Others") | ∅ | B2 |
| (1956, "Democrat") | {democratic} | C4 |
| (1960, "Democrat") | {democratic} | A9, C1 |
| (1960, "Republican") | {republican} | C5 |
| (1964, "Democrat") | {democratic} | C2 |
| (1968, "Democrat") | {democratic} | A10 |
| (1968, "Republican") | {republican} | C6 |
| (1972, "Republican") | {republican} | C7 |
| (1972, "Libertarian") | {libertarian} | B8 |

Headings on lines in the state's total only get empty-set entries in their transcription stories,
because the map is total; they are not first entries under AC5.

### 16.5 Where the notes live

- **Two grains.** A *popular-vote figure note*, keyed (year, state, candidate), for a figure the
  mapping gives to a candidate (A, B1, B2, B8, C1, C3–C7). A *state-total note*, keyed (year, state),
  for a printed figure credited to no candidate (B3–B6, C2 and group D's named lines). Group D's last
  bullet (scattering, blank and minor-party cells, and the notes on state names it lists, a locus of the
  second kind) takes the grain *none*: a ruled-case entry with no
  served note, its printed note recorded per cell or state name in E17-S8's format. The names are provisional; `ba`
  names both served grains for readers. Neither is the *Nominating-party note* (`nominating_party_note`, grain (year,
  candidate), `party.py:288`), and neither goes in it.
- **One closed literal of ruled cases**, in the same module family as the heading map, created empty
  by E17-S8 and filled by each transcription story. Each entry is keyed (year, state, locus), where
  the locus is one of three closed kinds: a cell (by its column heading), a note printed on the
  state's name (1928 Georgia and South Carolina), or a candidate who received electoral votes in the
  state and has no figure there (Walter B. Jones 1956 Alabama; Byrd 1960 Alabama, Mississippi and
  Oklahoma; Hospers 1972 Virginia). It holds the outcome, one of three closed values (a candidate,
  the state's total only, or no figure), the citation (edition, page, the note quoted; for an owner
  exception, its outside source), and the note's grain, one of three closed values (popular-vote
  figure note, state-total note, none). A locus of the third kind always takes the outcome *no
  figure*, and only it does (checked both ways). A no-figure entry carries no note of its own: its
  (year, state) must have another entry whose note records the other electoral votes (Jones 1956
  Alabama on C4's Stevenson note; Byrd 1960 Alabama on C1, Oklahoma on C5, Mississippi on B3's
  state-total note; Hospers 1972 Virginia on C7).
- **The detector**, a stdlib function given the state's electoral-vote recipients as an argument (the
  module carries no electoral votes; D024 §5 keeps them out of committed fixtures), flags every cell
  or state name carrying a note marker, every candidate who received electoral votes in the state and
  has no non-empty cell mapped to him (a cell the edition leaves empty is no cell; D140 (4)'s pairs
  are skipped, so 1964 District of Columbia is not flagged), and every state whose electoral votes
  went to more than one candidate. Every flagged locus must have an entry, or the build fails; that
  failure is how a new kind of case stops for the owner. Every entry must resolve to a transcribed
  locus; entries the detector does not require (B1, B4, B5, C2, unmarked D lines) are allowed, as
  documented outcomes. E17-S8 tests the detector on synthetic editions; the real-data run is in each
  transcription story and in E17-S14's pipeline, which runs it over every loaded Clerk edition with the
  spine's electoral votes and fails the build on any flagged locus with no entry. The detector reads
  the national table only, so it does not see a line §11.3 ties to a nominee through the candidate
  list; from 1976 those lines are E17-S9's and S10's list, put to the owner before merge (16.9).
- **The guard.** E17-S14 checks that every "no figure" entry is covered by an existing exemption
  (`EC_GETTERS_WITHOUT_POPULAR_VOTE`, D140 (4)'s set), so `assert_winners_have_pv` needs no new
  grain, and checks the note keys both ways against the loaded rows.
- **Note text** is not in this section or in the D-entry. `ba` writes it in E17-S8 or S19.
- **No warehouse column.** Nothing is added to `pv_votes`, `SHARED_PV_COLUMNS` or D018. The snapshot
  derives the notes in process from the literal, as it derives `pv_status` from `usvote/pv/absences.py`
  (`snapshot.py:137`), and pins them by key, as `assert_nominating_party_matches_catalog` does
  (`snapshot.py:718`), and the other way too: every literal note key in a served year is served.
- **Serving.** Decided now: both served grains are served, and a year's popular vote is not served
  before its notes are (1960 Alabama's above all). Two checks enforce it. E17-S14's pipeline
  runs the detector over every loaded edition, so no flagged locus is loaded without its entry. The
  detector does not require the unflagged entries (B1, B4, B5, C2, unmarked D lines), so E17-S19
  pins a hand-written set of every served note key, written from 16.2 and 16.5, E17-S9's and S10's
  ACs (their companion figure notes) and each owner-approved exception, rather than read from the
  literal, against the served ones. Left to E17-S19 with `ba`: the field or table, whether a
  state-total note rides on each candidate row or on a per-state structure, and the `DATA_COLUMNS`
  append inside S19's schema bump (D047 §3).

### 16.6 Impact list

| File | Change | Story |
|---|---|---|
| `.claude/specs/decisions.md` | the D-entry recording the ruling | #741 |
| `.claude/specs/backlog-pv-clerk.md` | S8: the format records each column's candidate (by heading, or the party-column pairing) and each cell's note marker and text; S8 creates the heading-map and ruled-cases modules and the pinned no-figure literal empty, the detector, and their both-ways checks, tested on synthetic editions. S9–S13 shared ACs: every locus the detector flags has a ruled-case entry; each story adds its year's entries. S11, S12: the real-row pins for the years they load (1960 Alabama Kennedy 324,050, no 1964 Alabama Johnson row, the guard's raise tests; 1952 South Carolina Eisenhower 168,082 with `party` "Republican"; S12 gains a dependency on S14). S14: the stored-heading rule, exception staleness, synthetic outcome pins, the "no figure" set covered by existing exemptions, the note-key checks, and the detector run over every loaded edition. S19: serve the notes, pinned both ways, with a hand-written set of every served note key; the owner's check list (D141 (12)). S20: the glossary and dashboard flags in 16.7. S9/S10: the list of §11.3's candidate-list-tied lines put to the owner (16.9) | #741, after the ruling |
| new top-level module(s) (names are S8's) | the heading map, the ruled cases, the detector, pinned tests | S8 (empty); entries in S9–S13 |
| `src/usvote/join.py:460–511` | no change: every "no figure" outcome is covered by an existing exemption (S14 checks it). Today only tests call the guard (`tests/unit/test_join.py:445`, `tests/integration/test_ec_pv_join.py:278`); S14 runs it over the Clerk (its winners-guard AC). Its docstring (`:483–486`) changes with the getters set's definition | S14; docstring S11 |
| `src/usvote/getters.py:3–5`, `:25–27`, `:56`; `src/usvote/ucsb/reconcile.py:477–483` | the set is redefined as electoral-vote recipients with no popular-vote figure in any state where they received electoral votes (D141 (8)); the docstring, the comment and UCSB's stale-exemption predicate change to match. Hospers stays (his Virginia cell is empty) | S11 |
| `src/usvote/snapshot.py` | the notes derived in process and pinned by key both ways | S19 |
| `src/usvote/pv/schema.py` | no change under (1) or (3); under (2), the first `reliability='estimated'` Clerk row (`:77`) and a rounding rule | S11 |
| `src/usvote/hybrid.py` | none under any option | — |
| `src/usvote/party_catalog.py:305–308` | none under the recommendations; through `ba` under (2b) | — |
| `docs/corrections.md` | one row per non-default ruled case (1952 South Carolina, 1964 Alabama), and the 1960 Louisiana column placement | S11–S13 |
| `docs/glossary.md`, the dashboard | the entries flagged in 16.7 | S20 |
| `.claude/skills/clerk-crosscheck/` | note that §11.3's tie through the candidate list differs from what is loaded (the S9/S10 list AC) | S9/S10 |

### 16.7 Public sentences and served fields flagged for `ba` and the guardrail (E17-S19/S20)

Flags only, not approved wording.
- 1960's `pv_winner`, `pv_margin` and `pv_flip`, the dashboard's count of elections with a different
  popular-vote winner, and charts C1 and C2 become computed public claims. Under any option that
  makes 1960 a flip, the dashboard states a contested historical result and needs a basis note the
  owner has checked. A served field is a claim under the guardrail, not only prose.
- The other served results D141 shapes are claims too, each on E17-S19's owner check list (D141
  (12)): 1964 Alabama in the state's total; Wallace's 1968 national figure without the Kansas and New
  York lines (447,785 fewer than totals that include the Kansas and New York lines); Humphrey's 1968 Alabama figure (two lines as
  printed); Nixon's and McGovern's 1972 New York figures without the Conservative and Liberal lines;
  and every served note. Each needs a basis note a reader comparing with other references can find.
- A pre-1976 figure that leaves a fusion line in the state's total sits beside 1976–2024 figures that
  may include one (§11.3). The owner decides whether that difference between eras needs a served
  sentence.
- *Popular votes* ("votes a candidate received from voters") becomes untrue for a figure that
  includes a slate's or another party's line (A, B2); D140 (1)'s qualifier already changes it.
- *Total popular vote (nation)* and *State's total popular vote* will include figures credited to no
  candidate (B3–B6, C2, D).
- *No popular-vote figure in this dataset*: 1948 Alabama's Truman becomes the typical example, and
  the owner's #693 note that an unpledged slate can return as an example when the window widens
  becomes due.
- *Unpledged electors* ("in this dataset the term appears in one note") goes stale if a new note uses
  the word. The glossary entry (with D079) gives the six Alabama electors who voted for Byrd no kind,
  and the published post on faithless electors calls them unpledged; the owner decides what follows.
- Fusion: each such figure says whether it includes another party's line, without suggesting the
  editions are inconsistent (New York prints the Liberal line inside the nominee's cell in 1948–1960
  and apart in 1968–1972).
- *Sources*: the credit to the Office of the Clerk and clerk.house.gov (D138 (c)).

### 16.8 Options put to the owner

**F0, the principle.** (a) Keyed on what the edition prints (recommended). (b) Keyed on whom each
slate's electors were pledged to: needs a cited source for every line in A10, B3–B6, C2 and D, and
departs from §11.3's frozen rule for 1976–2024.

**F1, 1960 Alabama.**

| Option | Guard and contract cost | Amends |
|---|---|---|
| (1) The whole figure to Kennedy (recommended), with a served popular-vote figure note | none | — |
| (2a) 5/11 to Kennedy, 6/11 in the total only | a rounded figure no edition prints (`candidate_votes` is an integer, `pv/schema.py:72`); the first `estimated` Clerk row (`:77`); Kennedy's served national figure no longer equals the printed Democrat column total | D005, D018 |
| (2b) 5/11 to Kennedy, 6/11 to Byrd | (2a)'s, plus Byrd gains a figure (the getters set's comment, `getters.py:55`) and a heading-map exception (1960, Alabama, Byrd) | (2a), D025 §3, D139 (4) |
| (3) None to any candidate (the alternative) | Kennedy, who received five of Alabama's electoral votes, has no Alabama figure: `assert_winners_have_pv` needs a (year, state, candidate) exemption once S14 runs it over the Clerk. (1960, Alabama) cannot go in D140 (4)'s set, because the edition prints figures there and a listed pair with rows fails (E17-S14's D140 (4) set AC in `backlog-pv-clerk.md`) | D026 (the guard's grain) |

The architect's recommendation, not a ruling: (1), or (3) if the owner judges crediting Kennedy with
the whole figure the larger claim. Never (2): it assumes voters divided a slate they voted for whole,
which no printing records (D005).

**F2, 1964 Alabama.** (a) Johnson, by the rule, with a popular-vote figure note recording what the
edition prints (recommended unless a citable source is found). (b) The state's total only, on a cited
public-domain source for the [HC]. Neither costs a guard: Johnson received no Alabama electoral votes,
the same shape as 1948 Truman. No winner changes. **Re-ruled 2026-12-10 after code review: (b).** No
public-domain primary record was found (the edition's state section, p. 2, prints "Democratic" and
"Republican" only; the National Archives' 1964 page is silent); the owner ruled on secondary sources,
which agree that the May 5, 1964 Democratic primary chose an unpledged slate and that neither Johnson
nor electors pledged to him were on the November ballot. An official record found later is added to
the citation.

**F3, 1960 Mississippi (B3).** (a) The state's total only (recommended): the note says the electors
"later agreed to support" Byrd, a tie made after the vote, and the published `BYRD_1960_NOTE`
(`party_catalog.py:305–308`) already describes these as votes for unpledged Democratic electors.
(b) Byrd: amends D025 §3; the stored heading is NULL, so no heading-map exception.

**F4, lines printed apart** (1936 New York American Labor; 1968 New York Liberal and Courage, Kansas
Conservative; 1972 New York Liberal and Conservative, Alabama National Democrat). (a) The state's
total only (recommended; consistent with §11.3). (b) Owner exceptions, line by line, each with a
citation for the [HC]. **Re-ruled 2026-12-10 after code review:** (a), plus a written path to (b).
Review showed (a)'s national effect: Wallace's 1968 figure is 447,785 fewer than totals that include
the Kansas and New York lines (Kansas 88,921 and New York 358,864), and Nixon's and McGovern's 1972 New York figures lack the
Conservative 368,136 and Liberal 183,128. Those totals come from compilations that differ from the
Clerk elsewhere, so they cannot be matched on the Clerk's figures (D137 (2), D005), and the editions'
state sections print these lines under party labels only, so no printing ties them. Each line takes a
state-total note now; a line may later be credited whole to a candidate where an official,
public-domain record ties it to him, as an owner exception approved line by line in its
transcription story (D141 (5)).

**F5, 1952 South Carolina (B2).** Confirm: Eisenhower, on the edition's note ("for Republican
candidates").

**F6, electors voting otherwise** (C3–C7, and 1976–2016 by 16.9). Confirm, as a class: the
column's nominee, plus a popular-vote figure note recording the other electoral votes; each other
candidate has no figure in that state. **Widened 2026-12-10 after code review** to any number of
electors and other candidates (2016 Texas and Washington, two other candidates each; D141 (7)).

**B8 (no fork; the rule settles it).** 1972's Libertarian figures go to Hospers: his nominating party
is `libertarian` (`party_catalog.py:642`). This makes the getters set's comment untrue for the Clerk
(amends D025 §3), and the set stays a guard exemption. UCSB's stale-exemption check reads UCSB's rows
only (`ucsb/reconcile.py:477–483`), so it is not affected unless UCSB holds a Hospers row (INFERRED
that it holds none, since local builds pass that check).

**Note serving.** Confirm 16.5's "decided now".

Under every option, D139 (4) (stored heading; exceptions) and D025 §3 (B8) are amended, and D018
gains a sentence for a fused cell (taken as printed). D077 and D140 (3) are affected, not amended.

### 16.9 Limits

- **Readings.** Fourteen of the twenty-four cases were read twice on the page image (a reader and
  the parent). Four were read once on the image and agree with #727's checksummed transcription
  (A6, B3, B4, B8). A1 was read once on the image, its notes also by OCR; its markers for
  Colorado, Connecticut and Missouri are uncertain. C2 was read once, by the parent; A5, C3, C5 and
  C7 once, by a reader. The electoral-vote splits in C3, C5 and C7 were not cross-checked against the
  spine here; the detector's real-data run does that (16.5). Group D's "every other noted cell" list
  rests on the readers' single page-image readings.
- **1964 Alabama** rests on secondary sources (16.8 F2); no public-domain primary record was found.
- **One page-image tile** (1960, p. 51, the columns from Socialist-Labor to Total, Louisiana to Rhode
  Island) could not be read in the tool as rendered; the same rows were read from a second crop.
- **1920–1940 electoral votes** are not printed by candidate; the spine's are used.
- **1976–2024.** The same rule applies, matching §11.3's frozen rule (`research-pv-source.md:330–334`)
  except where §11.3 ties a line to a candidate through the candidate list, a printing this rule does
  not read. The detector flags the 1976–2016 cases of electors voting otherwise (F6's class); anything it flags that no
  class ruling covers stops for the owner. It cannot see §11.3's candidate-list ties, so E17-S9 and
  S10 each list every line §11.3 tied to a nominee through the candidate list, say whether the
  national table prints it inside the nominee's cell, and put each line printed apart to the owner
  before merge.
- **[HC] items** are named in 16.2 and 16.8. Settled by the owner's ruling on secondary sources:
  whose electors 1964 Alabama's Democratic line carried (F2 (b)). Not settled here: which of 1968
  Alabama's lines carried which candidate; whom 1960 Louisiana's and Mississippi's, 1968 Kansas's
  and New York's lines were for (F4's path to cited exceptions).
- What the 1920–1932 state sections print for the split Republican lines is recorded in §12.2 and is
  outside this section (16.1).

## 17. The Clerk overlap gates' open parameters: gate 2's basis and the UCSB report's ratchet (#740, D-e, D-b)

**Date:** 2026-12-10 · **Issue:** #740 (E17-S4) · **Settles:** D137's open questions D-e and D-b, on
the owner's ruling (recorded as a new D-entry, D142 at the time of writing) · **Authors:** the
`architect` agent drafted the design; the owner rules

**Question.** D137 (4) keeps D051's three overlap gates for the Clerk against MIT over the Clerk–MIT
overlap years (1976–2024). That comparison fails the build. The Clerk against UCSB over 1920–2024
is reported, locally (`decisions.md:8635–8648`). D137 leaves two parameters open. **D-e:** which
side is the reference side of D051 gate 2's relative difference for the Clerk–MIT pair. Today the
relative difference is `|MIT − UCSB| ÷ max(UCSB, 1) × 100` (`src/usvote/pv/overlap.py:328–332`,
`:386–391`), which is asymmetric by decision (D051, `decisions.md:2762–2765`). **D-b:** whether a
ratchet guards the Clerk–UCSB report.

**Terms.** *The reference side* is the side whose figure is the basis of D051 gate 2's relative
difference. On the Clerk basis, for example, the relative difference is the difference as a share
of the Clerk's figure. Choosing a reference side is a mechanical choice, not a verdict on either
figure.

Design only; no code. Points worked out rather than read are marked INFERRED.

### 17.0 Verdict

**Owner's ruling (2026-12-10):** F1–F4, option (a) on each, as recommended below; recorded as
D142.

The items are numbered as the forks in 17.5.

1. **D-e, Clerk–MIT (F1): MIT is the reference side**, `|Clerk − MIT| ÷ max(MIT, 1) × 100`, at
   D051's 1% flag line and 15% fail line, both strict.
   - The check guards the Clerk's rows (D137 (4)). With MIT as the reference side, each cell's lines
     are fixed vote counts that no Clerk-side change can move.
   - On the one measured shape near the fail line, the MIT basis leaves the most room of the
     one-sided bases. That shape is MIT's New York figure including a line the Clerk prints apart:
     1992 New York Republican reads 13.00% on the MIT basis and 14.94% on the Clerk basis.
   - Rejected: the Clerk basis, the mean, the larger figure (`/ max`) and the smaller figure
     (`/ min`) (17.1).
2. **The no-magnitude property (F2).**
   - The basis does not decide it, because every basis inverts.
   - It no longer binds on the Clerk–MIT pair, since both sides are public.
   - `OverlapKey` stays as it is, with no numeric field.
   - The Clerk–MIT result gains a separate difference list that carries both public figures,
     state totals included. That list is E17-S21's instrument.
   - The property binds on the Clerk–UCSB report's output exactly as it bound on MIT–UCSB's.
3. **What the Clerk–UCSB report computes (F3): §12.7's rule**, on the loaded rows. There is no
   D051 gate 2 for that pair, so the pair needs no basis. D137 (4)'s "reported at D051's thresholds"
   is read as §12.7's bars (rules 13–14), which are already aligned with D051 gates 1 and 3.
4. **D-b (F4): no ratchet.** Every regression class a ratchet could see has a guard in criteria
   E17-S8, S9 to S13, S14 and S15 set (none is built yet), except two:
   - A transform or correction change that moves a loaded Clerk figure away from its
     transcription.
   - A change in UCSB's parsed figures: no guard pins a UCSB figure, and E17-S15 retires the
     MIT–UCSB gate, the one check that sees one today (1976–2024, locally).
   - A ratchet would see either only on a machine holding UCSB, never in CI, and only in
     state-years that already agreed. Nothing public reads UCSB's 1920–2024 rows (D139 (7)).
   - The report stays a printed measurement with no build or test consequence.

### 17.1 D-e: D051 gate 2's basis, per pair

**Basis and property are independent.** Take an attributed cell, the public side's figure P and a
relative difference r. Every basis inverts to the other side's figure O:
- on P's own basis, O = P × (1 ± r);
- on O's basis, O = P ÷ (1 ± r), the form `research-pv-overlap.md` works through at `:111–112` and
  in §5.3 (`:386–390`);
- on the mean of the two, O = P × (2 ± r) ÷ (2 ∓ r). (From r × (O + P) ÷ 2 = |O − P|.)

So the basis is chosen here on measurement grounds only. The no-magnitude property is settled in
17.2 by what each pair **emits**.

**What D051 gate 2 compares.**
- It compares `candidate_votes` per (year, state, candidate), for keys both sides carry
  (`overlap.py:370–375`, `:386–391`). Both lines are strict `>` (`:334–336`).
- A key only one side carries enters neither list (`:400–402`).
- The state total is not compared.
- Only Electoral College recipients carry rows (D007, cited at `decisions.md:2803–2804`). Other
  Electoral College recipients have no popular-vote line in either source
  (`research-pv-source.md:336–339`), so they carry no cell. In 1976–2024 the cells are therefore the
  two nominees in each of 51 jurisdictions, 102 a year (`decisions.md:2788–2789`).

**What each option does to the lines.** Write the line as a share of the Clerk's figure. On the
MIT basis with line L, a cell where the Clerk's figure is below MIT's fails at Δ/Clerk >
L ÷ (1 − L); a cell where it is above fails at L ÷ (1 + L). On the mean, the bounds are
L ÷ (1 − L/2) and L ÷ (1 + L/2).

| Reference side | 15% line, Clerk below MIT | 15% line, Clerk above MIT | 1% line, below / above |
|---|---|---|---|
| Clerk | 15% | 15% | 1% / 1% |
| MIT (recommended) | 17.65% (0.15 ÷ 0.85) | 13.04% (0.15 ÷ 1.15) | 1.010% / 0.990% |
| mean | 16.22% (0.15 ÷ 0.925) | 13.95% (0.15 ÷ 1.075) | 1.005% / 0.995% |
| `/ max` (larger figure) | as MIT | as Clerk | as MIT / as Clerk |
| `/ min` (smaller figure) | as Clerk | as MIT | as Clerk / as MIT |

Every option still fails a figure off by a factor of ten in either direction, which is what D051's
15% line is for (`decisions.md:2780–2782`):
- On the MIT basis, a Clerk figure ten times MIT's reads 900% and a tenth of it reads 90%.
- On the mean, both read 9 ÷ 5.5 = 164%.

**Measured cells.** These come from `research-pv-clerk-overlap.md` (Δ is Clerk minus MIT). Only the
nominee cells matter for D051 gate 2. Of the 39 differing state-years (§11.4):
- 23 differ on the state total only, so they enter neither D051 gate 1 nor gate 2:
  - 1976 CO; 1988 NM; 1992 VA, WI; 2000 MA; 2008 NY, NC;
  - 2020 CO, DC, HI, IL, IN, MT, RI, SC, WV;
  - 2024 AZ, DE, DC, GA, NY, RI, SC.
- The other 16 carry 25 non-matching nominee cells:
  - seven New York cells, 1980–1992 (table below);
  - 17 small cells (below);
  - one one-sided cell, Nebraska 2000 Republican. §11's Clerk side, read from the candidate list,
    has no Republican line there (`research-pv-source.md:411–413`).

| Cell | Clerk | MIT | Δ | ÷ Clerk | ÷ MIT (= ÷ max) | ÷ mean |
|---|--:|--:|--:|--:|--:|--:|
| 1980 NY R | 2,637,700 | 2,893,831 | −256,131 | 9.710% | 8.851% | 9.261% |
| 1984 NY R | 3,376,519 | 3,664,763 | −288,244 | 8.537% | 7.865% | 8.187% |
| 1984 NY D | 3,001,285 | 3,119,609 | −118,324 | 3.942% | 3.793% | 3.866% |
| 1988 NY R | 2,838,414 | 3,081,871 | −243,457 | 8.577% | 7.900% | 8.225% |
| 1988 NY D | 3,255,487 | 3,347,882 | −92,395 | 2.838% | 2.760% | 2.798% |
| 1992 NY R | 2,041,690 | 2,346,649 | −304,959 | 14.937% | 12.996% | 13.899% |
| 1992 NY D | 3,346,894 | 3,444,450 | −97,556 | 2.915% | 2.832% | 2.873% |

Arithmetic: r_Clerk = |Δ| ÷ Clerk; r_MIT = r_Clerk ÷ (1 + r_Clerk), since MIT = Clerk + |Δ| in every
row; r_mean = 2·r_Clerk ÷ (2 + r_Clerk). For example, 304,959 ÷ 2,041,690 = 0.149366, then
0.149366 ÷ 1.149366 = 0.129955 and 0.298732 ÷ 2.149366 = 0.138986. MIT's figure is the larger in
all seven rows, so `/ max` equals the MIT basis and `/ min` equals the Clerk basis.

The 17 small cells:
- 1976 Indiana R and Iowa R;
- 1992 Florida D;
- 2004 South Carolina D;
- 2016 Maryland R and D;
- 2020 Georgia R and D, Mississippi R and D, North Carolina R, Wisconsin R and D;
- 2024 Maine R and D, Virginia R and D.

All of them are below 0.17% on every basis. The largest is 1976 Indiana R: 2,000 ÷ 1,185,958 =
0.169% (Clerk basis) and 2,000 ÷ 1,183,958 = 0.169% (MIT basis). The largest in 2020–2024 is 2024
Virginia D: 1,617 ÷ 2,335,395 = 0.069%.

**What the measurement shows.**
- The flag set is the same on every basis: the seven New York cells. The smallest of them, 2.760%,
  is far above 1%, and the largest cell outside them, 0.169%, is far below it.
- The fail set is empty on every basis.
- The bases differ only in headroom. Hold MIT's 1992 New York Republican figure fixed and lower the
  Clerk's. D051 gate 2 fails:
  - on the Clerk basis below 2,346,649 ÷ 1.15 = 2,040,564, which is **1,126 votes** away (0.06 pp
    under the line);
  - on the mean below 2,346,649 × (1 − 0.15 ÷ 1.075) = 2,019,210, which is 22,480 votes away;
  - on the MIT basis below 0.85 × 2,346,649 = 1,994,652, which is 47,038 votes away.

**Where the New York cells come from.**
- In 1980–1992, MIT's New York nominee figures add lines that neither of the Clerk's printings
  credits to a nominee (`research-pv-source.md:342–346`, `:454–457`).
- Under D141 (1), applied to 1976–2024 by D141 (11), a line with no tie stays in the state's
  total, and E17-S9 and S10 put each line printed apart to the owner before merge
  (`decisions.md:9008–9017`, `:9091–9094`). The Clerk's cells are therefore expected to stay as §11
  read them unless the owner credits a line (INFERRED; E17-S10 re-transcribes).
- These are differences in what each source sums into a nominee's figure, both recorded, not a
  transcription fault on either side.

**The population caveat.** §11.4's primary tier only approximates D051 gate 2's cells:
- The tier includes the state total, and D051 gate 2 does not compare it.
- For 2000–2024, §11 took the Clerk's nominee figures from the candidate lists, adding lines the
  candidate list labels as the nominee's (`research-pv-source.md:326–335`, `:404–406`).
- E17-S9 reads the national table instead (D137 (2)), under D141, which does not read the
  candidate-list tie (`decisions.md:9091–9094`; §16.9, `research-pv-source.md:2386–2392`). Cells
  can move either way:
  - Nebraska 2000's one-sided cell is expected to pair, because MIT follows the national table
    there (`:411–413`).
  - A line the national table prints apart from a nominee's cell would produce a cell of the New
    York shape. None is measured.
- On MIT's side, §11.8 says `compare` applies §11.3's rule through the package's own MIT path
  (`:499–501`). The MIT figures above are therefore what MIT's loaded rows carry (INFERRED from
  that statement).

**Why MIT should be the reference side for the Clerk–MIT pair (recommended).** The reasons are
mechanical:
1. *Which side the check guards.* D137 (4) says a difference in 1976–2016 "measures ingestion
   fidelity, which is what a broken Clerk parser would break" (`decisions.md:8636–8638`).
   - The Clerk's rows change with every transcription story (E17-S9 to S13) and every correction
     constant.
   - MIT's rows change only when the MIT file changes, and D052's guards pin that file's years
     (`decisions.md:2878–2892`).
   - With MIT as the reference side, each cell's 1% and 15% lines are fixed vote counts that no
     Clerk-side change can move. On the Clerk basis or a symmetric one, the line moves with the
     figure under test.
2. *Headroom on the shape that occurs.* The only cells near either line have MIT's figure including
   a line the Clerk prints apart. On that shape, the MIT basis gives the most room of the one-sided
   bases and the Clerk basis the least.
   - D051 set its fail line at 15% rather than 10% so that it would not sit near live data
     (`decisions.md:2780–2782`). On the Clerk basis, the line sits 0.06 pp from 1992 New York.
   - A D051 gate 2 failure on a cell whose difference is a printing convention D141 has already
     ruled would fail the build with nothing on either side to fix.
   - On the opposite shape (the Clerk's figure above MIT's), the MIT basis is the strictest, at
     13.04%. No measured cell of that shape exceeds 0.17%.
3. *Continuity of form.* Today the reference side is UCSB, the side the served MIT figure is
   checked against. With MIT as the reference side, the side checked against is again the
   reference, and the served side (the Clerk, from E17-S19) is again the one being measured. D051
   states the UCSB basis without a reason (`decisions.md:2762–2765`;
   `research-pv-overlap.md:117–119`), so this is §17's reading, not something inherited from D051.
4. *Cost.* The change is the same under every option: the divisor column (`overlap.py:386–391`)
   and the two messages (`:457`, `:462`). The `max(…, 1)` guard stays (`.clip(lower=1)`, `:389`).
   The guard changes no outcome at either line: with MIT at 0, a Clerk figure of 1 or more reads at
   least 100% with or without it, and 0 against 0 flags on neither. No test at the lines can observe
   it; it is kept for finiteness only.

**Rejected options.**
- *Clerk basis:* the line moves with the figure under test, and 1992 New York has 0.06 pp of
  headroom.
- *Mean:* no side is privileged. But D137 (4) gives the check a direction, the lines move with both
  figures, and the headroom (22,480 votes) falls between the two one-sided bases.
- *`/ max`:* equals the MIT basis on every measured cell above 1%. But it switches the reference
  side cell by cell, so a cell's line depends on which figure is larger. It is harder to state and
  gains nothing measured.
- *`/ min`:* the strictest option, with 1992 New York at 14.94%.

**The Clerk–UCSB pair.** Whether the report computes D051 gate 2 at all is fork F3. The sources
read three ways:
- D137 (4) says the pair is "reported at D051's thresholds" (`decisions.md:8641–8643`).
- E17-S15, as written before this ruling, said the report "prints rates and kind codes only".
- §12.7's kind codes carry "no magnitude, no direction" (`research-pv-source.md:802`).

Under F3 (a), recommended, the report computes §12.7's rule. Its bars are aligned with D051 gates 1
and 3 (rules 13–14, `:815–819`), it has no gate-2 analogue, and the pair needs no basis.

Under F3 (b) or (c), UCSB would be the reference side:
- It follows the same pattern as F1, where the side checked against is the reference.
- It is `research-pv-overlap.md` §2's existing definition (`:117–119`).
- The report would emit keys and counts only (17.2).

### 17.2 The no-magnitude property, per pair

**Today.**
- `OverlapKey` carries no numeric field (`overlap.py:181–190`). The reason is that MIT is CC0, so
  an attributed relative difference would let a reader recover the UCSB figure (`:32–40`,
  `:175–178`).
- A field-set test pins that (`tests/unit/test_pv_overlap.py:127–137`).
- The raised message names keys only (`overlap.py:420–421`).
- `WarehouseResult.overlap` carries the report on that understanding (`warehouse.py:126–140`).

**Clerk–MIT: the property does not bind.**
- Both sides are public. MIT is CC0 (`research-pv-clerk-overlap.md:11–12`).
- The Clerk's figures are works of the U.S. Government under 17 U.S.C. §105 (§11.1,
  `research-pv-source.md:302–305`; §12.1, `:554–556`), and their transcriptions are committed
  (D138 (f), `decisions.md:8777–8782`; rationale `:8797–8799`).
- Inverting a relative difference from this pair recovers a figure that is already public, so
  D030's inversion argument (`overlap.py:32–40`) does not reach the pair.
- The Clerk's `redistributable=false`, from E17-S14 until E17-S19, is a publication flag, not a
  license term. D139 (8): until E17-S19, `redistributable` means "published" as well as "licensed"
  for that one row (`decisions.md:8866–8871`).

**What the Clerk–MIT result emits, and E17-S21.** E17-S21 lists each differing 2020 and 2024
state-year with the two figures and §11.4's category (`backlog-pv-clerk.md:1211–1212`). It names
E17-S15's output as "the instrument that lists them" (`:1219`). Today the gates emit keys of
one-sided cells and of cells above 1% (`overlap.py:400–402`). On §11's reading, that would list
**none** of the 22 state-years E17-S21 needs:
- 16 differ only on the state total, which is not compared (2020: 9; 2024: 7).
- The other six carry nominee cells, all below 0.07% on every basis (17.1).

So E17-S21's dependency cannot hold on today's emission. Fork F2 options:
- **(a) A separate difference list (recommended).** The Clerk–MIT result gains a list covering the
  Clerk–MIT overlap years. It is reported, never raised on.
  - Its entries are every (year, state, candidate) cell whose two figures are unequal, and every
    (year, state) whose two state totals are unequal, each with both figures; and every cell or
    state total only one side carries, with the absent side's figure empty (the owner's
    clarification, 2026-12-10; Nebraska 2000 Republican is the measured case).
  - It is a new type. `OverlapKey` and its field-set test are unchanged; only the reason in their
    docstrings is restated (17.4). A key type stays numeric-free for every pair, and the figures
    travel in a type only the Clerk–MIT pair builds.
  - The list compares state totals, which D051 gates 1 and 2 do not. It adds a comparison, not a
    gate.
  - §11.4's category stays a hand-written attribution in E17-S21 (`research-pv-source.md:392–394`);
    the list supplies the keys and figures.
  - How the page stays in step with the list is E17-S21's plan.
- **(b) No list.** E17-S21 builds its own, from the warehouse or from `scripts/clerk_crosscheck.py`.
  E17-S21's dependency text changes. The crosscheck tool is a research tool for hand tables
  (CLAUDE.md, "Clerk cross-check"), not the loaded rows.
- **(c) Numeric fields on `OverlapKey`.** Rejected: the key type would then permit a magnitude on a
  pair whose output must not carry one, which is what the field-set test exists to stop.

No option publishes a figure. E17-S21 publishes, and it already carries its `ba` wording criterion
(`backlog-pv-clerk.md:1214`), so this section has no `ba` flag section.

**Clerk–UCSB: the property binds, as it did for MIT–UCSB.**
- UCSB is `redistributable=false` (`overlap.py:34`; D016, `decisions.md:381`; D022, `:779`) and the
  Clerk's figures are public. Any attributed relative difference therefore lets a reader recover a
  UCSB figure: `UCSB = Clerk ÷ (1 ± r)` on the UCSB basis, `Clerk × (1 ∓ r)` on the Clerk's. That is
  exactly what `UCSB = MIT ÷ (1 ± r)` did.
- The report may emit what §2 allows (`research-pv-overlap.md:69–75`, `:109–115`): rates, counts
  above thresholds and keys, plus §12.7's kind codes (rule 12, `research-pv-source.md:812–813`; the
  owner's carve-out, `:834–836`).
- It may never emit:
  - a per-cell difference;
  - a maximum relative difference or a per-year extreme (`:109–115`; the §5.3 chain, `:386–399`);
  - any description below §12.4's level (`research-pv-source.md:705–706`).
- The owner's 2026-12-06 carve-out still applies. It covers a kind code that shows a UCSB figure
  equals a Clerk figure, or a sum or difference of Clerk figures (`:659–661`, `:834–836`).
- The report's output type gets its own field-set test, as `test_pv_overlap.py:127–137` does for
  `OverlapKey` today.
- The report is local only. Its output reaches the public repository if it is pasted into a PR body
  as local evidence (the UCSB-backed control test is a merge precondition, `pv/CLAUDE.md:15`), so
  whatever it prints must pass §2's test (INFERRED).

### 17.3 D-b: what the Clerk–UCSB report computes, the residual risk, and the ratchet

**First, what the report computes (F3).** There are two candidate rules:
- *D051's cell rule (gates 1 and 2):* a full outer join at (year, state, candidate), comparing
  `candidate_votes`, giving the per-cell exact-match rate per year and overall. A one-sided key
  lowers the rate (`overlap.py:248–254`, `:370–402`).
- *§12.7's rule,* per state-year:
  - the state-year tier: the Republican and Democratic nominee lines, plus the state total where the
    Clerk prints one;
  - the line tier: every candidate both sources print;
  - a candidate one side does not print is not scored (rule 5, `research-pv-source.md:792–794`);
  - kind codes, the count of state-years where the candidate with the most popular votes in the
    state differs, and the two-party margin (rules 8, 9 and 14; `:798–806`, `:818–819`).

The two rules measure different things before 1976:
- §12.7's tiers include the state total, and D051's cell rule does not. §12.4 found most
  differences in the total (74 state-years, `:689–690`).
- A one-sided candidate lowers the exact-match rate but is not scored under §12.7.
- The bases differ: cells against state-years and lines.

A floor taken from §12.4 and checked against D051's cell rule would therefore compare unlike
metrics. Options:
- **(a) §12.7's rule (recommended).** It is comparable in kind with the only published baseline
  (§12.4), it already yields the kind codes E17-S15 prints, and its bars are the D051-aligned ones.
- **(b) D051's cell rule.** It reuses `compute_overlap_report`, but it compares no totals and its
  rates are not comparable with §12.4's.
- **(c) Both.** Two instruments for one disclosure.

Even under (a), a run on the loaded rows will not reproduce §12.4's rates:
- §12.4 was hand-run on #727's transcriptions before D141.
- The loaded rows follow D141: 1960 Alabama's whole figure goes to Kennedy and 1964 Alabama's stays
  in the state's total (`decisions.md:9018–9030`). They also follow E17-S9 to S13's corrections
  (INFERRED).
- The code `grouping_differs` tests against Clerk figures in other columns (rule 9, `:805–806`).
  `dwh.pv_votes` does not carry those columns (`SHARED_PV_COLUMNS`,
  `src/usvote/pv/schema.py:36–44`). E17-S15's plan decides whether the report reads the
  transcriptions through a seam or drops that code.

**Then, the residual risk.** A **ratchet** here means a pinned per-year agreement count that a test
checks each new run against. A fall below the pin fails, and a rise is locked in by raising the pin
in the same change. It earns its place only if it catches a regression no other guard does. For
1920–1972, where the report is the only comparison between sources, the guards are:

| Regression | Guard | Where |
|---|---|---|
| A misread or mistyped figure | column checksums; row checksums where printed; second readings | D137 Follow-on (`decisions.md:8706–8710`); E17-S9 to S13 shared criteria (`backlog-pv-clerk.md:636–638`) |
| A missing year | the Clerk coverage guard | D137 (4) (`decisions.md:8645–8648`); E17-S15 (`backlog-pv-clerk.md:929–931`) |
| A missing state-year | the D024 roster check, per state-year | D139 (7) (`decisions.md:8858–8861`) |
| A figure credited to another candidate, or an unruled case | the D141 (10) detector; the heading check against `nominating_party` | `decisions.md:9076–9086`; `backlog-pv-clerk.md:847–852` |
| 1920's derived state totals | the derived-total assert | `backlog-pv-clerk.md:794–796` |
| A Clerk row matching no Electoral College row | `assert_db_pv_matches_ec` | `backlog-pv-clerk.md:845–846` |
| A change in UCSB's parsed figures | none pins a figure: UCSB's parse asserts (sums against the page's totals row, percent consistency, no zero, no residual cell) catch internal inconsistency only; the roster, `_scope_years` and `TestRealCorpus` check coverage and parseability. Until E17-S15 the MIT–UCSB gate sees it for 1976–2024, locally; S15 retires that gate | `src/usvote/ucsb/parse.py`; `pv/CLAUDE.md:11`, `:15` |

**What is left.** Two classes, and the Clerk-side guards above are criteria of E17-S8, S9 to S13,
S14 and S15, none built yet.
- A transform or correction change that moves a loaded 1920–1972 Clerk figure away from its
  transcription while every check stays green. The checksums run on the transcription, the heading
  stays right and the detector stays green.
- A change in UCSB's parsed figures, for example a parse or reconcile change that moves figures
  between candidates while the page's sums and percents still hold. No guard pins a UCSB figure,
  and none can be committed without committing UCSB-derived data (D022). Once E17-S15 retires the
  MIT–UCSB gate, only a ratchet would see it.
- A ratchet would see either class only:
  - in state-years where the Clerk and UCSB agreed before the change (in §12.4's sample, 73.5% of
    344 state-years on the state-year tier and 87.2% of 1,083 lines on the line tier,
    `research-pv-source.md:685–686`);
  - on a machine holding UCSB;
  - never in CI.
- The guard that would see it everywhere, in CI, is a check that the loaded rows plus the
  non-candidate cells reproduce each edition's printed column totals. E17-S14's derived-total
  assert does this for 1920 (`backlog-pv-clerk.md:794–796`). Widening it is a suggestion for
  E17-S14's plan, not part of D-b (INFERRED).
- D052 places a single-source question at the source's own seam (`decisions.md:2878–2881`); its
  guard works because a committed constant remembers the newest year MIT carried. It pins years,
  not figures, and no constant at UCSB's seam could remember a UCSB figure without committing it
  (D022), so no answer is built there.
- Nothing on the public path reads UCSB's 1920–2024 rows. The Clerk ranks first (D139 (3)), and
  `pv_redistributable` never falls through. On `pv_preferred`, only 1964 District of Columbia and
  the interim partial load fall through to UCSB (`decisions.md:8858–8865`).

The residual risk is small: the first class is better guarded by the column-total check, and the
second reaches nothing public. KISS favors no ratchet. The owner confirmed this on the corrected
rationale (2026-12-10): UCSB is not re-scraped, any re-parse reads the local copy, and pulling
UCSB's 2028 figures is not planned.

**Options (F4).**
- **(a) No ratchet (recommended).** The report is a printed measurement with no build or test
  consequence, and E17-S15's "applies E17-S4's ratchet if any" drops. Revisit only if some output
  comes to read UCSB's 1920–2024 rows beyond D139 (7)'s two fall-through cases.
- **(b) Report only now, revisit after E17-S9 to S13 and E17-S16.** The same as (a) now. E17-S16
  gains an owner criterion to rule D-b again from the report's first full run.
- **(c) A ratchet, pinned from the report's own first run per year.**
  - *What it pins:* per year, counts rather than percentages:
    - agreeing state-years out of state-years compared, on §12.7's state-year tier;
    - agreeing lines out of lines compared, on its line tier;
    - the count of state-years where the candidate with the most popular votes in the state
      differs, pinned at 0.
  - *What it does not pin:* per-state kind sets, which every correction would churn. Nor §12.4's
    figures: those are a sample of 7 of the 14 elections from 1920 to 1972 and none of 1976–2024,
    computed before D141 on another reading.
  - *Where the pins live:* a hand-written literal in a committed test module, so a change is visible
    in a diff and there is one source of truth.
    - Per-year counts at §12.4's level are the class §2 publishes (`research-pv-overlap.md:69–75`),
      under the equality carve-out (`:79–89`).
    - A pin moved by a named correction makes a chain across commits:
      - A rise says UCSB's figure equals the corrected Clerk figure.
      - A fall says UCSB's figure equaled the earlier transcribed one.
      - Both are equalities with a public figure (INFERRED that the carve-out covers both), and
        each pin change gets the §2 check in review.
    - Rejected home: an uncommitted local file named by an environment variable, which would be per
      machine and unreviewed.
  - *How it skips in CI:* the test skips when `USVOTE_UCSB_HTML_DIR` is unset or UCSB is not loaded,
    and never fails for that reason (D022). It runs locally as a merge precondition, following the
    `TestRealCorpus` precedent (`pv/CLAUDE.md:15`). Whether it runs over a built warehouse
    (integration tier) or computes in process is E17-S15's plan.
  - *A partial transcription set:* the test checks every pinned year and fails on a loaded year
    with no pin. Each of E17-S9 to S13 adds its years' pins after a local run, and E17-S16 confirms
    the pins cover every year of the report's span (1920–2024).

### 17.4 Impact list

| File | Change | Story |
|---|---|---|
| `.claude/specs/decisions.md` | D142, appended | #740, after the ruling |
| `src/usvote/pv/overlap.py:386–391` | the divisor becomes MIT's figure under F1's recommendation; `max(…, 1)` kept | S15 |
| `src/usvote/pv/overlap.py:328–332` | the basis docstring restated for the Clerk–MIT pair | S15 |
| `src/usvote/pv/overlap.py:457`, `:462` | "of the UCSB value" becomes "of the MIT figure"; "MIT/UCSB" becomes "Clerk/MIT" | S15 |
| `src/usvote/pv/overlap.py:32–40`, `:175–178`, `:194–196` | the no-magnitude reason restated per pair (module docstring, `OverlapKey`'s and `OverlapReport`'s): no licensing reason for Clerk–MIT; binds on the Clerk–UCSB report's output. This row, with the next row and the `test_pv_overlap.py`, `warehouse.py` and `pv/CLAUDE.md` rows, is the one list of sites that state the reason | S15 |
| `src/usvote/pv/overlap.py:193–217` | `OverlapReport` (or the Clerk–MIT result) gains the difference list, under F2 (a); the Clerk–UCSB report's output type is distinct from it and reaches no type that carries a figure | S15 |
| `tests/unit/test_pv_overlap.py:127–137`, `:819–831` | the field-set test stays and its docstring reason (`:130–135`) is restated; a new field-set test on the UCSB report's output type; basis tests (17.5, F1) | S15 |
| `src/usvote/pv/overlap.py:44–46`, `:420–421`; `src/usvote/pv/__init__.py:29–30`; `src/usvote/__main__.py:450–451`; `tests/unit/test_entry_points.py:818–819` | the same reason restated per pair | S15 |
| `src/usvote/warehouse.py:126–140`, `:366–369` | `WarehouseResult.overlap`'s comment restated per pair; the step adds the Clerk–UCSB report | S15 |
| `src/usvote/hybrid.py:96`, `:510` | the shared `read_overlap_frames` read moves to the Clerk's own rows and MIT's, which moves D051 gate 3's input too; D-e does not touch gate 3, which is in percentage points | S15 |
| `src/usvote/pv/CLAUDE.md:11` | the basis sentence and the "No magnitude leaves the module" sentence restated per pair | S15 |
| `.claude/specs/backlog-pv-clerk.md:900–933`, `:937–949` | S15's criteria and implementation notes, answered (17.5) | #740, after the ruling |
| `.claude/specs/backlog-pv-clerk.md:1195–1219` | S21: the dependency holds under F2 (a); under F2 (b) it changes to "builds its own list" | #740, after the ruling |
| S9 to S13, S16 | affected only under F4 (c) | — |
| S14; the Clerk coverage guard | not affected | — |

### 17.5 Options put to the owner

**F1, D051 gate 2's reference side for the Clerk–MIT pair.**

| Option | Effect | Amends |
|---|---|---|
| (a) MIT, `\|Clerk − MIT\| ÷ max(MIT, 1) × 100` (recommended) | fixed lines per cell; 1992 NY R at 13.00%, 47,038 votes of headroom | D051 (the gate-2 basis clause, `decisions.md:2762–2765`, for the Clerk–MIT pair) |
| (b) Clerk | lines move with the figure under test; 1992 NY R at 14.94%, 1,126 votes of headroom | the same clause |
| (c) mean | both figures move the line; 1992 NY R at 13.90%, 22,480 votes | the same clause |
| (d) `/ max` or `/ min` | the reference side switches cell by cell; `/ max` equals (a) on every measured cell above 1%, `/ min` equals (b) | the same clause |

Every option amends the same clause, because the clause names UCSB. Story changes for every
option:
- E17-S15 criterion 1: "with E17-S4's gate-2 basis" becomes the ruled expression (D142).
- E17-S15 adds a test that pins the reference side in both directions with hand-written literals.
  - A cell with Clerk 850 and MIT 1,000 is not failed under (a): 15.0% is not above 15%. It is
    failed under (b), at 17.65%, and under (c), at 16.2%.
  - A cell with Clerk 1,160 and MIT 1,000 is failed under (a), at 16.0%. It is not failed under
    (b), at 13.8%, or (c), at 14.8%.

**F2, the no-magnitude property and E17-S21's instrument.**
- (a) **Recommended.** `OverlapKey` is unchanged. The Clerk–MIT result gains a difference list
  (every unequal cell and every unequal state total, with both figures, and every one-sided one with
  the absent figure empty), reported and never raised on. Amends nothing.
  - Story changes: E17-S15 gains criteria for the list, the restated reasons (17.4) and the UCSB
    output type's field-set test. E17-S15's implementation note (`backlog-pv-clerk.md:937–939`) is
    answered: the property binds on the UCSB report, not on Clerk–MIT. E17-S21 is unchanged.
- (b) No list. Amends nothing.
  - Story changes: E17-S21's dependency becomes "builds its own list from the loaded rows";
    E17-S15 gains the restated reasons only.
- (c) Numeric fields on `OverlapKey`. Rejected (17.2).

**F3, what the Clerk–UCSB report computes.**
- (a) **Recommended.** §12.7's rule on the loaded rows: the state-year tier, the line tier, kind
  codes, the count of state-years where the candidate with the most popular votes in the state
  differs, and the two-party margin. The bars are §12.7's rules 13–14. There is no D051 gate 2 and
  no basis. This clarifies, and does not amend, D137 (4)'s "reported at D051's thresholds" (the form
  D140 used for D017, `decisions.md:8900–8901`).
  - Story change: E17-S15's Clerk-vs-UCSB criterion gains "computes `research-pv-source.md` §12.7's
    rule …; its bars are rules 13–14", and `grouping_differs`'s input is left to E17-S15's plan.
- (b) D051's cell rule: gates 1 and 2 reported, with UCSB as the reference side and keys and counts
  only. Amends nothing; E17-S15's Clerk-vs-UCSB criterion says so.
- (c) Both. Amends nothing; E17-S15's Clerk-vs-UCSB criterion names both.

**F4, D-b.**
- (a) **No ratchet (recommended).** Amends nothing.
  - Story change: E17-S15's Clerk-vs-UCSB criterion drops "and applies E17-S4's ratchet if any".
- (b) Report only now, revisit after E17-S9 to S13 and E17-S16. Amends nothing.
  - Story changes: as (a), plus an E17-S16 criterion: "the owner re-rules D-b from the report's
    first full run".
- (c) Ratchet, as 17.3 sets out. Amends nothing; affects D022 (the skip) and puts each committed
  pin under §2's test.
  - Story changes: E17-S15 builds the test, which skips in CI. E17-S9 to S13 each add their years'
    pins after a local run, with the §2 check in review. E17-S16 confirms the pins cover 1920–2024.

**D142's header, built from the recommendations** (D139's form, `decisions.md:8806–8810`):
- "**Status:** Accepted by the owner on …, as a ruling on D137's open questions D-b and D-e. It
  takes effect with D137's acceptance (#742), and E17-S15 and S21 build it."
- "**Evidence:** `research-pv-source.md` §17 (#740), the architect's design."
- "**Amends (when D137 takes effect):** D051 (the gate-2 basis clause, for the Clerk-vs-MIT pair)."
- "**Clarifies, not amends:** D137 (4) ('reported at D051's thresholds', for the Clerk-vs-UCSB
  pair)." This line applies under F3 (a) only.
- "**Affected, not amended:** D022, D030, D052, D141."

### 17.6 Limits

- **The population.** §11.4's primary tier is not D051 gate 2's cell population (17.1). For
  2000–2024, E17-S9's national-table reading under D141 may add cells of the New York shape. Their
  size is unmeasured.
  - On the recommended MIT basis, such a cell fails once the line printed apart exceeds 17.65% of
    the Clerk's figure. The 1980–1992 cells of that shape reach 12.996% on the MIT basis and 14.94%
    on the Clerk basis.
  - If one fails, the build fails on a convention D141 has ruled. E17-S9 and S15's plans must say
    what follows, for example the owner crediting the line when E17-S9 or S10 puts it to the owner
    under D141 (11). This section does not decide that.
- **D051 gate 1's margin above its floor in 2020 and 2024 is unmeasured at the loaded grain.** On
  §11's reading (17.1's 25 non-matching cells), the per-cell exact-match rate is:
  - 2020: 95 of 102 cells (93.1%);
  - 2024: 98 of 102 (96.1%);
  - overall: 1,301 of 1,326 (98.1%).

  The 80% per-year floor allows 20 non-matching cells of 102: 82 of 102 is 80.4% and 81 of 102 is
  79.4%. That leaves 13 cells of slack in 2020 and 16 in 2024. The 90% overall floor allows 132 of
  1,326. These are estimates on §11's reading, not measurements. E17-S15's plan measures them after
  E17-S9 and S10.
- **Thin grounds for the basis.** Through 2016, agreement tests MIT's copy of the Clerk
  (`research-pv-source.md:316–317`). Only the seven New York cells tell the bases apart, so the
  recommendation rests on mechanics more than on measurement.
- **No UCSB figure is used** for any basis argument. None may be printed (§2).
- **The report's rates on the loaded rows will differ from §12.4's** (17.3). §12.4 is a disclosure
  of a sample, not a baseline the report must reproduce.
- **Guards not yet built.** The residual-risk table's Clerk-side rows rest on criteria for guards
  that E17-S8, S9 to S13, S14 and S15 have not yet built, as those criteria are written today.

## 18. House Clerk "Statistics" — the manual check of #727's single readings (#735)

**Date:** 2026-12-11 · **Issue:** #735 · **Companion:**
[`research-pv-clerk-manual-check.md`](research-pv-clerk-manual-check.md) (every item, its page and
its result)

**Question.** §12.4 and §12.6 left 123 figures with a single reading and 21 state recapitulations
OCR could not read, and §12.2 left the 1920 p. 3 footnote's referent open. D137's precondition is
that every one has a recorded second reading or eye check, every recapitulation is read, and the
footnote is resolved or disclosed (`decisions.md`, "#735 is done").

### 18.0 Result

- **75 named figures (1932–1972): 74 confirmed, 1 unresolved and ruled by the owner.** The
  unresolved one is 1972 Florida's Democratic figure: its candidate list prints 2,718,117, its
  recapitulation and the national table print 718,117, and the owner ruled 718,117 (18.2). Three
  of the 74 (1952 Colorado's, 1968 New York's and 1972 Idaho's totals) are confirmed on a best
  reading of a digit not fully legible on the page image (18.1).
- **1932's 48 state totals: all re-read from the same national-table cell** and equal to #727's
  transcription. The 1932 state sections print no total, so no second printing exists.
- **No transcription error was found**, so no figure is corrected.
- **All 21 recapitulations read**, and each "Presidential electors" Total equals the national
  table's Total.
- **The 1920 p. 3 footnote is located and disclosed**: it is printed on the Georgia heading, and the
  page does not say which of Georgia's lines it covers. Georgia's presidential lines carry figures,
  so 1920 Georgia has a Clerk row (companion §4). Whether the note covers the presidential figures
  is not known from the page (18.2, 18.6).
- **1960 Florida's 4 votes are not explained** by any printed line. The state section prints the
  same total over the same two lines, so the difference is the edition's own (disclosed).
- **The *Congressional District Data Book* item is dropped** (owner, 2026-12-11; 18.3).
- **The owner's spot-check** of 12 readings agrees with the page on every one (18.4).

### 18.1 Method

- **Where the second reading comes from.** A candidate figure (1932–1972) is read from the state's
  candidate list ("For Presidential Electors"). A 1948–1972 state total is read from the state's
  recapitulation, "Presidential electors" row. Five items depart from that, each named in its
  companion note: three candidate figures were read from the recapitulation (1948 Washington's
  Wallace, 1972 Florida's Democratic and 1972 New Jersey's Republican figures), and the District of
  Columbia's 1968 and 1972 totals were read from the candidate list, because that section prints no
  total. Of the 75 named figures, 31 were read from a candidate list and 44 from a recapitulation.
  1932's state sections print no total (§12.2), so each 1932 total was re-read from the national
  table's Total cell; #727's row checksums already covered all 48.
- **Sums of printed lines.** 15 of the 75 national figures are the sum of lines the state section
  prints separately: a residual column (`others`, `scat`), two lines joined by a brace (a fusion
  line, e.g. 1948 New York's Democratic and Liberal), two party lines a national-table note combines
  (1968 Alabama, note 1), or a state section with no printed total (District of Columbia 1968 and
  1972). The plan fixed no sum rule in advance. The rule as applied: the lines summed are those the
  national table's column heading, brace or note assigns to the cell, or, where the state section
  prints no total, every line of its candidate list. Each such figure is confirmed when those lines
  sum to it, and the companion names the lines.
- **Readers.** #727's transcription is the first reading. Each located page was rendered at 300
  dpi; the state's block was cropped by word position, or the page was cut into overlapping bands
  where a block could not be located. Seven read-only subagents, the *edition readers*, gave the
  second readings: one per edition, and one for 1920 p. 3. A fresh *third reader* re-read eight
  items. Both were given the state and the block to read, never a transcribed or earlier figure, and
  returned every line or cell as printed, marking what they could not read. The parent, the agent
  that ran the check, read with the transcription known, so its reading is not blind. Every
  confirmation rests on at least one blind reading.
- **Routing.** A reading that was unreadable (a crop that cut off the figures), unclear, that left a
  row's assignment to inference, or that contradicted the figure went to the third reader on
  full-width page bands, and then to the parent: eight items. Where the stated printing's reading
  was absent or unclear but the item's other printing gave a clear blind reading, that reading was
  taken and no third read run: two items (1948 Washington's Wallace figure, whose candidate-list
  crop missed the block, and 1972 New Jersey's Republican figure, whose candidate-list reading had
  an unclear digit consistent with the figure). A reading that *contradicts* the figure goes to the
  third reader and then to the owner as *unresolved*: one item, 1972 Florida's Democratic figure.
- **Digits not fully legible.** In three totals a digit is not fully legible on the page image: the
  last digit of 1952 Colorado (630,103) and 1972 Idaho (310,379), and the tens digit of 1968 New
  York (6,790,066). The edition reader's and the third reader's best readings are the transcribed
  figure in each, and so are the parent's. The row's printed cells sum to each figure, which is
  consistent with the reading but cannot settle the digit: the editions print totals that differ
  from their own cells (1960 Florida, 18.2), and #727's transcription was checked against those
  totals.
- **Count.** 145 items: the 123 single readings, the 21 recapitulations, and 1960 Florida's total.
  No figure was corrected, one was unresolved (owner-ruled), and no recapitulation differs.
- **No UCSB figure was opened.** Every comparison is between two readings of the Clerk's own pages.

### 18.2 What the edition prints, beyond the figures

- **1920 Georgia.** The footnote mark follows the heading "GEORGIA." The "For Representatives"
  lines name each district's candidate and print no figure; the presidential and Senate lines
  print figures. The footnote does not say which lines it covers, so whether Georgia's
  presidential figures are among them cannot be identified from the page.
- **1960 Florida.** The candidate list (p. 9) prints Democratic 748,700 and Republican 795,476 and
  no other line; the recapitulation prints the same two cells and a Total of 1,544,180, which is 4
  above their sum. §12.4's "Inside the
  Clerk's editions" note stands.
- **1972 Florida.** Candidate list (p. 10): Democratic 2,718,117. Recapitulation (same page):
  718,117, with a Total of 2,583,283, which equals 718,117 + 1,857,759 + 7,407. The national table
  prints 718,117 and 2,583,283. The owner ruled on 2026-12-11 that 718,117 is the figure used; the
  candidate-list figure is disclosed here and in §12.4's "Inside the Clerk's editions" note.
- **Readings that differ by layout, not by figure.** 1968 New York's recapitulation folds the
  national table's Peace and Freedom column into its Others cell (footnote 4: "Total vote for
  Courage Party and Peace and Freedom Party"). In the 1952 edition, New York's recapitulation
  prints "Blank and void" 87,813 where the candidate list prints Blank 87,766 and Void 47, and its
  note excludes blank and void ballots from the totals. That note is the 1952 edition's: in 1948,
  the national `others` cells for Massachusetts and New York carry blank ballots (companion §1).
  Neither changes a compared figure.

### 18.3 The *Congressional District Data Book* (dropped)

#735's third item asked for a third figure for 1952–1956 from the Census Bureau's *Congressional
District Data Book* (1963). The owner dropped it on 2026-12-11, as recommended. The owner ruled on
2026-12-06 that the Clerk is the source the project adopts, and that the UCSB comparison is
reported, not a test for adoption (§12.4, last paragraph). A third figure would only classify
1952's differences from UCSB, and would change no decision. No online full-view copy was found
(§12.6).

### 18.4 The owner's spot-check

Twelve readings, listed in the companion's §5: the eight items that went to the third reader and
four drawn at random from the rest (seed 735; the population and call are stated there). The
owner compared each with the page and signed off on 2026-12-11: all 12 agree. The owner was shown
each reading before comparing, so the check confirms readings rather than reading blind; for the
three totals with a digit not fully legible it adds no independent reading of that digit. The owner
ruled that 1972 Florida's Democratic figure is 718,117 (18.2). For 1932 Pennsylvania, the national
table's Scattering cell prints Jobless 725 (note 5) and Scattering 34 as one cell, transcribed as
759, and its Reynolds cell prints the Industrialist line's 659 (note 3). Whether a transcription
keeps a cell's two printed figures apart is an open question for E17-S8's format and E17-S13's 1932
transcription, not yet in their criteria (18.6).

### 18.5 Limits

- Each reader is a model reading a scan, as #727's first reading was. Withholding every earlier
  figure guards against anchoring, and the third read guards against a single misread. The owner's
  spot-check is the human check, and it was not blind (18.4).
- 1932's 48 totals have one printing; their second reading is of the same cell.
- Three totals rest on a digit not fully legible on the page image (18.1). The printed cells of
  each row are consistent with the reading but cannot settle the digit, and no reader saw it whole.
- The page images, the readers' returns and the work file `results.tsv` are kept outside the
  repository with #727's working files (D138), not committed.

### 18.6 Questions left for #742

- **1920 Georgia.** The footnote's scope is not stated, so whether Georgia's 1920 presidential
  figures came from State authorities is not known from the page. Whether the public path discloses
  that is for #742's acceptance entry, carried by E17-S13 (whose Known list names the footnote) and
  E17-S19/S20 for any public wording.
- **Two-figure cells.** 1932 Pennsylvania's Scattering cell (725 and 34) and its Reynolds cell
  (659) are open questions for E17-S8's format and E17-S13's transcription (18.4); #742 updates the
  Phase 1–4 story bodies on acceptance.
- **The reading-status vocabulary.** E17-S8's per-figure reading status (`second_reading`,
  `eye_check`, `single`) has no value for "printings disagree, owner ruled" (1972 Florida) and no
  qualifier for a digit not fully legible. The 1972 Florida difference reaches S8 through §12.4's
  "Inside the Clerk's editions" note, from which D137's follow-on draws its correction constants.
