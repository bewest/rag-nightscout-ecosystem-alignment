<!-- DRAFT, not sent. Two #8898 comments, prepared 2026-12-15 by the pile coordinator. Post comment 1 with the refreshed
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

Merged `dev` (`[dev head]`) into this branch: `[n]` conflicts, resolved in favour of `dev`'s version wherever both had
changed the same behaviour, with the multitenant code fitted to it. Upload limits, socket permission checks and
query limits now use `dev`'s implementation. Repeated on `[merge head]`: full suite `[counts]`, 0 failing; single-site
differential `[result]`; kind run `[result]`. The 3,000-tenant confirm runs once, on the final series.
