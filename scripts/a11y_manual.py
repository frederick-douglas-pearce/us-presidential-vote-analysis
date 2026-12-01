"""Run the dashboard's manual accessibility checks, the ones axe cannot make (#678).

The checks of ``docs/a11y-manual-checks.md``, as #517 ran them for §9 of
``docs/a11y-baseline.md``, against one test page per page template. Each mode writes
``<mode>.json`` into ``--out``; ``tables`` prints §9's tables from those files, to
paste unchanged::

    uv run python scripts/a11y_manual.py keyboard     # Tab walks, rings, traps
    uv run python scripts/a11y_manual.py tree         # Chromium's accessibility tree
    uv run python scripts/a11y_manual.py atspi        # Firefox's, through AT-SPI
    uv run python scripts/a11y_manual.py forced       # the theme toggle, forced colors
    uv run python scripts/a11y_manual.py reflow       # 320 px, and 200% text
    uv run python scripts/a11y_manual.py tables       # §9's tables, from the above

``keyboard`` runs in Chromium (``--browser firefox`` for Firefox's pass, written to
``keyboard-firefox.json``, which ``tables`` never reads), in Light and Dark at 1280 px.
``tree`` and ``reflow`` run in Chromium, ``forced`` in Firefox with Playwright's
forced-colors emulation, and ``atspi`` in a Firefox window on the desktop.
``atspi`` needs a desktop session (``DISPLAY`` or ``WAYLAND_DISPLAY``), the AT-SPI
accessibility bus, and the system Python's ``gi`` with Atspi 2.0 (the ``python3-gi``
and ``gir1.2-atspi-2.0`` packages): it reads the tree through
``scripts/a11y_atspi_dump.py``, run under ``--system-python`` (default
``/usr/bin/python3``), because ``gi`` is not in this project's environment.

It reuses ``scripts/a11y_audit.py`` by import, and holds to that tool's rules (D129,
D130, D131). Every browser context comes from ``a11y_audit.open_context``, so every
document is opted out of the dashboard's analytics before any page script runs, and
every page load goes through :meth:`Session.visit`, which waits on
``a11y_audit.Pacer`` (``--interval``, at least 0.5 s) and reads the opt-out back from
the page. It imports nothing from ``dashboard/`` or ``tests/``.

Exit status: 0 when every page was checked; 1 when a page could not be loaded or
checked, its opt-out was missing, or it did not render its expected state (the
``errors`` in the mode's JSON, which is written either way); 2 when the mode could not
start, with one message naming what is missing: ``atspi``'s requirements above, a
browser Playwright cannot launch, or Firefox not found on the AT-SPI bus before any
page's tree has been read. After the preflight, every other AT-SPI helper failure is
that page's error (exit 1). ``tables`` exits 1 when ``keyboard.json`` or ``tree.json``
is missing or is not Chromium's, or when any record it reads holds errors (a missing
``atspi.json`` shows as "not run").
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any, Literal

import a11y_audit
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

MODES = ("keyboard", "tree", "atspi", "forced", "reflow")
BROWSER_MODES = {"tree": "chromium", "atspi": "firefox", "forced": "firefox"}
BROWSERS = ("chromium", "firefox")
WIDTH = 1280
#: The settling time after a page renders, and after a key press.
SETTLE_MS = 1500
KEY_SETTLE_MS = 40
#: The most stops a Tab walk takes before it gives up (§9's longest page has 284).
WALK_LIMIT = 1500
#: Presses of Tab or Shift+Tab from an open dropdown menu before it counts as kept.
TRAP_PRESSES = 119
DUMP_SCRIPT = Path(__file__).with_name("a11y_atspi_dump.py")
SYSTEM_PYTHON = "/usr/bin/python3"
DUMP_TIMEOUT_S = 120

#: One test page per template, the representative path §9 used. Every template of
#: ``a11y_audit.TEMPLATES`` has one (``test_every_template_has_a_test_page``).
TEST_PAGES: dict[str, str] = {
    "/": "/",
    "/elections": "/elections",
    "/elections/majority": "/elections/majority",
    "/elections/over-time": "/elections/over-time",
    "/election/<year>": "/election/2024",
    "/election/<year>/states": "/election/2024/states",
    "/election/<year>/per-capita": "/election/2024/per-capita",
    "/states": "/states",
    "/state/<usps>": "/state/GA",
    "/state/<usps>/elections": "/state/GA/elections",
    "/state/<usps>/per-capita": "/state/GA/per-capita",
    "/candidate/<slug>": "/candidate/andrew-jackson",
    "/privacy": "/privacy",
    a11y_audit.NOT_FOUND_404_PATH: a11y_audit.UNKNOWN_PATH,
}
NOT_FOUND_LABEL = "The 404 page"

#: §9's tables, column for column: ``TestColumns`` (``tests/unit/test_a11y_manual.py``)
#: holds them to ``docs/a11y-baseline.md`` (keyboard, charts) and
#: ``docs/a11y-manual-checks.md`` (names).
KEYBOARD_COLUMNS = (
    "Template",
    "Test page",
    "Tab stops",
    "Tab reaches the page's end, both themes",
    "Site ring",
    "Browser default ring",
    "Other ring",
)
CHART_COLUMNS = (
    "Chart",
    "Page",
    "Accessible name (the chart title)",
    "Caption",
    "Pointer target",
    "Companion table's column headers",
)
NAMES_COLUMNS = (
    "Control",
    "Page",
    "Accessible name (Chromium)",
    "Accessible name (Firefox)",
    "Visible label",
)

NEEDS = (
    "The atspi mode needs a desktop session (DISPLAY or WAYLAND_DISPLAY), the AT-SPI"
    " accessibility bus, and the system Python's gi with Atspi 2.0 (the python3-gi and"
    " gir1.2-atspi-2.0 packages), and Playwright's Firefox (uv run playwright install"
    " firefox)."
)
NO_DISPLAY = "No desktop session: neither DISPLAY nor WAYLAND_DISPLAY is set."
NO_GI = "The system Python cannot import gi with Atspi 2.0."
NO_BUS = "The AT-SPI bus did not answer."
NO_FIREFOX = (
    "Firefox is not on the AT-SPI bus (accessibility not enabled): its page was not"
    " found by its URL."
)
#: A helper failure on a page after the run started: that page's error, not the run's.
PAGE_NO_DOCUMENT = "the page's document was not found on the AT-SPI bus"
CANNOT_FOCUS = "could not focus"


class CouldNotStart(Exception):
    """The mode's requirements are missing: exit 2, with this message."""


class PageError(Exception):
    """A page that could not be checked: recorded, and the run exits 1."""


def no_python(path: str, error: OSError) -> str:
    reason = error.strerror or type(error).__name__
    return (
        f"No usable system Python at {path} ({reason}):"
        " install it, or pass --system-python."
    )


def no_browser(name: str, error: Exception) -> str:
    return (
        f"Playwright could not launch {name}: {first_line(error).rstrip('.')}."
        " Install it with"
        f" `uv run playwright install {name}`"
        + (
            ", and run atspi on a desktop with an X or XWayland display."
            if name == "firefox"
            else "."
        )
    )


# --- the opted-out, paced session ---


@dataclass
class Session:
    """The browser every page of a mode opens in, and the one way to open and load
    one: an opted-out context from ``a11y_audit.open_context``, and a paced load."""

    browser: Browser
    base: str
    pacer: a11y_audit.Pacer
    on_context: Callable[[BrowserContext], None] | None = None
    errors: list[str] = field(default_factory=list)

    @contextmanager
    def page(self, theme: str, width: int = WIDTH, **options: Any) -> Iterator[Page]:
        """A page in a fresh opted-out context, closed afterwards."""
        context = a11y_audit.open_context(
            self.browser, theme, width, self.on_context, **options
        )
        try:
            yield context.new_page()
        finally:
            context.close()

    def visit(
        self, page: Page, template: str, path: str, theme: str, width: int = WIDTH
    ) -> dict[str, Any]:
        """Loads ``path`` after the pacer's wait, through ``a11y_audit.load``; a page
        without the opt-out, in the wrong theme, or not in its expected state is a
        :class:`PageError`."""
        run = a11y_audit.Run(path=path, template=template, theme=theme, width=width)
        self.pacer.wait()
        a11y_audit.load(page, self.base, path, template, run)
        expected = a11y_audit.expected_state(path)
        if run.error is None and expected and run.rendered != expected:
            run.error = f"expected {expected}, rendered {run.rendered}"
        if run.error is not None:
            raise PageError(run.error)
        page.wait_for_timeout(SETTLE_MS)
        return {
            "rendered": run.rendered,
            "applied_theme": run.applied_theme,
            "opted_out": run.opted_out,
        }

    def check(
        self, label: str, pages: dict[str, Any], key: str, work: Callable[[], Any]
    ) -> None:
        """Runs one page's check, recording its result under ``key``, or its error
        (in the record and in :attr:`errors`)."""
        try:
            pages[key] = work()
        except CouldNotStart:
            raise
        except Exception as error:
            message = first_line(error)
            pages[key] = {"error": message}
            self.errors.append(f"{label}: {message}")


def first_line(error: BaseException) -> str:
    return (str(error).splitlines() or [type(error).__name__])[0]


# --- page scripts ---

# The selectors below copy the dashboard's markup (the theme buttons' ids and icon
# class, the chart figure's class, title id and caption, the popular-vote checklist's
# id, the site ring's ``--accent`` outline): ``TestDashboardCopies``
# (``tests/unit/test_a11y_manual.py``) holds each to its dashboard source. Dash's own
# menu class (``.dash-dropdown-content``) is held by the e2e run
# (``tests/e2e/test_a11y_manual_e2e.py``), where a menu that does not open is an error.

#: The focused element, and how its focus is drawn; null when focus is on the body or
#: has left the document.
FOCUS_JS = r"""() => {
  const e = document.activeElement;
  if (!e || e === document.body || e === document.documentElement) return null;
  const cs = getComputedStyle(e);
  const path = [];
  for (let n = e; n && n !== document.body && path.length < 5; n = n.parentElement)
    path.unshift(n.tagName.toLowerCase() + (n.id ? '#' + n.id : ''));
  const index = [...document.querySelectorAll('*')].indexOf(e);
  return {tag: e.tagName.toLowerCase(), id: e.id || null, role: e.getAttribute('role'),
    text: (e.getAttribute('aria-label') || e.textContent || '').replace(/\s+/g, ' ')
      .trim().slice(0, 60),
    href: e.getAttribute('href'), aria_hidden: !!e.closest('[aria-hidden="true"]'),
    focus_visible: e.matches(':focus-visible'), outline_style: cs.outlineStyle,
    outline_width: cs.outlineWidth, outline_color: cs.outlineColor,
    outline_offset: cs.outlineOffset,
    in_menu: !!e.closest('.dash-dropdown-content, [role=dialog]'),
    menu_open: !!document.querySelector('.dash-dropdown-content'),
    key: path.join('>') + '@' + index};
}"""
#: The site's accent color, resolved to rgb() as computed styles report it.
ACCENT_JS = """() => { const p = document.createElement('span');
  p.style.color = 'var(--accent)'; document.body.appendChild(p);
  const c = getComputedStyle(p).color; p.remove(); return c; }"""
TABBABLE = "a[href], button, input, select, textarea, summary, [tabindex]"
FOCUS_LAST_JS = f"""() => {{
  const all = [...document.querySelectorAll({json.dumps(TABBABLE)})]
    .filter(e => e.tabIndex >= 0 && e.checkVisibility() && !e.disabled);
  if (all.length) all[all.length - 1].focus(); return all.length; }}"""
START_JS = """() => { if (document.activeElement) document.activeElement.blur();
  window.scrollTo(0, 0); }"""
DROPDOWNS_JS = (
    "() => [...document.querySelectorAll('.dash-dropdown')]"
    ".filter(e => e.id && e.checkVisibility()).map(e => e.id)"
)
SLIDER_COUNT_JS = "() => document.querySelectorAll('[role=slider]').length"
#: Focuses the ``index``-th match of ``selector``; true only if it is shown and now
#: holds focus (``focus()`` does nothing on a hidden or unfocusable element).
FOCUS_TARGET_JS = """([selector, index]) => {
  const target = document.querySelectorAll(selector)[index];
  if (!target || !target.checkVisibility()) return false;
  target.focus(); return document.activeElement === target; }"""
#: Each chart's figure: its id, title, caption, pointer and companion table.
CHARTS_JS = r"""() => [...document.querySelectorAll('figure.chart[id]')].map(f => {
  const title = document.getElementById(f.id + '-title');
  const summary = f.querySelector('details.chart-caption > summary');
  const link = f.querySelector('figcaption a[href^="#"]');
  const target = link
    ? document.getElementById(link.getAttribute('href').slice(1)) : null;
  const table = !target ? null
    : target.matches('table') ? target : target.querySelector('table');
  return {id: f.id, title: title ? title.textContent.trim() : null,
    collapsed: !!summary, summary: summary ? summary.textContent.trim() : null,
    pointer: link ? link.getAttribute('href') : null,
    drawn: !!f.querySelector('[role=img]'),
    table_headers: table ? table.querySelectorAll('thead th, th[scope=col]').length
      : null};
})"""
#: Each dropdown filter's and slider handle's visible label.
LABELS_JS = r"""() => {
  const text = e => e ? e.textContent.replace(/\s+/g, ' ').trim() : null;
  const dropdowns = [...document.querySelectorAll('.dash-dropdown')]
    .filter(e => e.id && e.checkVisibility())
    .map(e => ({control: e.id, kind: 'dropdown',
      label: text(document.querySelector(`label[for="${e.id}"]`))}));
  const sliders = [...document.querySelectorAll('[role=slider]')].map((t, i) => {
    const root = t.parentElement ? t.parentElement.closest('[id]') : null;
    return {control: (root ? root.id : 'slider') + ' handle ' + (i + 1), kind: 'slider',
      index: i, label: root ? text(document.querySelector(`label[for="${root.id}"]`))
        : null};
  });
  return [...dropdowns, ...sliders];
}"""
#: The theme toggle under forced colors: the system colors, and each button's.
FORCED_JS = """() => {
  const sys = {}; const probe = document.createElement('span');
  document.body.appendChild(probe);
  const names = ['ButtonBorder', 'ButtonText', 'ButtonFace', 'CanvasText', 'Canvas'];
  for (const c of names) {
    probe.style.color = c; sys[c] = getComputedStyle(probe).color; }
  probe.remove();
  return {system: sys, forced: matchMedia('(forced-colors: active)').matches,
    dark: matchMedia('(prefers-color-scheme: dark)').matches,
    buttons: ['theme-dark', 'theme-auto', 'theme-light'].map(id => {
      const b = document.getElementById(id); const cs = getComputedStyle(b);
      const icon = b.querySelector('.theme-icon');
      return {id, pressed: b.getAttribute('aria-pressed'), face: cs.backgroundColor,
        border: cs.borderTopStyle + ' ' + cs.borderTopWidth,
        border_color: cs.borderTopColor,
        icon: icon ? getComputedStyle(icon).backgroundColor : null,
        focused: document.activeElement === b, hovered: b.matches(':hover'),
        outline: cs.outlineStyle + ' ' + cs.outlineWidth};
    })};
}"""
#: Sideways scroll at viewport width ``vw``: the page's, and what sticks out of it.
OVERFLOW_JS = r"""(vw) => {
  const doc = document.documentElement;
  const scrolls = e => { for (let n = e.parentElement; n && n !== document.body;
      n = n.parentElement) { const cs = getComputedStyle(n);
      if (/(auto|scroll)/.test(cs.overflowX) && n.scrollWidth > n.clientWidth)
        return true; }
    return false; };
  const out = [];
  for (const e of document.querySelectorAll('body *')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || (r.right <= vw + 1 && r.left >= -1)) continue;
    if (scrolls(e)) continue;
    if (e.closest('#js-plotly-tester, .visually-hidden, .sr-only')) continue;
    if (!e.checkVisibility({visibilityProperty: true, opacityProperty: true})) continue;
    out.push({tag: e.tagName.toLowerCase(), id: e.id || null,
      right: Math.round(r.right), in_header: !!e.closest('header'),
      text: (e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40)});
  }
  return {page_scrolls_x: doc.scrollWidth > doc.clientWidth,
    overflow_px: Math.max(0, doc.scrollWidth - doc.clientWidth),
    sticking_out: out.slice(0, 15), n_sticking_out: out.length};
}"""
ROOT_FONT_JS = "(size) => { document.documentElement.style.fontSize = size; }"


# --- keyboard ---


def ring_kind(stop: Mapping[str, Any], accent: str) -> str:
    """How a stop's focus is drawn: ``site`` (the site's 2 px accent outline, offset
    2 px), ``browser`` (the browser's own ``auto`` ring), ``other`` (any other
    outline: Dash's), or ``none`` (no focus-visible outline at all)."""
    style = stop.get("outline_style")
    width = stop.get("outline_width")
    if not stop.get("focus_visible") or style in (None, "none") or width == "0px":
        return "none"
    if style == "auto":
        return "browser"
    if (
        style == "solid"
        and width == "2px"
        and stop.get("outline_offset") == "2px"
        and stop.get("outline_color") == accent
    ):
        return "site"
    return "other"


def summarize_stop(stop: Mapping[str, Any], accent: str) -> dict[str, Any]:
    return {
        "tag": stop["tag"],
        "id": stop["id"],
        "text": stop["text"],
        "ring": ring_kind(stop, accent),
        "aria_hidden": stop["aria_hidden"],
    }


def walk(page: Page, key: str, limit: int) -> tuple[list[dict[str, Any]], str]:
    """Presses ``key`` until focus leaves the document (``end``), comes back to the
    first stop (``wrapped``), repeats one (``repeat``), or ``limit`` is reached."""
    stops: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _ in range(limit):
        page.keyboard.press(key)
        page.wait_for_timeout(KEY_SETTLE_MS)
        stop = page.evaluate(FOCUS_JS)
        if stop is None:
            return stops, "end"
        if stop["key"] in seen:
            return stops, "wrapped" if stop["key"] == stops[0]["key"] else "repeat"
        seen.add(stop["key"])
        stops.append(stop)
    return stops, "limit"


def focus_target(page: Page, selector: str, index: int = 0) -> bool:
    """Focuses the element; whether it is shown and focus landed on it."""
    focused = bool(page.evaluate(FOCUS_TARGET_JS, [selector, index]))
    page.wait_for_timeout(250)
    return focused


def leave(page: Page, selector: str, index: int, key: str) -> dict[str, Any]:
    """Focuses an element and presses ``key``: did focus move off it? An element
    focus did not land on is recorded as such, never as moved."""
    if not focus_target(page, selector, index):
        return {"key": key, "focused_target": False, "moved": False}
    before = page.evaluate(FOCUS_JS)
    page.keyboard.press(key)
    page.wait_for_timeout(400)
    after = page.evaluate(FOCUS_JS)
    moved = before is not None and (after is None or after["key"] != before["key"])
    return {
        "key": key,
        "focused_target": True,
        "from": _brief(before),
        "to": _brief(after),
        "moved": moved,
    }


def _brief(stop: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if stop is None:
        return None
    return {k: stop[k] for k in ("tag", "id", "role", "text", "in_menu")}


def widgets(page: Page) -> list[dict[str, Any]]:
    """Tab and Shift+Tab from each slider handle, the popular-vote checklist and the
    year buttons."""
    out: list[dict[str, Any]] = []
    for index in range(page.evaluate(SLIDER_COUNT_JS)):
        for key in ("Tab", "Shift+Tab"):
            out.append(
                {"widget": f"slider handle {index + 1}"}
                | leave(page, "[role=slider]", index, key)
            )
    for selector, name in (
        ("#elections-pv input", "popular-vote checklist"),
        ("input[type=radio]:checked", "year buttons"),
    ):
        if page.locator(selector).count():
            for key in ("Tab", "Shift+Tab"):
                out.append({"widget": name} | leave(page, selector, 0, key))
    return out


def dropdown_traps(page: Page, presses: int) -> list[dict[str, Any]]:
    """Per dropdown filter and key: open its menu, press the key up to ``presses``
    times, and record whether focus left the menu; then Escape, and where it lands.
    A menu that does not open is the page's error, never a recorded "no trap"."""
    out: list[dict[str, Any]] = []
    for ident in page.evaluate(DROPDOWNS_JS):
        for key in ("Tab", "Shift+Tab"):
            page.keyboard.press("Escape")
            page.focus(f"#{ident}")
            page.keyboard.press("Enter")
            try:
                page.wait_for_selector(
                    ".dash-dropdown-content", timeout=a11y_audit.MENU_TIMEOUT_MS
                )
                opened = True
            except Exception:
                opened = False
            if not opened:
                page.keyboard.press("Escape")
                raise PageError(f"dropdown {ident}'s menu did not open ({key} run)")
            page.wait_for_timeout(400)
            before = page.evaluate(FOCUS_JS)
            count, left, left_to = 0, False, None
            while count < presses and not left:
                count += 1
                page.keyboard.press(key)
                page.wait_for_timeout(KEY_SETTLE_MS)
                now = page.evaluate(FOCUS_JS)
                if now is None or not now["in_menu"]:
                    left, left_to = True, now
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)
            back = page.evaluate(
                f"() => !!document.activeElement"
                f" && !!document.activeElement.closest('#{ident}')"
            )
            out.append(
                {
                    "dropdown": ident,
                    "key": key,
                    "menu_opened": True,
                    "started_in_menu": bool(before and before["in_menu"]),
                    "from": _brief(before),
                    "presses": count,
                    "left": left,
                    "left_to": _brief(left_to),
                    "escape_returns": back,
                }
            )
    return out


def keyboard_page(
    session: Session, template: str, path: str, theme: str, presses: int
) -> dict[str, Any]:
    with session.page(theme) as page:
        visit = session.visit(page, template, path, theme)
        accent = page.evaluate(ACCENT_JS)
        page.evaluate(START_JS)
        page.mouse.click(1, 1)
        forward, forward_end = walk(page, "Tab", WALK_LIMIT)
        page.evaluate(FOCUS_LAST_JS)
        last = page.evaluate(FOCUS_JS)
        backward, backward_end = walk(page, "Shift+Tab", WALK_LIMIT)
        first = forward[0]["key"] if forward else None
        stops = [summarize_stop(s, accent) for s in forward]
        rings = {k: sum(1 for s in stops if s["ring"] == k) for k in RINGS}
        return {
            "visit": visit,
            "accent": accent,
            "stops": stops,
            "end": forward_end,
            "reaches_end": forward_end in ("end", "wrapped"),
            "rings": rings,
            "hidden_stops": [s for s in stops if s["aria_hidden"]],
            "shift_tab": {
                "from": _brief(last),
                "stops": len(backward),
                "end": backward_end,
                "reaches_first": any(s["key"] == first for s in backward),
            },
            "widgets": widgets(page),
            "dropdowns": dropdown_traps(page, presses),
        }


RINGS = ("site", "browser", "other", "none")


def keyboard(
    session: Session, templates: Sequence[str], presses: int
) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    for template in templates:
        per: dict[str, Any] = {}
        for theme in a11y_audit.THEMES:
            session.check(
                f"keyboard {template} {theme}",
                per,
                theme,
                partial(
                    keyboard_page,
                    session,
                    template,
                    TEST_PAGES[template],
                    theme,
                    presses,
                ),
            )
        pages[template] = per
    return pages


# --- Chromium's accessibility tree ---


def ax_value(node: Mapping[str, Any], key: str) -> Any:
    value = node.get(key)
    return value.get("value") if isinstance(value, dict) else None


def ax_summary(nodes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Landmarks, headings, tables (column-header counts), figures and images from
    ``Accessibility.getFullAXTree``'s flat node list."""
    by_id = {n["nodeId"]: n for n in nodes}

    def props(node: Mapping[str, Any]) -> dict[str, Any]:
        return {
            p["name"]: (p.get("value") or {}).get("value")
            for p in node.get("properties", [])
        }

    def descendants(node: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
        for child in node.get("childIds", []):
            if child in by_id:
                yield by_id[child]
                yield from descendants(by_id[child])

    live = [n for n in nodes if not n.get("ignored")]
    landmarks = ("banner", "navigation", "main", "contentinfo", "complementary")
    return {
        "landmarks": [
            {"role": ax_value(n, "role"), "name": ax_value(n, "name") or ""}
            for n in live
            if ax_value(n, "role") in landmarks
        ],
        "headings": [
            {"level": props(n).get("level"), "name": ax_value(n, "name") or ""}
            for n in live
            if ax_value(n, "role") == "heading"
        ],
        "tables": [
            sum(1 for d in descendants(n) if ax_value(d, "role") == "columnheader")
            for n in live
            if ax_value(n, "role") == "table"
        ],
        "figures": [
            ax_value(n, "name") or "" for n in live if ax_value(n, "role") == "figure"
        ],
        "images": [
            ax_value(n, "name") or "" for n in live if ax_value(n, "role") == "image"
        ],
        "current": [
            {"role": ax_value(n, "role"), "name": ax_value(n, "name"), "current": c}
            for n in live
            if (c := props(n).get("current")) not in (None, False, "false")
        ],
    }


def cdp_name(cdp: Any, selector: str, index: int = 0) -> str | None:
    """The accessible name Chromium gives the ``index``-th element matching
    ``selector``, or None when it has none or is not in the tree."""
    root = cdp.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    found = cdp.send("DOM.querySelectorAll", {"nodeId": root, "selector": selector})
    ids = found.get("nodeIds", [])
    if index >= len(ids):
        return None
    tree = cdp.send(
        "Accessibility.getPartialAXTree",
        {"nodeId": ids[index], "fetchRelatives": False},
    )
    named = [n for n in tree.get("nodes", []) if not n.get("ignored")]
    return (ax_value(named[0], "name") or None) if named else None


def control_selector(control: Mapping[str, Any]) -> tuple[str, int]:
    if control["kind"] == "slider":
        return "[role=slider]", int(control["index"])
    return f"#{control['control']}", 0


def tree_page(session: Session, template: str, path: str) -> dict[str, Any]:
    with session.page("light") as page:
        visit = session.visit(page, template, path, "light")
        cdp = page.context.new_cdp_session(page)
        summary = ax_summary(cdp.send("Accessibility.getFullAXTree")["nodes"])
        charts = page.evaluate(CHARTS_JS)
        for chart in charts:
            chart["figure_named"] = chart["title"] in summary["figures"]
            chart["image_named"] = chart["title"] in summary["images"]
        names = page.evaluate(LABELS_JS)
        for control in names:
            selector, index = control_selector(control)
            control["chromium"] = cdp_name(cdp, selector, index)
        return {"visit": visit, **summary, "charts": charts, "names": names}


def tree(session: Session, templates: Sequence[str]) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    for template in templates:
        session.check(
            f"tree {template}",
            pages,
            template,
            partial(tree_page, session, template, TEST_PAGES[template]),
        )
    return pages


# --- Firefox's tree through AT-SPI ---


#: When a helper call is made: the preflight, the first page's tree (before any page's
#: tree has been read), or any later read.
Phase = Literal["preflight", "first-page", "page"]


def run_dump(system_python: str, *args: str, phase: Phase = "page") -> dict[str, Any]:
    """Runs the AT-SPI helper under the system Python and returns its JSON. Any
    failure is one plain message, never a traceback. In the ``preflight`` every
    failure is :class:`CouldNotStart` (exit 2). After it, only Firefox missing from
    the bus on the ``first-page`` is: it cannot be reached at all. Every other
    failure is a :class:`PageError`, that page's alone (exit 1)."""
    try:
        done = subprocess.run(
            [system_python, "-I", str(DUMP_SCRIPT), *args],
            capture_output=True,
            text=True,
            timeout=DUMP_TIMEOUT_S,
        )
    except OSError as error:
        if phase == "preflight":
            raise CouldNotStart(f"{no_python(system_python, error)} {NEEDS}") from error
        raise PageError(no_python(system_python, error)) from error
    except subprocess.TimeoutExpired as error:
        if phase == "preflight":
            raise CouldNotStart(f"{NO_BUS} {NEEDS}") from error
        raise PageError(
            f"the AT-SPI helper gave no answer in {DUMP_TIMEOUT_S} s"
        ) from error
    try:
        result: dict[str, Any] = json.loads(done.stdout)
    except ValueError:
        detail = (done.stderr or done.stdout).strip().splitlines()
        last = detail[-1] if detail else "no output"
        if phase == "preflight":
            raise CouldNotStart(f"The AT-SPI helper failed: {last}. {NEEDS}") from None
        raise PageError(f"the AT-SPI helper failed: {last}") from None
    if done.returncode == 0:
        return result
    code = result.get("error")
    if phase == "preflight":
        if code == "gi-missing":
            raise CouldNotStart(f"{NO_GI} {NEEDS}")
        if code == "bus":
            raise CouldNotStart(f"{NO_BUS} {NEEDS}")
        raise CouldNotStart(
            f"The AT-SPI helper failed ({code or done.returncode}). {NEEDS}"
        )
    if code == "no-document":
        if phase == "first-page":
            raise CouldNotStart(NO_FIREFOX)
        raise PageError(PAGE_NO_DOCUMENT)
    raise PageError(f"the AT-SPI helper failed ({code or done.returncode})")


def preflight(system_python: str, environ: Mapping[str, str]) -> None:
    """``atspi``'s requirements, checked before a browser opens: a desktop session,
    then gi, Atspi 2.0 and the bus, as the system Python sees them."""
    if not (environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY")):
        raise CouldNotStart(f"{NO_DISPLAY} {NEEDS}")
    run_dump(system_python, "--check", phase="preflight")


def atspi_landmarks(tree: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The document's landmarks and headings, from the helper's tree."""
    out: dict[str, list[dict[str, Any]]] = {"landmarks": [], "headings": []}

    def visit(node: Mapping[str, Any]) -> None:
        role = node.get("role", "")
        if role in ("landmark", "navigation", "header", "footer", "main"):
            out["landmarks"].append(
                {
                    "role": role,
                    "name": node.get("name", ""),
                    "xml_roles": node.get("xml-roles"),
                }
            )
        if role == "heading":
            out["headings"].append(
                {"level": node.get("level"), "name": node.get("name", "")}
            )
        for child in node.get("children", []):
            visit(child)

    visit(tree)
    return out


def focused_name(result: Mapping[str, Any]) -> str | None:
    """The name of the innermost focused node the helper reported."""
    nodes = result.get("focused", [])
    return (nodes[-1].get("name") or None) if nodes else None


def atspi_page(
    session: Session,
    system_python: str,
    template: str,
    path: str,
    trees_read: list[str],
) -> dict[str, Any]:
    """One page's Firefox tree and names. Until a page's tree has been read
    (``trees_read`` is empty), Firefox not found on the bus means it cannot be
    reached at all; each page whose tree is read is added to ``trees_read``."""
    with session.page("light") as page:
        visit = session.visit(page, template, path, "light")
        page.bring_to_front()
        url = page.url
        phase: Phase = "page" if trees_read else "first-page"
        tree = run_dump(system_python, "--url", url, phase=phase)
        trees_read.append(template)
        summary = atspi_landmarks(tree)
        names = page.evaluate(LABELS_JS)
        for control in names:
            selector, index = control_selector(control)
            if not focus_target(page, selector, index):
                control["firefox_error"] = CANNOT_FOCUS
                continue
            control["firefox"] = focused_name(
                run_dump(system_python, "--url", url, "--focused")
            )
        return {"visit": visit, **summary, "names": names}


def atspi(
    session: Session, templates: Sequence[str], system_python: str
) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    trees_read: list[str] = []
    for template in templates:
        session.check(
            f"atspi {template}",
            pages,
            template,
            partial(
                atspi_page,
                session,
                system_python,
                template,
                TEST_PAGES[template],
                trees_read,
            ),
        )
    return pages


# --- forced colors ---


def parse_rgb(value: str) -> tuple[float, float, float]:
    """A computed ``rgb()``/``rgba()`` color's channels. A color that is not fully
    opaque is refused: its contrast depends on what shows through it."""
    numbers = [float(x) for x in re.findall(r"[\d.]+", value)]
    if len(numbers) not in (3, 4) or not value.startswith("rgb"):
        raise ValueError(f"not a color: {value!r}")
    if len(numbers) == 4 and numbers[3] < 1:
        raise ValueError(f"a color that is not opaque: {value!r}")
    return numbers[0], numbers[1], numbers[2]


def luminance(rgb: tuple[float, float, float]) -> float:
    def channel(x: float) -> float:
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    """WCAG's contrast ratio between two computed colors, to two decimals."""
    high, low = sorted((luminance(parse_rgb(a)), luminance(parse_rgb(b))), reverse=True)
    return round((high + 0.05) / (low + 0.05), 2)


def selection(state: Mapping[str, Any]) -> dict[str, Any]:
    """One selection's measurements: the selected button's border against its face,
    and the lowest icon contrast of the three."""
    buttons = state["buttons"]
    selected = [b for b in buttons if b["pressed"] == "true"]
    icons = [contrast(b["icon"], b["face"]) for b in buttons if b["icon"]]
    first = selected[0] if selected else None
    return {
        "selected": [b["id"] for b in selected],
        "border": first["border"] if first else None,
        "border_color": first["border_color"] if first else None,
        "border_contrast": contrast(first["border_color"], first["face"])
        if first
        else None,
        "icon_min": min(icons) if icons else None,
        "focused": any(b["focused"] for b in buttons),
        "hovered": any(b["hovered"] for b in buttons),
    }


def forced_page(
    session: Session, template: str, path: str, scheme: str
) -> dict[str, Any]:
    with session.page(
        a11y_audit.AUTO, forced_colors="active", color_scheme=scheme
    ) as page:
        visit = session.visit(page, template, path, a11y_audit.AUTO)
        state = page.evaluate(FORCED_JS)
        result: dict[str, Any] = {
            "visit": visit,
            "forced": state["forced"],
            "dark": state["dark"],
            "system": state["system"],
            "selections": {},
            "focus": {},
        }
        for choice in ("dark", "auto", "light"):
            page.click(f"#theme-{choice}")
            page.wait_for_timeout(300)
            page.evaluate(
                "() => document.activeElement && document.activeElement.blur()"
            )
            page.mouse.move(5, 600)
            page.wait_for_timeout(300)
            result["selections"][choice] = selection(page.evaluate(FORCED_JS))
        for ident in ("theme-dark", "theme-auto", "theme-light"):
            page.focus(f"#{ident}")
            page.keyboard.press("Shift+Tab")
            page.keyboard.press("Tab")
            page.wait_for_timeout(200)
            buttons = page.evaluate(FORCED_JS)["buttons"]
            result["focus"][ident] = next(b for b in buttons if b["id"] == ident)[
                "outline"
            ]
        return result


def forced(session: Session, templates: Sequence[str]) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    for template in templates:
        per: dict[str, Any] = {}
        for scheme in ("light", "dark"):
            session.check(
                f"forced {template} {scheme}",
                per,
                scheme,
                partial(forced_page, session, template, TEST_PAGES[template], scheme),
            )
        pages[template] = per
    return pages


# --- reflow ---

#: (width, root font size) pairs: 320 px as served, then 200% text at three widths.
REFLOW_RUNS: tuple[tuple[int, str | None], ...] = (
    (320, None),
    (320, "200%"),
    (390, "200%"),
    (1280, "200%"),
)


def reflow_page(
    session: Session, template: str, path: str, width: int, font: str | None
) -> dict[str, Any]:
    with session.page("light", width) as page:
        visit = session.visit(page, template, path, "light", width)
        if font:
            page.evaluate(ROOT_FONT_JS, font)
            page.wait_for_timeout(800)
        result: dict[str, Any] = page.evaluate(OVERFLOW_JS, width)
        return {"visit": visit, **result}


def reflow(session: Session, templates: Sequence[str]) -> dict[str, Any]:
    pages: dict[str, Any] = {}
    for template in templates:
        per: dict[str, Any] = {}
        for width, font in REFLOW_RUNS:
            session.check(
                f"reflow {template} {width} {font or '100%'}",
                per,
                f"{width} {font or '100%'}",
                partial(
                    reflow_page, session, template, TEST_PAGES[template], width, font
                ),
            )
        pages[template] = per
    return pages


# --- running a mode ---


def run(
    mode: str,
    browser: Browser,
    base: str,
    *,
    templates: Sequence[str] = tuple(TEST_PAGES),
    interval: float = 1.0,
    trap_presses: int = TRAP_PRESSES,
    system_python: str = SYSTEM_PYTHON,
    on_context: Callable[[BrowserContext], None] | None = None,
    pacer: a11y_audit.Pacer | None = None,
) -> dict[str, Any]:
    """Runs ``mode`` in ``browser`` against ``base`` and returns its JSON record."""
    session = Session(
        browser, base.rstrip("/"), pacer or a11y_audit.Pacer(interval), on_context
    )
    started = datetime.now(UTC).isoformat(timespec="seconds")
    if mode == "keyboard":
        pages = keyboard(session, templates, trap_presses)
    elif mode == "tree":
        pages = tree(session, templates)
    elif mode == "atspi":
        pages = atspi(session, templates, system_python)
    elif mode == "forced":
        pages = forced(session, templates)
    elif mode == "reflow":
        pages = reflow(session, templates)
    else:
        raise ValueError(f"unknown mode {mode!r}")
    return {
        "meta": {
            "mode": mode,
            "browser": browser.browser_type.name,
            "browser_version": browser.version,
            "base": session.base,
            "started": started,
            "interval": session.pacer.interval,
            "trap_presses": trap_presses if mode == "keyboard" else None,
        },
        "errors": session.errors,
        "pages": pages,
    }


# --- §9's tables ---


def cell(value: Any) -> str:
    return str(value).replace("|", "\\|")


def row(values: Sequence[Any]) -> str:
    return "| " + " | ".join(cell(v) for v in values) + " |"


def header(columns: Sequence[str]) -> list[str]:
    return [row(columns), "|" + "---|" * len(columns)]


def template_cell(template: str) -> str:
    return (
        NOT_FOUND_LABEL
        if template == a11y_audit.NOT_FOUND_404_PATH
        else f"`{template}`"
    )


def keyboard_table(record: Mapping[str, Any]) -> list[str]:
    lines = header(KEYBOARD_COLUMNS)
    for template, per in record["pages"].items():
        path = f"`{TEST_PAGES[template]}`"
        light, dark = per.get("light", {}), per.get("dark", {})
        if "stops" not in light or "stops" not in dark:
            lines.append(row([template_cell(template), path, "error", "", "", "", ""]))
            continue
        stops = str(len(light["stops"]))
        if len(dark["stops"]) != len(light["stops"]):
            stops += f" (Dark: {len(dark['stops'])})"
        reaches = "yes" if light["reaches_end"] and dark["reaches_end"] else "no"
        rings = light["rings"]
        other = str(rings["other"])
        if rings["none"]:
            other += f" (+{rings['none']} with no ring)"
        lines.append(
            row(
                [
                    template_cell(template),
                    path,
                    stops,
                    reaches,
                    rings["site"],
                    rings["browser"],
                    other,
                ]
            )
        )
    return lines


def error_row(columns: Sequence[str], template: str) -> str:
    cells = [template_cell(template), f"`{TEST_PAGES[template]}`", "error"]
    return row(cells + [""] * (len(columns) - len(cells)))


def chart_table(record: Mapping[str, Any]) -> list[str]:
    lines = header(CHART_COLUMNS)
    for template, page in record["pages"].items():
        if "error" in page:
            lines.append(error_row(CHART_COLUMNS, template))
            continue
        for chart in page.get("charts", []):
            title = chart["title"]
            name = (
                f'"{title}"'
                if chart["figure_named"]
                else f'not exposed (title "{title}")'
            )
            caption = (
                f'collapsed, "{chart["summary"]}"'
                if chart["collapsed"]
                else "shown open"
            )
            pointer = f"`{chart['pointer']}`" if chart["pointer"] else "none"
            headers = (
                chart["table_headers"] if chart["table_headers"] is not None else "none"
            )
            lines.append(
                row(
                    [
                        chart["id"],
                        f"`{TEST_PAGES[template]}`",
                        name,
                        caption,
                        pointer,
                        headers,
                    ]
                )
            )
    return lines


def quoted(name: str | None) -> str:
    return f'"{name}"' if name else "none"


def firefox_name(
    atspi_record: Mapping[str, Any] | None, template: str, control: str
) -> str:
    """The Firefox column: the name, or why there is none to show. "none" means the
    control was read and has no accessible name, which is a finding."""
    if atspi_record is None or template not in atspi_record["pages"]:
        return "not run"
    page = atspi_record["pages"][template]
    if "error" in page:
        return "error"
    found = [c for c in page.get("names", []) if c["control"] == control]
    if not found:
        return "not found"
    if found[0].get("firefox_error"):
        return str(found[0]["firefox_error"])
    return quoted(found[0].get("firefox"))


def names_table(
    tree_record: Mapping[str, Any], atspi_record: Mapping[str, Any] | None
) -> list[str]:
    lines = header(NAMES_COLUMNS)
    for template, page in tree_record["pages"].items():
        if "error" in page:
            lines.append(error_row(NAMES_COLUMNS, template))
            continue
        for control in page.get("names", []):
            lines.append(
                row(
                    [
                        f"`{control['control']}`",
                        f"`{TEST_PAGES[template]}`",
                        quoted(control.get("chromium")),
                        firefox_name(atspi_record, template, control["control"]),
                        control.get("label") or "none",
                    ]
                )
            )
    return lines


def record_problems(name: str, record: Mapping[str, Any]) -> list[str]:
    """Why a record cannot be pasted as §9's: it is not Chromium's (keyboard, tree),
    or it holds errors."""
    problems = []
    browser = record.get("meta", {}).get("browser")
    if name in ("keyboard", "tree") and browser != "chromium":
        problems.append(f"{name}.json is {browser}'s, not Chromium's")
    problems += [f"{name}.json: {e}" for e in record.get("errors", [])]
    return problems


def tables_from(
    keyboard_record: Mapping[str, Any] | None,
    tree_record: Mapping[str, Any] | None,
    atspi_record: Mapping[str, Any] | None,
    where: str = "the records given",
) -> tuple[str, list[str]]:
    """§9's tables from the mode records, and the problems that make them not
    pasteable: a missing keyboard or tree record (named, with ``where`` it was looked
    for), a record that is not Chromium's, or a record that holds errors."""
    lines: list[str] = []
    problems: list[str] = []
    lines += ["### Keyboard", ""]
    if keyboard_record is None:
        problems.append(f"No keyboard.json in {where}.")
        lines.append(problems[-1])
    else:
        problems += record_problems("keyboard", keyboard_record)
        lines += keyboard_table(keyboard_record)
    lines += ["", "### Charts", ""]
    if tree_record is None:
        problems.append(f"No tree.json in {where}.")
        lines.append(problems[-1])
    else:
        problems += record_problems("tree", tree_record)
        lines += chart_table(tree_record)
        lines += ["", "### Dropdown and slider names", ""]
        lines += names_table(tree_record, atspi_record)
    if atspi_record is not None:
        problems += record_problems("atspi", atspi_record)
    return "\n".join(lines) + "\n", problems


def tables(out: Path) -> tuple[str, list[str]]:
    """§9's tables from the records in ``out``; never ``keyboard-firefox.json``."""

    def read(mode: str) -> dict[str, Any] | None:
        path = out / f"{mode}.json"
        return json.loads(path.read_text()) if path.exists() else None

    return tables_from(read("keyboard"), read("tree"), read("atspi"), str(out))


def record_name(mode: str, browser: str) -> str:
    """The file a mode's record goes to: a non-Chromium keyboard pass gets its own."""
    return (
        f"{mode}-{browser}.json"
        if mode == "keyboard" and browser != "chromium"
        else f"{mode}.json"
    )


def launch(p: Any, mode: str, name: str) -> Browser:
    """The mode's browser; one Playwright cannot launch is :class:`CouldNotStart`."""
    try:
        if mode == "atspi":
            browser: Browser = p.firefox.launch(
                headless=False,
                env={**os.environ, "GNOME_ACCESSIBILITY": "1"},
                firefox_user_prefs={"accessibility.force_disabled": -1},
            )
        else:
            browser = getattr(p, name).launch()
    except PlaywrightError as error:
        raise CouldNotStart(no_browser(name, error)) from error
    return browser


# --- the command line ---


def _templates(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=(*MODES, "tables"))
    parser.add_argument("--out", type=Path, default=Path("a11y-manual"))
    parser.add_argument("--base", default=a11y_audit.DEFAULT_BASE)
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="seconds between page loads, start to start"
        f" (at least {a11y_audit.MIN_INTERVAL})",
    )
    parser.add_argument(
        "--templates",
        type=_templates,
        default=list(TEST_PAGES),
        help="comma-separated page templates (default: every one)",
    )
    parser.add_argument("--browser", choices=BROWSERS, default="chromium")
    parser.add_argument("--trap-presses", type=int, default=TRAP_PRESSES)
    parser.add_argument("--system-python", default=SYSTEM_PYTHON)
    args = parser.parse_args(argv)
    if args.interval < a11y_audit.MIN_INTERVAL:
        parser.error(f"--interval must be at least {a11y_audit.MIN_INTERVAL}")
    unknown = [t for t in args.templates if t not in TEST_PAGES]
    if not args.templates or unknown:
        parser.error(f"--templates takes templates of: {', '.join(TEST_PAGES)}")
    if args.trap_presses < 1:
        parser.error("--trap-presses must be at least 1")
    if args.browser != "chromium" and args.mode != "keyboard":
        parser.error("--browser applies to the keyboard mode only")
    return args


def main(
    argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None
) -> int:
    args = parse_args(argv)
    if args.mode == "tables":
        text, problems = tables(args.out)
        print(text, end="")
        for problem in problems:
            print(f"not pasteable: {problem}", file=sys.stderr)
        if args.out.is_dir():
            (args.out / "tables.md").write_text(text)
        return 1 if problems else 0
    name = BROWSER_MODES.get(args.mode, args.browser)
    try:
        if args.mode == "atspi":
            preflight(args.system_python, os.environ if environ is None else environ)
        with sync_playwright() as p:
            browser = launch(p, args.mode, name)
            try:
                record = run(
                    args.mode,
                    browser,
                    args.base,
                    templates=args.templates,
                    interval=args.interval,
                    trap_presses=args.trap_presses,
                    system_python=args.system_python,
                )
            finally:
                browser.close()
    except CouldNotStart as error:
        print(str(error), file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / record_name(args.mode, name)
    path.write_text(json.dumps(record, indent=1) + "\n")
    for message in record["errors"]:
        print(f"error: {message}", file=sys.stderr)
    print(
        f"{args.mode}: {len(record['pages'])} templates,"
        f" {len(record['errors'])} errors, in {path}"
    )
    return 1 if record["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
