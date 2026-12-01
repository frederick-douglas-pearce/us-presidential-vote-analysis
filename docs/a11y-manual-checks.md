# Accessibility: the manual checks protocol

The checks axe cannot make, written so they can be run again. #516's automated baseline
([`a11y-baseline.md`](a11y-baseline.md)) covers what axe-core tests; this protocol covers
keyboard use, what a screen reader is given and announces, the charts' text alternatives,
reflow and resize, forced colors, and the dropdown filters' accessible names (#517). The
first pass's results are §9 of [`a11y-baseline.md`](a11y-baseline.md). Rerun this protocol
after #518's fixes land, and after any change to the site's shell or shared components.

Target: WCAG 2.2 AA (#501). The pages are the dashboard's 14 page templates, one test page
each, chosen from the representative paths in `TEMPLATES` (`scripts/a11y_audit.py`).

## 1. Setup

- **Site:** the deployed dashboard, `https://explore.us-presidential-election-center.org`.
  Record the App Engine version that is live when the pass runs.
- **Analytics:** opt out first, so the pass is not counted as traffic. The privacy page's
  "How to opt out" section says how (the `umami.disabled` key in the browser's local
  storage).
- **Screen reader:** Orca on Linux, with Firefox (or Chromium). Record the Orca, browser and
  desktop versions. Use Orca's default verbosity, and let Orca switch between browse mode
  and focus mode by itself, unless a step says otherwise.
- **Themes:** run the keyboard checks in Light and in Dark (the theme toggle's Light and
  Dark buttons). Auto follows the device and is not checked separately.
- **Widths:** keyboard and screen-reader checks at a desktop width (1280 px). Reflow is
  checked at 320 px CSS width and at 200% text (§5).

## 2. What to record

One row per template per check, with: the test page, the theme, the result (pass, fail, or
note), and for a fail what happened and where (the element, as announced or as seen).
Quote what Orca says, word for word where it matters. Record only what was observed: what a
browser's accessibility tree exposes, or what the screen reader said, and say which.

A chart can be in three states (`docs/glossary.md`, *Chart*), and only two are reachable by
a reader:
- **Drawn:** an image named by its chart title.
- **Not yet drawn, or its plotly.js load failed:** still an image named by its chart title,
  with nothing inside it, and the title, caption, table pointer and companion table still
  on the page. §6 says how to produce the failed-load state.
- **Not drawn:** a figure the chart rules refused (`charts.figure_problems`) is no image,
  only its title and caption as text. No reader action produces it, so a manual pass does
  not check it. `TestChartBuilder::test_a_figure_with_problems_is_not_drawn_and_is_logged`
  (`tests/unit/test_dashboard_charts.py`) checks its markup (the title, caption and pointer
  kept, no mount point); nothing checks what an accessibility tree exposes for it.

## 3. What every page shares

Every template has the same shell, so check it once per page but expect the same result.

- **Landmarks, in order:** a header; the site navigation, a `nav` named "Site"
  (`labels.SITE_NAV_LABEL`), heard as "Site navigation"; the main content; and the site
  footer. Pages with subpages add one or two more `nav` landmarks inside the main content
  (named in §4).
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
  on it. On pages with subpages, the subpage being read is plain text carrying
  `aria-current="page"` in the subpage `nav`, not a link.
- **Footers:** inside the main content, on a page that shows data, the provenance footer:
  "Where the data comes from" (an h2) and each source's license link. After the main
  content, on every page, the site footer (the page's content-information landmark),
  holding one link, "Privacy" (`labels.SITE_FOOTER_PRIVACY_LINK`). The privacy page and
  the 404 page have no provenance footer.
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

Expected headings and landmarks are as the live site rendered them on 2026-11-30
(Chromium, the #517 inventory run); they are what a screen reader should announce.
"Controls" lists what the keyboard path reaches after the header, in order, as that run
recorded it. "The footer links" is the provenance footer's license links, then the site
footer's "Privacy".

### `/` — home (`/`)
- **Headings:** h1 "US Presidential Election Center" (`labels.HOME_HEADING`); h2 "What it
  covers"; h2 "Where the data comes from".
- **Current page:** the site name link.
- **Controls:** the two links into the site ("Browse every election in the dataset",
  "Browse by state"); the footer links. No filters, charts or tables.

### `/elections` — list of elections (`/elections`)
- **Headings:** h1 "Elections"; h2 "List of elections"; h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Pages for all elections" (`labels.ELECTIONS_SECTIONS_LABEL`),
  where "List of elections" is the current page.
- **Controls:** the two other subpage links; the year-range slider's two handles; the
  popular-vote checklist; the chart's "About this chart" summary
  (`labels.CHART_CAPTION_SUMMARY`) and table pointer; the table's election links; the CSV
  download; the column-name list's summary; the footer links.
- **Chart:** c9 (§6). **Table:** `elections-table`.

### `/elections/majority` (`/elections/majority`)
- **Headings:** h1 "Did the Electoral College leader win a majority?"; h2 "Each election's
  Electoral College leader"; h2 "Where the data comes from".
- **Landmarks:** as `/elections`, with "Electoral College majority" the current page.
- **Controls:** as `/elections`, except that the table holds each election's link followed
  by its Electoral College leader's link. **Chart:** c2. **Table:** `elections-leader-table`.

### `/elections/over-time` (`/elections/over-time`)
- **Headings:** h1 "Electors appointed and the total popular vote over time"; h2 "Each
  election's electors appointed and total popular vote"; h2 "Where the data comes from".
- **Landmarks:** as `/elections`, with "Electors appointed and total popular vote" the
  current page.
- **Controls:** as `/elections`, with two charts' summaries and table pointers in turn.
  **Charts:** c4 and c5, both pointing to `elections-over-time-table`.

### `/election/<year>` (`/election/2024`)
- **Headings:** h1 "The 2024 election"; h2 "Under each method"; h2 "National results";
  h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Earlier and later elections in this dataset"
  (`labels.ELECTION_NAV_LABEL`) and `nav` "Pages for this election"
  (`labels.ELECTION_SECTIONS_LABEL`), where "Overview" is the current page.
- **Controls:** the earlier/later link; the two other subpage links; the field-name
  list's summary; the chart's table pointer (its caption is shown open); the candidate
  links; the CSV download; the column-name list's summary; the footer links.
- **Chart:** c1. **Table:** `election-nation`.

### `/election/<year>/states` (`/election/2024/states`)
- **Headings:** h1 "The 2024 election: results by state"; h2 "Where the data comes from".
- **Landmarks:** as `/election/<year>`, with the earlier/later `nav` named "Results by
  state for earlier and later elections in this dataset", and "Results by state" the
  current page.
- **Controls:** the earlier/later link; the two other subpage links; four dropdown
  filters, state, candidate, popular-vote status and count status (`election-state`,
  `election-candidate`, `election-pv-status`, `election-count-status`); the table's state
  and candidate links; the CSV download; the column-name list's summary; the footer
  links. No chart. **Table:** `election-states`.

### `/election/<year>/per-capita` (`/election/2024/per-capita`)
- **Headings:** h1 "The 2024 election: people per electoral vote"; h2 "Where the data comes
  from".
- **Landmarks:** as `/election/<year>`, with the earlier/later `nav` named "People per
  electoral vote for earlier and later elections in this dataset", and "People per
  electoral vote" the current page.
- **Controls:** the earlier/later link; the two other subpage links; the chart's summary
  and table pointer; the state dropdown filter (`election-per-capita-state`); the table's
  state links; the CSV download; the column-name list's summary; the footer
  links.
- **Chart:** c3. **Table:** `election-per-capita`.

### `/states` (`/states`)
- **Headings:** h1 "States"; h2 "State histories compared"; h2 "Where the data comes from".
- **Controls:** the metric dropdown filter (`states-metric`); the chart's summary and table
  pointer; the table's state links; the CSV download; the column-name list's summary; the
  list of every state's link (`states-list`); the footer links.
- **Chart:** c11. **Table:** `states-history`.

### `/state/<usps>` (`/state/GA`)
- **Headings:** h1 "Georgia"; h2 "Electors appointed over time"; h2 "Total popular vote
  over time"; h2 "This state's electors appointed and total popular vote in each
  election"; h2 "Where the data comes from".
- **Landmarks:** adds `nav` "Pages for this state" (`labels.STATE_SECTIONS_LABEL`), where
  "State history" is the current page.
- **Controls:** the two other subpage links; the year-range slider's two handles; the two
  charts' summaries and table pointers; the table's election links; the CSV download; the
  column-name list's summary; the footer links.
- **Charts:** c7 and c10, both pointing to `state-electors`.

### `/state/<usps>/elections` (`/state/GA/elections`)
- **Headings:** h1 "Georgia: results by election"; h2 "Where the data comes from".
- **Landmarks:** as `/state/<usps>`, with "Results by election" the current page.
- **Controls:** the two other subpage links; the year-range slider's two handles; two
  dropdown filters, candidate and popular-vote status (`state-results-candidate`,
  `state-results-pv-status`); the table's election and candidate links; the CSV download;
  the column-name list's summary; the footer links. No chart. **Table:**
  `state-results`.

### `/state/<usps>/per-capita` (`/state/GA/per-capita`)
- **Headings:** h1 "Georgia: people per electoral vote"; h2 "Where the data comes from".
- **Landmarks:** as `/state/<usps>`, with "People per electoral vote" the current page.
- **Controls:** the two other subpage links; the year-range slider's two handles; the
  table's election links; the CSV download; the column-name list's summary; the footer
  links. No chart. **Table:** `state-per-capita`.

### `/candidate/<slug>` (`/candidate/andrew-jackson`)
- **Headings:** h1 "Andrew Jackson"; h2 "Where the data comes from".
- **Controls:** the year buttons (radio buttons in a group named "Election year", #444),
  reached at the checked one; the state dropdown filter (`candidate-state`); the table's
  election and state links; the CSV download; the column-name list's summary; the
  footer links. No chart. **Table:** `candidate-history`.
- **Current page:** no site navigation link is current on this page (it is in neither
  section). Record what the screen reader says.

### `/privacy` (`/privacy`)
- **Headings:** h1 "Privacy"; six h2s, "What is measured, and why there is no cookie
  banner" to "Contact".
- **Controls:** the page's links, then the site footer's "Privacy". No filters, charts or
  tables, and no provenance footer.

### The 404 page (`/no-such-page`)
- **Headings:** h1 "Page not found".
- **Controls:** "Go to the home page", then the site footer's "Privacy".

## 5. Reflow and resize (WCAG 1.4.10, 1.4.4)

On every template:
1. **320 px:** set the viewport to 320 CSS px wide (a 1280 px window at 400% zoom, or the
   browser's responsive mode). Nothing scrolls sideways except a data table inside its own
   scrolling region, and no text is cut off or overlaps.
2. **200% text:** at 1280 px, and at 320 px and 390 px, raise the text size to 200%
   (Firefox: View → Zoom → Zoom Text Only, then 200%; or a 200% default font size). No
   text is cut off or overlaps, and every control still works. #472 records the site
   navigation's links scrolling the page sideways at a larger text size; note whether it
   reproduces and where.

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
- **Failed load:** block the plotly.js request before the page loads (the browser's
  developer tools can block a request URL), so the charts never draw. Going offline after
  the page has loaded is not enough if plotly.js has already arrived. Record the same items
  as above, separately: expect each chart to be an image named by its title with nothing
  inside it, and the caption, pointer and companion table unchanged (§2).

## 7. Dropdown filters: label as accessible name (from #541)

For each dropdown filter on the five templates that have one (§4): the visible label above
it is an `html.Label` whose `htmlFor` is the dropdown's id (`components.dropdown_filter`,
`dashboard/explore/components.py`). Check, closed and open, that the control's accessible
name includes the label (for example "State"), as well as its current value. Record what
the accessibility tree exposes, or what the screen reader announces, on the Tab stop and on
the opened menu. #516's group D (the hidden focus target) is the same Tab stop; record what
is exposed or heard there too.

## 8. Theme toggle in forced colors (from #450)

In Firefox, with forced colors on, in a light and a dark forced palette (Linux: a
high-contrast desktop theme, or Firefox's Settings → Colors → "Override the colors
specified by the page with your selections: Always", with light and dark colors chosen),
on `/`, with each of Dark, Auto and Light selected in turn:
- with no button focused or hovered, every theme icon paints at 3:1 or more against its
  button;
- with no button focused or hovered, the selected button's border is opaque and at 3:1 or
  more against its button;
- then, as a separate step, focus is visible on each button when it is focused by
  keyboard.

The first two are #450's first acceptance criterion, which
`test_forced_colors_paint_every_icon_and_the_selection_border`
(`tests/e2e/test_dashboard_e2e_theme.py`) asserts in Chromium. The focus check is this
protocol's own.

## 9. Running the scripts (#678)

`scripts/a11y_manual.py` runs the checks a browser can make, and prints §9's tables of
[`a11y-baseline.md`](a11y-baseline.md) from its own output, so a pass pastes them
unchanged. What it cannot do is listen: what Orca says aloud (§3, §4) stays a person's
check. Run it from the repository root, where `uv sync` has installed the `dev` group:

```sh
uv run python scripts/a11y_manual.py keyboard   # §3: Tab walks, rings, leaving each control
uv run python scripts/a11y_manual.py tree       # §3, §4, §6, §7: Chromium's tree, charts, names
uv run python scripts/a11y_manual.py atspi      # §4, §7: Firefox's tree, through AT-SPI
uv run python scripts/a11y_manual.py forced     # §8: the theme toggle, forced colors emulated
uv run python scripts/a11y_manual.py reflow     # §5: 320 px, and 200% text at three widths
uv run python scripts/a11y_manual.py tables     # §9's tables, from the files above
```

- **Output:** each mode writes `<mode>.json` into `--out` (default `a11y-manual/`), with
  the browser's version, the site and the start time; `tables` prints the tables and
  writes them to `tables.md` there.
- **Pages:** one test page per template, the paths §4 names. `--templates` narrows a run.
- **Browsers:** `keyboard` runs in Chromium, in Light and in Dark (`--browser firefox` for
  Firefox's pass, written to `keyboard-firefox.json`, which `tables` never reads); `tree`
  and `reflow` in Chromium; `forced` in Firefox, with Playwright's
  forced-colors emulation under a light and a dark color scheme. The emulation's palette
  does not change with the color scheme, so a dark forced palette is still §8's desktop
  check.
- **Traffic:** every page opens in a context opted out of analytics before any page
  script runs, and the opt-out is read back from each page; loads are at least
  `--interval` seconds apart (default 1.0, never under 0.5), as for the audit tool (D129,
  D130, D131). The loads still reach App Engine's request log.
- **`atspi`** opens Firefox in a window on the desktop and reads its tree through
  `scripts/a11y_atspi_dump.py`, run under the system Python, because AT-SPI's Python
  binding is not in this project's environment. It needs a desktop session (`DISPLAY` or
  `WAYLAND_DISPLAY`), the AT-SPI accessibility bus, and the system Python's `gi` with Atspi
  2.0 (the `python3-gi` and `gir1.2-atspi-2.0` packages), and Playwright's Firefox (`uv
  run playwright install firefox`, which `forced` needs too); `--system-python` names
  another interpreter than `/usr/bin/python3`. It finds the page's document by its URL, so another
  Firefox window open on the desktop is not read by mistake.
- **Exit status:** 0 when every page was checked; 1 when a page could not be loaded or
  checked, its opt-out was missing, or it did not render its expected state (listed under
  `errors` in the mode's file, which is written either way); 2 when the mode cannot
  start, with one line naming what is missing: `atspi`'s requirements, a browser
  Playwright cannot launch, or Firefox not found on the AT-SPI bus before any page's
  tree has been read. After the preflight, every other helper failure is that page's
  error (exit 1). `tables` exits 1 when
  `keyboard.json` or `tree.json` is missing or is not Chromium's, or when any record it
  reads holds errors, naming each on stderr; a missing `atspi.json` shows as "not run".

The keyboard and chart tables have §9's columns. The dropdown filters' and slider handles'
names (§7, and #517's group F) go in a third table. Its Firefox column says "not run",
"error", "not found" or "could not focus" where it has no name to show; "none" means the
control was read and has no accessible name.

| Control | Page | Accessible name (Chromium) | Accessible name (Firefox) | Visible label |
|---|---|---|---|---|
