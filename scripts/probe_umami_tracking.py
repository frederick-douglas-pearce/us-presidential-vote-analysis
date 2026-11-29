"""Show what Umami's tracker would send from the dashboard, without sending it (#504).

The dashboard ships no analytics tag yet (#506 adds it). This script loads the real
hosted tracker into the live dashboard in a browser, as #506's tag would, and records
every request the tracker makes to its collection endpoint. **Every such request is
answered locally and never leaves the machine**, so nothing reaches Umami and no
website's numbers move. The website id is a dummy.

One scripted visit per scenario: land on ``/elections`` with ``utm_*`` tags, follow
the header link to ``/states`` and back (two client-side page changes, Dash's
``dcc.Link``), then tick and untick the popular-vote filter (two filter changes, each
written to the URL by the page's ``dcc.Location``). After each step it records how
many pageviews the tracker sent and their ``url``.

Scenarios (all run by default; ``--scenario``, repeatable, picks):

- ``default``: the tag as the blog ships it (``data-domains`` set to the host);
- ``exclude-search``: plus ``data-exclude-search="true"``, which drops the query from
  every pageview, the landing's campaign tags included;
- ``path-change-only``: plus a ``data-before-send`` hook that drops a pageview whose
  path equals the previous pageview's, so a filter change sends nothing while the
  landing keeps its query;
- ``opt-out``: ``localStorage`` ``umami.disabled`` set before the page loads, the
  tracker's own opt-out (the blog's own-traffic exclusion);
- ``blocked-script``: the tracker script request itself is aborted.

Prints one JSON document. Playwright is in the ``dev`` dependency group, so after
``uv run playwright install chromium``:

    uv run python scripts/probe_umami_tracking.py
    uv run python scripts/probe_umami_tracking.py --scenario exclude-search

Re-run it after #506's tag ships, with ``--tag-present``: the probe then uses the
page's own tag rather than injecting one (and runs only ``default``, ``opt-out`` and
``blocked-script``), and still answers every send locally. It answers requests to
``*.umami.is`` only, so a tag that sends somewhere else (a proxy on our own domain)
needs that host added to :func:`_is_umami` first.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any
from urllib.parse import urlsplit

from playwright.sync_api import Page, Request, Route, sync_playwright

DEFAULT_BASE = "https://explore.us-presidential-election-center.org"
DEFAULT_SCRIPT = "https://cloud.umami.is/script.js"
#: Not a real website: anything collected under it would be discarded anyway, and
#: nothing is collected, because every send is answered locally.
DUMMY_WEBSITE_ID = "00000000-0000-4000-8000-000000000000"
SCENARIOS = (
    "default",
    "exclude-search",
    "path-change-only",
    "opt-out",
    "blocked-script",
)
#: The scenarios that change the injected tag's attributes; meaningless with the
#: page's own tag.
TAG_VARIANTS = ("exclude-search", "path-change-only")
#: The landing carries campaign tags, as a tagged link into the dashboard would (#507),
#: so each scenario shows whether they survive into the landing's pageview.
LANDING = "/elections?utm_source=probe&utm_medium=test"
#: The tracker waits 300 ms after a history change before it sends; leave room.
SETTLE_S = 2.0

_INJECT = """
(() => {
  const cfg = %s;
  if (cfg.optOut) { try { localStorage.setItem('umami.disabled', '1'); } catch (e) {} }
  if (cfg.pathChangeOnly) {
    let last = null;
    window.__umamiPathChangeOnly = (type, payload) => {
      if (type !== 'event' || payload.name) return payload;
      const path = new URL(payload.url, location.href).pathname;
      if (path === last) return null;
      last = path;
      return payload;
    };
  }
  if (cfg.tagPresent) return;
  const add = () => {
    const s = document.createElement('script');
    s.defer = true;
    s.src = cfg.src;
    s.setAttribute('data-website-id', cfg.websiteId);
    s.setAttribute('data-domains', cfg.host);
    if (cfg.excludeSearch) s.setAttribute('data-exclude-search', 'true');
    if (cfg.pathChangeOnly) s.setAttribute('data-before-send', '__umamiPathChangeOnly');
    document.head.appendChild(s);
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', add);
  } else { add(); }
})();
"""


def _is_umami(url: str, script_url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return url != script_url and (host == "umami.is" or host.endswith(".umami.is"))


def run_scenario(
    page_factory: Any, base: str, script_url: str, scenario: str, tag_present: bool
) -> dict[str, Any]:
    """One scripted visit; returns the sends recorded after each step."""
    sends: list[dict[str, Any]] = []
    script_loads: list[str] = []
    page: Page = page_factory()
    host = urlsplit(base).hostname or ""

    def on_umami(route: Route, request: Request) -> None:
        # Answer locally: this is the one place a request to Umami could leave the
        # machine, and it never does.
        if request.method == "POST":
            try:
                body = json.loads(request.post_data or "{}")
            except json.JSONDecodeError:
                body = {"unparsed": request.post_data}
            sends.append(body)
        route.fulfill(status=200, content_type="application/json", body="{}")

    def on_script(route: Route) -> None:
        script_loads.append(route.request.url)
        if scenario == "blocked-script":
            route.abort()
        else:
            route.continue_()

    page.route(lambda u: _is_umami(u, script_url), on_umami)
    page.route(script_url, on_script)
    cfg = {
        "src": script_url,
        "websiteId": DUMMY_WEBSITE_ID,
        "host": host,
        "excludeSearch": scenario == "exclude-search",
        "pathChangeOnly": scenario == "path-change-only",
        "optOut": scenario == "opt-out",
        "tagPresent": tag_present,
    }
    page.add_init_script(_INJECT % json.dumps(cfg))

    steps: list[dict[str, Any]] = []

    def record(step: str) -> None:
        # Wait until the send count has held still for SETTLE_S (the tracker sends
        # 300 ms after a history change, and a cold page loads it late), capped so a
        # scenario that sends nothing still finishes.
        deadline = time.monotonic() + 6 * SETTLE_S
        seen, still_since = len(sends), time.monotonic()
        while time.monotonic() < deadline:
            page.wait_for_timeout(250)
            if len(sends) != seen:
                seen, still_since = len(sends), time.monotonic()
            elif time.monotonic() - still_since >= SETTLE_S:
                break
        pageviews = [
            s
            for s in sends
            if s.get("type") == "event" and not (s.get("payload") or {}).get("name")
        ]
        steps.append(
            {
                "step": step,
                "location": page.url,
                "pageviews_so_far": len(pageviews),
                "sends_so_far": len(sends),
            }
        )

    page.goto(f"{base}{LANDING}", wait_until="networkidle")
    page.wait_for_selector("#elections-pv input", timeout=30_000)
    record("land /elections?utm_*")
    page.click("#nav-states")
    page.wait_for_url("**/states")
    record("header link to /states")
    page.click("#nav-elections")
    page.wait_for_url("**/elections")
    page.wait_for_selector("#elections-pv input", timeout=30_000)
    record("header link back to /elections")
    page.click("#elections-pv input")
    page.wait_for_url("**/elections?*pv=1*")
    # The router re-renders the page from the new URL, replacing the control; click
    # the re-rendered one, not the one the first click hit.
    page.wait_for_selector("#elections-pv input:checked", timeout=30_000)
    record("tick the popular-vote filter")
    page.click("#elections-pv input")
    page.wait_for_function("() => !location.search.includes('pv=1')")
    record("untick the popular-vote filter")
    page.close()

    return {
        "scenario": scenario,
        "script_requested": bool(script_loads),
        "steps": steps,
        "sends": [
            {
                "type": s.get("type"),
                "name": (s.get("payload") or {}).get("name"),
                "url": (s.get("payload") or {}).get("url"),
                "referrer": (s.get("payload") or {}).get("referrer"),
                "hostname": (s.get("payload") or {}).get("hostname"),
            }
            for s in sends
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--base", default=DEFAULT_BASE, help="dashboard origin")
    parser.add_argument("--script-url", default=DEFAULT_SCRIPT)
    parser.add_argument("--scenario", choices=SCENARIOS, action="append")
    parser.add_argument(
        "--tag-present",
        action="store_true",
        help="the page ships its own tag (#506): inject none; sends still answered",
    )
    args = parser.parse_args(argv)
    if args.tag_present:
        # The page's own tag fixes its attributes, so the scenarios that vary them
        # would only measure that tag again under another name.
        varied = set(TAG_VARIANTS) & set(args.scenario or [])
        if varied:
            parser.error(f"--tag-present cannot run {sorted(varied)}")
        scenarios = args.scenario or [s for s in SCENARIOS if s not in TAG_VARIANTS]
    else:
        scenarios = args.scenario or list(SCENARIOS)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for scenario in scenarios:
                # A fresh context per scenario: empty storage, so one scenario's
                # opt-out never leaks into the next.
                context = browser.new_context()
                try:
                    results.append(
                        run_scenario(
                            context.new_page,
                            args.base.rstrip("/"),
                            args.script_url,
                            scenario,
                            args.tag_present,
                        )
                    )
                finally:
                    context.close()
        finally:
            browser.close()
    json.dump({"base": args.base, "results": results}, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
