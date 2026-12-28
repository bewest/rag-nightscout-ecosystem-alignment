# Multitenant parity after 16.0.0: progress and open points

*Contributor-facing record, 2026-12-28. Multitenant roles are beta in Nightscout 16. Status word for all the work below: **fixed** (on
branches), not merged and not released.*

## Where the work is

| item | state |
|---|---|
| source | cgm-remote-monitor `claude/mt-parity-join-20261227` `f8f46b287`, on `official/dev` `31137ec29` |
| pull requests | 13 local branches `claude/post16b-mt-<n>-<topic>-20261228`, each on the one before; the last has the same tree as the source. Items `MTP16B-01` to `MTP16B-13` in the [work queue](../../../queue/QUEUE.md) |
| pushed, pull requests, CI | nothing pushed, no pull request opened, CI has not run |
| waits for | the 16.0.0 tag, and public 16.0.0 release notes |
| defects | [backfix register](../remedial/nightscout-backfix-register.md) BF-325 to BF-347, BF-263; multitenant side of BF-322 to BF-324 |

## What was measured

Node 22.24.0, PostgreSQL 16.15, MongoDB 8.0.34 (8.0.40 for the full suite), Vault, synthetic data, one run each. **Reproduced**.

- The full suite ran once, on `bfe6d49f9`, and found no product fault. Later commits change only tests and documents, and the full suite was
  not repeated on them. Unit tier: 19 failures, from a flaky test and a long temporary-directory path. Integration files: 394 of 394 executed,
  across the MongoDB-only run, the multitenant run and two files run separately.
- Not run: the browser tier of the suite, `test:connect`, other Node or MongoDB versions, coverage.
- Each branch ran its affected tests; the pull request drafts carry the counts.

## Not yet checked against real services

No message was sent to Apple, Pushover or IFTTT; no real glucose vendor and no real proxy was used; AndroidAPS, Loop and the other apps were
not run; nothing ran on Kubernetes. Loop commands can dose insulin, so they need a live check on a test phone, in open loop or on a simulator
pump, before anyone relies on them.

## Maintainer decisions

Recorded in the [decision reference](multitenancy-decisions.md): [push-sent-by-api](multitenancy-decisions.md#push-sent-by-api),
[tenant-v3-token-parity](multitenancy-decisions.md#tenant-v3-token-parity),
[catchup-settings-listed](multitenancy-decisions.md#catchup-settings-listed),
[vcpool-signin-pauses](multitenancy-decisions.md#vcpool-signin-pauses),
[vcpool-one-proxy-per-route](multitenancy-decisions.md#vcpool-one-proxy-per-route),
[tenant-heartbeat-as-built](multitenancy-decisions.md#tenant-heartbeat-as-built).

## Open questions

Numbers are the maintainer's decisions page's. Only what the lane handoffs state is listed.

- **19 and 23:** whether, on a return to the old site, a dose that only multitenant has can be handled without a person, who today checks the
  list and can write it with `--nothing-removed`.
- **16, 17, 21 and 22:** recorded as not answered; the handoffs do not state the questions.
- **18, 20, 24 to 28:** no question under these numbers is stated in the handoffs.

## Open points without a number

Findings and questions from the lanes. None is a decision.

- A changed dose: should the catch-up never write a changed insulin or carb entry over the old site's copy? A form of that rule was built on a
  lane branch and is not in the source head.
- A load of a time window runs with the admin role's operator login. Over `rest:` a window cannot be loaded.
- Stopped vendor sources are tried once more after each restart of the connector pool.
- A write that changes one delivery setting without sending the others (BF-346).
- The connector pool has no owner per tenant, so two members poll twice (BF-345).
- Whether a single site that follows another one gets the multitenant correction (BF-322, BF-323, BF-324).
