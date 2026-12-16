<!-- DRAFT, not sent. Three #8898 comments, prepared 2026-12-15 and 2026-12-16 by the pile coordinator. Post comment 1 with the refreshed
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
