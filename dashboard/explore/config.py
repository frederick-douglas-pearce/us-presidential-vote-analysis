"""The dashboard's fixed addresses. None is configurable, on purpose.

D070(b) and #277's acceptance criteria make the public API the dashboard's **only** data
input, through one base URL. Any override (an environment variable, an ``app.yaml``
setting, a dev flag) would be a second input, and a base URL supplied by configuration
is exactly what a source-text guard cannot see. So every value here is a constant, and
the tests pin them against independent literals rather than against this module.

The Umami constants (#506, D128) are the one source for the analytics tag's facts: the
tag, the privacy page's host names and the scripts' cross-check tests all read them.
"""

from __future__ import annotations

#: The public API host, behind Cloudflare. Never the Cloud Run origin (D070(b)), which
#: would also bypass the edge cache the dashboard relies on.
API_HOST = "api.us-presidential-election-center.org"

#: The only base every request is built on (``API_BASE + "/v1/..."``).
API_BASE = f"https://{API_HOST}"

#: Where the dashboard is served (D071(c)). The App Engine default host redirects here,
#: and every page's canonical link and ``og:url`` name it.
CANONICAL_HOST = "explore.us-presidential-election-center.org"

#: The site title, used for the browser tab and link previews.
SITE_TITLE = "Explore — US Presidential Election Center"


#: Where the Umami tracker script loads from (#506, D128). A reader's browser fetches
#: it; the server never does (D070(b) concerns the server's connections only).
UMAMI_SCRIPT_HOST = "cloud.umami.is"

#: Where the tracker sends its data: the served script's default when the tag sets no
#: ``data-host-url``, which ours never does (#504, ``docs/traffic.md`` §10).
UMAMI_COLLECT_HOST = "gateway.umami.is"

#: The tracker script itself.
UMAMI_SCRIPT_URL = f"https://{UMAMI_SCRIPT_HOST}/script.js"

#: The blog's Umami website, which the dashboard shares (#504; read from the blog's
#: published tag, 2026-11-29). Reports separate the two sites by hostname.
UMAMI_WEBSITE_ID = "62937af2-8c10-446c-b7d9-9429a0dd1bbe"

#: The ``localStorage`` key that stops the tracker sending from a browser (#504's
#: opt-out). ``labels.PRIVACY_OPT_OUT_CODE`` and the three browser scripts under
#: ``scripts/`` (the probe, the cold-start tool and the accessibility audit, #515) carry
#: their own copies, which the analytics unit tests' ``TestCopies`` cross-checks against
#: this one.
UMAMI_OPT_OUT_KEY = "umami.disabled"
