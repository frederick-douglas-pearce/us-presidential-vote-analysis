# Accessibility baseline: the deployed dashboard

The first automated accessibility audit of the public dashboard
(`explore.us-presidential-election-center.org`), run with the audit tool #515 built
(`scripts/a11y_audit.py`, D129, D130) against WCAG 2.x Level A and AA. It is the starting
map for the manual checks (#517, §9) and for the remediation issues (#518), which
filed one issue per root cause; each group's heading below names its issue. Target:
WCAG 2.2 AA (#501).

Every table, and the data bullet lists in §2, §4 and §6, was printed from the tool's JSON,
committed beside this file as [`a11y-baseline.json.gz`](a11y-baseline.json.gz)
(byte-for-byte the tool's output once decompressed; 5.9 MB uncompressed), by a derivation
script and pasted unchanged. The script's source is in PR #675's description and in #676,
which retires it into the tool. The prose, including §7's group descriptions, is written
by hand. Facts that are not in the JSON name their source where they appear.

## 1. What was audited

- **Date:** 2026-11-30. The run started at 10:43:16 UTC (the JSON's `started`).
- **Deployed version:** App Engine version `v-99fea0f32327-r45-a1`, deployed by
  `deploy-dashboard.yml` run 45 from commit `99fea0f` (#506's merge), the last deploy
  before the run (from the workflow's run history and log). The only change under
  `dashboard/explore/` between that commit and the tool's (`2f8663b`) is a comment in
  `config.py` (`git diff 99fea0f 2f8663b -- dashboard/explore/`).
- **Tool:** axe-core 4.14.0, from `axe-playwright-python` 0.1.9's wheel (both from the
  JSON), through Python Playwright (Chromium).
- **Exact command**, from the repository root at `2f8663b`, with every other option at its
  default. `<tmp>` stands for a scratch directory outside the repository:

  ```sh
  uv run python scripts/a11y_audit.py --out <tmp>/a11y-audit.json --summary <tmp>/a11y-audit.md
  gzip -9 -n -c <tmp>/a11y-audit.json > docs/a11y-baseline.json.gz
  ```

  The defaults: base `https://explore.us-presidential-election-center.org`; themes Light and
  Dark; widths 390 px and 1280 px; up to 2 sitemap URLs per page template beyond its test
  pages (`--sample 2`, seed 0), so a template whose only URL is its test page gets none;
  one page load at least 1 s after the last; dropdown and keyboard-focus runs on. It
  exited 0 (the JSON records no errors, and the tool exits 1 only on one).
- **Test pages:** the tool's representative paths for each template (`TEMPLATES` in
  `scripts/a11y_audit.py`): the single-page templates' own paths (`/`, `/elections`,
  `/elections/majority`, `/elections/over-time`, `/states`, `/privacy`); for the data
  templates, the years and states with recorded responses and `andrew-jackson`, plus each
  one's not-found path; and `/no-such-page` for the 404 page. Eight of the pages audited are
  deliberate not-found paths (`NOT_FOUND_PATHS`): `/election/1825`, `/election/1825/states`,
  `/election/1825/per-capita`, `/state/ZZ`, `/state/ZZ/elections`, `/state/ZZ/per-capita`,
  `/candidate/no-such-candidate` and `/no-such-page`. Their runs are the headline's
  not-found renders, and they are counted in every page and run figure below.
- **What a run is:** one page, in one theme, at one width, in one run state. A page's own
  run state (`page`), the theme toggle focused by keyboard (`theme-toggle-focus`), and each
  visible dropdown opened (`dropdown:<id>`) are separate runs. Every run opted out of
  analytics and confirmed its theme by reading it back from the page (the tool's own
  attestations, D129).
- **What counts:** a conformance violation is a rule that fired in a run, tagged with a
  WCAG 2.x A or AA criterion. axe's `best-practice` rules are listed separately (§3) and
  never counted as conformance. A node is one element a rule flagged.

## 2. Headline

- base: https://explore.us-presidential-election-center.org; started: 2026-11-30T10:43:16+00:00; axe-core 4.14.0 (axe-playwright-python 0.1.9)
- themes ['light', 'dark'], widths [390, 1280], sample 2, seed 0
- pages (distinct paths): 56
- runs: 676 (by state: page 224, theme-toggle-focus 224, dropdown:election-state 36, dropdown:election-candidate 36, dropdown:election-pv-status 36, dropdown:election-count-status 36, dropdown:election-per-capita-state 36, dropdown:states-metric 4, dropdown:state-results-candidate 16, dropdown:state-results-pv-status 16, dropdown:candidate-state 12)
- runs audited: 676; skipped 0; errors 0
- rendered: data 612, not-found 64
- conformance violations (rule x run): 1404; nodes 6880
- distinct conformance rules: 4
- runs with no conformance violation: 0
- pages with none (no conformance violation in any run): 0
- every page run opted out of analytics: True; every applied theme matched: True

`html-has-lang` fires on every page, so no page is free of conformance violations. The
last line of §4's per-template table counts the pages whose only violation it is.
Not-found counts both the site's page-not-found page (`/no-such-page`) and the not-found
state an election, state or candidate page shows for a link this dataset does not serve.

## 3. Every rule that fired

Meaning is axe's own one-line description of the rule. Impact is the worst axe reported in
any run. Pages counts distinct paths; runs counts runs the rule fired in.

### Conformance (WCAG 2.x A/AA)

| Rule | Impact | Nodes | Pages | Runs | Meaning (axe) | WCAG tags |
|---|---|---|---|---|---|---|
| `nested-interactive` | serious | 5484 | 29 | 260 | Interactive controls must not be nested | wcag2a, wcag412 |
| `html-has-lang` | serious | 676 | 56 | 676 | &lt;html&gt; element must have a lang attribute | wcag2a, wcag311 |
| `aria-hidden-focus` | serious | 456 | 26 | 208 | ARIA hidden element must not be focusable or contain focusable elements | wcag2a, wcag412 |
| `aria-input-field-name` | serious | 264 | 29 | 260 | ARIA input fields must have an accessible name | wcag2a, wcag412 |

### Best practice (not conformance)

| Rule | Impact | Nodes | Pages | Runs | Meaning (axe) | WCAG tags |
|---|---|---|---|---|---|---|
| `aria-allowed-role` | minor | 5484 | 29 | 260 | ARIA role should be appropriate for the element | best-practice |
| `aria-dialog-name` | serious | 228 | 26 | 228 | ARIA dialog and alertdialog nodes should have an accessible name | best-practice |

## 4. Where the rules fire

### By page template

| Template | Pages | Runs | Rules (nodes) |
|---|---|---|---|
| `/` | 1 | 8 | `html-has-lang` (8) |
| `/candidate/<slug>` | 4 | 44 | `aria-hidden-focus` (24), `aria-input-field-name` (24), `html-has-lang` (44), `nested-interactive` (552) |
| `/election/<year>` | 10 | 80 | `html-has-lang` (80) |
| `/election/<year>/per-capita` | 10 | 116 | `aria-hidden-focus` (72), `aria-input-field-name` (36), `html-has-lang` (116), `nested-interactive` (1520) |
| `/election/<year>/states` | 10 | 224 | `aria-hidden-focus` (288), `aria-input-field-name` (144), `html-has-lang` (224), `nested-interactive` (1836) |
| `/elections` | 1 | 8 | `aria-input-field-name` (8), `html-has-lang` (8), `nested-interactive` (8) |
| `/elections/majority` | 1 | 8 | `aria-input-field-name` (8), `html-has-lang` (8), `nested-interactive` (8) |
| `/elections/over-time` | 1 | 8 | `aria-input-field-name` (8), `html-has-lang` (8), `nested-interactive` (8) |
| `/not-found-404` | 1 | 8 | `html-has-lang` (8) |
| `/privacy` | 1 | 8 | `html-has-lang` (8) |
| `/state/<usps>` | 5 | 40 | `html-has-lang` (40) |
| `/state/<usps>/elections` | 5 | 72 | `aria-hidden-focus` (64), `aria-input-field-name` (32), `html-has-lang` (72), `nested-interactive` (1536) |
| `/state/<usps>/per-capita` | 5 | 40 | `html-has-lang` (40) |
| `/states` | 1 | 12 | `aria-hidden-focus` (8), `aria-input-field-name` (4), `html-has-lang` (12), `nested-interactive` (16) |

- pages whose only conformance violation is html-has-lang: 27

### By run state

- dropdown:candidate-state: aria-input-field-name 16n/12r, html-has-lang 12n/12r, nested-interactive 520n/12r
- dropdown:election-candidate: aria-input-field-name 36n/36r, html-has-lang 36n/36r, nested-interactive 124n/36r
- dropdown:election-count-status: aria-input-field-name 36n/36r, html-has-lang 36n/36r, nested-interactive 108n/36r
- dropdown:election-per-capita-state: aria-input-field-name 36n/36r, html-has-lang 36n/36r, nested-interactive 1520n/36r
- dropdown:election-pv-status: aria-input-field-name 36n/36r, html-has-lang 36n/36r, nested-interactive 108n/36r
- dropdown:election-state: aria-input-field-name 36n/36r, html-has-lang 36n/36r, nested-interactive 1496n/36r
- dropdown:state-results-candidate: aria-input-field-name 16n/16r, html-has-lang 16n/16r, nested-interactive 1488n/16r
- dropdown:state-results-pv-status: aria-input-field-name 16n/16r, html-has-lang 16n/16r, nested-interactive 48n/16r
- dropdown:states-metric: aria-input-field-name 4n/4r, html-has-lang 4n/4r, nested-interactive 16n/4r
- page: aria-hidden-focus 228n/104r, aria-input-field-name 16n/16r, html-has-lang 224n/224r, nested-interactive 28n/16r
- theme-toggle-focus: aria-hidden-focus 228n/104r, aria-input-field-name 16n/16r, html-has-lang 224n/224r, nested-interactive 28n/16r

The dropdown runs carry most of the nodes: an open menu lists every option, and each
option is a flagged node.

## 5. Light against Dark, 390 px against 1280 px

| Rule | light nodes / runs | dark nodes / runs |
|---|---|---|
| `aria-hidden-focus` | 228 / 104 | 228 / 104 |
| `aria-input-field-name` | 132 / 130 | 132 / 130 |
| `html-has-lang` | 338 / 338 | 338 / 338 |
| `nested-interactive` | 2742 / 130 | 2742 / 130 |
| `aria-allowed-role` (bp) | 2742 / 130 | 2742 / 130 |
| `aria-dialog-name` (bp) | 114 / 114 | 114 / 114 |
| runs | 338 | 338 |

| Rule | 390 nodes / runs | 1280 nodes / runs |
|---|---|---|
| `aria-hidden-focus` | 228 / 104 | 228 / 104 |
| `aria-input-field-name` | 132 / 130 | 132 / 130 |
| `html-has-lang` | 338 / 338 | 338 / 338 |
| `nested-interactive` | 2742 / 130 | 2742 / 130 |
| `aria-allowed-role` (bp) | 2742 / 130 | 2742 / 130 |
| `aria-dialog-name` (bp) | 114 / 114 | 114 / 114 |
| runs | 338 | 338 |

**No violation depends on the theme or the width.** Every rule fires the same number of
times on the same runs in Light and Dark, and at 390 px and 1280 px. Every group in §7 is
markup, which neither the theme nor the width changes.

## 6. Contrast

- color-contrast nodes: 0

No `color-contrast` violation fired, so there is no color pair to group and no token to
name. The theme tokens' contrast is also pinned by the dashboard's own tests:
`TestThemeContrast` (`tests/unit/test_dashboard_theme.py`) holds text and links to WCAG AA
in both palettes.

axe could not decide contrast for many elements, which it reports as **needs review**
rather than as a pass or a failure. The tool keeps only each such rule's count, not its
nodes, so these elements cannot be grouped here:

| Rule | Nodes | Pages | Runs |
|---|---|---|---|
| `color-contrast` | 131484 | 46 | 422 |
| `aria-hidden-focus` | 692 | 26 | 228 |
| `aria-valid-attr-value` | 228 | 26 | 228 |
| `aria-allowed-role` | 48 | 2 | 24 |

- light 390: 62796
- light 1280: 2946
- dark 390: 62796
- dark 1280: 2946

Most of the contrast cases needing review are at 390 px. Which elements they are is not
recorded, so a manual pass should check contrast on the narrow layout by eye (carried to #677; §9).

## 7. Findings by root cause

Each group is one cause, however many nodes it flags. The table assigns every flagged node
from §3 to a group: `html-has-lang` to A, `aria-hidden-focus` to D and `aria-dialog-name`
to C by rule alone; `nested-interactive`, `aria-input-field-name` and `aria-allowed-role` to
B or C by the node's own markup. None is left unclassified. The owning epic
follows #501's label policy: a change that would look the same whatever the data belongs to
E14 (`epic:dashboard-ui`), which also owns theme tokens, the site's shell and shared
components. Every group here meets that test, so **every group is E14's**, and none is
E9's. The API's `/docs` page is outside this audit.

| Group | Rule | Kind | Nodes | Pages | Runs | Templates |
|---|---|---|---|---|---|---|
| A: `<html>` has no lang | `html-has-lang` | conformance | 676 | 56 | 676 | `/`, `/candidate/<slug>`, `/election/<year>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/elections`, `/elections/majority`, `/elections/over-time`, `/not-found-404`, `/privacy`, `/state/<usps>`, `/state/<usps>/elections`, `/state/<usps>/per-capita`, `/states` |
| B: radio/checklist (#444) | `aria-allowed-role` | best_practice | 72 | 4 | 36 | `/candidate/<slug>`, `/elections`, `/elections/majority`, `/elections/over-time` |
| B: radio/checklist (#444) | `aria-input-field-name` | conformance | 36 | 4 | 36 | `/candidate/<slug>`, `/elections`, `/elections/majority`, `/elections/over-time` |
| B: radio/checklist (#444) | `nested-interactive` | conformance | 72 | 4 | 36 | `/candidate/<slug>`, `/elections`, `/elections/majority`, `/elections/over-time` |
| C: dropdown open menu | `aria-allowed-role` | best_practice | 5412 | 26 | 228 | `/candidate/<slug>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/state/<usps>/elections`, `/states` |
| C: dropdown open menu | `aria-dialog-name` | best_practice | 228 | 26 | 228 | `/candidate/<slug>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/state/<usps>/elections`, `/states` |
| C: dropdown open menu | `aria-input-field-name` | conformance | 228 | 26 | 228 | `/candidate/<slug>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/state/<usps>/elections`, `/states` |
| C: dropdown open menu | `nested-interactive` | conformance | 5412 | 26 | 228 | `/candidate/<slug>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/state/<usps>/elections`, `/states` |
| D: dropdown focus target | `aria-hidden-focus` | conformance | 456 | 26 | 208 | `/candidate/<slug>`, `/election/<year>/per-capita`, `/election/<year>/states`, `/state/<usps>/elections`, `/states` |

### A. The page's `<html>` element has no `lang` attribute — new, #683

- **Rule:** `html-has-lang` (WCAG 3.1.1, serious). On every page, in every run.
- **Cause:** the site's shell. Dash's page template writes `<html>` with no `lang`, and the
  dashboard's template (`app.index_string` in `dashboard/explore/app.py`) keeps it. A
  screen reader then has to guess the page's language.
- **Owner:** E14, as the site's shell.

### B. Dash's radio buttons and checklist as a list box — known (#444)

- **Rules:** `nested-interactive` (WCAG 4.1.2, serious), `aria-input-field-name` (WCAG
  4.1.2, serious), and `aria-allowed-role` (best practice).
- **Where:** the popular-vote checklist on the three elections pages (`#elections-pv`)
  and the candidate page's year buttons (`#candidate-year`).
- **Cause:** Dash 4 (4.5.0, from `uv.lock`) renders `dcc.Checklist` and `dcc.RadioItems` as an
  unnamed `role="listbox"` whose `label role="option"` elements wrap the native inputs.
- **Status: known, not new.** This is the residual the owner accepted at #359's review
  (2026-11-05) and filed as **#444** (`epic:dashboard-ui`, `a11y`), recorded in
  `dashboard/CLAUDE.md`. #518 filed nothing new for it. The theme toggle no longer uses
  this markup (#447), and the audit flags nothing on it.

### C. A dropdown's open menu — new, #684

- **Rules:** `nested-interactive` and `aria-input-field-name` (WCAG 4.1.2, serious); and as
  best practice, `aria-allowed-role` and `aria-dialog-name`.
- **Where:** every dropdown filter the audit opened, on the five templates in the table
  above (the `dropdown:` runs in §4).
- **Cause:** the same Dash options-list markup as group B, inside `dcc.Dropdown`'s menu
  (`dash-dropdown-options`). The menu is an unnamed `role="listbox"` of `label
  role="option"` elements wrapping inputs, in a pop-up `role="dialog"` with no name. #444
  names only the checklist and the radio buttons, so its accepted residual does not cover
  the dropdowns.
- **Owner:** E14, as a shared component: every dropdown filter is built by one helper,
  `components.dropdown_filter` (#475), and
  `TestDropdownFilter.test_only_the_helper_builds_a_dropdown`
  (`tests/unit/test_dashboard_elections.py`) checks that no other runtime module names
  `Dropdown`.

### D. A closed dropdown's hidden focus target — new, #684

- **Rule:** `aria-hidden-focus` (WCAG 4.1.2, serious).
- **Where:** every closed dropdown filter, in the page and theme-toggle-focus runs; and, in
  §9's keyboard runs, Shift+Tab from an open menu's button (2 of 36 runs, Chromium).
- **Cause:** Dash's `dcc.Dropdown` (4.5.0, from `uv.lock`) renders `<input class="dash-dropdown-focus-target"
  tabindex="0" readonly="" aria-hidden="true">` as the dropdown's tab stop. When it takes
  focus by Tab, Dash moves focus on to the dropdown's button, which has `tabindex="-1"`
  (Dash 4.5.0's `dcc/async-dropdown.js`: the input's `onFocus` handler). axe flags it
  because an element hidden from assistive technology is focusable (WCAG 4.1.2). What a
  screen reader is given on that Tab is in §9: the dropdown's button, named by its value
  (group E). Focus does not always move on: §9 records Shift+Tab from the button of an
  open menu landing on this input and staying there.
- **Owner:** E14, as a shared component (`components.dropdown_filter`, #475).

Groups B, C and D come from Dash's own markup. #518 filed each new group as an issue in
E14 and recommended a fix path in each: C, D, E, J and H's dropdown arrow (§9) share one
issue, #684, which recommends replacing `dcc.Dropdown` inside
`components.dropdown_filter`; B stays #444.

## 8. Caveats

- **axe finds a minority of real problems.** Automated rules catch only part of what
  WCAG asks. Keyboard use, screen-reader announcements, focus visibility, reading order and
  the charts' text alternatives need a person (§9, and #677 for Orca).
- **A clean rule is not conformance.** A rule that did not fire means axe found nothing it
  could test. It does not mean the page meets that criterion. axe has no rule for a visible
  focus indicator, so a clean `theme-toggle-focus` run is no evidence of one.
- **The audit reflects the last deploy.** It describes version `v-99fea0f32327-r45-a1` on
  2026-11-30. A later deploy can change any figure, and this file is not updated
  automatically.
- **Needs review is not a pass.** §6's cases are elements axe could not decide.
- **Best practice is not conformance.** §3's best-practice table is reported for
  completeness and counted nowhere in the headline.
- **The pages are a sample.** Each template is audited at its test pages plus up to 2
  sitemap URLs (§1), not at every URL the sitemap lists.
- **One browser.** Chromium only, through Playwright, with no assistive technology running.


## 9. Manual checks (#517)

The checks axe cannot make, run against the protocol in
[`a11y-manual-checks.md`](a11y-manual-checks.md). In place of a screen reader, this pass
read what each browser exposes to one: its accessibility tree, the names, roles and states
a screen reader speaks. Listening to Orca itself is #677 (the owner's split of #517,
2026-11-30), which follows the whole protocol.

### Method

- **Date and site:** 2026-11-30, the deployed dashboard, App Engine version
  `v-99fea0f32327-r45-a1` (`deploy-dashboard.yml` run 45; no later run in the workflow's
  history), the same version as §1.
- **Pages:** one test page per template, the representative paths in §1's sense (§4 of the
  protocol names them).
- **Browsers:** Chromium 156.0.8078.4 and Firefox 157.0, both Playwright's builds (Python
  Playwright 1.64.1), each context opted out of analytics with the audit tool's own
  `configure_context` (`scripts/a11y_audit.py`).
- **Accessibility trees:** Chromium's through its DevTools protocol
  (`Accessibility.getFullAXTree`); Firefox's through AT-SPI, the Linux accessibility
  interface Orca reads, with Firefox run in a window on the desktop.
- **Scripts and screenshots:** throwaway Python scripts and their screenshots, not in the
  tree; the scripts' source is in the description of the pull request that closes #517.
  #678 consolidated them into `scripts/a11y_manual.py` (protocol §9), which reruns these
  checks and prints the keyboard and chart tables below. The numbers here are #517's
  run.
- **Not checked here**, all in #677's pass: what Orca says aloud; the keyboard checks in
  Firefox (they ran in Chromium only, apart from each dropdown's Escape, checked in both);
  a dark forced palette (group I); a chart whose
  plotly.js load failed (protocol §6); and contrast on the narrow layout by eye (§6 above).

### Keyboard (protocol §3)

Chromium at 1280 px, in Light and in Dark: Tab from the top of the page to its end, then
Shift+Tab from the last stop back to the first. The two themes gave the same stops in the
same order on every template.

| Template | Test page | Tab stops | Tab reaches the page's end, both themes | Site ring | Browser default ring | Other ring |
|---|---|---|---|---|---|---|
| `/` | `/` | 14 | yes | 7 | 7 | 0 |
| `/elections` | `/elections` | 72 | yes | 10 | 60 | 2 |
| `/elections/majority` | `/elections/majority` | 123 | yes | 10 | 111 | 2 |
| `/elections/over-time` | `/elections/over-time` | 74 | yes | 11 | 61 | 2 |
| `/election/<year>` | `/election/2024` | 21 | yes | 10 | 11 | 0 |
| `/election/<year>/states` | `/election/2024/states` | 225 | yes | 10 | 211 | 4 |
| `/election/<year>/per-capita` | `/election/2024/per-capita` | 71 | yes | 11 | 59 | 1 |
| `/states` | `/states` | 119 | yes | 8 | 110 | 1 |
| `/state/<usps>` | `/state/GA` | 73 | yes | 11 | 60 | 2 |
| `/state/<usps>/elections` | `/state/GA/elections` | 284 | yes | 9 | 271 | 4 |
| `/state/<usps>/per-capita` | `/state/GA/per-capita` | 69 | yes | 9 | 58 | 2 |
| `/candidate/<slug>` | `/candidate/andrew-jackson` | 160 | yes | 7 | 152 | 1 |
| `/privacy` | `/privacy` | 13 | yes | 7 | 6 | 0 |
| The 404 page | `/no-such-page` | 9 | yes | 7 | 2 | 0 |

- **Order:** the header first (the site name, the three site navigation links, then the
  theme toggle's Dark, Auto and Light), then the page in reading order (the protocol's §4
  lists it per template), then the provenance footer's license links and the site
  footer's "Privacy".
- **Shift+Tab:** from the last stop, Shift+Tab reached the site name link on every
  template, in both themes.
- **Leaving each control:** Tab and Shift+Tab each move focus off both slider handles,
  the popular-vote checklist and the year buttons, on every template that has them, in
  both themes. **An open dropdown menu keeps focus once focus is in it:** of 36 runs
  (each dropdown filter, Tab and Shift+Tab, both themes), 34 started with focus in the open
  menu, and in each Tab or Shift+Tab stayed among the menu's search box and options. In
  separate runs (Light), 119 presses each way from the open menu on `election-pv-status`,
  `election-state` and `states-metric` never left it; and in the two reruns (Dark), 119
  more Tabs after the first on `election-candidate` and `state-results-pv-status` never
  left it (group J). Those two reruns are two of the 34, replacing two runs whose menu had
  not opened (`election-candidate` and `state-results-pv-status`, Tab, Dark). In the other
  2 runs (`election-pv-status` in Light and `candidate-state` in Dark), focus was still on the dropdown's button with the menu open: Shift+Tab closed the
  menu and moved focus to the hidden focus target, where it stayed (group D). Escape closes
  an open menu and returns focus to the dropdown, on every dropdown filter, in both
  browsers.
- **Focus visible:** every stop matched `:focus-visible` and drew an outline. "Site ring"
  is the site's own 2 px accent outline: the header's links and theme toggle, the subpage
  links, the earlier-and-later links, and the charts' "About this chart" summary. "Browser
  default ring" is the browser's own focus ring (an `auto` outline): the page's other
  links, the table links, the CSV downloads, the provenance footer's license links, the
  site footer's "Privacy", the popular-vote checklist, the year buttons, and the
  column-name and field-name lists' summaries. "Other ring" is Dash's own outline on the
  dropdown filters (1 px) and the slider handles (2 or 3 px).
- **No stop hidden from assistive technology on the Tab walk:** no stop of the walk
  carried `aria-hidden`. #516's group D input is not one there: when Tab gives it focus,
  Dash moves focus to the dropdown's button (§7), and that button is what both trees
  report as focused. Shift+Tab from an open menu's button is the exception above.

### What a screen reader is given (protocol §3, §4)

In both browsers' trees, on every template, except where a line says otherwise:
- **Landmarks:** a banner, the "Site" navigation, the main content, and the site footer as
  the page's content information. The subpage and earlier-and-later navigations are named
  as the protocol's §4 lists them.
- **Headings:** as the protocol's §4 lists them, with their levels.
- **Theme toggle:** a group named "Theme" holding three buttons, "Dark", "Auto" and
  "Light", each a toggle button with the chosen one pressed.
- **Current page:** in Firefox's tree, the site navigation link for the section being read
  carries `current` ("Elections" or "States"), and the subpage being read is text with
  `current: page`. Chromium's tree as captured carries no `current` property; the same
  elements carry `aria-current` in Chromium's page. What a screen reader says there is
  #677's to hear. The candidate, privacy and 404 pages mark no site navigation link
  current.
- **Tables:** every data table exposes its column headers (from 3 to 11 a table). No table
  has an accessible name of its own; each follows its section's heading.
- **Year buttons** (`/candidate/<slug>`): a group named "Election year" of radio buttons,
  inside an unnamed list box (#444's markup).

### Charts (protocol §6; WCAG 1.1.1, 1.3.1)

| Chart | Page | Accessible name (the chart title) | Caption | Pointer target | Companion table's column headers |
|---|---|---|---|---|---|
| c9 | `/elections` | "Candidates with electoral votes in each election" | collapsed, "About this chart" | `#elections-table` | 8 |
| c2 | `/elections/majority` | "The Electoral College leader's electoral share, popular-vote share and hybrid score in each election" | collapsed, "About this chart" | `#elections-leader-table` | 11 |
| c4 | `/elections/over-time` | "Electors appointed in each election, all states" | collapsed, "About this chart" | `#elections-over-time-table` | 3 |
| c5 | `/elections/over-time` | "Total popular vote in each election, all states" | collapsed, "About this chart" | `#elections-over-time-table` | 3 |
| c1 | `/election/2024` | "Each candidate's electoral share and popular-vote share in 2024" | shown open | `#election-nation` | 11 |
| c3 | `/election/2024/per-capita` | "People per electoral vote in each state in 2024 (census used: 2020)" | collapsed, "About this chart" | `#election-per-capita` | 7 |
| c11 | `/states` | "Elections with electors appointed, by state" | collapsed, "About this chart" | `#states-history` | 5 |
| c7 | `/state/GA` | "Electors appointed by Georgia in each election" | collapsed, "About this chart" | `#state-electors` | 4 |
| c10 | `/state/GA` | "Total popular vote in Georgia in each election" | collapsed, "About this chart" | `#state-electors` | 4 |

Each chart is a figure named by its title, and its drawing is an image named by the same
title, in both browsers. Every pointer's target is the companion table on the same page,
present with its column headers. So a non-visual reader gets the title, the caption and a
link to a table holding the numbers: WCAG 1.1.1 and 1.3.1 are met by that path, and the
drawing having no per-mark text is not a gap. The one gap is group H below.

### Reflow and resize (protocol §5; WCAG 1.4.4, 1.4.10)

Chromium, each template at 320 px, and at 320 px, 390 px and 1280 px with the page's root
font size at 200% (`document.documentElement.style.fontSize`). That scales text the site
sizes in `rem` and `em`, as a larger default font size does; it is not Firefox's
text-only zoom.

- **No sideways page scroll** on any template in any of those runs, except the home page
  at 320 px with 200% text (group G).
- **Wide tables** scroll inside their own container (`table-scroll`), which WCAG 1.4.10
  allows for data tables.
- **#472 does not reproduce on the test pages:** at 320 px and 390 px with 200% text, the
  site navigation wraps onto more rows and nothing in the header leaves the viewport. #472
  names a 24 px root at 320 px as its case, and the 200% runs are larger than that.
- **Charts at 320 px:** part of c2's legend is cut off at the drawing's edge, and c1's at
  200% text. WCAG 1.4.10 exempts content that needs a two-dimensional layout, and the
  companion table carries the same values, so this is noted, not counted.

### Dropdown filters (protocol §7, from #541)

In both browsers, every dropdown filter's button is named by its current value ("All
states", "All candidates", "Any", "Elections with electors appointed"), never by its
visible label ("State", "Candidate", and so on). Opened, focus moves to a text entry named
"Search" (except `states-metric`, which opens on its options), inside an unnamed dialog and
an unnamed list box (#516's group C). This is group E.

### Theme toggle in forced colors (protocol §8, from #450)

Firefox 157 with Playwright's forced-colors emulation (`forced_colors="active"`, which the
page's `(forced-colors: active)` query matched), with each of Dark, Auto and Light
selected in turn and no button focused or hovered: on every template's test page with a
light color scheme, and on `/` again with a dark color scheme (`color_scheme`, which the
page's `prefers-color-scheme` query matched). Every run gave the same system colors: `ButtonFace` rgb(233, 233, 237), `ButtonText`
rgb(0, 0, 0), `ButtonBorder` rgb(143, 143, 157). So Firefox's emulated forced palette did
not change with the color scheme. A dark forced palette needs a high-contrast desktop
theme or Firefox's Colors override (protocol §8), which is #677's.

- **Icons:** every icon paints `ButtonText` on `ButtonFace`, 17.34:1, in every selection,
  on all 14 templates.
- **Selected border:** opaque, 2 px, in `ButtonBorder`, 2.63:1 against `ButtonFace`, in
  every selection, on all 14 templates. #450 asks for 3:1. Group I.
- **Focus:** each button shows a 2 px outline when focused by keyboard (checked on `/`; the
  toggle is the same shared header on every page).

### Findings by root cause

Continuing §7's groups. Each is new, and each meets #501's E14 test (a change that would
look the same whatever the data).

#### E. A dropdown filter is named by its value, not its label — new, #684

- **WCAG:** 2.5.3 Label in Name (A) and 1.3.1 (A): the visible label is not the control's
  name.
- **Where:** all nine dropdown filters, on `/election/<year>/states` (4),
  `/election/<year>/per-capita`, `/states`, `/state/<usps>/elections` (2) and
  `/candidate/<slug>`.
- **Cause:** Dash's `dcc.Dropdown` (4.5.0, from `uv.lock`) gives its button
  `aria-labelledby="<id>-value-count <id>-value"`, its own value text, which takes
  precedence over the site's `<label for="<id>">` (`components.dropdown_filter`,
  `dashboard/explore/components.py`). Read from the live markup of `election-state`.
- **Owner:** E14, as a shared component (`components.dropdown_filter`, #475). It shares
  the Dash dropdown with groups C, D and J.

#### F. The year-range slider's handles are named "Minimum" and "Maximum" — new, #685

- **WCAG:** 2.5.3 Label in Name (A) and 2.4.6 Headings and Labels (AA): "Years" is in
  neither handle's name.
- **Where:** both handles, on the six templates with a year-range slider:
  `/elections`, `/elections/majority`, `/elections/over-time`, `/state/<usps>`,
  `/state/<usps>/elections` and `/state/<usps>/per-capita`. Both browsers' trees give each
  handle the role slider and the name "Minimum" or "Maximum", with no word of what it
  ranges over.
- **Cause:** Dash's range slider sets `aria-label` to "Minimum" or "Maximum" on a
  two-handle slider (Dash 4.5.0's `dcc/async-slider.js`), which overrides the site's
  label. On `/elections` the label "Years" is a `<label for="elections-years">` on the
  slider's wrapper.
- **Owner:** E14, as a shared component: every year-range slider is built by
  `components.year_slider` (`dashboard/explore/components.py`).

#### G. The home page's heading does not fit at 320 px with 200% text — new, #687

- **WCAG:** 1.4.4 Resize Text (AA) and 1.4.10 Reflow (AA).
- **Where:** `/`, at 320 px with a 200% root font size. The page is 338 px wide in a
  320 px viewport, so it scrolls sideways by 18 px, and the run's screenshot shows the
  heading "US Presidential Election Center" (`labels.HOME_HEADING`) clipped at the right
  edge ("Presidentia").
- **Cause:** a single long word in a large heading with nothing to let it break.
- **Owner:** E14, as the site's shell.

#### H. Decorative SVGs are exposed as unnamed images — new, #688 (the dropdown's icon: #684)

- **WCAG:** 1.1.1 (A), which asks that decoration be ignorable by assistive technology.
  Minor: none of these carries content.
- **Where:** in both browsers' trees: Plotly's three SVG layers inside every chart's
  drawing, under the drawing's named image (Chromium also exposes unnamed graphics-symbol
  nodes there); Plotly's off-screen measuring SVG (`js-plotly-tester`); and the dropdown
  filter's arrow icon (`dash-dropdown-trigger-icon`) inside each dropdown's button.
- **Cause:** Plotly's and Dash's SVGs carry no `aria-hidden`.
- **Owner:** E14 (`components.chart`, `components.dropdown_filter`).

#### I. The selected theme button's border is under 3:1 in forced colors — new, #686

- **WCAG:** 1.4.11 Non-text Contrast (AA), as #450's acceptance criteria apply it.
- **Where:** the theme toggle on every page, in Firefox's emulated forced palette: the
  selected button's border is `ButtonBorder` rgb(143, 143, 157) on `ButtonFace`
  rgb(233, 233, 237), 2.63:1, whichever of Dark, Auto and Light is selected. The icons
  pass (17.34:1).
- **Cause:** the stylesheet gives the selected button a 2 px solid border whose color is
  transparent outside forced colors (`.theme-control button`,
  `dashboard/explore/assets/style.css`); in forced colors Firefox paints it in its
  `ButtonBorder` system color. The width and style are the site's, and the color is the
  browser's palette.
- **Not checked:** a dark forced palette. Playwright's emulation gave the same palette in
  Firefox under a light and a dark color scheme, so a dark palette needs a high-contrast
  desktop theme or Firefox's Colors override (protocol §8), which is #677's.
- **Owner:** E14, as the site's shell. #450's third criterion (fix the stylesheet, or
  record the difference as a residual in `dashboard/CLAUDE.md`) goes with this group to
  #518, now #686; #450 stays closed (owner, 2026-11-30).

#### J. An open dropdown menu keeps Tab focus until Escape — new, #684

- **WCAG:** 2.1.2 No Keyboard Trap (A). Escape leaves the menu and returns focus to the
  dropdown, and WCAG 2.1.2 allows a standard exit method, so this is not counted as a
  trap. It is recorded because, once focus is in the open menu, Tab, the key a keyboard
  user tries first, never leaves.
- **Where:** every dropdown filter's open menu, once focus is in it (34 of 36 runs,
  Chromium; Keyboard, above). The other 2 runs are group D's.
- **Cause:** Dash's `dcc.Dropdown` keeps focus inside its pop-up while it is open.
- **Owner:** E14, as a shared component (`components.dropdown_filter`), with groups C, D
  and E.

#### Noted, not findings

- **No skip link.** WCAG 2.4.1 (Bypass Blocks) is met by the landmarks, and the header
  before the content is seven Tab stops.
- **Two focus styles.** Content links show the browser's own ring rather than the site's
  accent ring. Both are visible (2.4.7 is met); the difference is a design choice for E14.
- **Unnamed tables.** Each table follows a heading and exposes its headers (1.3.1 is met).
