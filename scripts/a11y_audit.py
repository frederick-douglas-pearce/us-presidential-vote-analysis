"""Audit the dashboard's accessibility with axe-core, on demand (#515).

Drives axe-core through Playwright over every page template at representative values,
plus a sample of the sitemap's URLs per template, in the Light and Dark themes, at
390 px and 1280 px, and writes a JSON record and a Markdown summary. Each page's
dropdowns are opened, and the theme toggle focused, as extra runs, because axe cannot
see a control's open state while it is closed. It follows the blog's
``bin/a11y-audit.js`` (frederick-douglas-pearce.github.io) and, like it, is not in CI.

Run it from the repo root, where ``uv sync`` has installed the ``dev`` group (axe-core
arrives vendored in ``axe-playwright-python``'s wheel, so no run fetches it)::

    uv run python scripts/a11y_audit.py                      # the deployed site
    uv run python scripts/a11y_audit.py --base http://127.0.0.1:8050 --sample 0

The second form audits a local server started as
``(cd dashboard && PYTHONPATH=.:.. uv run python -m tests.e2e.serve 8050)``. Most of
the local sitemap's years and states have no recorded responses there and render
degraded, hence ``--sample 0``.

It imports nothing from ``dashboard/`` or ``tests/``. It audits the deployed site, and
that site's truth is its own HTML and ``/sitemap.xml``, not this working tree. Every
fact it shares with the dashboard is a local copy that
``tests/unit/test_a11y_audit.py`` and ``TestCopies`` in
``tests/unit/test_dashboard_analytics.py`` check against its source.

Every browser context comes from :func:`configure_context`, which opts the context out
of the dashboard's analytics before any page script runs (#506, D128(e)). Its loads
are then not counted as pageviews and send no custom events. They still reach the
App Engine request log (``docs/traffic.md`` §6.1). Each run reads the opt-out back
from the page and records it as ``opted_out``, and a run without it is an error.

Loads are sequential, at least ``--interval`` seconds apart start to start (default
1.0, never below 0.5), well below the 2.5 loads/s knee in ``docs/deploy-dashboard.md``
§12. Exit status 0 means every run audited; 1 means at least one run errored.
Violations alone do not fail it: it records a baseline (#516).
"""

from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    ViewportSize,
    sync_playwright,
)

#: The dashboard's canonical host (``dashboard/explore/config.py``,
#: ``CANONICAL_HOST``); every sitemap ``<loc>`` is on it.
CANONICAL_HOST = "explore.us-presidential-election-center.org"
DEFAULT_BASE = f"https://{CANONICAL_HOST}"

#: Umami's opt-out key (``config.UMAMI_OPT_OUT_KEY``, #506): while it is set the
#: tracker sends nothing.
UMAMI_OPT_OUT_KEY = "umami.disabled"
#: Runs in every document before any page script: the tracker then sends nothing.
OPT_OUT_INIT_SCRIPT = (
    f"try {{ window.localStorage.setItem({json.dumps(UMAMI_OPT_OUT_KEY)}, '1'); }}"
    " catch (error) {}"
)

#: The theme's ``localStorage`` key (``app.THEME_STORAGE_KEY``) and the two explicit
#: choices it stores; Auto is the key's absence, which this tool never audits.
THEME_STORAGE_KEY = "explore-theme"
THEMES = ("light", "dark")
WIDTHS = (390, 1280)
HEIGHT = 900

#: The theme toggle's Light button (``components.THEME_BUTTON_IDS["light"]``).
THEME_FOCUS_TARGET = "#theme-light"

#: WCAG 2.0, 2.1 and 2.2 at levels A and AA: the conformance set. A rule counts as
#: conformance when its tags include one of exactly these; every rule also carries
#: success-criterion tags such as ``wcag143``, so no prefix test is used.
CONFORMANCE_TAGS = ("wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa")
#: axe's own rules: reported separately, never counted as conformance.
BEST_PRACTICE_TAG = "best-practice"
AXE_OPTIONS: dict[str, Any] = {
    "runOnly": {"type": "tag", "values": [*CONFORMANCE_TAGS, BEST_PRACTICE_TAG]},
    "resultTypes": ["violations", "incomplete"],
}

#: The degraded state's id (``components.unavailable``), and every not-found state's:
#: each page's ``NOT_FOUND_ID`` and the custom 404 page's end in ``-not-found``.
UNAVAILABLE = "#unavailable"
NOT_FOUND = '[id$="-not-found"]'

#: The recorded-fixture values (``tests/dashboard_fixtures.py``): the years and states
#: with recorded responses, so a local run renders them from data.
RECORDED_YEARS = (1824, 1860, 1868, 1872, 1896, 2016, 2024)
RECORDED_STATES = ("GA", "TX")
RECORDED_CANDIDATE = "andrew-jackson"

#: A path no page matches: Dash serves the custom 404 page for it.
UNKNOWN_PATH = "/no-such-page"
#: The custom 404 page's registered path; it is reached by :data:`UNKNOWN_PATH`.
NOT_FOUND_404_PATH = "/not-found-404"

MIN_INTERVAL = 0.5
LOAD_TIMEOUT_MS = 45_000
MENU_TIMEOUT_MS = 5_000

PATH_VARIABLE_RE = re.compile("<(.*?)>")
LOC_RE = re.compile(r"<loc>\s*([^<]+?)\s*</loc>")


@dataclass(frozen=True)
class Template:
    """One registered page: its success marker and the paths audited for it."""

    success: str
    paths: tuple[str, ...]


def _years(section: str) -> tuple[str, ...]:
    return tuple(f"/election/{year}{section}" for year in RECORDED_YEARS)


def _states(section: str) -> tuple[str, ...]:
    return tuple(f"/state/{usps}{section}" for usps in RECORDED_STATES)


#: Every registered page template (``path_template`` or ``path``), with its success
#: id (each page's ``PAGE_ID``) and representative paths, not-found states included.
#: ``test_the_tool_covers_every_registered_page`` fails until a new page is added here.
TEMPLATES: dict[str, Template] = {
    "/": Template("#coverage", ("/",)),
    "/elections": Template("#elections", ("/elections",)),
    "/elections/majority": Template("#elections-majority", ("/elections/majority",)),
    "/elections/over-time": Template("#elections-over-time", ("/elections/over-time",)),
    "/election/<year>": Template("#election", (*_years(""), "/election/1825")),
    "/election/<year>/states": Template(
        "#election-states-page", (*_years("/states"), "/election/1825/states")
    ),
    "/election/<year>/per-capita": Template(
        "#election-per-capita-page",
        (*_years("/per-capita"), "/election/1825/per-capita"),
    ),
    "/states": Template("#states", ("/states",)),
    "/state/<usps>": Template("#state", (*_states(""), "/state/ZZ")),
    "/state/<usps>/elections": Template(
        "#state-results-page", (*_states("/elections"), "/state/ZZ/elections")
    ),
    "/state/<usps>/per-capita": Template(
        "#state-per-capita-page", (*_states("/per-capita"), "/state/ZZ/per-capita")
    ),
    "/candidate/<slug>": Template(
        "#candidate",
        (f"/candidate/{RECORDED_CANDIDATE}", "/candidate/no-such-candidate"),
    ),
    "/privacy": Template("#privacy-page", ("/privacy",)),
    NOT_FOUND_404_PATH: Template("#page-not-found", (UNKNOWN_PATH,)),
}


@dataclass
class Run:
    """One audit: a path in one theme at one width, in one interaction state."""

    path: str
    template: str
    theme: str
    width: int
    state: str = "page"
    applied_theme: str | None = None
    rendered: str | None = None
    opted_out: bool | None = None
    passes: int | None = None
    conformance: list[dict[str, Any]] = field(default_factory=list)
    best_practice: list[dict[str, Any]] = field(default_factory=list)
    incomplete: list[dict[str, Any]] = field(default_factory=list)
    skipped: str | None = None
    error: str | None = None


def configure_context(context: Any) -> Any:
    """Make ``context`` an opted-out one: the opt-out is set in every document it
    opens before any page script runs. Every context this tool audits with comes from
    here (``TestCopies``), and it adds that one script and nothing else."""
    context.add_init_script(OPT_OUT_INIT_SCRIPT)
    return context


def theme_init_script(theme: str) -> str:
    """Pins ``theme`` before any page script reads it, as a reader's choice would."""
    return (
        f"try {{ window.localStorage.setItem({json.dumps(THEME_STORAGE_KEY)}, "
        f"{json.dumps(theme)}); }} catch (error) {{}}"
    )


def template_pattern(template: str) -> re.Pattern[str]:
    """``template`` as an anchored pattern: each ``<var>`` matches one path segment."""
    parts = PATH_VARIABLE_RE.split(template)
    # split() alternates literal text and variable names; only the literals stay.
    body = "[^/]+".join(re.escape(text) for text in parts[::2])
    return re.compile(f"^{body}$")


def classify(path: str, templates: Iterable[str] = TEMPLATES) -> str | None:
    """The one template ``path`` matches in full, or None."""
    matches = [t for t in templates if template_pattern(t).match(path)]
    return matches[0] if len(matches) == 1 else None


def sitemap_paths(xml: str) -> tuple[list[str], list[str]]:
    """The paths of a sitemap's ``<loc>`` entries, and an error for each loc that is
    not on the canonical host. Paths are kept as served, undecoded."""
    paths: list[str] = []
    errors: list[str] = []
    for loc in LOC_RE.findall(xml):
        url = urlsplit(html.unescape(loc))
        if url.netloc != CANONICAL_HOST:
            errors.append(f"sitemap loc off the canonical host: {loc}")
            continue
        paths.append(url.path + (f"?{url.query}" if url.query else ""))
    return paths, errors


def sample_sitemap(
    paths: Iterable[str], per_template: int, seed: int
) -> tuple[list[tuple[str, str]], list[str]]:
    """Up to ``per_template`` sitemap paths per template, chosen deterministically for
    ``seed``, leaving out the representative paths; and an error for each path that
    matches no template (a page the tool does not cover)."""
    known = {p for t in TEMPLATES.values() for p in t.paths}
    grouped: dict[str, list[str]] = {}
    errors: list[str] = []
    for path in sorted(set(paths)):
        template = classify(path)
        if template is None:
            errors.append(
                f"unclassified: the site has a page the tool does not cover: {path}"
            )
        elif path not in known:
            grouped.setdefault(template, []).append(path)
    rng = random.Random(seed)
    chosen: list[tuple[str, str]] = []
    for template in sorted(grouped):
        pool = grouped[template]
        for path in sorted(rng.sample(pool, min(per_template, len(pool)))):
            chosen.append((template, path))
    return chosen, errors


def partition(violations: Iterable[dict[str, Any]]) -> tuple[list[Any], list[Any]]:
    """axe's violations split into conformance (a WCAG level tag) and best-practice."""
    conformance: list[Any] = []
    best: list[Any] = []
    for v in violations:
        record = {
            "id": v["id"],
            "impact": v.get("impact"),
            "help": v.get("help"),
            "helpUrl": v.get("helpUrl"),
            "tags": v.get("tags", []),
            "nodes": [
                {
                    "target": " ".join(str(t) for t in n.get("target", [])),
                    "html": n.get("html", "")[:300],
                    "summary": (n.get("failureSummary") or "")[:500],
                }
                for n in v.get("nodes", [])
            ],
        }
        if set(record["tags"]) & set(CONFORMANCE_TAGS):
            conformance.append(record)
        else:
            best.append(record)
    return conformance, best


class Pacer:
    """Holds each page load at least ``interval`` seconds after the previous one's
    start, on a monotonic clock."""

    def __init__(
        self,
        interval: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if interval < MIN_INTERVAL:
            raise ValueError(f"--interval must be at least {MIN_INTERVAL} s")
        self.interval = interval
        self.clock = clock
        self.sleep = sleep
        self.last: float | None = None

    def wait(self) -> None:
        now = self.clock()
        if self.last is not None and now - self.last < self.interval:
            self.sleep(self.interval - (now - self.last))
            now = self.clock()
        self.last = now


def open_context(
    browser: Browser,
    theme: str,
    width: int,
    on_context: Callable[[BrowserContext], None] | None = None,
) -> BrowserContext:
    """An opted-out context in ``theme`` at ``width``: the one place a context opens."""
    viewport: ViewportSize = {"width": width, "height": HEIGHT}
    context: BrowserContext = configure_context(browser.new_context(viewport=viewport))
    context.add_init_script(theme_init_script(theme))
    if on_context is not None:
        on_context(context)
    return context


def audit_state(axe: Axe, page: Page, run: Run) -> None:
    """Runs axe on ``page`` as it stands and fills ``run``'s results."""
    response = axe.run(page, options=AXE_OPTIONS).response
    run.passes = len(response.get("passes", []))
    run.conformance, run.best_practice = partition(response.get("violations", []))
    run.incomplete = [
        {"id": v["id"], "impact": v.get("impact"), "count": len(v.get("nodes", []))}
        for v in response.get("incomplete", [])
    ]
    if run.passes == 0:
        run.error = "axe reported no passes: the page did not render"


def load(page: Page, base: str, path: str, template: str, run: Run) -> None:
    """Loads ``path`` and waits until it rendered: from data, degraded or not found.
    Records the rendered state, the applied theme and the opt-out."""
    page.goto(base + path, wait_until="domcontentloaded", timeout=LOAD_TIMEOUT_MS)
    success = TEMPLATES[template].success
    page.locator(f"{success}, {UNAVAILABLE}, {NOT_FOUND}").first.wait_for(
        timeout=LOAD_TIMEOUT_MS
    )
    page.wait_for_load_state("networkidle", timeout=LOAD_TIMEOUT_MS)
    if page.locator(UNAVAILABLE).count():
        run.rendered = "degraded"
    elif page.locator(NOT_FOUND).count():
        run.rendered = "not-found"
    else:
        run.rendered = "rendered"
    run.applied_theme = page.get_attribute("html", "data-theme")
    run.opted_out = (
        page.evaluate(
            f"() => window.localStorage.getItem({json.dumps(UMAMI_OPT_OUT_KEY)})"
        )
        == "1"
    )
    if not run.opted_out:
        run.error = "the analytics opt-out was not set"
    elif run.applied_theme != run.theme:
        run.error = f"theme {run.theme} requested, {run.applied_theme} applied"


def _first_line(error: BaseException) -> str:
    return (str(error).splitlines() or [type(error).__name__])[0]


def interaction_runs(axe: Axe, page: Page, page_run: Run) -> list[Run]:
    """The extra runs for one loaded page: each visible dropdown opened, then the theme
    toggle focused by keyboard. Nothing here reloads the page."""
    runs: list[Run] = []

    def extra(state: str) -> Run:
        return Run(
            path=page_run.path,
            template=page_run.template,
            theme=page_run.theme,
            width=page_run.width,
            state=state,
            applied_theme=page_run.applied_theme,
            rendered=page_run.rendered,
            opted_out=page_run.opted_out,
        )

    dropdowns = page.locator(".dash-dropdown")
    for index in range(dropdowns.count()):
        # Located afresh each time: a chart mount or a callback re-renders the layout.
        dropdown = page.locator(".dash-dropdown").nth(index)
        ident = dropdown.evaluate("e => (e.closest('[id]') || {}).id || ''") or str(
            index
        )
        run = extra(f"dropdown:{ident}")
        runs.append(run)
        if not dropdown.is_visible():
            run.skipped = "not visible"
            continue
        try:
            dropdown.click()
            # The menu may render outside the dropdown, so it is found page-wide.
            page.locator("[role=listbox]").first.wait_for(
                state="visible", timeout=MENU_TIMEOUT_MS
            )
            audit_state(axe, page, run)
        except Exception as error:
            run.error = _first_line(error)
        finally:
            page.keyboard.press("Escape")
    run = extra("theme-toggle-focus")
    runs.append(run)
    try:
        # A key press first, so Chromium treats the focus as keyboard focus and the
        # :focus-visible styles apply.
        page.keyboard.press("Shift")
        page.locator(THEME_FOCUS_TARGET).focus()
        audit_state(axe, page, run)
    except Exception as error:
        run.error = _first_line(error)
    return runs


def plan_paths(
    sampled: Sequence[tuple[str, str]],
) -> list[tuple[str, str]]:
    """Every (template, path) to audit: the representative ones, then the sample."""
    planned = [(t, p) for t, spec in TEMPLATES.items() for p in spec.paths]
    return planned + list(sampled)


def audit(
    browser: Browser,
    base: str,
    *,
    themes: Sequence[str] = THEMES,
    widths: Sequence[int] = WIDTHS,
    sample: int = 2,
    seed: int = 0,
    interval: float = 1.0,
    interactions: bool = True,
    paths: Sequence[tuple[str, str]] | None = None,
    on_context: Callable[[BrowserContext], None] | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Audits ``base`` in ``browser`` and returns the JSON record. ``paths`` replaces
    the planned (template, path) list; ``on_context`` is applied to every context."""
    base = base.rstrip("/")
    started = datetime.now(UTC).isoformat(timespec="seconds")
    pacer = Pacer(interval)
    axe = Axe()
    errors: list[str] = []
    contexts = [
        (theme, width, open_context(browser, theme, width, on_context))
        for theme in themes
        for width in widths
    ]
    try:
        sampled: list[tuple[str, str]] = []
        if paths is None and sample > 0:
            try:
                pacer.wait()
                response = contexts[0][2].request.get(f"{base}/sitemap.xml")
                if not response.ok:
                    raise RuntimeError(f"sitemap.xml answered {response.status}")
                found, loc_errors = sitemap_paths(response.text())
                sampled, class_errors = sample_sitemap(found, sample, seed)
                errors += loc_errors + class_errors
            except Exception as error:
                errors.append(f"sitemap: {_first_line(error)}")
        planned = list(paths) if paths is not None else plan_paths(sampled)
        pages = [(theme, width, ctx.new_page()) for theme, width, ctx in contexts]
        runs: list[Run] = []
        # Each path in every context back to back, so only its first load can miss
        # the dashboard's API cache.
        for template, path in planned:
            for theme, width, page in pages:
                for attempt in (1, 2):
                    run = Run(path=path, template=template, theme=theme, width=width)
                    try:
                        pacer.wait()
                        load(page, base, path, template, run)
                        if run.error is None:
                            audit_state(axe, page, run)
                    except Exception as error:
                        run.error = _first_line(error)
                    if run.rendered != "degraded" or attempt == 2:
                        break
                runs.append(run)
                if interactions and run.error is None:
                    runs += interaction_runs(axe, page, run)
                log(_progress(run))
    finally:
        for _, _, ctx in contexts:
            ctx.close()
    return {
        "axe_version": _axe_version(axe),
        "package_version": version("axe-playwright-python"),
        "base": base,
        "started": started,
        "tags": {
            "conformance": list(CONFORMANCE_TAGS),
            "reported": [BEST_PRACTICE_TAG],
        },
        "themes": list(themes),
        "widths": list(widths),
        "sample": sample,
        "sample_seed": seed,
        "errors": errors,
        "runs": [asdict(r) for r in runs],
    }


def _axe_version(axe: Axe) -> str:
    match = re.match(r"/\*! axe v(\S+)", axe.axe_script)
    return match.group(1) if match else "unknown"


def _progress(run: Run) -> str:
    nodes = sum(len(v["nodes"]) for v in run.conformance)
    status = run.error or (f"{nodes} conformance nodes" if nodes else "ok")
    return f"[{run.theme} {run.width}] {run.rendered or '-':9} {run.path} :: {status}"


def summarize(record: dict[str, Any]) -> str:
    """The Markdown summary: each rule's impact, nodes and where it appears, conformance
    and best-practice in separate tables; then the run counts."""
    lines = [
        f"# Accessibility audit: {record['base']}",
        "",
        f"axe-core {record['axe_version']}, started {record['started']}.",
        "",
    ]
    runs = record["runs"]
    for title, key in (
        ("Conformance (WCAG 2.x A/AA)", "conformance"),
        ("Best practice (not conformance)", "best_practice"),
    ):
        rules: dict[str, dict[str, Any]] = {}
        for run in runs:
            where = f"{run['path']} {run['theme']} {run['width']} {run['state']}"
            for v in run[key]:
                rule = rules.setdefault(
                    v["id"], {"impact": v["impact"], "nodes": 0, "where": set()}
                )
                rule["nodes"] += len(v["nodes"])
                rule["where"].add(where)
        lines += [f"## {title}", ""]
        if not rules:
            lines += ["None.", ""]
            continue
        lines += ["| Rule | Impact | Nodes | Runs |", "|---|---|---|---|"]
        for rule_id in sorted(rules, key=lambda r: (-rules[r]["nodes"], r)):
            rule = rules[rule_id]
            runs_with = len(rule["where"])
            lines.append(
                f"| {rule_id} | {rule['impact']} | {rule['nodes']} | {runs_with} |"
            )
        lines.append("")
    audited = [r for r in runs if r["passes"] is not None and r["error"] is None]
    degraded = [r for r in runs if r["rendered"] == "degraded" and r["state"] == "page"]
    lines += [
        "## Runs",
        "",
        f"- Audited: {len(audited)}",
        f"- Skipped: {sum(1 for r in runs if r['skipped'])}",
        f"- Degraded renders: {len(degraded)}",
        f"- Errors: {sum(1 for r in runs if r['error']) + len(record['errors'])}",
    ]
    lines += [f"  - {e}" for e in record["errors"]]
    lines += [
        f"  - {r['path']} {r['theme']} {r['width']} {r['state']}: {r['error']}"
        for r in runs
        if r["error"]
    ]
    return "\n".join(lines) + "\n"


def exit_status(record: dict[str, Any]) -> int:
    """0 when every run audited; 1 when any run, or the sitemap, errored."""
    return 1 if record["errors"] or any(r["error"] for r in record["runs"]) else 0


def _csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default=DEFAULT_BASE, help="site root to audit")
    parser.add_argument("--out", type=Path, default=Path("a11y-audit.json"))
    parser.add_argument("--summary", type=Path, default=Path("a11y-audit.md"))
    parser.add_argument("--themes", type=_csv, default=list(THEMES))
    parser.add_argument(
        "--widths", type=lambda v: [int(w) for w in _csv(v)], default=list(WIDTHS)
    )
    parser.add_argument(
        "--sample", type=int, default=2, help="sitemap URLs per template; 0 skips it"
    )
    parser.add_argument("--seed", type=int, default=0, help="the sitemap sample's seed")
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help=f"seconds between page loads, start to start (at least {MIN_INTERVAL})",
    )
    parser.add_argument("--no-interactions", action="store_true")
    args = parser.parse_args(argv)
    if args.interval < MIN_INTERVAL:
        parser.error(f"--interval must be at least {MIN_INTERVAL}")
    if not set(args.themes) <= set(THEMES):
        parser.error(f"--themes takes {', '.join(THEMES)}")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            record = audit(
                browser,
                args.base,
                themes=args.themes,
                widths=args.widths,
                sample=args.sample,
                seed=args.seed,
                interval=args.interval,
                interactions=not args.no_interactions,
            )
        finally:
            browser.close()
    args.out.write_text(json.dumps(record, indent=2) + "\n")
    summary = summarize(record)
    args.summary.write_text(summary)
    print(summary)
    return exit_status(record)


if __name__ == "__main__":
    sys.exit(main())
