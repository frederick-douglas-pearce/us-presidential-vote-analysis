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
- the mechanics: lowercase values, the parameter order, and where the query goes;
- on LinkedIn, putting the tagged link in a comment rather than the post text;
- checking every link from the live post after it is published ("Verifying a tag landed").

## What links into the dashboard add

### A link inside one of the blog's own posts: `utm_source=blog`

A link from a post on the blog to the dashboard takes `utm_source=blog` and
`utm_medium=referral` (owner, 2026-11-13 and 2026-12-01). `referral` because the link sits in a
post that stays up and keeps sending readers, which is the blog's definition of a standing
placement; it is not social media. The `blog` value is in the blog's closed vocabulary table
(added in the same change as this page). `utm_campaign` is the slug of the post the link sits
in.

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

A one-to-one email is not a placement to an audience, and `newsletter` is not its source, so
it carries no tags.

### Link the page's current address

Link the dashboard page as it is now addressed, never an older form of it. The dashboard
answers some old links with a redirect to the page that now shows them:

- an election overview with a results-by-state filter, such as
  `/election/1960?candidate=harry-f-byrd`, redirects to `/election/1960/states?…`;
- a state history with a results filter, such as `/state/GA?candidate=…`, redirects to
  `/state/GA/elections?…`;
- `/elections?state=GA` redirects to `/state/GA`.

Each redirect rebuilds the address from the filters the target page reads, so **it drops the
UTM tags**, and the visit arrives unattributed (#690 tracks carrying them through). Copy the
link from the address bar after the page has loaded, then add the tags. Filters in the query
are fine beside the tags: a page reads its own keys and ignores the rest.

## Where the numbers are

In the Umami website shared with the blog, filtered by hostname
`explore.us-presidential-election-center.org` ([`traffic.md`](traffic.md) §10.2). The tags
arrive with the landing's pageview only: later page and filter changes in the same visit do
not repeat them (§10.3). Your own clicks are not recorded once the opt-out is set on the
dashboard's host (§10.4), so check a link from the address bar, as the blog's convention
says.

## Worked examples

A blog post linking one election's results by state, from the post
`how-many-times-has-anyone-organized-faithless-electors`:

```
https://explore.us-presidential-election-center.org/election/1960/states?candidate=harry-f-byrd&utm_source=blog&utm_medium=referral&utm_campaign=how-many-times-has-anyone-organized-faithless-electors
```

The same link in the comment under a LinkedIn post announcing that post:

```
https://explore.us-presidential-election-center.org/election/1960/states?candidate=harry-f-byrd&utm_source=linkedin&utm_medium=social&utm_campaign=how-many-times-has-anyone-organized-faithless-electors
```

## Links placed before this page: not retro-tagged

The one blog post that already links the dashboard,
`posts/2026-10-26-how-many-times-has-anyone-organized-faithless-electors.md`, keeps its
untagged link (owner, 2026-11-13), and so does the Medium piece
`social/published/2026-10-30-medium-222-votes-away.md`. This follows the blog's own rule:
editing a live link does not recover the clicks it already received. The cut-off is the date
this page merged. A draft not yet posted is not pre-convention: tag it before it goes out.

## Drafting with the `marketer` agent: two homes, one source of truth

The `marketer` agent is user-global and holds only a generic rule: apply the convention the
target site documents. So a delegation that may produce a link to the dashboard names both
files by path in its prompt: this page, and the blog's `doc/utm-conventions.md`.
[`tooling/CLAUDE.md`](../tooling/CLAUDE.md) states the same rule for this repo's publishing
work.
