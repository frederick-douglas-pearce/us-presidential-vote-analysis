# UTM tags on links into the dashboard

Every link to the dashboard, `https://explore.us-presidential-election-center.org`, that is
placed off-site (LinkedIn, X, dev.to, Medium, Reddit, a newsletter, a profile) or inside a blog
post carries UTM parameters, so the traffic it sends can be attributed. Tagging is a one-way
door: a link published untagged can never be attributed afterward.

The dashboard shares the blog's Umami website (#504, #506), so it uses the blog's taxonomy.
**The source of truth is the blog's
[`doc/utm-conventions.md`](https://github.com/frederick-douglas-pearce/frederick-douglas-pearce.github.io/blob/main/doc/utm-conventions.md).**
This page does not restate it. It records only what links into the dashboard add or need.

## What the blog's convention already settles

Read these in the blog's file, and follow them for dashboard links unchanged:

- the three required parameters, `utm_source`, `utm_medium` and `utm_campaign`, and the
  optional `utm_content`;
- the closed `utm_source` vocabulary and the two `utm_medium` values, `social` and `referral`;
- `utm_campaign` keyed on one post, never on a series;
- the mechanics: lowercase values and the parameter order (where the query goes differs for
  dashboard links: see below);
- on LinkedIn, putting the tagged link in a comment rather than the post text;
- checking every link from the live post after it is published ("Verifying a tag landed").

## What links into the dashboard add

### A link inside one of the blog's own posts: `utm_source=blog`

A link from a post on the blog to the dashboard takes `utm_source=blog` and
`utm_medium=social` (owner, 2026-11-13 and 2026-12-01): a link in a post is `social` under the
blog's convention, whatever the platform. `utm_campaign` is the slug of the post the link sits
in. The `blog` value, and the blog convention's note that links to the dashboard are tagged
too, are added by
[frederick-douglas-pearce.github.io#185](https://github.com/frederick-douglas-pearce/frederick-douglas-pearce.github.io/pull/185).

A link to the dashboard placed anywhere else takes the platform's own `utm_source` from the
blog's table, as a link to the blog would.

### `utm_campaign` when the link belongs to no post

`utm_campaign` is the slug of the blog post the link belongs to: the post it sits in, or the
post a social post announces. A placement tied to no blog post (a social post announcing a
dashboard feature, say) takes a fixed name instead, recorded in this table in the same change
that first uses it, as the blog does for its standing placements (owner, 2026-12-01):

| Placement | `utm_source` | `utm_medium` | `utm_campaign` |
| --------- | ------------ | ------------ | -------------- |

No such placement exists yet. Keep the name constant for the life of the placement.

### Where the query goes

The blog puts the query after a permalink's trailing slash. Dashboard addresses have no
trailing slash, so add none: the query follows the path directly (`/election/1960/states?…`),
and on a filtered view the tags follow the page's own filters (`?candidate=…&utm_source=…`).

### Link the page's current address

Link the dashboard page as it is now addressed, never an older form of it. The dashboard
answers some old links with a redirect to the page that now shows them:

- an election overview with a results-by-state filter, such as
  `/election/1960?candidate=harry-f-byrd`, redirects to `/election/1960/states?…`;
- a state history with a results filter, such as `/state/GA?candidate=…`, redirects to
  `/state/GA/elections?…`;
- `/elections?state=GA` redirects to `/state/GA`.

The first two redirects rebuild the query from the filters the target page reads; the third
sends no query at all. Either way **the redirect drops the UTM tags**, and the visit arrives
unattributed (#690 tracks carrying them through). Copy the
link from the address bar after the page has loaded, then add the tags. Filters in the query
are fine beside the tags: a page reads its own keys and ignores the rest.

## Where the numbers are

In the Umami website shared with the blog, filtered by hostname
`explore.us-presidential-election-center.org` ([`traffic.md`](traffic.md) §10.2). The tags
arrive with the landing's pageview only (see §10.3 for what a later page or filter change
sends). Your own clicks are not recorded once the opt-out is set on the
dashboard's host (§10.4), so check a link from the address bar, as the blog's convention
says.

## Worked examples

A blog post linking one election's results by state, from the post
`how-many-times-has-anyone-organized-faithless-electors`:

```
https://explore.us-presidential-election-center.org/election/1960/states?candidate=harry-f-byrd&utm_source=blog&utm_medium=social&utm_campaign=how-many-times-has-anyone-organized-faithless-electors
```

The same link in the comment under a LinkedIn post announcing that post:

```
https://explore.us-presidential-election-center.org/election/1960/states?candidate=harry-f-byrd&utm_source=linkedin&utm_medium=social&utm_campaign=how-many-times-has-anyone-organized-faithless-electors
```

## Links placed before this page: not retro-tagged

The one blog post that already links the dashboard,
`posts/2026-10-26-how-many-times-has-anyone-organized-faithless-electors.md`, keeps its
untagged link (owner, 2026-11-13), and so does the comment under its LinkedIn post (posted
2026-10-28), whose link uses an older address form that the dashboard redirects (owner,
2026-12-01). This follows the blog's own rule: editing a live link does not recover the clicks
it already received. The cut-off is the date
this page merged. A draft not yet posted is not pre-convention: tag it before it goes out.

## Drafting with the `marketer` agent: two homes, one source of truth

The `marketer` agent is user-global and holds only a generic rule: apply the convention the
target site documents. So a delegation that may produce a link to the dashboard names both
files in its prompt: this page (`docs/utm-links.md`), and the blog's convention by its full
address,
<https://github.com/frederick-douglas-pearce/frederick-douglas-pearce.github.io/blob/main/doc/utm-conventions.md>.
[`tooling/CLAUDE.md`](../tooling/CLAUDE.md) states the same rule for this repo's publishing
work.
