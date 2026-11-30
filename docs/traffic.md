# Traffic records: retention, export and cost

Request logs are the project's only record of traffic to the dashboard and the API. This
runbook says how long each record is kept, how to export it, and how to keep the cost of
keeping it in check (§1–§5, #502). It then says what each source counts and cannot see
(§6), how to recognize the project's own traffic (§7), the queries that read a window (§8),
and whether API callers can be identified at all (§9) (§6–§9, #503). §10 is the
dashboard's analytics: how Umami counts it since #506 added the tag (D128), and how to
read it (#504, #506).

**Never commit an export.** Request logs carry client IP addresses. Exports live on the
owner's machine (or a private bucket), never in this public repo, and nothing per-visitor
is quoted here: aggregates only.

## 1. Where the records are

| Source | Project / account | Log | Retention |
|---|---|---|---|
| Dashboard requests (App Engine) | GCP `uspv-explore` | `appengine.googleapis.com/request_log` in the `_Default` bucket | 365 days (from 2026-11-22; was 30) |
| API origin requests (Cloud Run `usvote-api`) | GCP `uspv-api` | `run.googleapis.com/requests` in the `_Default` bucket | 365 days (from 2026-11-22; was 30) |
| API edge (`usvote-api-proxy` Worker, zone analytics) | Cloudflare, Workers Free | HTTP requests log, Workers Logs and analytics views (§6.3) | 30 days for the HTTP requests log, Zone Analytics and Worker metrics; 7 days for Workers Logs (Observability Free, §4) |
| Google Search (the apex's Domain property) | Google Search Console | Performance, Pages, Sitemaps reports | about 16 months for Performance |

The `_Required` bucket in each project (audit logs only, 400 days, free) is unchanged.

## 2. Retention in GCP

Read the current setting:

```
for p in uspv-explore uspv-api; do
  gcloud logging buckets list --project "$p" \
    --format='table(name.basename(),retentionDays,lifecycleState)'
done
```

Read on 2026-11-22, before the change (both projects identical):

```
LOCATION   RETENTION_DAYS  LIFECYCLE_STATE
_Default   30              ACTIVE
_Required  400             ACTIVE
```

Changed the same day:

```
for p in uspv-explore uspv-api; do
  gcloud logging buckets update _Default --location=global \
    --retention-days=365 --project "$p"
done
```

Read back afterward: `retentionDays: 365` in both.

**Cost.** Cloud Logging bills ingestion past a free 50 GiB per project per month
($0.50/GiB after that), and storage kept past 30 days at $0.01/GiB per month
([pricing](https://cloud.google.com/products/observability/pricing)). It is billed through
the GCP billing account both projects already use, as Cloud Logging line items beside
Cloud Run and App Engine. At 2026-11-22, month-to-date ingestion was about 28 MB
(`uspv-explore`) and 30 MB (`uspv-api`), so a full year of retention costs well under
$0.01 a month. The cost scales with traffic: at 100 times today's traffic, a year comes to
roughly 60 GiB across both projects (about $0.60 a month); at 1,000 times, about $6 a
month, and ingestion passes the free tier. §5 says when to act.

## 3. Exporting the request logs

Run this before any change that could shorten retention, and whenever a snapshot of the
current window is wanted. It writes gzipped newline-delimited JSON, oldest first, to a
dated folder outside the repo:

```
D=~/Documents/Projects/data/usvote-request-logs/$(date -u +%F)
mkdir -p "$D" && chmod 700 "$(dirname "$D")"
gcloud logging read \
  'logName="projects/uspv-explore/logs/appengine.googleapis.com%2Frequest_log"' \
  --project uspv-explore --freshness=400d --order=asc --format=json \
  | jq -c '.[]' | gzip -9 > "$D/explore_request_log.ndjson.gz"
gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="usvote-api"
   AND logName="projects/uspv-api/logs/run.googleapis.com%2Frequests"' \
  --project uspv-api --freshness=400d --order=asc --format=json \
  | jq -c '.[]' | gzip -9 > "$D/api_requests.ndjson.gz"
chmod 600 "$D"/*
```

The first export (2026-11-22) held everything both projects still had: 10,450 dashboard
entries and 21,325 API entries, from 2026-10-24 to 2026-11-23 UTC. Nothing older remained.
One dashboard visit writes several entries (the page, its callbacks), so entries are not
visits; §6 says what each source counts.

**A later export** starts where the earlier one ends: add
`AND timestamp>="<the earlier export's last timestamp, UTC>"` to each filter. Exports may
overlap, at that boundary entry or by more; §8's queries drop repeated entries by their
`insertId`, so an overlap never counts twice. The second export (2026-11-28) started at
2026-11-23T00:00Z, before the first one's end (it ran at about 01:53 UTC on 2026-11-23),
so the two share the entries from 2026-11-23 00:00 to 01:50 UTC; nothing between them is
missing.

## 4. Cloudflare

The account is on **Workers Free**, so from 2026-12-01 it stays on **Observability Free**:
no charges, 0.5 GB of Workers Logs ingested per day, seven days' retention. When the daily
limit is reached, ingestion pauses until it resets, so a large spike can leave Worker logs
missing for the rest of that day. The GCP logs still record every request that reaches the
origin; requests the Worker answers from its cache never reach it.

The free plan's history is short, so the owner captures the zone's analytics and the
`usvote-api-proxy` Worker's metrics views (CSV or screenshot, kept privately) when a record
of them is wanted. §6.3 records which views exist and their retention.

## 5. Periodic size check

**When:** on the first of each month, and after any marketing push.

**Read:** the stored and ingested bytes for each project, from Cloud Monitoring.
`bytes_stored` is what the retention charge is billed on: logs kept past 30 days. It has
no data until the first entries pass 30 days under the new setting.

```
T=$(gcloud auth print-access-token)
END=$(date -u +%FT%TZ); START=$(date -u -d '-1 day' +%FT%TZ)
for p in uspv-explore uspv-api; do
  for m in monthly_bytes_ingested bytes_stored; do
    v=$(curl -s -G -H "Authorization: Bearer $T" \
      "https://monitoring.googleapis.com/v3/projects/$p/timeSeries" \
      --data-urlencode "filter=metric.type=\"logging.googleapis.com/billing/$m\"" \
      --data-urlencode "interval.startTime=$START" \
      --data-urlencode "interval.endTime=$END" \
      | jq -r '[.timeSeries[]?.points[0].value
                | (.int64Value // .doubleValue) | tonumber] | add // "no data"')
    echo "$p $m: $v"
  done
done
```

**Act** when either project's logging cost would pass **$3 a month**: `bytes_stored` above
300 GiB, or `monthly_bytes_ingested` heading past the 50 GiB free tier. The API's budget
kill-switch ([`deploy-cloud-run.md` §9](deploy-cloud-run.md)) pauses the API at $5 a month
of total project cost, logging included, so act well before that.

**How:** export first (§3), then shorten retention with the §2 `update` command and a
smaller `--retention-days`. Shortening deletes the older entries after a seven-day grace
period, during which extending retention again restores them.

## 6. What each source counts

### 6.1 Dashboard: App Engine `request_log` (`uspv-explore`)

**Counts:** every request that reaches the app: document loads, Dash callbacks
(`POST /_dash-update-component`), script and font assets, App Engine's own `/_ah/warmup`
(one per instance start), and scanner probes, which are most of the 4xx.

**A landing** is a `GET` with status 200 for a page path, not an asset (§8.1 defines both).
Landings are counted per page template (`/state/<usps>`, `/election/<year>/states`, …).

**Client-side navigations do not appear with their own path.** The site navigation is Dash
Pages' `dcc.Link`: it changes the address bar in the browser and asks the server for the
new page's layout through a callback, so the request the log records is
`POST /_dash-update-component`, the same path for every page. The new page's path survives
only in that request's `referrer`: the browser sends the current page's address as the
Referer on same-origin requests, and the app sets no referrer policy that would trim it.
So the server log counts **landings, not pageviews**. Navigations can be recovered, as a
count, by ordering each visitor's callback referrers and counting the changes of path
(§8.3); every interaction on a page sends the same referrer, so a change of path is the
only sign of a navigation. **That count is an upper bound.** A visitor is an IP address and
user agent pair, so two tabs open on different pages, or two people on one network with the
same browser, interleave their referrers and every switch counts as a navigation. Landings
alone are the lower bound. Both export windows show pages in callback referrers that no
browser landed on, which is the navigation path at work.

**Cannot see:** who is a person. Many `Mozilla/…` user agents load `/` and never run a
callback: link previews, prefetchers and crawlers that present a browser user agent. A
visitor that ran at least one callback ran the app's JavaScript, which is the closest the
log comes to a person (§8.3 counts them). It also cannot tell the owner's own browsing from
anyone else's without an IP address (§7).

**Retention:** 365 days (§1). **Query:** §8.1 (landings), §8.3 (navigations).

### 6.2 API origin: Cloud Run request logs (`uspv-api`)

**Counts:** requests that reach the origin, which are **edge-cache misses only** for
`GET /v1`. The Worker answers cached `GET /v1` 200s from Cloudflare's edge for 30 days
(`s-maxage=2592000`, [`deploy-cloud-run.md` §7](deploy-cloud-run.md)). The cache is per
data center and keyed on the full URL, query string included, so the origin sees **at
least** the first request for each URL at each data center after a purge; it sees more when
Cloudflare evicts an entry early, and every request whose query string is new.
**Origin counts for `/v1` are a floor, not API use.** Paths outside `/v1` (`/`, `/docs`,
`/openapi.json`, `/health`) and every non-200 the Worker handles is never cached, so the
origin sees all of those that get past Cloudflare: requests the zone blocks first (the WAF
rate limit on `/v1`, [`deploy-cloud-run.md` §7](deploy-cloud-run.md), or its security
checks) never reach the Worker or the origin.

**Cannot see:** cached `/v1` reads, which are the normal case for a repeat caller. The
`referer` is logged when sent: the `/docs` page's own requests carry
`api.us-presidential-election-center.org`, and search arrivals carry a search engine's host.
A referer naming the apex is forged: the apex has no address record (§6.3), and every such
request in the exports was a failed scanner probe.

**Retention:** 365 days (§1). **Query:** §8.2.

### 6.3 API edge: Cloudflare (free plan)

Cloudflare sees **only the API host**. The dashboard's record is a DNS-only CNAME to App
Engine ([`deploy-dashboard.md`](deploy-dashboard.md), the custom-domain steps), so its
traffic never passes through Cloudflare. The apex has no address record yet, so it serves
nothing (#510 adds its redirect).

| View | Shows | Per endpoint? | Per user agent? | History |
|---|---|---|---|---|
| Zone Analytics (the zone's requests view) | requests, data transfer, visits, cache hit rate, status codes, cache status, top paths, countries, hosts, browsers, OS, device types, user agents | top paths, zone-wide | top user agents, zone-wide; not crossed with paths | 30 days |
| Worker `usvote-api-proxy` → Metrics | invocations, subrequests to the origin by status, errors, CPU and wall time, requests by data center | no | no | 30 days |
| HTTP requests log (Observability → Logs → HTTP requests) | one entry per request to the zone, cached or not: time, method, host, path, edge status, cache status, client IP, with further request and client fields | yes, per request | not checked: the client field group is where it would be | 30 days |
| Workers Logs (Observability) | the Worker's own log lines, of which the published Worker ([`deploy-cloud-run.md` §7](deploy-cloud-run.md)) writes none, plus each invocation's request if invocation logs are on (not checked) | only with invocation logs | only with invocation logs | 7 days (§4) |

Zone Analytics and the HTTP requests log also show client IPs. A capture of Zone Analytics
is kept privately (§4); neither is quoted here. **Query:** these are console views; there
is no query to save. A reading is a capture, taken when wanted (§4).

### 6.4 Google Search Console (Domain property)

The apex is verified as a **Domain property**, which covers every host under it, so the
dashboard and the API appear in one property, separated by page URL.

- **Performance** (search type Web): clicks, impressions, click-through rate and average
  position, by query, page, country, device and date; about 16 months of history, with a
  delay of a few days.
- **Indexing → Pages:** which URLs Google has indexed and why the others are not.
- **Indexing → Sitemaps:** the dashboard serves `/sitemap.xml` since #508; once the owner
  submits it (`docs/deploy-dashboard.md` §8, steps 5–7), the sitemap's status and how many
  of its URLs were discovered.

**Before #508**, Google found dashboard pages only by following links, so few were indexed.
**After the sitemap is submitted**, the Pages report should show its URLs being discovered, and
Performance gains impressions for pages beyond `/`. **Query:** console views, read by the
owner (search.google.com/search-console → the property → the report).

## 7. Our own traffic: exclusion filters

Each filter recognizes our traffic by a field in the log, never by an IP address.

| Filter | Recognized by | Where it shows |
|---|---|---|
| `own-agents` | user agent starting `usvote-`: `usvote-explore` (the dashboard's keep-warm `/health` ping and its `/v1` fills, `dashboard/explore/api.py`), `usvote-load-test` (`scripts/dashboard_load_test.py`), and one-off scripts not in the repo, seen in the logs as `usvote-density-check/1.0`, `usvote-dev-check`, `usvote-fixture-recorder` and others | dashboard and API |
| `canary` | user agent `curl/…`, inside a run of `api-canary.yml` (daily, scheduled 13:17 UTC, though GitHub often starts it late, so match the run's own start and end, §8.4) | dashboard and API |
| `deploy-smoke` | user agent `curl/…`, inside a run of `deploy.yml` or `deploy-dashboard.yml` (§8.4) | dashboard and API |
| `unattributed-curl` | user agent `curl/…` outside any workflow run: mostly the owner's and the loop's own checks, but a third-party caller using curl lands here too, so do not exclude it as ours without looking | dashboard and API |
| `cold-start-script` | user agent containing `HeadlessChrome`: `scripts/measure_dashboard_cold_start.py` and `scripts/probe_umami_tracking.py` (§10) drive headless Chromium with Playwright's default user agent. Headless crawlers share it, so this filter over-excludes | dashboard |
| `owner-browsing` | **not recognizable** in the logs without an IP address. Exclude it in analytics instead: Umami's own opt-out in each browser the owner uses (§10.4) | dashboard |
| `warmup` | path `/_ah/warmup`: App Engine starting an instance, not a request from outside | dashboard |

## 8. Reading a window: the queries

The queries run against an export (§3), offline. Save the definitions below once as
`~/Documents/Projects/data/usvote-request-logs/traffic.jq`, beside the exports and outside
the repo. Each query prints counts only; the ones that group by visitor hold the IP
address in memory and never print it. Set the window and the export folders first:

```
cd ~/Documents/Projects/data/usvote-request-logs
FROM=2026-10-01; TO=2026-11-23          # UTC dates; TO is exclusive
EX="2026-11-22 2026-11-28"              # the export folders that cover the window
```

```
def uaclass: (. // "") as $u
  | if $u == "" then "script"
    elif ($u | test("^usvote-"; "i")) then "own"
    elif ($u | test("^curl/"; "i")) then "curl"
    elif ($u | test("HeadlessChrome")) then "headless"
    elif ($u | test("bot|crawl|spider|slurp|facebookexternalhit|preview|ahrefs|semrush|petalbot|yandex|baidu|bytespider|gptbot|claude|ccbot|perplexity|amazonbot|applebot|censys|expanse|zgrab|scan|internet-measurement"; "i")) then "crawler"
    elif ($u | test("^(wget|python|go-http|okhttp|java|libwww|node|axios|httpx|aiohttp|undici|postman|php|ruby|reqwest|powershell)"; "i")) then "script"
    elif ($u | startswith("Mozilla/")) then "browser"
    else "other" end;
def bare: split("?")[0] | (rtrimstr("/") | if . == "" then "/" else . end);
def asset: test("^/(_dash-|_ah/|assets/|_favicon|_reload|static/)|[.](js|css|map|png|ico|svg|woff2?|txt|xml|json)$");
def page: bare
  | sub("^/election/[0-9]{4}"; "/election/<year>")
  | sub("^/state/[A-Za-z]{2}"; "/state/<usps>")
  | sub("^/candidate/[^/]+$"; "/candidate/<slug>");
def endpoint: bare
  | gsub("/[0-9]{4}(?=/|$)"; "/<year>")
  | sub("^/v1/states/[A-Za-z]{2}"; "/v1/states/<usps>")
  | sub("^/v1/candidates/[^/]+"; "/v1/candidates/<id>");
def landing: .protoPayload | .method == "GET" and .status == 200 and ((.resource | bare | asset) | not);
def tally: group_by(.) | map({(.[0]): length}) | add // {} | to_entries | sort_by(-.value) | from_entries;
def entries: [inputs] | unique_by(.insertId) | .[];
```

`entries` reads every export in `EX` and keeps one copy of each log entry, so overlapping
exports (§3) are safe. The user-agent classes are `browser`, `crawler` (including
scanners), `script`, `curl`, `headless` and `own`; §7 says which of them are ours.

### 8.1 Dashboard landings, by user-agent class and by page

```
for d in $EX; do zcat "$d/explore_request_log.ndjson.gz"; done \
| jq -n -L . --arg from "$FROM" --arg to "$TO" 'include "traffic";
  [entries | select(.timestamp >= $from and .timestamp < $to) | select(landing)
   | .protoPayload | {c: (.userAgent | uaclass), p: (.resource | page),
                      r: ((.referrer // "") | sub("^https?://"; "") | split("/")[0] // "(none)")}]
  | {landings_by_class: (map(.c) | tally),
     browser_landings_by_page: (map(select(.c == "browser") | .p) | tally),
     browser_landings_by_referrer_host: (map(select(.c == "browser") | .r) | tally)}'
```

### 8.2 API origin requests, by class, status and endpoint

```
for d in $EX; do zcat "$d/api_requests.ndjson.gz"; done \
| jq -n -L . --arg from "$FROM" --arg to "$TO" 'include "traffic";
  [entries | select(.timestamp >= $from and .timestamp < $to) | .httpRequest
   | {c: (.userAgent | uaclass), ua: .userAgent, s: .status,
      e: (.requestUrl | sub("^https?://[^/]+"; "") | endpoint),
      r: ((.referer // "") | sub("^https?://"; "") | split("/")[0] // "(none)")}]
  | {by_class: (map(.c) | tally), status: (map("\(.s / 100 | floor)xx") | tally),
     own_by_agent: (map(select(.c == "own") | .ua) | tally),
     served_by_endpoint: (map(select(.s < 400) | .e) | tally),
     served_v1_not_own_by_class: (map(select(.s < 400 and .c != "own" and (.e | startswith("/v1"))) | .c) | tally),
     referrer_host: (map(select(.r != "(none)") | .r) | tally)}'
```

### 8.3 Visitors that ran the app, and client-side navigations

A visitor here is one IP address and user agent pair, held in memory only. It ran the app
if it sent at least one callback; a navigation is a change of path in its callback
referrers (§6.1). Two tabs, or two people on one network with the same browser, share a
key, so `client_side_navigations` is an upper bound.

```
for d in $EX; do zcat "$d/explore_request_log.ndjson.gz"; done \
| jq -n -L . --arg from "$FROM" --arg to "$TO" 'include "traffic";
  [entries | select(.timestamp >= $from and .timestamp < $to) | .timestamp as $t | .protoPayload
   | select(.status == 200 and (.userAgent | uaclass) == "browser")
   | if .method == "GET" and ((.resource | bare | asset) | not)
     then {k: (.ip + "|" + .userAgent), t: $t, kind: "L", p: (.resource | bare)}
     elif .method == "POST" and (.resource | bare | endswith("_dash-update-component"))
          and ((.referrer // "") | test("^https://explore[.]"))
     then {k: (.ip + "|" + .userAgent), t: $t, kind: "C", p: (.referrer | sub("^https://[^/]+"; "") | bare)}
     else empty end]
  | group_by(.k) | map(sort_by(.t)) | map(select(any(.kind == "C"))) as $runners
  | ($runners | map(reduce .[] as $e ({cur: null, navs: []};
        if $e.kind == "L" or .cur == null then .cur = $e.p
        elif $e.p != .cur then .navs += [$e.p | page] | .cur = $e.p else . end) | .navs)
     | add // []) as $navs
  | {visitors_that_ran_the_app: ($runners | length),
     their_landings: ($runners | map(map(select(.kind == "L") | .p | page)) | add // [] | tally),
     client_side_navigations: ($navs | length), navigations_by_page: ($navs | tally)}'
```

### 8.4 Our curl traffic, by workflow run

`gh` lists each workflow's runs; a `curl/…` request inside a run (plus a minute either
side) belongs to it. Two limits: a re-run moves the run's `updatedAt` to the re-run's end,
so its window also takes in every curl in between; and a manual curl made while a run is
going is counted as the run's. Both can also count a curl that is not ours, the owner's or
a third party's, as the run's, so a run's bucket is not proof that every request in it is
ours.

```
for w in api-canary.yml deploy.yml deploy-dashboard.yml; do
  gh run list -R frederick-douglas-pearce/us-presidential-vote-analysis --workflow "$w" \
    --created ">=$FROM" --limit 400 --json createdAt,updatedAt \
    --jq ".[] | {w: \"$w\", from: .createdAt, to: .updatedAt}"
done | jq -s . > runs.json
for f in explore_request_log api_requests; do
  for d in $EX; do zcat "$d/$f.ndjson.gz"; done \
  | jq -n -c -L . --slurpfile runs runs.json --arg from "$FROM" --arg to "$TO" 'include "traffic";
    def secs: sub("[.][0-9]+"; "") | sub("Z$"; "") | . + "Z" | fromdate;
    ($runs[0] | map({w, a: ((.from | secs) - 60), b: ((.to | secs) + 60)})) as $r
    | [entries | select(.timestamp >= $from and .timestamp < $to)
       | select(((.protoPayload.userAgent // .httpRequest.userAgent) // "") | uaclass == "curl")
       | (.timestamp | secs) as $t
       | ([$r[] | select($t >= .a and $t <= .b) | .w] | first // "outside any run")]
    | tally'
done
```

**Live, without an export:** pipe `gcloud logging read` with the §3 filters (add
`AND timestamp>="<FROM>T00:00:00Z"`) and `--format=json | jq -c '.[]'` into the same `jq`
commands in place of the `zcat` loop.

## 9. Who calls the API

**Callers other than the dashboard and the canary can be identified only partly today.**

- **At the origin (§6.2):** a caller is visible by user-agent class and endpoint, but only
  for requests that missed the edge cache. A caller that reads routes someone else has
  already warmed at the same data center never reaches the origin, so the origin shows that
  callers exist, never how much they read. `/docs` and `/openapi.json` are never cached, so
  readers of the API's documentation are fully visible there, with search arrivals in the
  `referer`.
- **At the edge (§6.3):** Zone Analytics lists the zone's top user agents and top paths for
  30 days, separately, so a new caller shows up only once it is among the top entries, and
  never as "this agent read these routes". Worker metrics carry no path or user agent.
  Workers Logs hold no line the Worker writes (it writes none), and at most seven days of
  invocations if invocation logs are on. The **HTTP requests log** has one entry per
  request, cached or not, with its path and cache status, for 30 days: it is the one place
  a single cached read is visible, with its path (Zone Analytics shows cached reads only in
  aggregate), in the console only.

**What would make callers visible:** a record written at the edge for every request,
cached or not, that keeps the user agent's class, the endpoint template, the cache result
and the data center, and no IP address, kept longer than 30 days and readable by a query
rather than in the console. Options are a regular export from the HTTP requests log, if
the plan allows one (#511 checks), the Worker writing that line to Workers Logs with a
weekly export, or the Worker writing it to a store Cloudflare keeps longer. Choosing one,
and the report built on it, is the API usage report story (#511).

## 10. Dashboard analytics: Umami (#504)

The dashboard shares the blog's Umami Cloud website (owner decision, 2026-11-13, on #504).
#506 added the tag (D128); this section records how the tracker behaves on the dashboard and
how to read the dashboard's numbers (§10.6). The evidence comes from two sources. The first is the
tracker as served on 2026-11-28, US Pacific (`https://cloud.umami.is/script.js`,
`last-modified: Wed, 25 Nov 2026 16:08:24 GMT`). The second is
`scripts/probe_umami_tracking.py`, which loads that tracker into the live dashboard and
answers every request the tracker sends locally. The probe fetches the script from
`cloud.umami.is` as any visitor's browser does, but no send reaches Umami.

**The tracker's hosts.** It loads from `cloud.umami.is` and posts to
`https://gateway.umami.is/api/send` (its default when the tag sets no `data-host-url`). A
CSP, a test harness's routes and a privacy page all need both hosts. Both come from
`dashboard/explore/config.py` (`UMAMI_SCRIPT_HOST`, `UMAMI_COLLECT_HOST`): the tag is built
from them and the privacy page (`/privacy`, #505) names them.

### 10.1 Volume and the free plan

Umami counts **each pageview as one event, each custom event as one, and each event
property stored as one more** (umami.is/pricing, FAQ "How is usage measured?", read
2026-11-28). So an MVP event that carries one property costs two.

| | Events a month |
|---|---|
| Blog, last 30 days to 2026-11-28 (owner read) | 257 pageviews, 0 custom events |
| Dashboard, planning figure (#503: up to about 200 pageviews, one MVP event with one property per pageview) | up to about 600 |
| Dashboard, ceiling (#503: about 950 pageviews in a window of mostly the owner's own sessions, same event rate) | about 2,850 |
| **Combined** | about 860 (planning) to about 3,100 (ceiling), against 100,000 |

Headroom is about 97% at the ceiling before `filter-change` (below: about 78% with it). **Retention:** the Hobby plan keeps "6 month data
retention" (umami.is/pricing, read 2026-11-13 by #504 and again 2026-11-29 by #505); the
dashboard's privacy page states it.

**`filter-change` (#506's estimate).** The table above counts no `filter-change` events, which
the owner put in #506's event set (§10.3). No filter rate is measured yet: the first month's
Events report gives one. Each `filter-change` carries one property, so it costs two. At a
planning rate of two filter changes per pageview (about 400 a month, 800 events), the
dashboard comes to about 1,400 and the combined total to about 1,660, about 2% of the
allowance. At the ceiling, taking ten per pageview (about 9,500, 19,000 events), the
dashboard comes to about 21,850 and the combined total to about 22,100, about 22%. Either way
one website suffices (D128).

**Over the limit, the pricing page does not say what Hobby does** (read 2026-11-28). The
plan table's "Additional events" row shows a dash for Hobby, where Pro lists "$0.00003 per
event". The Hobby card reads "Up to 100K events per month". The FAQ says that over a plan's
allowance "additional events are billed at a per-event rate" and "Your data collection will
not be interrupted", and does not exclude Hobby. So it is **unresolved** whether Hobby stops
collecting or bills. At about 2% to 22% of the allowance (above) the question does not arise; ask Umami
before the combined count passes about 50,000 a month.

### 10.2 The dashboard alone in a report

Every pageview carries the page's `hostname`. The dashboard's is
`explore.us-presidential-election-center.org`; the blog's is
`frederick-douglas-pearce.github.io`. Each site's tag lists only its own host in
`data-domains`, so neither collects the other's pages, and the blog's tag needs no change.
No `data-tag` is needed.

**The query is the console's Hostname filter.** Reports filter by Hostname, "the domain
where the page was accessed" (docs.umami.is/docs/filters). In the console (owner-checked
2026-11-29): open the website, then **Filter → Fields → Other → Hostname**, operator
**Is**, and pick `explore.us-presidential-election-center.org` from the list. The list
appears to offer only hosts that have sent data (the dashboard's host, which has sent
nothing yet, is not in it), so expect it once the tag has sent its first pageview (#506's
post-deploy check). The
filter stays applied when switching between reports, for example from Overview to Events.
**The API is not available on Hobby**: the pricing page lists API access for Pro and
above, not Hobby (read 2026-11-28). After a move to Pro, the stats endpoints take the same
filter as a `hostname` query parameter
(docs.umami.is/docs/api-reference/get-website-stats).

### 10.3 Page changes and filter changes

The dashboard is a single-page app. After the first load, a header link (`dcc.Link`) and a
filter change (a page-local `dcc.Location` writing `search`) both change the URL with
`history.pushState` (Dash 4.5.0), and no page is fetched. The browser's Back and Forward
buttons change it without one. The tracker sees all three:

- it wraps `history.pushState` and `replaceState`;
- it listens for `popstate` (Back and Forward), comparing URLs without their `#` part;
- on a change that leaves a different URL, it sends a pageview 300 ms later, with the
  previous URL as the referrer.

The probe's visit: land on `/elections` with `utm_*` tags; header link to `/states` and back;
tick and untick the popular-vote filter; then Back three times (to `/elections?pv=1`, to
`/elections`, to `/states`). That visit has three page changes and four filter-only
changes.

| Tag | Pageviews sent | Landing's query |
|---|---|---|
| `data-domains` only (as the blog ships it) | 8: the landing, the three page changes, **and all four filter-only changes** | kept |
| plus `data-exclude-search="true"` | 4 | **dropped**, `utm_*` tags included |
| plus a `data-before-send` hook that drops a pageview whose path equals the previous pageview's | 4: the landing and the three page changes | kept |

**Owner decision (#504, 2026-11-28): the `before-send` hook.** A filter change is not a
page change, so it sends no pageview, and the landing keeps its query, so a tagged link
(#507) and a shared filtered view are still attributed. `data-exclude-search` is ruled out
because it strips the landing's query too. The probe's `__umamiPathChangeOnly` is the
reference hook; #506 ships it as the pageview branch of `__exploreBeforeSend`
(`app.ANALYTICS_HEAD_SCRIPT`), whose custom-event branch also cuts each event's address, and
a same-site referrer, to origin and path with no query or hash (D128(d)).

**With the hook, filter use leaves no record unless an event carries it. So `filter-change`
is in #506's event set (owner, 2026-11-29): the names of the filters that changed, never their settings.** As shipped
(D128), it comes from the analytics script's own `history.pushState`/`replaceState` wrapper,
not the hook: a write that keeps the path and changes an allow-listed key sends one
`filter-change`, so Back and Forward send none. That
answers #506's condition, which includes the event only if filter changes "are not already
pageviews": under the hook, they are not. D128 sets the event's property and when it fires,
and §10.1 its volume. A visit that lands and only filters has one pageview. How Umami reports
it is **not visible in what the tracker sends**: the probe's recorded payloads (§10.5) cannot
show a bounce or a visit time, which Umami computes. It is Umami's report to read after deploy
(D128's residual). The metric definitions (docs.umami.is/docs/metric-definitions, read 2026-11-29) say:

- **Visit time:** "Total time is only calculated for visitors that visit more than one
  page", but also "The difference between the first and last event timestamps per visit is
  summed into a duration time". A `filter-change` event is a timestamped event, so whether
  such a visit gets a duration is not settled by the docs.
- **Bounce:** "A bounce is defined when a visit has only 1 event." Upstream, umami-software/umami
  PR #4408 (merged 2026-07-29, #3614 remade for v3) counts a visit as a bounce when its
  custom events fall below a configurable `BOUNCE_THRESHOLD`, default 1. By that rule, a
  visit with one `filter-change` event is not a bounce. Its description calls the default
  "current behavior", and which rule Umami Cloud runs is not stated.

**Under a future CSP**, the tag needs `script-src https://cloud.umami.is` and
`connect-src https://gateway.umami.is`. The hook is an inline script, so its hash must be
computed from its own text, as for `THEME_HEAD_SCRIPT` in `dashboard/explore/app.py`:
`app.csp_hashes()` covers only Dash's own inline scripts.

### 10.4 Keeping our own traffic out

The tracker sends nothing when any of these holds (from its source):

- the page's host is not in `data-domains`;
- `localStorage` holds `umami.disabled`;
- `data-do-not-track="true"` is set and the browser asks not to be tracked.

| Who | How | Why that one |
|---|---|---|
| The owner's browsing | `localStorage.setItem('umami.disabled', 1)` in the console on the dashboard's host (docs.umami.is/docs/exclude-my-own-visits), once in each browser profile, and again after clearing that host's site data | the blog's method. Storage is per origin, so the blog's setting does not cover the dashboard, and **a private window is never covered**: review in a normal window |
| Tools that drive a browser over the live site: `scripts/a11y_audit.py` (#515) and `scripts/measure_dashboard_cold_start.py` | **set `umami.disabled` in an init script before the first navigation**, as the audit sets its theme key (`explore-theme`). The audit also reads the key back from each page and counts a run without it as an error | it works on a fresh context with empty storage, and it leaves the run unintercepted. The tracker script still downloads, as it does for a visitor, so the cold-start tool measures what a visitor gets. `data-domains` cannot help, because these tools run on the live host |
| A tool that does not time the page and cannot set storage | block the tracker's script request (a Playwright route on `cloud.umami.is` that aborts) | the fallback only. A route intercepts every request in the run, and the page then makes one request fewer than a visitor's, so it is **not** for the cold-start tool |
| A local or preview build | `data-domains` (the live host only) | as the blog does for its local audit |

The probe shows both methods send nothing, and it checks that the zero is the method's. In
the `opt-out` scenario the tracker loaded (`window.umami` defined) and sent nothing. In
`blocked-script` it never loaded. Headless loads would add up to about 400 pageviews a
month if not kept out (#503), so **the opt-out is required in each tool**, not optional. If
Umami ever renames the key, the tools would start counting with no error. The decision draft
on #506 asked two things of #506, both now answered. The probe's tagged mode re-runs its
`opt-out` scenario on the tagged page, which shows the key still works (§10.5). And
`test_the_cold_start_tool_opts_out` (`tests/unit/test_dashboard_analytics.py`) shows the
cold-start tool sets the key, exactly; #515's tool inherits the requirement (D128(e)).

**The probe keeps itself out differently**: it answers every send locally, and untagged it
refuses to run on a page that already ships a tag (§10.5). Its `opt-out` scenario sets the key only to
test the key.

### 10.5 Re-running the probe

```sh
uv run playwright install chromium                                   # once
uv run python scripts/probe_umami_tracking.py                        # all scenarios
uv run python scripts/probe_umami_tracking.py --scenario opt-out     # one
```

**Since #506 the live page ships its tag, so run tagged mode** (`--tagged`): it runs the page's
own tag and hook, injects nothing, and still answers every send locally. With
`--local-origin` it serves the canonical address from a local server, so the tag's
`data-domains` matches without touching the live site:

```sh
(cd dashboard && PYTHONPATH=.:.. uv run python -m tests.e2e.serve 8051) &
uv run python scripts/probe_umami_tracking.py --tagged --local-origin http://127.0.0.1:8051
```

**Recorded run, 2026-11-29** (#506's branch after code review round 1, the tracker as served
that day, exit 0):

| Scenario | Pageviews | Custom events | Notes |
|---|---|---|---|
| `tagged` | 4: the landing (query kept), `/states`, back to `/elections`, Back to `/states` | `filter-change` {`filter`: `pv`} on the tick and on the untick; `theme-choice` `dark`, then `auto`; `csv-download` {`table`: `states-history`}; `api-docs-link` | nothing for the two filter-only Back steps; every event's `url` was this site's origin and path, with no query or hash, and every event's referrer (all same-site, sent by the tracker as a path) a path with neither; the `api-docs-link` send arrived although the link navigates in the same tab |
| `opt-out` | 0 | 0 | tracker loaded |
| `blocked-script` | 0 | 0 | tracker never loaded |
| `other-host` | 0 | 0 | tracker loaded on the local origin itself (`127.0.0.1`), where the tag's `data-domains` does not match |

The API docs page's own requests after that link (Cloudflare's beacons on the API host) are
answered locally too and listed under `answered_off_site`, without failing the run.

It prints JSON, labeling each send with the step it arrived in, and exits nonzero if a
precondition fails or a request it did not expect appears. **Untagged, it refuses to run once
the page ships its own tag** (#506), because the injected tracker and the page's own would both
count, and the page's would send under the real website id. It checks twice:

- before any browser starts, one plain fetch of the landing HTML; it stops if the HTML
  carries `data-website-id`;
- in the browser, before injecting its own tag.

Until the second check runs, a tag the page added would have its requests routed like any
other, so none of its sends leaves the machine (its script download still does, as any
visitor's does). That holds even if the tag posts to the dashboard's own host: only
Dash's own `/_dash-` callbacks go through. Tagged mode (above) is the probe for the tagged
page.

### 10.6 Where the numbers are read

In the Umami Cloud console, on the website the blog and the dashboard share: apply the
Hostname filter for `explore.us-presidential-election-center.org` (§10.2), then:

- the **Overview** for pageviews and the pages they were on (the landing and each change of
  path);
- the **Events** report for the four custom events (`csv-download`, `theme-choice`,
  `api-docs-link`, `filter-change`; glossary *Custom event*) and their properties: which table,
  theme or filter;
- the Hostname list itself as the first check after a deploy: only the canonical host should
  appear for the dashboard, never an `appspot.com` host or `localhost` (#506's last criterion).

Hobby has no API (§10.2), so the numbers are read in the console only.
