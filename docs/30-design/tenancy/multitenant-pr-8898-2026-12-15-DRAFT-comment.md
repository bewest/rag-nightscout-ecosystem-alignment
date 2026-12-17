<!-- DRAFT, not sent. Four #8898 comments, prepared 2026-12-15 to 2026-12-17 by the pile coordinator. Post comment 1 with the refreshed
     description (multitenant-pr-8898-2026-12-15-DRAFT-body.md). Comment 2 is posted when the dev merge is pushed; its
     bracketed figures come from the PILE-DEV-MERGE handoff. Supersedes the 2026-12-14 comment draft. -->

### Comment 1: the design and implementation phase is closed

This branch is at `79a96ca3a`, and the description now records the exit of the design and implementation phase.

- **Capacity at 3,000 tenants passed on this exact commit** (2026-12-14). All 79,122 accepted writes were stored, and
  0 of 131,795 requests failed. Clinical output stayed within its 120 s deadline through a rolling restart with the
  Vault pod deleted: evaluator max 1.4 s steady and 13.7 s during the restart. The two shutdown failures of the
  2026-12-10 run are gone with `e87db52b0`.
- **Full suite and single-site parity passed on this commit.** 0 failing across the single-site tiers and the
  multitenant corpus. Against `dev`, 111 of 114 corpus requests are identical; the 3 that differ are the one intended
  conversion (profile `mills`).
- **The design (eight component contracts, C1–C8) was ratified on 2026-12-15.** Each open item was closed or deferred,
  and the deferrals are listed under Limits in the description. One of them is new: no multi-day soak has passed on
  this candidate line. An earlier soak found two day-2 faults, which are fixed in deploy and checked by targeted drills.

What comes next: `dev` has moved with the 16.0.0 work and will be merged into this branch. After that, the single-site
pieces go through the 16.0.0 PRs wherever those PRs already carry them: the upload limits are merged (#8943, #8962),
and the data loader changes are open as #8945 and #8946. The remaining single-site pieces follow as small PRs, then
one multitenant PR. Multitenant is not required for 16.0.0; its target release is open, most likely the one after.
This PR stays as the reference and is closed with links when the series reaches the same tree.

### Comment 2 (after the dev merge is pushed)

Merged `dev` into this branch twice (`f3a36584d`, then `277835e75`), now at `321f9dcb6`: 21 conflicts in all. Where `dev`
and this branch fixed the same thing (upload limits, query limits, socket permission checks), `dev`'s version is kept
and the multitenant code fitted to it. Three small fits follow from that:

- the read-only refusal from #8954 reads one record with an explicit sort, so the PostgreSQL storage accepts it; the
  same two-line change will be proposed for `dev`;
- multitenant `/api/v2/ddata/at` withholds the same collections a single site does;
- the request-shape test from #8968 checks the refusal (400, the field named, nothing stored) rather than its wording,
  because this branch's field contract answers first with its own message. That message change is listed with the other
  single-site changes in the description.

Repeated on `321f9dcb6`: single-site suite 0 failing, multitenant corpus 1,131 passing and 0 failing, single-site
differential against `dev` 111 of 114 identical (the known profile `mills` conversion), and a 20-tenant kind run
passing every capacity gate. Multitenant images now need Node 24.24.0 or later, the floor `dev` enforces since #8934. The
3,000-tenant confirm runs once, on the final series.

### Comment 3 (after the second dev merge is pushed)

Merged `dev` again (`04b9e2cf4`), now at `d523441da`. As before, `dev`'s behaviour is kept wherever both sides touched
the same thing, and the multitenant code is fitted to it:

- **Alarms and acks follow #8976 in multitenant too.** A snooze covers its level, group and direction, so acking a high
  no longer silences a low. An ack must match the active alarm and stays within that alarm's snooze choices. An urgent
  ack extends the same direction's warning snooze. A refused ack answers the sender, so the dashboard shows its
  "Snoozed on this device only" warning, and a replaced alarm is cleared before the new one sounds. Multitenant stores the direction with each snooze, and alarm state
  saved in the earlier shape is reset once on upgrade. The shared MongoDB snoozes of `ALARM_SNOOZE_SHARING` do not
  apply to multitenant, which already shares acks across a tenant's processes through PostgreSQL.
- **The data loader from #8945 is used unchanged.** The multitenant evaluator now gives it copies of the few records it
  writes to.
- **A failed bulk DELETE reaches the final error handler as `dev` does**, and answers 500 in both modes.
- **API v3 settings reads follow `dev`'s stricter default** (admin permission), in both modes.

Repeated on `88fb008da`: single-site suite 0 failing, multitenant corpus 1,131 passing and 0 failing, single-site
differential against `dev` 111 of 114 identical (the known profile `mills` conversion), and the 20-tenant kind run
passing every capacity gate. An independent review of the alarm port then found four differences from the single-site
behaviour; they are fixed in `6c3dedc20..d523441da` (multitenant files only, each with a test that failed first), and
the multitenant corpus passed again: 1,131 passing, 0 failing.

### Comment 4: the single-site series is open

The single-site parts of this branch are now open as stacked draft PRs, all based on `dev` at `7c1ba8c08`. Review and
merge from the bottom; each PR passes the full suite on its own head.

| PR | what | base | what a single site notices |
|---|---|---|---|
| #8989 | Move the socket write handlers and settings parsing into their own modules | `dev` | nothing |
| #8990 | Test runner: per-file isolated MongoDB databases, `--grep`, stdin file lists, committed site shapes | `dev` | nothing (tests only) |
| #8991 | One clinical field contract for writes on API v1, API v3 and the socket | #8989 | the write changes listed in its description |
| #8992 | Storage through one port interface, with the MongoDB adapter chosen at boot | #8991 | nothing |
| #8993 | Optional OIDC sign-in for a single site (`ENABLE=oidc`) | #8992 | nothing with OIDC off; sign-in with a provider when on |

#8989 and #8990 are independent and small, so they are the place to start. Against `dev`, the single-site differential
is identical for #8989 and #8990 (114 of 114 requests); #8991, #8992 and #8993 differ only in the profile `mills`
conversion #8991 describes. The OIDC sign-in client loads as its own chunk only on sites that enable it, and the page
bundle stays inside `dev`'s budget with OIDC off.

Pieces that `dev` already carries left the series: the data loader and treatment glucose fit (#8940, #8945, #8946), the upload body limit and
JSON parser (#8943, #8944), and the small v1 fixes and backend rules (#8941, #8942, #8954, #8960). What remains here and
in no PR above is the multitenant code itself. It follows as one PR on top of #8993, reviewed commit by commit; its
files are new and run only under a multitenant `serve` role. This PR stays open as the reference until that PR and the
series reach the same tree.

---

## Comment 5 (DRAFT, not sent): pile head `5ecaf4c61` and the multitenant PR

This branch moved from `d523441da` to `5ecaf4c61`. What changed, all multitenant unless it says otherwise:

- **One tenant-resolution rule in every role.** The request's `Host` selects the tenant among every name it registered;
  forwarded or selector headers never select. From a peer listed in `TRUST_PROXY` a forwarded host may only confirm the
  same tenant (another tenant is refused); from any other peer they are refused. The two resolution modes and their
  switch are gone, and a tenant may register any number of names.
- **`TRUST_PROXY` is the one peer list and is required.** It uses the single-site rules (`lib/server/client-ip.js`,
  unchanged); api, realtime and tenant-admin refuse to start without it (`false` means nothing sits in front).
- **Realtime origin check is `dev`'s own** `lib/server/socket-origin.js`, called with `TRUST_PROXY`, so a browser behind
  a TLS-terminating proxy connects exactly as on a single site.
- **Alarms** follow `dev`'s per-direction model; one evaluation's notifications are retried in the order they were
  emitted.
- **OIDC:** one document per session, the sign-in client as its own chunk, fixes from review.
- **Single site:** none in behaviour. The page bundle is 424,663 gzip bytes against the 426,000 budget; isolated test
  mode needs only MongoDB.

Measured on the head: `test:multitenant` 1,139 passing, 0 failing; `test:unit` 0 failing; a two-hop proxy lab (TLS
terminator, hostname lookup, the deployment's edge) passes REST, polling and websocket on every route, with a red
control when the roles do not trust the edge.

**The multitenant PR** is open as #&lt;PR-MT&gt; on top of #8993 (it also carries #8990 as a merge that empties once
#8990 lands). Seven commits, each with a "read first" list. Against this branch it differs in 91 files, every one
explained: planned deletions of retired code, local cleanups, and the slice text it keeps.
