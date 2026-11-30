# Accessibility: the manual checks protocol

The checks axe cannot make, written so they can be run again. #516's automated baseline
([`a11y-baseline.md`](a11y-baseline.md)) covers what axe-core tests; this protocol covers
keyboard use, what a screen reader announces, the charts' text alternatives, reflow and
resize, forced colors, and the dropdown filters' accessible names (#517). The first pass's
results are §9 of [`a11y-baseline.md`](a11y-baseline.md). Rerun this protocol after
#518's fixes land, and after any change to the site's shell or shared components.

Target: WCAG 2.2 AA (#501). The pages are the dashboard's 14 page templates, one test page
each, chosen from the representative paths in `TEMPLATES` (`scripts/a11y_audit.py`).

## 1. Setup

- **Site:** the deployed dashboard, `https://explore.us-presidential-election-center.org`.
  Record the App Engine version that is live when the pass runs.
- **Analytics:** opt out first, so the pass is not counted as traffic. The privacy page's
  "How to opt out" section says how (the `umami.disabled` key in the browser's local
  storage).
- **Screen reader:** Orca on Linux, with Firefox (or Chromium). Record the Orca, browser and
  desktop versions. Use Orca's default verbosity, and browse mode (Orca's "browse" or
  "focus" mode as it switches by itself) unless a step says otherwise.
- **Themes:** run the keyboard checks in Light and in Dark (the theme toggle's Light and
  Dark buttons). Auto follows the device and is not checked separately.
- **Widths:** keyboard and screen-reader checks at a desktop width (1280 px). Reflow is
  checked at 320 px CSS width and at 200% text (§5).

## 2. What to record

One row per template per check, with: the test page, the theme, the result (pass, fail, or
note), and for a fail what happened and where (the element, as announced or as seen).
Quote what Orca says, word for word where it matters. Keep a drawn chart and an undrawn one
(still loading, or its load failed) apart: an undrawn chart offers only its title and
caption as text, and the companion table carries the numbers (`docs/glossary.md`, *Chart*).

## 3. What every page shares

Every template has the same shell, so check it once per page but expect the same result.

- **Landmarks, in order:** a header; the site navigation, a `nav` named "Site"
  (`labels.SITE_NAV_LABEL`), heard as "Site navigation"; the main content; and the site
  footer. Pages with sub-pages add a second `nav` inside the main content (named in §4).
- **Keyboard path through the header**, in this order: the site name link, whose
  accessible name is the full site title, "Explore — US Presidential Election Center"
  (`labels.SITE_NAME_SHORT` + `labels.SITE_NAME_REST`); "Elections", "States" and
  "API docs" (`labels.NAV_ELECTIONS`, `NAV_STATES`, `NAV_API_DOCS`); then the theme
  toggle's three buttons, "Dark", "Auto", "Light" (`labels.THEME_CHOICES`), in a group named
  "Theme" (`labels.THEME_CONTROL`). The chosen theme's button should be announced as
  pressed.
- **The nav's current page:** the site navigation link for the section being read
  ("Elections" or "States") carries `aria-current`, and the home page's site name link
  carries `aria-current="page"`. A screen reader should say "current page" (or "current")
  on it. On pages with sub-pages, the sub-page being read is plain text carrying
  `aria-current="page"` in the sub-page `nav`, not a link.
- **Footer:** "Where the data comes from" (a heading), the source license links, and
  "Privacy".
- **Each check, on every page:**
  1. Tab from the top of the page to the end, then Shift+Tab back. Every control is
     reached, in reading order, and focus never stops on something invisible.
  2. Each focused element shows a visible focus indicator, in both themes.
  3. No trap: Tab and Shift+Tab always move on, including out of an open dropdown menu,
     a slider and the year buttons. Escape closes an open dropdown menu.
  4. In the screen reader, move through the headings and the landmarks with Orca's
     structural navigation (its heading and landmark keys, listed in Orca's help). They
     match §4.
  5. Every control announces a name, a role and its state.

## 4. Per template

Expected headings and landmarks are as the live site rendered them on 2026-11-30 (Chromium,
the #517 inventory run); they are what a screen reader should announce. "Controls" lists
what the keyboard path should reach after the header, in order.

### `/` — home (`/`)
- **Headings:** h1 "US Presidential Election Center" (`labels.HOME_HEADING`); h2 "What it
  covers"; h2 "Where the data comes from".
- **Current page:** the site name link.
- **Controls:** the page's links; no filters, no charts, no tables.

### `/elections` — list of elections (`/elections`)
- **Headings:** h1 "Elections"; h2 "List of elections"; h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Pages for all elections" (`labels.ELECTIONS_SECTIONS_LABEL`).
- **Controls:** the sub-page links; the year-range slider (two handles); the popular-vote
  checklist; the chart's "About this chart" summary (`labels.CHART_CAPTION_SUMMARY`) and
  table pointer; the table's election links; the column-name list's summary; the CSV
  download.
- **Chart:** c9, one per page (§6). **Table:** `elections-table`.

### `/elections/majority` (`/elections/majority`)
- **Headings:** h1 "Did the Electoral College leader win a majority?"; h2 "Each election's
  Electoral College leader"; h2 "Where the data comes from".
- **Landmarks and controls:** as `/elections`. **Chart:** c2. **Table:**
  `elections-leader-table`.

### `/elections/over-time` (`/elections/over-time`)
- **Headings:** h1 "Electors appointed and the total popular vote over time"; h2 "Each
  election's electors appointed and total popular vote"; h2 "Where the data comes from".
- **Landmarks and controls:** as `/elections`. **Charts:** c4 and c5, both pointing to
  `elections-over-time-table`.

### `/election/<year>` (`/election/2024`)
- **Headings:** h1 "The 2024 election"; h2 "Under each method"; h2 "National results";
  h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Earlier and later elections in this dataset"
  (`labels.ELECTION_NAV_LABEL`) and `nav` "Pages for this election"
  (`labels.ELECTION_SECTIONS_LABEL`), where "Overview" is the current page.
- **Controls:** the earlier/later link; the sub-page links; the field-name list's summary;
  the chart's table pointer; the candidate links; the CSV download; the column-name list's
  summary.
- **Chart:** c1. **Table:** `election-nation`.

### `/election/<year>/states` (`/election/2024/states`)
- **Headings:** h1 "The 2024 election: results by state"; h2 "Where the data comes from".
- **Landmarks:** as `/election/<year>`, with the earlier/later `nav` named for results by
  state.
- **Controls:** four dropdown filters, state, candidate, popular-vote status and count
  status (`election-state`, `election-candidate`, `election-pv-status`,
  `election-count-status`); the table's links. No chart.
- **Table:** `election-states`.

### `/election/<year>/per-capita` (`/election/2024/per-capita`)
- **Headings:** h1 "The 2024 election: people per electoral vote"; h2 "Where the data comes
  from".
- **Controls:** the state dropdown filter (`election-per-capita-state`); the chart's
  summary and table pointer; the table's links.
- **Chart:** c3. **Table:** `election-per-capita`.

### `/states` (`/states`)
- **Headings:** h1 "States"; h2 "State histories compared"; h2 "Where the data comes from".
- **Controls:** the metric dropdown filter (`states-metric`); the chart's summary and table
  pointer; the table's state links.
- **Chart:** c11. **Table:** `states-history`.

### `/state/<usps>` (`/state/GA`)
- **Headings:** h1 "Georgia"; h2 "Electors appointed over time"; h2 "Total popular vote
  over time"; h2 "This state's electors appointed and total popular vote in each
  election"; h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Pages for this state" (`labels.STATE_SECTIONS_LABEL`), where
  "State history" is the current page.
- **Controls:** the sub-page links; the year-range slider; the two charts' summaries and
  table pointers; the table's links.
- **Charts:** c7 and c10, both pointing to `state-electors`.

### `/state/<usps>/elections` (`/state/GA/elections`)
- **Headings:** h1 "Georgia: results by election"; h2 "Where the data comes from".
- **Controls:** the year-range slider; two dropdown filters, candidate and popular-vote
  status (`state-results-candidate`, `state-results-pv-status`); the table's links.
  No chart. **Table:** `state-results`.

### `/state/<usps>/per-capita` (`/state/GA/per-capita`)
- **Headings:** h1 "Georgia: people per electoral vote"; h2 "Where the data comes from".
- **Controls:** the year-range slider; the table's links. No chart. **Table:**
  `state-per-capita`.

### `/candidate/<slug>` (`/candidate/andrew-jackson`)
- **Headings:** h1 "Andrew Jackson"; h2 "Where the data comes from".
- **Controls:** the year buttons (radio buttons, #444); the state dropdown filter
  (`candidate-state`); the table's links. No chart. **Table:** `candidate-history`.
- **Current page:** no site navigation link is current on this page (it is in neither
  section). Record what the screen reader says.

### `/privacy` (`/privacy`)
- **Headings:** h1 "Privacy"; six h2s, "What is measured, and why there is no cookie
  banner" to "Contact".
- **Controls:** the page's links. No filters, charts or tables.

### The 404 page (`/no-such-page`)
- **Headings:** h1 "Page not found".
- **Controls:** the page's links.

## 5. Reflow and resize (WCAG 1.4.10, 1.4.4)

On every template:
1. **320 px:** set the viewport to 320 CSS px wide (a 1280 px window at 400% zoom, or the
   browser's responsive mode). Nothing scrolls sideways except a data table inside its own
   scrolling region, and no text is cut off or overlaps.
2. **200% text:** at 1280 px, raise the text size to 200% (Firefox: View → Zoom → Zoom Text
   Only, then 200%). No text is cut off or overlaps, and every control still works. #472
   records the site navigation's links scrolling the page sideways at a larger text size;
   note whether it reproduces and where.

## 6. Charts (WCAG 1.1.1, 1.3.1)

For each shipped chart (c1, c2, c3, c4, c5, c7, c9, c10, c11), record what a non-visual
reader gets:
- **The drawing's accessible name:** the chart's `figure` and its drawing (`role="img"`)
  are both named by the chart title (`aria-labelledby` pointing to the `c<n>-title`
  paragraph). The screen reader should announce the title and "image" (or "graphic").
- **The caption:** a `figcaption`, opened by the "About this chart" summary
  (`labels.CHART_CAPTION_SUMMARY`), except c1, whose caption is shown open.
- **The table pointer:** the caption ends with the link "See this chart's numbers in a
  table on this page" (`labels.CHART_TABLE_POINTER`), to the companion table's id.
  Following it should move focus or the reading position to the table.
- **The companion table:** present, with column headers announced as headers.
- **Gaps:** state each one against WCAG 1.1.1 (a text alternative that serves the same
  purpose) and 1.3.1 (structure exposed to assistive technology). The companion table is a
  text path to the chart's numbers; do not record the drawing's lack of per-mark detail as
  a gap when the table carries it.
- **Undrawn:** where you can, record the same items for a chart that has not drawn (for
  example with the browser offline after the page loads), separately.

## 7. Dropdown filters: label as accessible name (from #541)

For each dropdown filter on the five templates that have one (§4): the visible label above
it is an `html.Label` whose `htmlFor` is the dropdown's id (`components.dropdown_filter`,
`dashboard/explore/components.py`). Check, closed and open, that a screen reader announces
the label (for example "State") as the control's name, as well as its current value. Record
what is announced on the Tab stop and on the opened menu. #516's group D (the hidden focus
target) is the same Tab stop; record what is heard there too.

## 8. Theme toggle in forced colors (from #450)

In Firefox, with forced colors on (Linux: a high-contrast desktop theme, or Firefox's
Settings → Colors → "Override the colors specified by the page with your selections:
Always"), on any page: each of the three theme buttons shows its icon and its border, the
pressed button is distinguishable from the others, and focus is visible on each.
