"""Structural guards for the dashboard: one source of truth (D070(b), #277, #293).

These are the only acceptance guard for three promises the public dashboard makes:

1. **No ``usvote`` at runtime.** ``usvote`` is installed in the dev environment, so the
   guard cannot rely on an import failing. It runs the dashboard in a fresh interpreter
   whose ``usvote`` finder **records every attempt** and refuses it, drives the app's
   real request paths, and asserts there were no attempts at all. Recording the attempt
   is what catches ``try: import usvote / except ImportError`` and dynamic imports: a
   refused import never reaches ``sys.modules``, so checking that alone would not. The
   audit hook also records the ``import`` event for ``usvote``, a second recorder beside
   the finder. It complements the finder and cannot replace it:
   ``importlib.import_module`` raises no ``import`` event for its target (CPython 3.14),
   so only the finder sees that spelling.
2. **One data input: HTTPS to one host.** The same interpreter installs an **audit hook**
   on the socket events (``connect``, ``getaddrinfo``, ``gethostbyname``, ``sendto``),
   which fire for C-level calls too, records each host and refuses it. It also refuses
   ``socket.__new__`` and records the code that asked for the socket: a raw socket is
   created before its hostname is resolved, so this covers the raw connect to a
   *hostname* that the ``connect`` event alone would miss (urllib resolves first, so
   its requests still record their host). A socket created by anything but a named
   creator in :data:`ALLOWED_SOCKET_CREATORS` fails the test.
   The recorded hosts are compared with an **independent literal**, not with
   ``explore.config``, so repointing the config fails the test instead of moving it.
   Proxy variables are set in that interpreter before the app is imported, so an opener
   that honoured them would show the proxy's host.
3. **No data files.** The hook records every ``open`` event, and both runs fail on any
   file opened outside :data:`LIBRARY_ROOTS`, ``dashboard/explore/`` and the named
   files in :data:`ALLOWED_FILES`, and on any file under ``tests/`` whatever those
   lists allow. It also refuses ``sqlite3.connect``, which opens its file in C with no
   ``open`` event. Beside the behavioural check: no data files and no ``run.app`` in the
   deploy root, and the exact ``app.yaml``.

**Two runs, and what each covers.** The *refused* run drives warmup, the page shell and
every registered page with every connection refused. The *success* run replaces
``http.client.HTTPSConnection.connect`` with a fake transport that answers the API host
only, from recorded fixtures; ``fetch``, its proxy and redirect handling, the cache and
the renders all run as shipped on top of it. It registers at least two prefetch paths,
renders every registered page from a filled cache, and makes fills on a miss. So the
code that runs only after a successful response is under the guard too.

**Each page's success contract.** Every registered page declares ``success=``, the id of
an element it renders only from a successful read. The success run asserts each page's
render carries that id (and ``/`` its snapshot version too); the refused run asserts
none does, so a marker the degraded state also renders is caught. Templated pages are
rendered at a concrete value from :data:`GUARD_PATH_VALUES` in both runs, in order of
their concrete paths. The candidate history, ``/candidate/andrew-jackson`` (#331), sorts
first, so its render makes the success run's first fill on a miss,
:data:`CANDIDATE_MISSES` (the candidate's rows; the index it validates the slug
against is prefetched since #508, D126, as the state roster is). The
election pages (#307, #465) make the next ones, :data:`ELECTION_MISSES`, rendered at
1824: the overview, ``/election/<year>``, reads :data:`MISS_PATH` on a miss, the
per-capita page its table (#280) and the states page nothing more, each render's own
slice checked (:data:`ELECTION_PAGE_MISSES`, and the three state pages' likewise,
:data:`STATE_PAGE_MISSES`, #559, #619), through the render-scoped view pages use;
the elections index then fills N1 for its averages, which C2's and C4 and C5's pages
find cached, :data:`ELECTIONS_MISSES` (#434, #437, #562); the run checks every named miss, in some registered page's ``on_miss`` and in
the snapshot. It validates the year from the
``/v1/elections`` it prefetches before formatting it into a path (#312), and the
success run renders each of the three at 1825 too: each page's own not-found state,
neither its success marker nor the degraded state, with no request reaching the transport at all (``REQUESTED``, which records
every request, fixture or not). Until #307 a fake page the guard registered stood in.

**What the guard does not claim.** A file read that bypasses Python's ``open`` (C code
other than SQLite's) raises no event and is not seen. A page's success marker proves its
post-success code ran, not that what it rendered is right; that is the page's own
tests' job. The AST pass is a lint against *accidental*
regressions: a second HTTP client, a file read, a dynamic import. It is not a sandbox
against code written to evade it (a name built at runtime, say), and it does not claim
to be.

Recorded API responses under ``tests/fixtures/dashboard/`` are test input only. The
success run reads them in this process and embeds them in the guard program, so the
runtime under test never opens them, and the ``open`` check would fail if it did.
"""

from __future__ import annotations

import ast
import json
import mimetypes
import os
import shlex
import subprocess
import sys
import sysconfig
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
DASHBOARD = REPO / "dashboard"
PACKAGE = DASHBOARD / "explore"
TESTS = REPO / "tests"
FIXTURES = TESTS / "fixtures" / "dashboard"
WORKFLOW = REPO / ".github" / "workflows" / "deploy-dashboard.yml"
PROBE = REPO / "scripts" / "probe_dashboard.sh"
ROUTING_CHECK = REPO / "scripts" / "check_dashboard_routing.sh"
#: Contributor guidance (#298), never uploaded: `.gcloudignore` is an allow-list that
#: does not name it, which `test_gcloudignore_uploads_only_the_runtime` pins. Its prose
#: says the runtime names no `run.app` URL, so the text scan below skips this one path.
GUIDANCE = DASHBOARD / "CLAUDE.md"

#: The public API host, written out here rather than imported from ``explore.config``:
#: a test that read the host from the module under test would move with it.
PUBLIC_API_HOST = "api.us-presidential-election-center.org"

#: Set in the guard interpreter before the app is imported. An opener that honoured
#: proxy variables would resolve this host, and the host check would see it.
GUARD_PROXY = "http://proxy.guard.invalid:3128"

RUNTIME_MODULES = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)

#: The responses the success run's fake transport serves, by API path. A page that
#: registers a new prefetch path needs its fixture here, or the success run fails: the
#: transport answers 404, warmup's refresh fails, and the program stops at its
#: "warmup did not fill the cache" assertion.
FIXTURE_FILES = {
    "/v1/meta": "v1_meta.json",
    "/v1/elections": "v1_elections.json",
    "/v1/elections/1824": "v1_elections_1824.json",
    # N1 (#431), the elections pages' fill on a miss (#434, #436, #437, #562).
    "/v1/elections/summary": "v1_elections_summary.json",
    # N2 (#428), /states' history table's fill on a miss since #641 (D123, amending
    # D107), the run's last: ``/states`` renders after every ``/state/GA…`` page.
    "/v1/elections/states": "v1_elections_states.json",
    # The state roster, ``/v1/elections/{year_max}`` (#279), and the state page's fill.
    "/v1/elections/2024": "v1_elections_2024.json",
    "/v1/states/GA": "v1_states_GA.json",
    # The per-capita tables (#280): each page's last fill on a miss.
    "/v1/elections/1824/per-capita": "v1_elections_1824_per_capita.json",
    "/v1/states/GA/per-capita": "v1_states_GA_per_capita.json",
    # The candidate history (#331): the index it validates against, then its rows.
    "/v1/candidates": "v1_candidates.json",
    "/v1/candidates/andrew-jackson": "v1_candidates_andrew-jackson.json",
}

#: Each table's download link (#309), by the page that renders it, all rendered by the
#: success run at :data:`GUARD_PATH_VALUES`: the CSV is built there, in the render,
#: under the guard. Checked per page, so a link that moved to another page fails.
DOWNLOAD_IDS_BY_PAGE = {
    "/elections": ("elections-table-csv",),
    # Chart C2's page, and C4 and C5's, since #562.
    "/elections/majority": ("elections-leader-table-csv",),
    "/elections/over-time": ("elections-over-time-table-csv",),
    "/election/<year>": ("election-nation-csv",),
    "/election/<year>/states": ("election-states-csv",),
    "/election/<year>/per-capita": ("election-per-capita-csv",),
    "/state/<usps>": ("state-electors-csv",),
    # T4's download, on its own page since #619 (``state-history-csv`` is retired).
    "/state/<usps>/elections": ("state-results-csv",),
    "/state/<usps>/per-capita": ("state-per-capita-csv",),
    "/candidate/<slug>": ("candidate-history-csv",),
    # The history table (#641, D123).
    "/states": ("states-history-csv",),
}
DOWNLOAD_IDS = tuple(i for ids in DOWNLOAD_IDS_BY_PAGE.values() for i in ids)

#: Prefetched by no page: the election overview's fill on a miss (#307; the states
#: page's too, when cold), after :data:`CANDIDATE_MISSES`, rendered at
#: :data:`GUARD_PATH_VALUES`.
MISS_PATH = "/v1/elections/1824"

#: The concrete value each path variable is rendered at, in both runs. Every templated
#: page's variables need an entry (the programs assert it), or Dash would render it at
#: its inferred ``/…/none`` path and the run would check nothing. Each value must make
#: the page read a path in :data:`FIXTURE_FILES`.
GUARD_PATH_VALUES = {"year": "1824", "usps": "GA", "slug": "andrew-jackson"}

#: The candidate history's fill on a miss (#331), the success run's first: its
#: ``/candidate/…`` path sorts before every other templated page's. The candidate's
#: rows; the index it validates the slug against is prefetched since #508 (D126).
CANDIDATE_MISSES = ["/v1/candidates/andrew-jackson"]

#: The election pages' fills on a miss (#465), by page, each the page's one fill or
#: none: the overview the year's rows (:data:`MISS_PATH`), the per-capita page its own
#: table (#280), and the states page none, since the overview, which sorts first, has
#: filled the year. The success run checks each render's own slice of ``SERVED``, which
#: sees only fills that reach the transport, never a cache hit: it pins each page's own
#: fills under this guard. That a page reads no other page's path is
#: ``test_a_render_reads_what_it_read_before``'s job (``READS_BEFORE`` in
#: ``test_dashboard_export.py``), which records every ``view.get``.
ELECTION_PAGE_MISSES = {
    "/election/<year>": [MISS_PATH],
    "/election/<year>/per-capita": ["/v1/elections/1824/per-capita"],
    "/election/<year>/states": [],
}
#: The same fills after :data:`CANDIDATE_MISSES`, in the order the success run renders
#: the pages (by concrete path: the overview, then ``/per-capita``, then ``/states``).
ELECTION_MISSES = [MISS_PATH, "/v1/elections/1824/per-capita"]

#: The elections pages' fills on a miss after :data:`ELECTION_MISSES` (``/elections``
#: sorts after ``/election/1824…`` and before ``/state/GA``): N1, which the index's
#: averages read first, and its two subpages (#562) then find cached. N2 is read by
#: ``/states`` alone since #641 (D123): :data:`STATES_MISSES`. The program still runs
#: on a permissive bucket (D100(h)).
ELECTIONS_MISSES = ["/v1/elections/summary"]
#: The same fill by page (#562), each render's own slice of ``SERVED``.
ELECTIONS_PAGE_MISSES = {
    "/elections": ["/v1/elections/summary"],
    "/elections/majority": [],
    "/elections/over-time": [],
}
#: N2 (#641, D123, amending D107): the one page that declares it, and its fill.
N2_PATH = "/v1/elections/states"

#: The fills on a miss after :data:`ELECTIONS_MISSES`, in the order the success run
#: renders the pages that make them: the state history's own rows, then the per-capita
#: page's table (#280, #559). The roster, ``/v1/elections/{year_max}``, is prefetched
#: since #508 (D126), resolved from the fresh index during warmup.
STATE_MISSES = ["/v1/states/GA", "/v1/states/GA/per-capita"]
#: The same fills by page (#559), each render's own slice of ``SERVED`` as
#: :data:`ELECTION_PAGE_MISSES` is: the history page its rows and never T7's path,
#: which the flat order above cannot show, since ``/state/GA`` sorts before
#: ``/state/GA/per-capita`` either way; the results page (#619), which sorts between
#: them, nothing, since it reads the history's rows, already filled; the per-capita
#: page T7's rows alone.
STATE_PAGE_MISSES = {
    "/state/<usps>": ["/v1/states/GA"],
    "/state/<usps>/elections": [],
    "/state/<usps>/per-capita": ["/v1/states/GA/per-capita"],
}
#: The fill on a miss after :data:`STATE_MISSES`: ``/states`` sorts after every
#: ``/state/GA…`` page; the roster is prefetched, so N2 is its one fill (#641, D123).
STATES_MISSES = [N2_PATH]
#: The same by page: the slice that pins N2 to ``/states``' render, since an earlier
#: page reading it would leave this slice empty.
STATES_PAGE_MISSES = {"/states": [N2_PATH]}


def _run(program: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.upper().endswith("_PROXY")}
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        env[name] = GUARD_PROXY
    # On stdin, not ``-c``: the program embeds the fixtures, and one argument is
    # capped (128 KiB on Linux) well below what the table pages' fixtures add up to. ``-I``
    # ignores every PYTHON* variable (a PYTHONPYCACHEPREFIX would move .pyc reads off
    # the allowed roots), so the app's directory goes on sys.path in the program.
    program = f"import sys\nsys.path.insert(0, {str(DASHBOARD)!r})\n" + program
    return subprocess.run(
        [sys.executable, "-I", "-"],
        input=program,
        capture_output=True,
        text=True,
        cwd=DASHBOARD,
        env=env,
        timeout=120,
    )


#: Installed before anything else runs. Every ``usvote`` import attempt is recorded and
#: refused; every socket host is recorded and refused, and so is creating a socket (so
#: no connection the hook sees can succeed); ``sqlite3.connect`` is recorded and
#: refused; ``open`` and ``import`` events are only recorded, since refusing them would
#: break imports. They are classified after the run, in this process.
_PRELUDE = """
import sys

ATTEMPTS = []
IMPORT_EVENTS = []
HOSTS = []
OPENS = []
SQLITE = []
SOCKETS = []
SERVED = []
REQUESTED = []


class _BlockUsvote:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "usvote" or fullname.startswith("usvote."):
            ATTEMPTS.append(fullname)
            raise ImportError(f"usvote is unimportable in this process: {fullname}")
        return None


sys.meta_path.insert(0, _BlockUsvote())


def _audit(event, args):
    if event == "open":
        OPENS.append(args[0])
        return
    if event == "import":
        name = str(args[0])
        if name == "usvote" or name.startswith("usvote."):
            IMPORT_EVENTS.append(name)
        return
    if event == "sqlite3.connect":
        SQLITE.append(str(args[0]))
        raise OSError("sqlite disabled by the guard")
    if event == "socket.__new__":
        # Recorded by the code that asked for it, the first frame outside socket.py.
        frame = sys._getframe(1)
        while frame is not None and frame.f_code.co_filename.endswith("/socket.py"):
            frame = frame.f_back
        where = "?" if frame is None else frame.f_code.co_filename
        name = "?" if frame is None else frame.f_code.co_name
        SOCKETS.append(f"{where}:{name}")
        raise OSError("socket creation disabled by the guard")
    if event in ("socket.getaddrinfo", "socket.gethostbyname"):
        host = args[0]
    elif event in ("socket.connect", "socket.sendto"):
        address = args[1]
        host = address[0] if isinstance(address, tuple) else address
    else:
        return
    HOSTS.append(host.decode() if isinstance(host, bytes) else str(host))
    raise OSError("network disabled by the guard")


sys.addaudithook(_audit)
"""


def _transport(fixtures: dict[str, str], version: str) -> str:
    """The fake transport: ``HTTPSConnection.connect`` answering the API host only.

    Installed after the prelude and before ``explore`` is imported. Only the connection
    step is replaced, so the dashboard's real opener (no proxy, no redirects), real
    ``fetch`` and the stdlib's request and response handling all run on top of it. The
    socket is an in-memory buffer, never a real one: creating a socket is refused. Every
    200 response carries the meta fixture's snapshot version as its ``ETag``, since the
    cache compares only that; a 404 carries none. As the live edge does (#494), a 200
    to a request that asks for gzip is the gzipped fixture with ``Content-Encoding:
    gzip`` and a weak ``ETag``, so the real response handling, bounded read and
    decoding run here too. ``ASKED_GZIP`` records, per request, whether it asked.
    """
    return f"""
import gzip
import http.client
import io

_FIXTURES = {ascii(fixtures)}
_VERSION = {version!r}
_API_HOST = {PUBLIC_API_HOST!r}
ASKED_GZIP = []


class _FixtureSocket:
    def __init__(self):
        self._sent = b""

    def sendall(self, data):
        self._sent += bytes(data)

    def makefile(self, mode, *args, **kwargs):
        target = self._sent.split(b" ", 2)[1].decode("ascii")
        REQUESTED.append(target)  # every request, answered from a fixture or not
        head_lines = self._sent.split(b"\\r\\n\\r\\n", 1)[0].split(b"\\r\\n")[1:]
        asked = any(
            line.lower().replace(b" ", b"") == b"accept-encoding:gzip"
            for line in head_lines
        )
        ASKED_GZIP.append(asked)
        body = _FIXTURES.get(target)
        if body is None:
            head = "HTTP/1.1 404 Not Found\\r\\n"
            payload = b'{{"error": "no fixture"}}'
        elif asked:
            SERVED.append(target)
            head = (
                f'HTTP/1.1 200 OK\\r\\nETag: W/"{{_VERSION}}"\\r\\n'
                "Content-Encoding: gzip\\r\\n"
            )
            payload = gzip.compress(body.encode("utf-8"), mtime=0)
        else:
            SERVED.append(target)
            head = f'HTTP/1.1 200 OK\\r\\nETag: "{{_VERSION}}"\\r\\n'
            payload = body.encode("utf-8")
        head += (
            "Content-Type: application/json\\r\\n"
            f"Content-Length: {{len(payload)}}\\r\\nConnection: close\\r\\n\\r\\n"
        )
        return io.BytesIO(head.encode("ascii") + payload)

    def close(self):
        pass


def _connect(self):
    HOSTS.append(self.host)
    if self.host != _API_HOST:
        raise OSError(f"the guard's transport answers {{_API_HOST}} only")
    self.sock = _FixtureSocket()


# The method, not the class: the stdlib's __init__ names the class through the module
# global, so rebinding that global would break every connection.
http.client.HTTPSConnection.connect = _connect
"""


def _fixture_transport() -> str:
    fixtures = {
        path: (FIXTURES / name).read_text(encoding="utf-8")
        for path, name in FIXTURE_FILES.items()
    }
    meta = json.loads(fixtures["/v1/meta"])
    return _transport(fixtures, meta["provenance"]["snapshot_version"])


#: Shared by both runtime runs: drives the routing callback for one page path.
_ROUTE = """
def route(client, path):
    body = {
        "output": ".._pages_content.children..._pages_store.data..",
        "outputs": [{"id": "_pages_content", "property": "children"},
                    {"id": "_pages_store", "property": "data"}],
        "inputs": [{"id": "_pages_location", "property": "pathname", "value": path},
                   {"id": "_pages_location", "property": "search", "value": ""}],
        "changedPropIds": ["_pages_location.pathname"],
        "state": [],
    }
    response = client.post("/_dash-update-component", json=body)
    assert response.status_code == 200, (path, response.status_code)
    return response.get_data(as_text=True)
"""

#: Shared by both runtime runs, after the app is imported: checks every page's
#: declarations, and finds the ids a routed render carries.
_PAGES = f"""
import json as _json
import re as _re

GUARD_PATH_VALUES = {GUARD_PATH_VALUES!r}


def concrete(page):
    template = page.get("path_template")
    if not template:
        return page["path"]
    path = template
    for name in _re.findall("<(.*?)>", template):
        assert name in GUARD_PATH_VALUES, (page["module"], name)
        path = path.replace(f"<{{name}}>", GUARD_PATH_VALUES[name])
    return path


def _ids(node):
    found = set()
    if isinstance(node, dict):
        props = node.get("props")
        if isinstance(props, dict) and isinstance(props.get("id"), str):
            found.add(props["id"])
        for value in node.values():
            found |= _ids(value)
    elif isinstance(node, list):
        for value in node:
            found |= _ids(value)
    return found


def rendered_ids(text):
    return _ids(_json.loads(text)["response"]["_pages_content"])


# The custom-404 page (#325) reads no data, so it has no success marker and no
# degraded state; each run routes an unmatched path to it below instead.
(NOT_FOUND_PAGE,) = [
    p for p in dash.page_registry.values() if appmod.is_not_found_page(p)
]
assert NOT_FOUND_PAGE is appmod.NOT_FOUND_PAGE
# A page that reads no API data (the privacy page, #505) has no degraded state either,
# so it is not held to the data pages' contract: each run renders it below and requires
# its marker, the refused run included. Which pages count is app.py's one predicate,
# derived from their declarations (no prefetch, no fill on a miss).
STATIC_PAGES = sorted(
    (p for p in dash.page_registry.values() if appmod.is_static_page(p)), key=concrete
)
# Pinned, so the static branch is shown to run, and a page that stops reading data is
# a deliberate edit here (#505).
assert [p["module"] for p in STATIC_PAGES] == ["pages.privacy"], STATIC_PAGES
PAGES = sorted(
    (
        p
        for p in dash.page_registry.values()
        if p is not NOT_FOUND_PAGE and not appmod.is_static_page(p)
    ),
    key=concrete,
)
for page in PAGES + STATIC_PAGES:
    assert page.get("success"), f"{{page['module']}} declares no success marker"
"""

#: Every runtime module was actually loaded, so none escaped the checks.
_ALL_MODULES_LOADED = """
from pathlib import Path

loaded = {Path(m.__file__).resolve() for m in list(sys.modules.values())
          if getattr(m, "__file__", None)}
package = Path(api.__file__).resolve().parent
missing = sorted(str(p) for p in package.rglob("*.py")
                 if "__pycache__" not in p.parts and p.resolve() not in loaded)
assert not missing, f"runtime modules never imported: {missing}"
"""

#: The recorders' contents, as one line of JSON for this process to read.
_RESULT = """
import json as _json
import os as _os

_opened = sorted({_os.fsdecode(_os.fspath(p)) for p in list(OPENS)
                  if not isinstance(p, int)})
print("RESULT=" + _json.dumps({
    "attempts": ATTEMPTS,
    "import_events": IMPORT_EVENTS,
    "hosts": sorted(set(HOSTS)),
    "opens": _opened,
    "sqlite": SQLITE,
    "sockets": SOCKETS,
    "served": SERVED,
}))
"""

def _refused_program(extra: str = "") -> str:
    """Every connection refused. ``extra`` registers a twin's page before the run."""
    return (
        _PRELUDE
        + _ROUTE
        + """
import threading

BASELINE_THREADS = set(threading.enumerate())

import dash
import explore.app as appmod
from explore import api

assert set(threading.enumerate()) == BASELINE_THREADS, "a thread started at import"
assert api.CLIENT._thread is None, "the refresher started at import"
assert HOSTS == [], f"importing the app made a network call: {HOSTS}"
"""
        + extra
        + _PAGES
        + """
client = appmod.server.test_client()
assert client.get("/_ah/warmup").status_code == 200
assert client.get("/").status_code == 200
assert "/" in [concrete(page) for page in PAGES]
for page in PAGES:
    path = concrete(page)
    text = route(client, path)
    assert "isn't responding" in text, path  # offline: degraded
    # The marker is a success signal only if the degraded state never carries it.
    assert page["success"] not in rendered_ids(text), (path, page["success"])
# A path no page matches renders the custom-404 page, offline or not (#325).
text = route(client, "/no-such-view")
assert "page-not-found" in rendered_ids(text)
assert "isn't responding" not in text
# A static page renders whole with every connection refused (#505): its marker, and
# never the degraded state.
for page in STATIC_PAGES:
    text = route(client, concrete(page))
    assert page["success"] in rendered_ids(text), (page["path"], page["success"])
    assert "isn't responding" not in text, page["path"]
"""
        + _ALL_MODULES_LOADED
        + _RESULT
    )


def _success_program(extra: str = "") -> str:
    """The API answers from fixtures. ``extra`` is code run after the app imports and
    before the pages load: a twin's page to register, or a patch."""
    return (
        _PRELUDE
        + _fixture_transport()
        + _ROUTE
        + """
import dash
import explore.app as appmod
from explore import api
"""
        + extra
        + _PAGES
        + f"""
registered = list(dict.fromkeys(api.registered_prefetch_paths()))
# The elections pages prefetch their index, so the prefetch loop runs past /v1/meta.
assert len(registered) >= 2, registered
assert {MISS_PATH!r} not in registered, "the miss path must not be prefetched"
# Named, so a page that stops declaring the miss in on_miss fails here; one that
# still declares it but stops reading it fails no later than "the miss was not
# stored" below. Every template resolves, from a path value or a coverage variable
# (#279) read from the recorded index: one that cannot fails here, never skipped.
values = {{
    **api.coverage_vars(_json.loads(_FIXTURES[api.ELECTIONS_PATH])),
    **GUARD_PATH_VALUES,
}}
misses = []
for page in PAGES:
    for template in page.get("on_miss", ()):
        unresolved = set(_re.findall("{{(.*?)}}", template)) - set(values)
        assert not unresolved, (page["module"], template, unresolved)
        misses.append(template.format(**values))
assert {MISS_PATH!r} in misses, f"no registered page reads the miss path: {{misses}}"
# Every named fill, so a page that stops declaring one in on_miss fails by name.
assert set({CANDIDATE_MISSES!r} + {ELECTION_MISSES!r} + {ELECTIONS_MISSES!r} + {STATE_MISSES!r} + {STATES_MISSES!r}) <= set(
    misses
), misses
# Warmup's fills wait for tokens without limit: past the bucket's burst each one sleeps
# for real, and enough of them run into this subprocess's timeout. The run plans more
# fills than the burst since #436 (and #429 adds the next), so the process client's
# bucket is a permissive one, unconditionally (D100): the burst guarded this program's
# warmup, never production's, whose bucket is unchanged.
api.CLIENT._bucket = api.TokenBucket(burst=float("inf"))

client = appmod.server.test_client()
assert client.get("/_ah/warmup").status_code == 200  # refresh: meta, then prefetch
assert api.CLIENT.snapshot is not None, "warmup did not fill the cache"
assert api.CLIENT.snapshot.version == _VERSION
assert client.get("/").status_code == 200
assert "/" in [concrete(page) for page in PAGES]
rendered = set()
by_page = {{}}
served_by_page = {{}}
for page in PAGES:
    path = concrete(page)
    key = page.get("path_template") or page["path"]
    # The candidate history's render makes the first fills on a miss
    # (CANDIDATE_MISSES), then the election pages', at 1824 (ELECTION_MISSES), then
    # the elections index's N1 for its averages (ELECTIONS_MISSES, #437; the subpages
    # find it cached, #562).
    before = len(SERVED)
    text = route(client, path)
    served_by_page[key] = SERVED[before:]
    assert "isn't responding" not in text, path  # rendered from the filled cache
    assert page["success"] in rendered_ids(text), (path, page["success"])
    rendered |= rendered_ids(text)
    by_page[key] = rendered_ids(text)
    if path == "/":
        assert _VERSION in text
# Each election page made its own fill and no other's (#465), and so did each state
# page (#559).
for key, misses in {{
    **{ELECTION_PAGE_MISSES!r}, **{STATE_PAGE_MISSES!r}, **{ELECTIONS_PAGE_MISSES!r},
    **{STATES_PAGE_MISSES!r},
}}.items():
    assert served_by_page[key] == misses, (key, served_by_page[key], misses)
# N2 is declared by /states alone (#641, D123): a second reader is a deliberate edit.
assert [p["path"] for p in PAGES if {N2_PATH!r} in p.get("on_miss", ())] == ["/states"]
# Every table's CSV (#309) is built in these renders, under this guard, on its own
# page. That a download is its link's data: URL with no route or callback behind it
# is checked elsewhere: link_problems and TestRequestBudget in test_dashboard_export.py.
for key, ids in {DOWNLOAD_IDS_BY_PAGE!r}.items():
    missing = set(ids) - by_page[key]
    assert not missing, ("a table rendered no download link", key, missing)

# Every live registered chart (#432) renders on its own page, under this guard.
from explore import charts as _charts


def unrendered_charts(registry):
    return sorted(
        chart_id
        for chart_id, row in registry.items()
        if not row.retired and _charts.dom_id(chart_id) not in by_page.get(row.page, set())
    )


assert not unrendered_charts(_charts.CHARTS), unrendered_charts(_charts.CHARTS)
# Non-vacuity: a live row no page renders fails; a retired one is not required.
assert unrendered_charts(
    {{"C99": _charts.Chart("/elections", "t"), "C98": _charts.Chart("/elections", "t", True)}}
) == ["C99"]

for miss in {CANDIDATE_MISSES!r} + {ELECTION_MISSES!r} + {ELECTIONS_MISSES!r} + {STATE_MISSES!r} + {STATES_MISSES!r}:
    assert miss in api.CLIENT.snapshot.responses, ("the miss was not stored", miss)

# A static page (#505) renders its marker and never the degraded state with the API
# answering too, and its render requests nothing: it reads no data (REQUESTED records
# every request, answered from a fixture or not).
for page in STATIC_PAGES:
    requested_before = list(REQUESTED)
    text = route(client, concrete(page))
    assert page["success"] in rendered_ids(text), (page["path"], page["success"])
    assert "isn't responding" not in text, page["path"]
    assert REQUESTED == requested_before, (page["path"], REQUESTED[len(requested_before):])

# A year the index does not serve: refused from the cached index, so nothing is
# requested at all (a request for a path with no fixture would answer 404 and never
# reach SERVED, so REQUESTED is what sees it). Its not-found state, written here as a
# literal: neither the page's success marker nor the degraded state.
requested_before = list(REQUESTED)
# The literals below are each page's markers; pinned, so a rename cannot leave them
# vacuous. Each election page renders its own not-found state (#465), so a page that
# captured another's path (the overview's greedy <year>) fails here.
for section, marker, not_found in (
    ("", "election", "election-not-found"),
    ("/states", "election-states-page", "election-states-not-found"),
    ("/per-capita", "election-per-capita-page", "election-per-capita-not-found"),
):
    text = route(client, "/election/1825" + section)
    (election_page,) = [
        p for p in PAGES if p.get("path_template") == "/election/<year>" + section
    ]
    assert election_page["success"] == marker, election_page["success"]
    ids = rendered_ids(text)
    assert marker not in ids, section
    assert not_found in ids, (section, ids)
    assert "isn't responding" not in text
    assert REQUESTED == requested_before, (REQUESTED, requested_before)

# A code the roster does not name (#279): refused from the prefetched roster (#508,
# D126), so nothing is requested, and never /v1/states/ZZ. Each state page
# renders its own not-found state (#559), so a page that captured the other's path
# (the history page's greedy <usps>) fails here.
for section, marker, not_found in (
    ("", "state", "state-not-found"),
    ("/elections", "state-results-page", "state-results-not-found"),
    ("/per-capita", "state-per-capita-page", "state-per-capita-not-found"),
):
    text = route(client, "/state/ZZ" + section)
    (state_page,) = [
        p for p in PAGES if p.get("path_template") == "/state/<usps>" + section
    ]
    assert state_page["success"] == marker, state_page["success"]
    ids = rendered_ids(text)
    assert marker not in ids, section
    assert not_found in ids, (section, ids)
    assert "isn't responding" not in text
    assert REQUESTED == requested_before, (REQUESTED, requested_before)

# A slug the candidate index does not list (#331): refused from the prefetched index
# (#508, D126), so nothing is requested, and never
# /v1/candidates/no-such-candidate.
text = route(client, "/candidate/no-such-candidate")
(candidate_page,) = [
    p for p in PAGES if p.get("path_template") == "/candidate/<slug>"
]
assert candidate_page["success"] == "candidate", candidate_page["success"]
assert "candidate" not in rendered_ids(text)
assert "candidate-not-found" in rendered_ids(text)
assert "isn't responding" not in text
assert REQUESTED == requested_before, (REQUESTED, requested_before)

# A path no page matches (#325): the custom-404 page, which requests nothing.
text = route(client, "/no-such-view")
assert "page-not-found" in rendered_ids(text)
assert "isn't responding" not in text
assert REQUESTED == requested_before, (REQUESTED, requested_before)
(states_page,) = [p for p in PAGES if p.get("path") == "/states"]
assert states_page["success"] == "states", states_page["success"]

# The robots file and the sitemap (#508) answer from the snapshot in memory: neither
# requests anything, through the real transport.
robots = client.get("/robots.txt")
assert robots.status_code == 200, robots.status_code
assert REQUESTED == requested_before, (REQUESTED, requested_before)
sitemap = client.get("/sitemap.xml")
assert sitemap.status_code == 200, sitemap.status_code
assert b"/state/GA</loc>" in sitemap.data and b"/candidate/andrew-jackson</loc>" in sitemap.data
assert REQUESTED == requested_before, (REQUESTED, requested_before)

# Prefetch: literals in registry order, then templates (the roster, #508, D126) resolved
# from the recorded index, which the literals have already filled.
literal = [p for p in registered if "{{" not in p and p != api.META_PATH]
templated = [p.format(**values) for p in registered if "{{" in p]
assert "/v1/elections/2024" in templated and api.CANDIDATES_PATH in literal, registered
expected = [api.META_PATH, *literal, *templated]
expected += [*{CANDIDATE_MISSES!r}, *{ELECTION_MISSES!r}, *{ELECTIONS_MISSES!r}, *{STATE_MISSES!r}, *{STATES_MISSES!r}]
assert SERVED == expected, (SERVED, expected)
# #494: every request the dashboard made asked for gzip, so every fill above was
# decoded at the chokepoint.
assert len(ASKED_GZIP) == len(REQUESTED) and all(ASKED_GZIP), ASKED_GZIP
"""
        + _ALL_MODULES_LOADED
        + _RESULT
    )


def _result(completed: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    assert completed.returncode == 0, completed.stderr[-3000:]
    lines = [ln for ln in completed.stdout.splitlines() if ln.startswith("RESULT=")]
    assert lines, completed.stdout[-3000:]
    result: dict[str, Any] = json.loads(lines[-1].removeprefix("RESULT="))
    return result


# --- which file opens are allowed ----------------------------------------------------

#: The interpreter's own library roots: the stdlib and the environment's site-packages,
#: each as configured and as resolved.
LIBRARY_ROOTS = tuple(
    dict.fromkeys(
        path
        for key in ("stdlib", "platstdlib", "purelib", "platlib")
        for path in (
            Path(os.path.abspath(sysconfig.get_paths()[key])),
            Path(os.path.realpath(sysconfig.get_paths()[key])),
        )
    )
)

#: Named files outside those roots that the runtime opens, each with its reason. A CI
#: environment that opens another one adds it here with a reason, never a directory.
ALLOWED_FILES = frozenset(
    Path(os.path.realpath(p))
    for p in (
        # Dash calls ``mimetypes.add_type`` at import, which reads the system's MIME
        # tables from the stdlib's own list of locations.
        *mimetypes.knownfiles,
        # The OS randomness source.
        "/dev/urandom",
        # The zipped stdlib's place on ``sys.path`` (its name varies with the
        # platform's libdir and a free-threaded build), which importlib.metadata
        # opens when it scans the path for distributions.
        *(entry for entry in sys.path if entry.endswith(".zip")),
    )
)


def _is_under(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _open_violation(raw: str) -> bool:
    """Whether the runtime opening ``raw`` (as the audit event named it) is a violation.

    Relative names are read from the guard program's working directory. Every rule uses
    the resolved name, so ``../tests/x`` or a symlink cannot reach a file unnoticed,
    with one exception: a name written under :data:`LIBRARY_ROOTS` is accepted as
    written too, since an installer may make site-packages entries symlinks into a
    store (uv's symlink mode, Nix). ``tests/`` wins over every allow.
    """
    if raw.startswith("<") and raw.endswith(">"):
        return False  # a pseudo-filename (``<unknown>``), as linecache tries
    written = Path(os.path.abspath(os.path.join(DASHBOARD, raw)))
    resolved = Path(os.path.realpath(written))
    if _is_under(resolved, TESTS.resolve()):
        return True
    if resolved in ALLOWED_FILES or _is_under(resolved, PACKAGE.resolve()):
        return False
    return not any(
        _is_under(path, root) for root in LIBRARY_ROOTS for path in (written, resolved)
    )


#: Code allowed to create a socket, as (path suffix, function), each with its reason.
#: Creation is refused either way; these never connect.
ALLOWED_SOCKET_CREATORS = frozenset(
    {
        # urllib3 (imported by a dependency) probes for IPv6 at import by binding
        # ``::1``. Refused, it reads as no IPv6, which the dashboard never uses.
        ("/urllib3/util/connection.py", "_has_ipv6"),
    }
)


def _socket_violation(entry: str) -> bool:
    """Whether a socket created by ``entry`` (``path:function``) is a violation."""
    path, _, function = entry.rpartition(":")
    return not any(
        path.endswith(suffix) and function == name
        for suffix, name in ALLOWED_SOCKET_CREATORS
    )


def _assert_runtime_clean(result: dict[str, Any]) -> None:
    assert result["attempts"] == [], "the runtime tried to import usvote"
    assert result["import_events"] == [], "the runtime raised a usvote import event"
    assert result["sqlite"] == [], "the runtime opened a SQLite database"
    sockets = [entry for entry in result["sockets"] if _socket_violation(entry)]
    assert sockets == [], f"the runtime created sockets outside the allow-list: {sockets}"
    violations = [raw for raw in result["opens"] if _open_violation(raw)]
    assert violations == [], f"the runtime opened files outside the allow-list: {violations}"


def test_the_runtime_imports_no_usvote_and_reaches_only_the_public_api() -> None:
    """The refused run: every connection refused, every registered page driven."""
    result = _result(_run(_refused_program()))
    _assert_runtime_clean(result)
    assert result["served"] == []
    # Non-empty: the paths above did try the API, so the host check is not vacuous.
    assert set(result["hosts"]) == {PUBLIC_API_HOST}


#: The start of the line ``components.chart`` logs, in ``app.py``'s ``basicConfig``
#: format, for a figure it does not draw (#467, D095).
NOT_DRAWN_LINE = "ERROR explore.components:"


def test_the_success_path_reaches_only_the_public_api_and_reads_no_files() -> None:
    """The success run: the API answers, so prefetch, renders and a miss all execute.
    No chart is left not drawn (#467): before D095 a figure that broke the chart rules made
    the routing request fail here; now the page renders, so its log line is checked."""
    completed = _run(_success_program())
    assert NOT_DRAWN_LINE not in completed.stderr, completed.stderr[-3000:]
    result = _result(completed)
    _assert_runtime_clean(result)
    # The program asserted the order; this pins that the run reached all three stages.
    assert result["served"][0] == "/v1/meta"
    assert MISS_PATH in result["served"]
    assert len(result["served"]) >= 3
    assert set(result["hosts"]) == {PUBLIC_API_HOST}


#: A twin's page: reads ``/v1/meta`` through a view and declares ``success="twin-ok"``.
#: ``{ok}`` and ``{degraded}`` are the ids its two branches render.
_TWIN_PAGE = """
from dash import html as _twin_html


def _twin_layout(**_query):
    try:
        with api.CLIENT.view() as view:
            view.get(api.META_PATH)
    except api.ApiUnavailable:
        return _twin_html.P("The service isn't responding.", id={degraded!r})
    return _twin_html.Div("rendered", id={ok!r})


dash.register_page(
    "guard_twin", path="/guard-twin", layout=_twin_layout,
    prefetch=(api.META_PATH,), on_miss=(), success="twin-ok",
)
"""


def test_a_chart_not_drawn_in_the_success_run_reaches_its_stderr() -> None:
    """Non-vacuity for the check above: with every figure refused, the run still
    renders every page (each chart keeps its DOM id), and the line is on stderr."""
    forced = "import explore.charts as _c\n_c.figure_problems = lambda f, **_k: ['forced']\n"
    completed = _run(_success_program(forced))
    assert completed.returncode == 0, completed.stderr[-3000:]
    assert NOT_DRAWN_LINE in completed.stderr


def test_the_success_run_fails_a_page_that_skips_its_post_success_content() -> None:
    """Non-vacuity: a page rendering without its marker fails the success run."""
    twin = _TWIN_PAGE.format(ok="something-else", degraded="twin-degraded")
    completed = _run(_success_program(twin))
    assert completed.returncode != 0
    assert "twin-ok" in completed.stderr


def test_the_refused_run_fails_a_marker_the_degraded_state_carries() -> None:
    """Non-vacuity: a marker that also appears when the API is down is no signal."""
    twin = _TWIN_PAGE.format(ok="twin-ok", degraded="twin-ok")
    completed = _run(_refused_program(twin))
    assert completed.returncode != 0
    assert "twin-ok" in completed.stderr


def test_the_twin_page_passes_both_runs_when_it_keeps_its_contract() -> None:
    """The twins above fail for their defect alone: the same page, kept honest, passes."""
    twin = _TWIN_PAGE.format(ok="twin-ok", degraded="twin-degraded")
    _assert_runtime_clean(_result(_run(_refused_program(twin))))
    _assert_runtime_clean(_result(_run(_success_program(twin))))


def test_a_path_variable_with_no_guard_value_fails_the_run() -> None:
    """Non-vacuity: a templated page the guard cannot render concretely is refused."""
    twin = """
dash.register_page(
    "guard_twin_state", path_template="/guard-state/<state>",
    layout=lambda state=None, **_q: None, prefetch=(), on_miss=(), success="x",
)
"""
    completed = _run(_refused_program(twin))
    assert completed.returncode != 0
    assert "'state'" in completed.stderr


def test_an_on_miss_template_the_guard_cannot_resolve_fails_the_run() -> None:
    """Non-vacuity (#279): a template naming neither a guard path value nor a coverage
    variable fails the success run, where it was once skipped unchecked."""
    twin = """
dash.register_page(
    "guard_twin_unresolved", path="/guard-twin-unresolved",
    layout=lambda **_q: None, prefetch=(api.ELECTIONS_PATH,),
    on_miss=("/v1/elections/{year_min}",), success="x",
)
"""
    completed = _run(_success_program(twin))
    assert completed.returncode != 0
    assert "{year_min}" in completed.stderr


def test_the_guard_values_render_the_miss_path() -> None:
    """The literal miss template, at :data:`GUARD_PATH_VALUES`, is exactly the miss,
    and its response is recorded. The page's own ``on_miss`` is checked by name in
    the success run."""
    assert "/v1/elections/{year}".format(**GUARD_PATH_VALUES) == MISS_PATH
    assert ELECTION_MISSES[0] == MISS_PATH
    # Every fill on a miss the success run expects is answered from a recording.
    assert set(
        CANDIDATE_MISSES
        + ELECTION_MISSES
        + ELECTIONS_MISSES
        + STATE_MISSES
        + STATES_MISSES
    ) <= set(FIXTURE_FILES)


def test_the_guard_program_can_fail(tmp_path: Path) -> None:
    """Non-vacuity: each recorder sees what it exists to see."""
    outside = tmp_path / "data.json"
    outside.write_text("{}", encoding="utf-8")
    fixture = FIXTURES / "v1_meta.json"
    program = (
        # Created before the prelude, so its connect reaches the connect event rather
        # than being refused at creation.
        "import socket\n_EARLY = socket.socket()\n"
        + _PRELUDE
        + f"""
import importlib
import sqlite3
import urllib.request

try:
    importlib.import_module("usvote")  # a dynamic import, swallowed: the finder
except ImportError:
    pass
try:
    import usvote  # the statement form: the import event (and the finder again)
except ImportError:
    pass
try:  # C level, no helper, to an IP literal: the connect event
    _EARLY.connect(("203.0.113.7", 443))
except OSError:
    pass
REFUSED = []
try:  # a raw socket to a hostname: refused at creation, before any lookup
    raw = socket.socket()
except OSError:
    REFUSED.append("socket")
else:
    raw.connect(("raw.guard.invalid", 443))
try:  # urllib's default opener honours the proxy variables the guard sets
    urllib.request.build_opener().open("http://example.invalid/", timeout=5)
except OSError:
    pass
try:
    sqlite3.connect(":memory:")
except OSError:
    REFUSED.append("sqlite")
assert REFUSED == ["socket", "sqlite"], REFUSED
for name in ({str(fixture)!r}, {str(outside)!r}):
    with open(name, encoding="utf-8") as handle:
        handle.read()
"""
        + _RESULT
    )
    result = _result(_run(program))
    assert result["attempts"] == ["usvote", "usvote"]
    # The statement form raises the event; whether import_module does is CPython's call.
    assert "usvote" in result["import_events"]
    hosts = set(result["hosts"])
    assert "203.0.113.7" in hosts
    assert any(_socket_violation(entry) for entry in result["sockets"])
    assert "proxy.guard.invalid" in hosts
    assert result["sqlite"] == [":memory:"]
    violations = {raw for raw in result["opens"] if _open_violation(raw)}
    assert {str(fixture), str(outside)} <= violations


def test_the_fake_transport_answers_the_api_host_only() -> None:
    """Non-vacuity for the success run's transport: it serves, and it refuses."""
    program = (
        _PRELUDE
        + _fixture_transport()
        + f"""
import json
import urllib.error
import urllib.request

opener = urllib.request.build_opener(urllib.request.ProxyHandler({{}}))
with opener.open("https://{PUBLIC_API_HOST}/v1/meta", timeout=5) as response:
    assert response.status == 200
    assert response.headers["ETag"] == f'"{{_VERSION}}"'
    assert json.loads(response.read())["provenance"]["snapshot_version"] == _VERSION
asking = urllib.request.Request(
    "https://{PUBLIC_API_HOST}/v1/meta", headers={{"Accept-Encoding": "gzip"}}
)
with opener.open(asking, timeout=5) as response:
    assert response.headers["ETag"] == f'W/"{{_VERSION}}"'
    assert response.headers["Content-Encoding"] == "gzip"
    body = gzip.decompress(response.read())
    assert json.loads(body)["provenance"]["snapshot_version"] == _VERSION
assert ASKED_GZIP == [False, True], ASKED_GZIP
try:
    opener.open("https://{PUBLIC_API_HOST}/v1/no-such-path", timeout=5)
except urllib.error.HTTPError as exc:
    assert exc.code == 404
else:
    raise AssertionError("an unrecorded path was answered")
try:
    opener.open("https://example.invalid/v1/meta", timeout=5)
except urllib.error.URLError:
    pass
else:
    raise AssertionError("another host was answered")
"""
        + _RESULT
    )
    result = _result(_run(program))
    assert result["served"] == ["/v1/meta", "/v1/meta"]
    assert set(result["hosts"]) == {PUBLIC_API_HOST, "example.invalid"}


@pytest.mark.parametrize(
    ("raw", "violation"),
    [
        (os.path.join(sysconfig.get_paths()["stdlib"], "json", "__init__.py"), False),
        (str(PACKAGE / "app.py"), False),
        ("explore/pages/home.py", False),  # relative to the program's directory
        (mimetypes.knownfiles[0], False),
        ("/dev/urandom", False),
        ("<unknown>", False),
        (str(FIXTURES / "v1_meta.json"), True),
        ("../tests/fixtures/dashboard/v1_meta.json", True),
        (str(DASHBOARD / "app.yaml"), True),
        (str(REPO / "src" / "usvote" / "__init__.py"), True),
        ("/etc/passwd", True),
        (os.path.join(sys.base_prefix, "share", "data.json"), True),
    ],
)
def test_the_open_rules_flag_what_they_should(raw: str, violation: bool) -> None:
    """Non-vacuity at the level of the rules."""
    assert _open_violation(raw) is violation


@pytest.mark.parametrize(
    ("entry", "violation"),
    [
        ("/venv/site-packages/urllib3/util/connection.py:_has_ipv6", False),
        ("/venv/site-packages/urllib3/util/connection.py:create_connection", True),
        ("/elsewhere/_has_ipv6.py:_has_ipv6", True),
        ("<stdin>:<module>", True),
        ("?:?", True),
    ],
)
def test_the_socket_rules_flag_what_they_should(entry: str, violation: bool) -> None:
    assert _socket_violation(entry) is violation


def test_tests_wins_over_every_allow_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    """The ``tests/`` check is not merely the roots' fallback: it beats an allow."""
    fixture = FIXTURES / "v1_meta.json"
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "LIBRARY_ROOTS", (*LIBRARY_ROOTS, REPO.resolve()))
    monkeypatch.setattr(module, "ALLOWED_FILES", ALLOWED_FILES | {fixture.resolve()})
    assert _open_violation(str(REPO / "src" / "usvote" / "__init__.py")) is False
    assert _open_violation(str(fixture)) is True


def test_a_symlink_into_tests_is_a_violation(tmp_path: Path) -> None:
    """The ``tests/`` check uses the resolved name."""
    link = tmp_path / "innocent.json"
    link.symlink_to(FIXTURES / "v1_meta.json")
    assert _open_violation(str(link)) is True


# --- a lint over the runtime modules --------------------------------------------------

#: Modules no runtime module may import: each is a way to read data other than the
#: public API through ``explore.api.fetch``, or to reach one dynamically.
BANNED_MODULES = frozenset(
    {
        "usvote",
        "sqlite3",
        "pickle",
        "shelve",
        "csv",
        "socket",
        "http",
        "ssl",
        "urllib3",
        "requests",
        "httpx",
        "aiohttp",
        "subprocess",
        "io",
        "pandas",
        "os",
        "pathlib",
        "importlib",
        "pkgutil",
        "glob",
        "shutil",
        "tempfile",
        "builtins",
        # Figures are plain dicts (#432): plotly.express needs pandas, which the
        # deployed group lacks, and plotly.graph_objects is a second way to build one.
        # The whole package is banned, since ``from plotly import express`` and plotly's
        # lazy ``plotly.graph_objects`` attribute would pass a dotted-name rule.
        "plotly",
        # Decompression and archives (#494, D125): only ``fetch`` decodes a body, with
        # ``zlib`` under its cap (``CHOKEPOINT_ONLY``). ``gzip`` and the archive modules
        # also open files, and ``codecs`` can decode a compressed body by name.
        "gzip",
        "bz2",
        "lzma",
        "zipfile",
        "tarfile",
        "zipimport",
        "codecs",
    }
)

#: ``urllib.parse`` is pure string handling; the rest of ``urllib`` opens connections
#: and is allowed only in the chokepoint module.
CHOKEPOINT = PACKAGE / "api.py"
URLLIB_ANYWHERE = frozenset({"urllib.parse"})

#: Modules only the chokepoint module may import, each with the dotted names any module
#: may import. ``zlib`` decompresses, so it is allowed only in ``api.py``, and only as a
#: plain ``import zlib`` (``PLAIN_IMPORT_ONLY``), so every use is a ``zlib`` name the
#: lint can see; a ``zlib`` name is allowed only inside :data:`DECODER` (#494, D125).
CHOKEPOINT_ONLY = {"urllib": URLLIB_ANYWHERE, "zlib": frozenset()}
PLAIN_IMPORT_ONLY = frozenset({"zlib"})

#: The one function allowed to name ``zlib``, and only as a bare name. Everywhere, a
#: ``zlib`` attribute (``api.zlib``), a ``zlib`` alias in a ``from`` import at any
#: level, and outside it the string ``"zlib"`` (``sys.modules["zlib"]``) are flagged.
#: Accepted residual: the lint tracks only the innermost function's name, so a nested
#: function named ``_decode_body`` inside another function of ``api.py`` would pass,
#: the same weakness the ``fetch`` rule has. Who calls it is
#: ``test_only_fetch_calls_the_decoder``'s rule.
DECODER = "_decode_body"

#: Names that read files or open connections, flagged wherever they appear (as a name
#: or an attribute, called or not), so ``o = open; o(x)`` is caught too.
BANNED_NAMES = frozenset(
    {
        "open",
        "__import__",
        "urlopen",
        "urlretrieve",
        "read_text",
        "read_bytes",
        "get_data",
        "popen",
        "load",
    }
)


def _is_the_chokepoint_call(node: ast.AST, func: str | None, path: Path) -> bool:
    """``_OPENER.open`` inside ``fetch`` in ``api.py`` — the one allowed ``open``."""
    return (
        path == CHOKEPOINT
        and func == "fetch"
        and isinstance(node, ast.Attribute)
        and node.attr == "open"
        and isinstance(node.value, ast.Name)
        and node.value.id == "_OPENER"
    )


def _violations(tree: ast.AST, path: Path) -> list[str]:
    found: list[str] = []

    def check_import(name: str, line: int, plain: bool) -> None:
        top = name.split(".")[0]
        if top in BANNED_MODULES:
            found.append(f"line {line}: imports {name}")
        elif (
            top in CHOKEPOINT_ONLY
            and name not in CHOKEPOINT_ONLY[top]
            and path != CHOKEPOINT
        ):
            found.append(f"line {line}: imports {name}; only api.py may")
        elif top in PLAIN_IMPORT_ONLY and not (plain and name == top):
            found.append(f"line {line}: imports {name} other than as `import {top}`")

    def visit(node: ast.AST, func: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            inner = (
                child.name
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                else func
            )
            line = getattr(child, "lineno", 0)
            if isinstance(child, ast.Import):
                for alias in child.names:
                    check_import(alias.name, line, plain=alias.asname is None)
            elif isinstance(child, ast.ImportFrom):
                if child.module and child.level == 0:
                    check_import(child.module, line, plain=False)
                # The names at every level: ``from .api import zlib`` is relative.
                for alias in child.names:
                    if alias.name in BANNED_NAMES:
                        found.append(f"line {line}: imports {alias.name}")
                    if "zlib" in (alias.name, alias.asname):
                        found.append(f"line {line}: imports zlib by name")
            elif isinstance(child, ast.Name) and child.id in BANNED_NAMES:
                found.append(f"line {line}: {child.id}")
            elif (
                isinstance(child, ast.Name)
                and child.id == "zlib"
                and (path != CHOKEPOINT or func != DECODER)
            ):
                found.append(f"line {line}: zlib outside api.{DECODER}")
            elif isinstance(child, ast.Attribute) and child.attr == "zlib":
                found.append(f"line {line}: .zlib")
            elif (
                isinstance(child, ast.Constant)
                and child.value == "zlib"
                and (path != CHOKEPOINT or func != DECODER)
            ):
                found.append(f"line {line}: 'zlib' outside api.{DECODER}")
            elif (
                isinstance(child, ast.Attribute)
                and child.attr in BANNED_NAMES
                and not _is_the_chokepoint_call(child, func, path)
            ):
                found.append(f"line {line}: .{child.attr}")
            elif (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Name)
                and child.func.id == "getattr"
                and len(child.args) >= 2
                and isinstance(child.args[1], ast.Constant)
                and isinstance(child.args[1].value, str)
            ):
                found.append(f"line {line}: getattr(..., {child.args[1].value!r})")
            visit(child, inner)

    visit(tree, None)
    return found


@pytest.mark.parametrize("path", RUNTIME_MODULES, ids=lambda p: str(p.relative_to(REPO)))
def test_no_runtime_module_has_another_data_path(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assert _violations(tree, path) == []


def test_the_runtime_modules_are_the_expected_ones() -> None:
    """The parametrized lint above cannot pass by finding nothing to check."""
    names = {str(p.relative_to(PACKAGE)) for p in RUNTIME_MODULES}
    assert {"api.py", "app.py", "config.py", "pages/home.py"} <= names


@pytest.mark.parametrize(
    ("source", "path", "flagged"),
    [
        ("import os\n", PACKAGE / "app.py", True),
        ("from importlib import import_module\n", PACKAGE / "app.py", True),
        ("o = open\n", PACKAGE / "pages" / "home.py", True),
        ("x = getattr(p, 'read_text')()\n", PACKAGE / "app.py", True),
        ("import urllib.request\n", PACKAGE / "app.py", True),
        ("from urllib.parse import quote\n", PACKAGE / "app.py", False),
        ("import urllib.request\n", CHOKEPOINT, False),
        ("def fetch():\n    return _OPENER.open(r)\n", CHOKEPOINT, False),
        ("def other():\n    return _OPENER.open(r)\n", CHOKEPOINT, True),
        ("def fetch():\n    return open('meta.json').read()\n", CHOKEPOINT, True),
        ("def fetch():\n    return urllib.request.urlopen(u)\n", CHOKEPOINT, True),
        ("import json\njson.load(f)\n", PACKAGE / "app.py", True),
        ("import json\njson.loads(s)\n", PACKAGE / "app.py", False),
        # #432: every way to reach plotly's figure builders.
        ("import plotly.express as px\n", PACKAGE / "charts.py", True),
        ("import plotly.graph_objects as go\n", PACKAGE / "charts.py", True),
        ("from plotly import express\n", PACKAGE / "charts.py", True),
        ("import plotly\nplotly.graph_objects.Figure()\n", PACKAGE / "charts.py", True),
        # #494: only api._decode_body decompresses, through a plain `import zlib`.
        ("import zlib\n", PACKAGE / "app.py", True),
        ("import gzip\n", CHOKEPOINT, True),
        ("import codecs\n", CHOKEPOINT, True),
        ("import lzma\n", CHOKEPOINT, True),
        ("from zlib import decompressobj\n", CHOKEPOINT, True),
        ("import zlib as z\n", CHOKEPOINT, True),
        ("def fetch():\n    return zlib.decompress(b)\n", CHOKEPOINT, True),
        ("def other():\n    return zlib.decompressobj()\n", CHOKEPOINT, True),
        ("import zlib\n", CHOKEPOINT, False),
        (
            "def _decode_body():\n    return zlib.decompressobj(wbits=31)\n",
            CHOKEPOINT,
            False,
        ),
        # The zlib token rule: no attribute, alias or string reaches it elsewhere.
        ("from explore import api\napi.zlib.decompress(b)\n", PACKAGE / "app.py", True),
        (
            "import explore.api\nexplore.api.zlib.decompressobj()\n",
            PACKAGE / "app.py",
            True,
        ),
        ("from explore.api import zlib as z\n", PACKAGE / "app.py", True),
        ("from .api import zlib as z\n", PACKAGE / "app.py", True),
        ("import sys\nsys.modules['zlib']\n", PACKAGE / "app.py", True),
        ("def other():\n    return 'zlib'\n", CHOKEPOINT, True),
    ],
)
def test_the_lint_rules_flag_what_they_should(
    source: str, path: Path, flagged: bool
) -> None:
    """Non-vacuity at the level of the rules, not of the tree walk."""
    assert bool(_violations(ast.parse(source), path)) is flagged


@pytest.mark.parametrize("module", sorted(BANNED_MODULES))
@pytest.mark.parametrize("path", [PACKAGE / "app.py", CHOKEPOINT], ids=["app", "api"])
def test_every_banned_module_is_flagged_even_in_the_chokepoint(
    module: str, path: Path
) -> None:
    assert _violations(ast.parse(f"import {module}\n"), path)


def dash_table_uses(source: str) -> list[str]:
    """The listed ways ``source`` reaches dash_table to render one (#524). No page
    loads dash_table's bundle (``app.defer_dash_table_bundle``), so a DataTable in a
    layout would fail in the browser. Flags an import naming ``dash_table`` or
    ``DataTable``; any use of the name or attribute ``dash_table`` other than as the
    base of a ``._js_dist`` access (any number, in any module: this lint keeps
    DataTable out, and does not guard the override, whose undo at import fails the
    live-entry premise in ``TestDashTableBundle``); any use of ``DataTable``; and,
    outside bare string statements (docstrings among them), a string that is the
    namespace ``"dash_table"`` or contains ``"DataTable"`` (``getattr(...,
    "DataTable")``, or a table returned as component JSON). The bundle's path,
    ``"dash_table/bundle.js"``, is not the namespace and is not flagged. It reads
    source: a dynamic import is the data-path lint's above."""
    tree = ast.parse(source)
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    docstrings = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }
    found = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            if any("dash_table" in n or "DataTable" in n for n in names):
                found.append(f"line {line}: imports {', '.join(names)}")
        elif (isinstance(node, ast.Name) and node.id == "dash_table") or (
            isinstance(node, ast.Attribute) and node.attr == "dash_table"
        ):
            parent = parents.get(node)
            if not (
                isinstance(parent, ast.Attribute)
                and parent.value is node
                and parent.attr == "_js_dist"
            ):
                found.append(f"line {line}: {ast.unparse(node)}")
        elif (isinstance(node, ast.Name) and node.id == "DataTable") or (
            isinstance(node, ast.Attribute) and node.attr == "DataTable"
        ):
            found.append(f"line {line}: {ast.unparse(node)}")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and (node.value == "dash_table" or "DataTable" in node.value)
            and id(node) not in docstrings
        ):
            found.append(f"line {line}: {node.value!r}")
    return found


def test_no_runtime_module_reaches_dash_table() -> None:
    assert RUNTIME_MODULES, "no runtime modules found"
    found = {
        str(path): uses
        for path in RUNTIME_MODULES
        if (uses := dash_table_uses(path.read_text(encoding="utf-8")))
    }
    assert found == {}


@pytest.mark.parametrize(
    ("source", "caught"),
    [
        ("from dash import dash_table\ndash_table.DataTable()\n", True),
        ("from dash import dash_table as t\nt.DataTable()\n", True),
        ("from dash.dash_table import DataTable\nDataTable()\n", True),
        ("import dash.dash_table\n", True),
        ("import dash\ndash.dash_table.DataTable(id='t')\n", True),
        ("import dash\nmake = dash.dash_table\n", True),
        ("import dash\ngetattr(dash.dash_table, 'DataTable')\n", True),
        ("import dash\ngetattr(dash, 'dash_table')\n", True),
        ("x = {'type': 'DataTable', 'namespace': 'dash_table'}\n", True),
        # #534's review: one case each that only the DataTable name/attribute rule,
        # or only the "DataTable" string rule, catches.
        ("import sys\nsys.modules['dash.dash_table'].DataTable()\n", True),
        ("x = {'type': 'DataTable'}\n", True),
        # #524's mutation pass: one case each that only one rule half catches (an
        # imported DataTable under an alias, a module named dash_table, a bare
        # dash_table name, an attribute of dash_table other than _js_dist, a bare
        # DataTable name, and a string that contains DataTable without being it).
        ("from x import DataTable as T\nT()\n", True),
        ("from dash.dash_table import Format\n", True),
        ("dash_table = None\n", True),
        ("import dash\ndash.dash_table.Format\n", True),
        ("DataTable()\n", True),
        ("x = 'dash_table.DataTable'\n", True),
        ("import dash\nd = dash.dash_table._js_dist\n", False),
        ("PATH = 'dash_table/bundle.js'\n", False),
        ('"""A docstring naming dash_table and DataTable."""\n', False),
        ("from dash import dcc\ndcc.Dropdown(id='d')\n", False),
    ],
)
def test_the_dash_table_lint_catches_the_listed_ways(source: str, caught: bool) -> None:
    assert bool(dash_table_uses(source)) is caught


def _class_values(tree: ast.AST) -> list[ast.AST]:
    """Every expression a module gives as a component's class: a ``className=``
    argument, a ``"className"`` dict entry, or an assignment to ``.className``."""
    values: list[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "className":
            values.append(node.value)
        elif isinstance(node, ast.Dict):
            values += [
                v
                for k, v in zip(node.keys, node.values, strict=True)
                if isinstance(k, ast.Constant) and k.value == "className"
            ]
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if node.value is not None and any(
                isinstance(t, ast.Attribute) and t.attr == "className" for t in targets
            ):
                values.append(node.value)
    return values


def pair_class_uses(source: str) -> list[str]:
    """Each place ``source`` sets the ``pair`` class (#553, D103): :func:`class_uses`
    for ``pair``."""
    return class_uses(source, "pair")


def card_class_uses(source: str) -> list[str]:
    """Each place ``source`` sets the ``card`` class (#567, D111): :func:`class_uses`
    for ``card``."""
    return class_uses(source, "card")


def class_uses(source: str, name: str) -> list[str]:
    """Each place ``source`` sets the class ``name``, as
    ``"<function>: line <n>"`` (the line where the class expression names it): a
    string in a class expression whose words include ``name``, literal, in a
    multi-class string, an f-string or a join, or a module-level name a plain,
    chained, tuple or annotated assignment binds to such a string. It reads source,
    so a class passed through a local variable, a function's return value or a
    parameter, ``setattr``, ``exec`` or ``eval``, and a class built at runtime are
    not seen."""
    tree = ast.parse(source)
    # A module-level name bound to a string reads as that string in a class
    # expression, so ``PAIR = "pair"`` then ``className=PAIR`` is caught, as are a
    # chained (``A = B = "pair"``), tuple (``A, B = "pair", "x"``) or annotated one.
    constants: dict[str, ast.Constant] = {}

    def bind(target: ast.AST, value: ast.AST | None) -> None:
        if isinstance(target, ast.Name):
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                constants[target.id] = value
        elif (
            isinstance(target, (ast.Tuple, ast.List))
            and isinstance(value, (ast.Tuple, ast.List))
            and len(target.elts) == len(value.elts)
        ):
            for inner, held in zip(target.elts, value.elts, strict=True):
                bind(inner, held)

    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                bind(target, stmt.value)
        elif isinstance(stmt, ast.AnnAssign):
            bind(stmt.target, stmt.value)
    owner: dict[int, str] = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for inner in ast.walk(fn):
                owner[id(inner)] = fn.name
    found: list[str] = []
    for value in _class_values(tree):
        for found_node in ast.walk(value):
            node = (
                constants.get(found_node.id, found_node)
                if isinstance(found_node, ast.Name)
                else found_node
            )
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and name in node.value.split()
            ):
                where = owner.get(id(found_node), "<module>")
                line = getattr(found_node, "lineno", 0)
                found.append(f"{where}: line {line}")
    return found


def test_only_components_builds_a_pair() -> None:
    """D103: a ``.pair`` is built only by ``components.pair``, which refuses a table
    (``TestPair`` in ``test_dashboard_elections.py``), so no page can put a table in
    one. Any other module setting the class fails here."""
    assert RUNTIME_MODULES, "no runtime modules found"
    found = {
        str(path.relative_to(PACKAGE)): uses
        for path in RUNTIME_MODULES
        if (uses := pair_class_uses(path.read_text(encoding="utf-8")))
    }
    # The builder sets it once, in its own body.
    owners = [use.split(":")[0] for use in found.pop("components.py", [])]
    assert owners == ["pair"]
    assert found == {}


def test_only_components_builds_a_card() -> None:
    """D111: a ``.card`` is built only by ``components.card``, which refuses a card in
    a card, as ``components.pair`` refuses one in a column (``TestCard`` in
    ``test_dashboard_cards.py``). Any other module setting the class fails here."""
    assert RUNTIME_MODULES, "no runtime modules found"
    found = {
        str(path.relative_to(PACKAGE)): uses
        for path in RUNTIME_MODULES
        if (uses := card_class_uses(path.read_text(encoding="utf-8")))
    }
    owners = [use.split(":")[0] for use in found.pop("components.py", [])]
    assert owners == ["card"]
    assert found == {}


PAIR_LINT_CASES = [
    ("html.Div([], className='pair')\n", True),
    ("html.Div([], className='note pair')\n", True),
    ("html.Div([], className=f'{x} pair')\n", True),
    ("html.Div([], className=' '.join(['a', 'pair']))\n", True),
    ("html.Div([], className='pair' if x else 'b')\n", True),
    ("html.Div([], **{'className': 'pair'})\n", True),
    ("d = html.Div([])\nd.className = 'pair'\n", True),
    ("PAIR = 'pair'\nhtml.Div([], className=PAIR)\n", True),
    ("PAIR: str = 'note pair'\nhtml.Div([], className=f'{PAIR} x')\n", True),
    ("A = B = 'pair'\nhtml.Div([], className=A)\n", True),
    ("A, B = 'x', 'pair'\nhtml.Div([], className=B)\n", True),
    ("[A, (B, C)] = ['x', ('y', 'pair')]\nhtml.Div([], className=C)\n", True),
    ("A, B = 'pair', 'x'\nhtml.Div([], className=B)\n", False),
    ("PAIR = 'pairs'\nhtml.Div([], className=PAIR)\n", False),
    ("NAME = 'pair'\nhtml.Div([], id=NAME)\n", False),
    ('"""A docstring about a pair."""\n', False),
    ("html.Div([], className='pairs pair-col')\n", False),
    ("html.Div([], id='pair')\n", False),
    ("x = 'pair'\n", False),
]


@pytest.mark.parametrize(("source", "caught"), PAIR_LINT_CASES)
def test_the_pair_lint_catches_the_listed_ways(source: str, caught: bool) -> None:
    assert bool(pair_class_uses(source)) is caught


@pytest.mark.parametrize(("source", "caught"), PAIR_LINT_CASES)
def test_the_card_lint_catches_the_same_ways(source: str, caught: bool) -> None:
    """The card lint is the pair lint for another name (#567): every shape it reads,
    and every shape it does not, is the same."""
    assert bool(card_class_uses(source.replace("pair", "card"))) is caught
    # And one never stands for the other.
    assert not card_class_uses(source)


def test_the_pair_lint_names_where_the_class_is_set() -> None:
    """A resolved constant is reported at the class expression, not its definition."""
    source = "PAIR = 'pair'\n\n\ndef build():\n    return html.Div([], className=PAIR)\n"
    assert pair_class_uses(source) == ["build: line 5"]


def test_nothing_in_the_dashboard_or_its_deploy_names_run_app() -> None:
    offenders = [
        str(p.relative_to(REPO))
        for p in [*DASHBOARD.rglob("*"), WORKFLOW, PROBE, ROUTING_CHECK]
        if p.is_file()
        and "__pycache__" not in p.parts
        and p != GUIDANCE
        and "run.app" in p.read_text(encoding="utf-8", errors="replace")
    ]
    assert WORKFLOW.is_file() and PROBE.is_file() and ROUTING_CHECK.is_file()
    assert offenders == []


def _deploy_root_file_allowed(relative: Path) -> bool:
    """Where each kind of file may sit in the deploy root. A later story that needs
    another kind of file (a favicon, say) extends this, with a reason."""
    parts = relative.parts
    if len(parts) == 1:
        return relative.name in {
            "app.yaml",
            ".gcloudignore",
            "requirements.txt",
            "CLAUDE.md",  # GUIDANCE: the allow-list keeps it out of the upload
        }
    if parts[0] != "explore":
        return False
    if relative.suffix == ".py":
        return True
    # The /states map's state outlines (D121(i)): geometry built from Natural Earth
    # (public domain), not election data, so D070(b)'s rule against bundling a copy of
    # the data stands. Admitted by its exact path only. What keeps it geometry is
    # tests/unit/test_dashboard_topojson.py: every key named with its shape, the
    # served roster, and a byte-exact rebuild from the pinned source.
    if relative == Path("explore/assets/usa_110m.json"):
        return True
    return relative.suffix == ".css" and parts[1] == "assets"


def test_the_deploy_root_holds_no_data_files() -> None:
    offenders = [
        str(p.relative_to(REPO))
        for p in DASHBOARD.rglob("*")
        if p.is_file()
        and "__pycache__" not in p.parts
        and not _deploy_root_file_allowed(p.relative_to(DASHBOARD))
    ]
    assert offenders == []


@pytest.mark.parametrize(
    ("relative", "allowed"),
    [
        ("app.yaml", True),
        ("CLAUDE.md", True),
        ("explore/CLAUDE.md", False),  # explore/ uploads whole
        ("explore/results.yaml", False),
        ("explore/data.json", False),
        ("explore/assets/style.css", True),
        ("explore/assets/usa_110m.json", True),  # D121(i): the map's outlines
        ("explore/assets/usa_50m.json", False),
        ("explore/assets/usa_110m.geojson", False),
        ("explore/assets/x/usa_110m.json", False),
        ("explore/assets/data.json", False),
        ("explore/usa_110m.json", False),
        ("explore/pages/extra.css", False),
        ("explore/pages/home.py", True),
        ("snapshot.sqlite", False),
    ],
)
def test_the_deploy_root_allow_list(relative: str, allowed: bool) -> None:
    assert _deploy_root_file_allowed(Path(relative)) is allowed


def test_only_chart_config_names_topojson_url() -> None:
    """``topojsonURL`` is set once, as a key of the ``CHART_CONFIG`` literal in
    ``explore/charts.py``, and named nowhere else under ``explore/`` (D121(i)): no other
    module, no keyword argument, and no script asset (Dash serves ``assets/*.js``).

    A tripwire, not the guarantee. No figure carries its own config because
    ``charts.figure_problems`` refuses a figure with a ``config`` key, pinned by
    ``TestColorAllowlist.test_a_figure_that_is_not_a_plain_chart_figure_fails`` (its
    ``{"data": [], "config": {}}`` case); and the one config a graph receives is the one
    the mount callback puts in (``charts._GRAPH_JSON``'s ``props``), pinned by
    ``TestMountCallback.test_its_text_returns_dccs_own_graph_with_the_shared_config_hidden``
    and ``TestMountCallback.test_no_runtime_module_builds_a_graph``, with the config's
    value pinned by ``TestTemplate.test_the_config`` (all in test_dashboard_charts.py).
    This catches a second spelling of the key in code; a key built at run time would
    pass it.
    """
    charts = PACKAGE / "charts.py"
    elsewhere = [
        str(p.relative_to(REPO))
        for p in [*RUNTIME_MODULES, *PACKAGE.rglob("*.js")]
        if p != charts and "topojsonURL" in p.read_text(encoding="utf-8")
    ]
    assert elsewhere == []
    tree = ast.parse(charts.read_text(encoding="utf-8"))
    as_key = [
        target.id
        for node in ast.walk(tree)
        if isinstance(node, ast.AnnAssign | ast.Assign) and isinstance(node.value, ast.Dict)
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Name)
        and any(
            isinstance(k, ast.Constant) and k.value == "topojsonURL"
            for k in node.value.keys
        )
    ]
    strings = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "topojsonURL" in node.value
    ]
    keywords = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.keyword) and node.arg == "topojsonURL"
    ]
    assert as_key == ["CHART_CONFIG"]
    assert len(strings) == 1
    assert keywords == []


@pytest.mark.parametrize("path", RUNTIME_MODULES, ids=lambda p: str(p.relative_to(REPO)))
def test_only_api_names_the_keep_warm_path(path: Path) -> None:
    """``/health`` is the refresher's ping and nothing else's (D076): no other runtime
    module names it, by literal or by ``api.HEALTH_PATH``. Who may call the ping is the
    next guard's rule."""
    text = path.read_text(encoding="utf-8")
    named = "/health" in text or "HEALTH_PATH" in text
    assert named is (path == PACKAGE / "api.py")


def _ping_references(tree: ast.AST) -> list[str]:
    """Where a module refers to ``_ping``, as the enclosing ``Class.function`` name.

    A call, a bare reference (``f = client._ping``) and a ``getattr`` string all count,
    so none of them can refer to the ping outside ``Client._cycle``.
    """
    found: list[str] = []

    def visit(node: ast.AST, scope: tuple[str, ...]) -> None:
        for child in ast.iter_child_nodes(node):
            inner = scope
            if isinstance(child, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                inner = (*scope, child.name)
            if (
                (isinstance(child, ast.Attribute) and child.attr == "_ping")
                or (isinstance(child, ast.Name) and child.id == "_ping")
                or (isinstance(child, ast.Constant) and child.value == "_ping")
            ):
                found.append(".".join(scope) or "<module>")
            visit(child, inner)

    visit(tree, ())
    return found


@pytest.mark.parametrize("path", RUNTIME_MODULES, ids=lambda p: str(p.relative_to(REPO)))
def test_only_the_refresher_cycle_calls_the_ping(path: Path) -> None:
    """``Client._cycle`` is the one place any runtime module refers to the ping (D076).

    Who calls ``_cycle`` is not checked here; ``TestKeepWarm`` checks that warmup and a
    visitor's miss never ping."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    expected = ["Client._cycle"] if path == PACKAGE / "api.py" else []
    assert _ping_references(tree) == expected


@pytest.mark.parametrize(
    ("source", "found"),
    [
        ("class Client:\n    def _cycle(self):\n        self._ping()\n", ["Client._cycle"]),
        ("class Client:\n    def _ping(self):\n        pass\n", []),
        ("class Client:\n    def _ping_due(self):\n        self._ping_due()\n", []),
        ("def hook():\n    api.CLIENT._ping()\n", ["hook"]),
        ("class View:\n    def get(self):\n        f = c._ping\n", ["View.get"]),
        ("def hook():\n    getattr(api.CLIENT, '_ping')()\n", ["hook"]),
    ],
)
def test_the_ping_call_site_rule_finds_what_it_should(
    source: str, found: list[str]
) -> None:
    """Non-vacuity of the call-site guard, rule by rule."""
    assert _ping_references(ast.parse(source)) == found


def _decode_body_references(tree: ast.AST) -> list[str]:
    """Where a module refers to ``_decode_body``, as the enclosing function's name.

    A call, a bare reference (``f = api._decode_body``), a ``getattr`` string and an
    imported name all count, so none of them can reach the decoder outside ``fetch``.
    """
    found: list[str] = []

    def visit(node: ast.AST, scope: tuple[str, ...]) -> None:
        for child in ast.iter_child_nodes(node):
            inner = scope
            if isinstance(child, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                inner = (*scope, child.name)
            if (
                (isinstance(child, ast.Attribute) and child.attr == DECODER)
                or (isinstance(child, ast.Name) and child.id == DECODER)
                or (isinstance(child, ast.Constant) and child.value == DECODER)
                or (isinstance(child, ast.alias) and DECODER in (child.name, child.asname))
            ):
                found.append(".".join(scope) or "<module>")
            visit(child, inner)

    visit(tree, ())
    return found


@pytest.mark.parametrize("path", RUNTIME_MODULES, ids=lambda p: str(p.relative_to(REPO)))
def test_only_fetch_calls_the_decoder(path: Path) -> None:
    """``fetch`` is the one place any runtime module refers to ``_decode_body`` (#494,
    D125), so every decoded body has passed the chokepoint's bounded read."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    expected = ["fetch"] if path == CHOKEPOINT else []
    assert _decode_body_references(tree) == expected


@pytest.mark.parametrize(
    ("source", "found"),
    [
        ("def fetch():\n    _decode_body(p, b, e)\n", ["fetch"]),
        ("def _decode_body(p, b, e):\n    pass\n", []),
        (
            "from explore.api import _decode_body\n\n"
            "def layout():\n    _decode_body(p, b, e)\n",
            ["<module>", "layout"],
        ),
        ("from explore import api\n\ndef layout():\n    api._decode_body(p)\n", ["layout"]),
        ("def hook():\n    f = api._decode_body\n", ["hook"]),
        ("def hook():\n    getattr(api, '_decode_body')(p, b, e)\n", ["hook"]),
        (
            "def fetch():\n    _decode_body(p, b, e)\n\n"
            "def other():\n    _decode_body(p, b, e)\n",
            ["fetch", "other"],
        ),
    ],
)
def test_the_decoder_call_site_rule_finds_what_it_should(
    source: str, found: list[str]
) -> None:
    """Non-vacuity of the decoder's call-site guard, rule by rule."""
    assert _decode_body_references(ast.parse(source)) == found


@pytest.mark.parametrize("path", RUNTIME_MODULES, ids=lambda p: str(p.relative_to(REPO)))
def test_no_runtime_module_names_the_test_fixtures(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert "fixtures" not in text
    assert "tests/" not in text


# --- deploy configuration ------------------------------------------------------------------


def test_app_yaml_is_exactly_the_pinned_configuration() -> None:
    """Every setting, including the whole entrypoint and the absence of env_variables.

    One F1, pinned (D071(b)); warmup; one gunicorn worker, so one process and one cache
    (D071(d)), with the thread count #277's load test measured; the least-privilege
    runtime account (#283). A change here is a change to what was measured and reviewed.
    """
    config = yaml.safe_load((DASHBOARD / "app.yaml").read_text(encoding="utf-8"))
    assert config == {
        "runtime": "python314",
        "instance_class": "F1",
        "service_account": "explore-run@uspv-explore.iam.gserviceaccount.com",
        "entrypoint": (
            "gunicorn -b :$PORT -w 1 --threads 8 --timeout 60 explore.app:server"
        ),
        "inbound_services": ["warmup"],
        "automatic_scaling": {"min_instances": 1, "max_instances": 1},
    }


def test_gcloudignore_uploads_only_the_runtime() -> None:
    lines = [
        ln.strip()
        for ln in (DASHBOARD / ".gcloudignore").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    assert lines == [
        "/*",
        "!/app.yaml",
        "!/requirements.txt",
        "!/explore/",
        "/explore/**/__pycache__/",
    ]


def _groups() -> dict[str, list[str]]:
    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    groups = data["dependency-groups"]
    assert isinstance(groups, dict)
    return groups


def test_the_api_image_does_not_gain_dash() -> None:
    """D033: the serve group is the API container's whole closure."""
    serve = " ".join(_groups()["serve"]).lower()
    assert "dash" not in serve
    assert "gunicorn" not in serve


#: The export the deploy workflow must run: the dashboard group only, without the
#: project itself (so the deployed runtime has no usvote to import).
EXPORT_ARGV = [
    "uv",
    "export",
    "--frozen",
    "--only-group",
    "dashboard",
    "--no-emit-project",
    "-o",
    "dashboard/requirements.txt",
]


def _workflow_export_argv() -> list[str]:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    commands = [
        step["run"]
        for step in workflow["jobs"]["deploy"]["steps"]
        if "uv export" in step.get("run", "")
    ]
    assert len(commands) == 1, "expected exactly one uv export in the deploy workflow"
    joined = commands[0].replace("\\\n", " ")
    line = next(ln for ln in joined.splitlines() if "uv export" in ln)
    return shlex.split(line)


def test_the_workflow_exports_exactly_the_dashboard_group() -> None:
    assert _workflow_export_argv() == EXPORT_ARGV


def test_the_dashboard_export_cannot_install_usvote(tmp_path: Path) -> None:
    """Runs the workflow's own export command (into a temp file) and reads the result."""
    argv = [*_workflow_export_argv()[:-1], str(tmp_path / "requirements.txt")]
    result = subprocess.run(argv, capture_output=True, text=True, cwd=REPO, timeout=120)
    assert result.returncode == 0, result.stderr
    requirements = [
        ln.strip()
        for ln in (tmp_path / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith(("#", "--hash"))
    ]
    names = {ln.split("==")[0].split(" ")[0].lower() for ln in requirements}
    assert {"dash", "flask-compress", "gunicorn"} <= names
    assert "usvote" not in names
    assert not {"pandas", "geopandas", "psycopg2-binary", "fastapi"} & names
    assert not [ln for ln in requirements if ln.startswith(("-e", "."))]


def _link_out(tmp_path: Path, root: Path) -> Path:
    """A ``.py`` name inside ``root`` that is a symlink to a data file outside it."""
    target = tmp_path / "outside" / "data.json"
    target.parent.mkdir()
    target.write_text("{}", encoding="utf-8")
    root.mkdir()
    link = root / "pkg.py"
    link.symlink_to(target)
    return link


@pytest.mark.parametrize("key", ["stdlib", "platstdlib", "purelib", "platlib"])
def test_the_library_roots_carry_the_configured_form(key: str) -> None:
    """A root that itself sits behind a symlink matches the names imports write."""
    configured = sysconfig.get_paths()[key]
    assert Path(os.path.abspath(configured)) in LIBRARY_ROOTS
    assert Path(os.path.realpath(configured)) in LIBRARY_ROOTS


def test_a_symlink_under_a_library_root_is_accepted_as_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A store-symlinked site-packages entry (uv's symlink mode, Nix) is allowed."""
    root = tmp_path / "site-packages"
    link = _link_out(tmp_path, root)
    monkeypatch.setattr(sys.modules[__name__], "LIBRARY_ROOTS", (*LIBRARY_ROOTS, root))
    assert _open_violation(str(link)) is False
    assert _open_violation(str(link.resolve())) is True  # the target itself is not


def test_a_symlink_out_of_the_package_is_a_violation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the library roots accept a name as written; ``explore/`` does not."""
    package = tmp_path / "explore"
    link = _link_out(tmp_path, package)
    monkeypatch.setattr(sys.modules[__name__], "PACKAGE", package)
    assert _open_violation(str(link)) is True


#: What a static page's module (``app.is_static_page``, #505) may not name: a way to
#: the API client, or a callback. The static branch of the runs above proves only that
#: its layout renders offline; this is what keeps a callback, or a read inside a layout
#: ``try``, from reaching the API from such a page (the architect, at #505's plan gate).
_STATIC_PAGE_BANNED_NAMES = frozenset(
    {"CLIENT", "callback", "clientside_callback", "__import__", "import_module"}
)


def static_page_source_problems(source: str) -> list[str]:
    """Each reach for ``explore.api`` or a callback in ``source``, by line."""
    problems = []
    for node in ast.walk(ast.parse(source)):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "explore.api" or alias.name.startswith("explore.api."):
                    problems.append(f"{line}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = {alias.name for alias in node.names}
            # A banned name imported under any alias (``callback as cb``).
            for name in sorted(names & _STATIC_PAGE_BANNED_NAMES):
                problems.append(f"{line}: from {module} import {name}")
            if module in ("explore.api", "api") or module.startswith("explore.api."):
                problems.append(f"{line}: from {module} import")
            elif module in ("explore", "") and "api" in names:
                problems.append(f"{line}: from {'.' * node.level}{module} import api")
        elif isinstance(node, ast.Attribute):
            if node.attr in _STATIC_PAGE_BANNED_NAMES:
                problems.append(f"{line}: .{node.attr}")
            elif node.attr == "api":
                problems.append(f"{line}: .api")
        elif isinstance(node, ast.Name) and node.id in _STATIC_PAGE_BANNED_NAMES:
            problems.append(f"{line}: {node.id}")
    return problems


STATIC_LINT_CASES = [
    ("from explore import api\n", True),
    ("from explore import components, api as a\n", True),
    ("import explore.api\n", True),
    ("import explore.api as a\n", True),
    ("from explore.api import CLIENT\n", True),
    ("from . import api\n", True),
    ("from .. import api\n", True),
    ("import explore\nexplore.api.CLIENT.view()\n", True),
    ("@dash.callback(1, 2)\ndef f(x):\n    return x\n", True),
    ("from dash import callback\n@callback(1, 2)\ndef f(x):\n    return x\n", True),
    ("app.clientside_callback('x', 1, 2)\n", True),
    ("importlib.import_module('explore.api')\n", True),
    ("from dash import callback as cb\n", True),
    ("from dash import clientside_callback as c\n", True),
    ("from importlib import import_module as im\n", True),
    ("__import__('explore.api')\n", True),
    ("from explore import components, labels\n", False),
    ("from explore.config import SITE_TITLE\n", False),
    ("html.P(labels.PRIVACY_LEDE)\n", False),
]


@pytest.mark.parametrize(("source", "caught"), STATIC_LINT_CASES)
def test_the_static_page_lint_catches_the_listed_ways(source: str, caught: bool) -> None:
    assert bool(static_page_source_problems(source)) is caught


def test_a_static_page_imports_no_api_and_registers_no_callback() -> None:
    """#505: every static page's module, read as source, names no way to the API and
    no callback; the runs above check only that its layout renders offline."""
    import dash

    import explore.app as appmod

    statics = [p for p in dash.page_registry.values() if appmod.is_static_page(p)]
    assert [p["module"] for p in statics] == ["pages.privacy"]
    for page in statics:
        path = PACKAGE / (page["module"].replace(".", "/") + ".py")
        assert static_page_source_problems(path.read_text(encoding="utf-8")) == [], path


#: The privacy page's layout replaced, before the runs drive it (#505): ``{body}`` is
#: the new layout's body, which may read ``api`` and ``_static_html``.
_STATIC_PATCH = """
from dash import html as _static_html


def _static_layout(**_query):
{body}


dash.page_registry["pages.privacy"]["layout"] = _static_layout
"""


def test_a_static_page_without_its_marker_offline_fails_the_refused_run() -> None:
    """Non-vacuity for the refused run's static branch (#505): a privacy page that
    renders no marker with the API refused fails it."""
    patch = _STATIC_PATCH.format(body="    return _static_html.P('nothing')")
    completed = _run(_refused_program(patch))
    assert completed.returncode != 0
    assert "AssertionError: ('/privacy', 'privacy-page')" in completed.stderr


def test_a_static_page_that_reads_the_api_fails_the_success_run() -> None:
    """Non-vacuity for the success run's static branch (#505): a privacy page that
    still renders its marker but makes a request fails on the request."""
    patch = _STATIC_PATCH.format(
        body=(
            "    try:\n"
            "        api.fetch(api.META_PATH)\n"
            "    except Exception:\n"
            "        pass\n"
            "    return _static_html.Div('x', id='privacy-page')"
        )
    )
    completed = _run(_success_program(patch))
    assert completed.returncode != 0
    assert "AssertionError: ('/privacy', ['/v1/meta'])" in completed.stderr


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"success": None}, "declares no success marker"),
        ({"validate": object()}, "declares a validate"),
        ({"query": str}, "declares a query parser"),
    ],
)
def test_the_static_page_check_refuses_a_page_out_of_contract(
    change: dict[str, Any], problem: str
) -> None:
    """#505: what app.py runs at import over the registry raises for a static page
    that breaks its contract, and passes the shipped registry."""
    import dash

    import explore.app as appmod

    appmod.check_static_pages(dash.page_registry)
    broken = {"x": {**dash.page_registry["pages.privacy"], **change, "module": "x"}}
    with pytest.raises(RuntimeError, match=rf"x: a static page \['{problem}'\] \(#505\)"):
        appmod.check_static_pages(broken)


def test_app_checks_the_static_pages_at_import() -> None:
    """#505: app.py calls the check on the page registry at module level, so a static
    page out of contract fails the import, not only this file's call."""
    tree = ast.parse((PACKAGE / "app.py").read_text(encoding="utf-8"))
    calls = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
    ]
    assert [ast.unparse(c) for c in calls if ast.unparse(c.func) == "check_static_pages"] == [
        "check_static_pages(dash.page_registry)"
    ]
