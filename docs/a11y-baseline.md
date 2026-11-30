# Accessibility baseline: the deployed dashboard

The first automated accessibility audit of the public dashboard
(`explore.us-presidential-election-center.org`), run with the audit tool #515 built
(`scripts/a11y_audit.py`, D129, D130) against WCAG 2.x Level A and AA. It is the starting
map for the owner's manual checks (#517) and for the remediation issues (#518), which file
one issue per root-cause group below. Target: WCAG 2.2 AA (#501).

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
recorded, so #517's manual pass should check contrast on the narrow layout by eye.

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

### A. The page's `<html>` element has no `lang` attribute — new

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
  `dashboard/CLAUDE.md`. #518 files nothing new for it. The theme toggle no longer uses
  this markup (#447), and the audit flags nothing on it.

### C. A dropdown's open menu — new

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

### D. A closed dropdown's hidden focus target — new

- **Rule:** `aria-hidden-focus` (WCAG 4.1.2, serious).
- **Where:** every closed dropdown filter, in the page and theme-toggle-focus runs.
- **Cause:** Dash's `dcc.Dropdown` (4.5.0, from `uv.lock`) renders `<input class="dash-dropdown-focus-target"
  tabindex="0" readonly="" aria-hidden="true">` as the dropdown's tab stop. When it takes
  focus, Dash moves focus on to the dropdown's button (which has `tabindex="-1"`), so
  focus does not stay on the hidden input (from Dash 4.5.0's `dcc/async-dropdown.js`: the
  input's `onFocus` handler). axe flags it because an element hidden from
  assistive technology is focusable (WCAG 4.1.2). What a screen reader announces on that
  Tab is #517's to check.
- **Owner:** E14, as a shared component (`components.dropdown_filter`, #475).

Groups B, C and D come from Dash's own markup. Whether each fix goes upstream to Dash or
into the site's own markup is #518's call (as #444's proposal frames it), not this
baseline's.

## 8. Caveats

- **axe finds a minority of real problems.** Automated rules catch only part of what
  WCAG asks. Keyboard use, screen-reader announcements, focus visibility, reading order and
  the charts' text alternatives need a person (#517).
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
