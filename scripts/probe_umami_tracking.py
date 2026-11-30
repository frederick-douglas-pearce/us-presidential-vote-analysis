"""Show what Umami's tracker would send from the dashboard, without sending it (#504).

By default this script loads the real hosted tracker into a dashboard page that ships
no tag, with a dummy website id, and records what it would send (#504). With
``--tagged`` it instead runs the page's own tag, as #506 ships it (D128), and checks
what that tag sends (below).

**It fails closed.** Every request the page makes is routed. Plain reads (``GET``/
``HEAD``: the dashboard's pages and assets, the plotly.js CDN, the tracker script
itself) and the dashboard's own Dash callbacks (``POST`` to a ``/_dash-`` path) go
through (with ``--local-origin``, the dashboard's to the local origin). Every other
request is answered locally, recorded, and never reaches the
network: any other ``POST``, the dashboard's host included, and any read of a
``*.umami.is`` URL that is not the tracker script. One that is not a ``POST`` to the
tracker's collection host (``gateway.umami.is``), on the dashboard's host or a
``*.umami.is`` host, is reported as ``unexpected`` and makes the run exit nonzero; one
on another site (the API docs page's own beacons, after tagged mode follows that link)
is answered the same way and listed under ``answered_off_site``.
The tracker script is still fetched from ``cloud.umami.is``, as any visitor's browser
fetches it; nothing it would send leaves the machine.

One scripted visit per scenario, each step labeled:

1. land on ``/elections`` with ``utm_*`` tags (a tagged link, #507);
2. the header link to ``/states``, then back to ``/elections`` (two client-side page
   changes, Dash's ``dcc.Link``, which calls ``history.pushState``);
3. tick, then untick, the popular-vote filter (two filter changes, each written to the
   URL by the page's ``dcc.Location``, also ``pushState``);
4. the browser's Back button three times: to ``/elections?pv=1`` and ``/elections``
   (filter-only changes) and to ``/states`` (a page change); the tracker sees these
   through ``popstate``.

Each send is labeled with the step during which it arrived. A step waits ``SETTLE_S``
after its action completes (several times the tracker's 300 ms delay); the landing
waits first for the tracker to load (``window.umami`` defined), so a late script load
is not counted under a later step.

Scenarios (all run by default; ``--scenario``, repeatable, picks):

- ``default``: the tag as the blog ships it (``data-domains`` set to the host);
- ``exclude-search``: plus ``data-exclude-search="true"``, which drops the query from
  every pageview, the landing's campaign tags included;
- ``path-change-only``: plus a ``data-before-send`` hook that drops a pageview whose
  path equals the previous pageview's, so a filter change sends nothing while the
  landing keeps its query (the owner's choice for #506, ``docs/traffic.md`` §10.3);
- ``opt-out``: ``localStorage`` ``umami.disabled`` set by an init script before the
  page loads, the tracker's own opt-out (§10.4's method for our tools);
- ``blocked-script``: the tracker script request itself is aborted (the fallback for
  a tool that does not time the page).

Each scenario checks its precondition and the run exits nonzero if one fails: the
tracker script was requested, and the tracker loaded (``window.umami`` defined) in
every scenario but ``blocked-script``, where it must not have. So a zero from
``opt-out`` is the opt-out working, never a tracker that did not run.

**Tagged mode** (``--tagged``, #506). The page's own tag and hook run; the probe
injects neither. Its scenarios are ``tagged``, ``opt-out``, ``blocked-script`` and,
with ``--local-origin``, ``other-host``. The
visit adds four steps after the Back steps: the Dark and then the Auto theme button, the
``/states`` table's CSV download link, and the API docs link. It fails the run unless
``tagged`` sends the landing pageview (a ``data-domains`` mismatch would otherwise read
as "no filter pageviews"), each step sends the pageviews and events
:data:`EXPECTED_TAGGED` lists, every custom event's ``url`` has no query or hash, and so
has every same-site event ``referrer``; ``opt-out``, ``blocked-script`` and
``other-host`` must send nothing. ``other-host`` (only with ``--local-origin``) loads
the local origin itself, so the tag's ``data-domains`` does not match: the tracker
loads and must send nothing (D128(c)). Whether the API docs link's event survives the
navigation it starts is recorded, not required. Every send is still answered locally.
With ``--local-origin http://127.0.0.1:PORT`` (a local server, e.g.
``tests/e2e/serve.py``, which answers from recorded fixtures), the browser still loads
the canonical ``https://`` address, so the tag's ``data-domains`` matches, and that
host's reads and Dash callbacks are fetched from the local origin instead; any other
request to it is answered locally as unexpected:

    (cd dashboard && PYTHONPATH=.:.. uv run python -m tests.e2e.serve 8050) &
    uv run python scripts/probe_umami_tracking.py --tagged \\
        --local-origin http://127.0.0.1:8050

**Untagged, it refuses to run on a page that already ships a tracker tag**: the
injected tracker and the page's own would both count, and the page's would send under
the real website id. Before any browser starts, it fetches the landing page's HTML once
and stops if that carries a ``data-website-id``. Inside the browser it also counts tags
before injecting its own, and stops on any it finds; any send such a tag made before
that check was routed like any other request, so it was answered locally, never sent
on (its script download still went out, as any visitor's does). For a tagged page, run
tagged mode, which requires the page's tag instead (#506).

Prints one JSON document. Playwright is in the ``dev`` dependency group, so after
``uv run playwright install chromium``:

    uv run python scripts/probe_umami_tracking.py
    uv run python scripts/probe_umami_tracking.py --scenario path-change-only
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from playwright.sync_api import Page, Route, sync_playwright

DEFAULT_BASE = "https://explore.us-presidential-election-center.org"
DEFAULT_SCRIPT = "https://cloud.umami.is/script.js"
#: Where the served tracker posts when its tag sets no ``data-host-url``.
COLLECT_HOST = "gateway.umami.is"
#: Not a real website: nothing is collected under it anyway, because every send is
#: answered locally.
DUMMY_WEBSITE_ID = "00000000-0000-4000-8000-000000000000"
#: Umami's opt-out key (#504, D128); ``tests/unit/test_dashboard_analytics.py``
#: cross-checks it, and the two hosts above, against ``explore.config``.
UMAMI_OPT_OUT_KEY = "umami.disabled"
SCENARIOS = (
    "default",
    "exclude-search",
    "path-change-only",
    "opt-out",
    "blocked-script",
)
#: Tagged mode's scenarios: the page's own tag, then the three ways it must send nothing
#: (``other-host`` only with ``--local-origin``).
TAGGED_SCENARIOS = ("tagged", "opt-out", "blocked-script", "other-host")
#: The scenario that loads the local origin itself, not the canonical address: the
#: tag's ``data-domains`` then does not match, so the tracker must load and send nothing
#: (D128(c)). It needs ``--local-origin``.
OTHER_HOST = "other-host"
#: The three click steps tagged mode adds after the Back steps, as (label, selector),
#: before its last step, :data:`DOCS_STEP`.
TAGGED_STEPS = (
    ("choose the Dark theme", "#theme-dark"),
    ("choose the Auto theme", "#theme-auto"),
    ("download the states table", "#states-history-csv"),
)
DOCS_STEP = "follow the API docs link"
#: What each step must send in tagged mode: (pageviews, {event name: count}). The hook
#: drops a same-path pageview, so a filter change sends a ``filter-change`` and no
#: pageview, and a Back to a same-path view sends neither (``docs/traffic.md`` §10.3).
EXPECTED_TAGGED: dict[str, tuple[int, dict[str, int]]] = {
    "land /elections?utm_*": (1, {}),
    "header link to /states": (1, {}),
    "header link back to /elections": (1, {}),
    "tick the popular-vote filter": (0, {"filter-change": 1}),
    "untick the popular-vote filter": (0, {"filter-change": 1}),
    "back to /elections?pv=1": (0, {}),
    "back to /elections": (0, {}),
    "back to /states": (1, {}),
    "choose the Dark theme": (0, {"theme-choice": 1}),
    "choose the Auto theme": (0, {"theme-choice": 1}),
    "download the states table": (0, {"csv-download": 1}),
}
#: The landing carries campaign tags, as a tagged link into the dashboard would (#507),
#: so each scenario shows whether they survive into the landing's pageview.
LANDING = "/elections?utm_source=probe&utm_medium=test"
#: How long a step waits after its action: several times the tracker's 300 ms delay
#: between a URL change and its send.
SETTLE_S = 3.0
READ_METHODS = ("GET", "HEAD")
#: The dashboard's own callback requests, the only ``POST`` allowed through.
DASH_POST_PREFIX = "/_dash-"
#: Sent on the one plain fetch of the landing HTML; ``usvote-`` is the prefix the
#: own-traffic filter matches (``docs/traffic.md`` §7).
USER_AGENT = "usvote-probe-umami"

# The init script. It runs before any page script. It counts tracker tags the page
# already ships (the probe then refuses to run), sets the opt-out when asked, defines
# the reference before-send hook, and injects the tracker tag.
#
# The hook is the reference for #506 (docs/traffic.md §10.3). A pageview is the
# tracker's ``event`` type with no ``name`` (a custom event carries its name); the
# hook passes everything else through untouched, and guards a missing payload.
_INJECT = """
(() => {
  const cfg = %s;
  if (cfg.optOut) { try { localStorage.setItem(cfg.optOutKey, '1'); } catch (e) {} }
  if (cfg.pathChangeOnly) {
    let last = null;
    window.__umamiPathChangeOnly = (type, payload) => {
      if (type !== 'event' || !payload || payload.name) return payload;
      const path = new URL(payload.url, location.href).pathname;
      if (path === last) return null;
      last = path;
      return payload;
    };
  }
  const add = () => {
    window.__probeExistingTags =
      document.querySelectorAll('script[data-website-id]').length;
    if (!cfg.inject || window.__probeExistingTags > 0) return;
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


class ProbeError(RuntimeError):
    """A precondition failed: the run's numbers would not mean what they say."""


def _host(url: str) -> str:
    return urlsplit(url).hostname or ""


def _is_umami(url: str) -> bool:
    host = _host(url)
    return host == "umami.is" or host.endswith(".umami.is")


def forwarded_to_local(url: str, method: str, origin_host: str) -> bool:
    """Whether tagged mode with ``--local-origin`` fetches this request from the local
    origin: a read, or one of Dash's own callbacks, on the base host. Anything else on
    that host falls through and is answered locally as unexpected (fail closed)."""
    own_read = method in READ_METHODS or (
        method == "POST" and urlsplit(url).path.startswith(DASH_POST_PREFIX)
    )
    return _host(url) == origin_host and own_read


def tagged_failures(scenario: str, sends: list[dict[str, Any]]) -> list[str]:
    """Tagged mode's checks on one scenario's sends (see the module docstring)."""
    if scenario != "tagged":
        return [f"{len(sends)} send(s) where none may be made"] if sends else []
    if not sends:
        return ["no send at all: not even the landing pageview"]
    failures = []
    first = (sends[0]["body"].get("payload") or {}).get("url") or ""
    origin = urlsplit(first).hostname
    for step_label, (pageviews, events) in EXPECTED_TAGGED.items():
        in_step = [s for s in sends if s["step"] == step_label]
        names = [(s["body"].get("payload") or {}).get("name") for s in in_step]
        got_events = {n: names.count(n) for n in set(names) if n}
        if names.count(None) != pageviews or got_events != events:
            failures.append(
                f"{step_label}: {names.count(None)} pageview(s) and {got_events},"
                f" expected {pageviews} and {events}"
            )
    for send in sends:
        payload = send["body"].get("payload") or {}
        if not payload.get("name"):
            continue
        url = payload.get("url") or ""
        if "?" in url or "#" in url:
            failures.append(f"{send['step']}: event url keeps its query or hash")
        referrer = payload.get("referrer") or ""
        same_site = urlsplit(referrer).hostname in (origin, None, "")
        if same_site and ("?" in referrer or "#" in referrer):
            failures.append(
                f"{send['step']}: same-site event referrer keeps its query or hash"
            )
    return failures


def run_scenario(
    page: Page,
    base: str,
    script_url: str,
    scenario: str,
    *,
    tagged: bool = False,
    fetch_from: str | None = None,
) -> dict[str, Any]:
    """One scripted visit; returns every send, labeled with its step. Tagged, the
    page's own tag runs and nothing is injected; with ``fetch_from``, ``base``'s host's
    reads and Dash callbacks are answered from that local origin, and any other request
    to it is answered locally as unexpected."""
    origin_host = _host(base)
    sends: list[dict[str, Any]] = []
    unexpected: list[dict[str, str]] = []
    off_site: list[dict[str, str]] = []
    script_loads: list[str] = []
    step = {"label": "load"}

    def on_request(route: Route) -> None:
        # Fail closed: the one handler for every request the page makes.
        request = route.request
        url, method = request.url, request.method
        if fetch_from and forwarded_to_local(url, method, origin_host):
            # The canonical address, served by the local origin (tagged mode): its
            # reads and Dash's callbacks only; any other request to the host falls
            # through and is answered locally as unexpected.
            route.fulfill(response=route.fetch(url=fetch_from + url[len(base) :]))
            return
        if url == script_url:
            script_loads.append(url)
            if scenario == "blocked-script":
                route.abort()
            else:
                route.continue_()
            return
        host = _host(url)
        dash_callback = (
            host == origin_host
            and method == "POST"
            and urlsplit(url).path.startswith(DASH_POST_PREFIX)
        )
        if dash_callback or (method in READ_METHODS and not _is_umami(url)):
            route.continue_()
            return
        # Answered here, never sent on.
        if method == "POST" and host == COLLECT_HOST:
            try:
                body = json.loads(request.post_data or "{}")
            except json.JSONDecodeError:
                body = {"unparsed": request.post_data}
            sends.append({"step": step["label"], "body": body})
        elif host == origin_host or _is_umami(url):
            unexpected.append({"step": step["label"], "method": method, "url": url})
        else:
            # Another site's own requests, after a link off this one (the API docs
            # page's beacons): answered here too, recorded, but no failure.
            off_site.append({"step": step["label"], "method": method, "url": url})
        route.fulfill(status=200, content_type="application/json", body="{}")

    page.route("**/*", on_request)
    cfg = {
        "src": script_url,
        "websiteId": DUMMY_WEBSITE_ID,
        "host": origin_host,
        "excludeSearch": scenario == "exclude-search",
        "pathChangeOnly": scenario == "path-change-only",
        "optOut": scenario == "opt-out",
        "optOutKey": UMAMI_OPT_OUT_KEY,
        "inject": not tagged,
    }
    page.add_init_script(_INJECT % json.dumps(cfg))

    def settle(label: str) -> None:
        step["label"] = label
        page.wait_for_timeout(SETTLE_S * 1000)

    step["label"] = "land /elections?utm_*"
    page.goto(f"{base}{LANDING}", wait_until="domcontentloaded")
    existing = page.evaluate("() => window.__probeExistingTags || 0")
    if tagged and existing != 1:
        raise ProbeError(f"tagged mode needs exactly one tracker tag; found {existing}")
    if not tagged and existing:
        raise ProbeError(
            "the page already ships a tracker tag; this probe would double-count"
        )
    page.wait_for_selector("#elections-pv input", timeout=30_000)
    tracker_expected = scenario != "blocked-script"
    if tracker_expected:
        page.wait_for_function("() => typeof window.umami === 'object'", timeout=30_000)
    settle("land /elections?utm_*")
    tracker_loaded = page.evaluate("() => typeof window.umami === 'object'")

    step["label"] = "header link to /states"
    page.click("#nav-states")
    page.wait_for_url("**/states")
    settle("header link to /states")

    step["label"] = "header link back to /elections"
    page.click("#nav-elections")
    page.wait_for_url("**/elections")
    page.wait_for_selector("#elections-pv input", timeout=30_000)
    settle("header link back to /elections")

    step["label"] = "tick the popular-vote filter"
    page.click("#elections-pv input")
    page.wait_for_url("**/elections?*pv=1*")
    # The router re-renders the page from the new URL, replacing the control; click
    # the re-rendered one, not the one the first click hit.
    page.wait_for_selector("#elections-pv input:checked", timeout=30_000)
    settle("tick the popular-vote filter")

    step["label"] = "untick the popular-vote filter"
    page.click("#elections-pv input")
    page.wait_for_function("() => !location.search.includes('pv=1')")
    settle("untick the popular-vote filter")

    for label, pattern in (
        ("back to /elections?pv=1", "**/elections?*pv=1*"),
        ("back to /elections", "**/elections"),
        ("back to /states", "**/states"),
    ):
        step["label"] = label
        page.go_back()
        page.wait_for_url(pattern)
        settle(label)

    docs_event_sent = None
    if tagged:
        for label, selector in TAGGED_STEPS:
            step["label"] = label
            page.wait_for_selector(selector, timeout=30_000)
            page.click(selector)
            settle(label)
        step["label"] = DOCS_STEP
        page.click("#nav-api-docs")
        settle(DOCS_STEP)
        docs_event_sent = any(
            (s["body"].get("payload") or {}).get("name") == "api-docs-link"
            for s in sends
        )

    failures = []
    if not script_loads:
        failures.append("tracker script never requested")
    if tracker_loaded != tracker_expected:
        failures.append(f"tracker loaded={tracker_loaded}, expected {tracker_expected}")
    if unexpected:
        failures.append(f"{len(unexpected)} unexpected request(s) answered locally")

    def summary(send: dict[str, Any]) -> dict[str, Any]:
        payload = send["body"].get("payload") or {}
        return {
            "step": send["step"],
            "type": send["body"].get("type"),
            "name": payload.get("name"),
            "website": payload.get("website"),
            "url": payload.get("url"),
            "referrer": payload.get("referrer"),
            "hostname": payload.get("hostname"),
            "data": payload.get("data"),
        }

    pageviews = [
        s
        for s in sends
        if s["body"].get("type") == "event"
        and not (s["body"].get("payload") or {}).get("name")
    ]
    if tagged:
        failures.extend(tagged_failures(scenario, sends))
    return {
        "scenario": scenario,
        "api_docs_link_event_sent": docs_event_sent,
        "script_requested": bool(script_loads),
        "tracker_loaded": tracker_loaded,
        "pageviews": len(pageviews),
        "sends": [summary(s) for s in sends],
        "unexpected": unexpected,
        "answered_off_site": off_site,
        "failures": failures,
    }


def page_ships_a_tag(origin: str) -> bool:
    """Whether the landing page's served HTML already carries a tracker tag."""
    request = urllib.request.Request(
        f"{origin}{LANDING}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return b"data-website-id" in response.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--base", default=DEFAULT_BASE, help="dashboard origin")
    parser.add_argument("--script-url", default=DEFAULT_SCRIPT)
    parser.add_argument(
        "--scenario",
        choices=SCENARIOS + ("tagged", OTHER_HOST),
        action="append",
    )
    parser.add_argument(
        "--tagged", action="store_true", help="run the page's own tag (#506)"
    )
    parser.add_argument(
        "--local-origin",
        help="tagged mode: serve the base host's reads and Dash callbacks from this"
        " local origin",
    )
    args = parser.parse_args(argv)
    base = args.base.rstrip("/")
    if args.local_origin and not args.tagged:
        parser.error("--local-origin needs --tagged")
    fetch_from = args.local_origin.rstrip("/") if args.local_origin else None
    allowed = TAGGED_SCENARIOS if args.tagged else SCENARIOS
    if args.tagged and not args.local_origin:
        allowed = tuple(x for x in allowed if x != OTHER_HOST)
    scenarios = args.scenario or list(allowed)
    if not set(scenarios) <= set(allowed):
        parser.error(f"scenarios for this mode: {', '.join(allowed)}")
    shipped = page_ships_a_tag(fetch_from or base)
    if args.tagged and not shipped:
        parser.exit(1, "tagged mode: the landing page ships no tracker tag\n")
    if not args.tagged and shipped:
        parser.exit(
            1,
            "the landing page already ships a tracker tag (data-website-id); this probe"
            " would double-count and send under the real id. Use --tagged.\n",
        )
    results = []
    status = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for scenario in scenarios:
                # A fresh context per scenario: empty storage, so one scenario's
                # opt-out never leaks into the next.
                context = browser.new_context()
                try:
                    other_host = scenario == OTHER_HOST
                    result = run_scenario(
                        context.new_page(),
                        fetch_from if other_host and fetch_from else base,
                        args.script_url,
                        scenario,
                        tagged=args.tagged,
                        fetch_from=None if other_host else fetch_from,
                    )
                except ProbeError as exc:
                    result = {"scenario": scenario, "failures": [str(exc)]}
                finally:
                    context.close()
                if result["failures"]:
                    status = 1
                results.append(result)
        finally:
            browser.close()
    json.dump({"base": args.base, "results": results}, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
