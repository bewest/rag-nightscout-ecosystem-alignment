# Multitenant parity after 16.0.0: progress and open points

*Contributor-facing record, 2026-12-28. Multitenant roles are beta in Nightscout 16. Status word for all the work below: **fixed** (on
branches), not merged and not released.*

## Where the work is

| item | state |
|---|---|
| source | cgm-remote-monitor `claude/mt-parity-join-20261227` `796db8896`, on `official/dev` `31137ec29` |
| pull requests | 13 local branches `claude/post16b-mt-<n>-<topic>-20261228`, each on the one before, cut from `f8f46b287`. They are a rehearsal and do not hold the later fixes; they are cut again when 16.0.0 is on `dev`. Items `MTP16B-01` to `MTP16B-13` in the [work queue](../../../queue/QUEUE.md) |
| pushed, pull requests, CI | nothing pushed, no pull request opened, CI has not run |
| waits for | the 16.0.0 tag, and public 16.0.0 release notes |
| defects | [backfix register](../remedial/nightscout-backfix-register.md) BF-325 to BF-347, BF-355 to BF-357, BF-360 to BF-365, BF-263; multitenant side of BF-322 to BF-324 |

## What was measured

Node 22.24.0, PostgreSQL 16.15, MongoDB 8.0.34 (8.0.40 for the full suite), Vault, synthetic data, one run each. **Reproduced**.

- The last full suite ran 2026-12-29 on the source at `d19efcd2b` merged with the 16.0.0 closeout at `9c5dc2630`, and found no product fault.
  Integration files: 397 of 397 executed. Unit tier: 9 timeouts on a loaded machine; the four files pass alone. Multitenant integration: 9
  failures in one file, all from one timing fault in a test, reproduced and corrected in `796db8896`; that file then passed alone.
- The full suite was not repeated on `796db8896`. It adds the narrower catch-up of question 23 and test corrections; their affected tests
  passed. `prcheck` passed on it merged with the closeout at `65b75a6c5`.
- An earlier full suite, on `bfe6d49f9` (2026-12-28), found no product fault either.
- Not run in the last full suite: the browser tier (last on `19add7f91`: 789 passed in each of three browsers), `test:connect`,
  other Node or MongoDB versions, coverage.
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
[vcpool-failover-in-deployment](multitenancy-decisions.md#vcpool-failover-in-deployment),
[tenant-public-base-url](multitenancy-decisions.md#tenant-public-base-url),
[push-failure-shown-and-retried](multitenancy-decisions.md#push-failure-shown-and-retried),
[live-message-retry](multitenancy-decisions.md#live-message-retry),
[catchup-carries-unchanged-edits](multitenancy-decisions.md#catchup-carries-unchanged-edits),
[vcpool-egress-tunable](multitenancy-decisions.md#vcpool-egress-tunable),
[connector-updates-profiles](multitenancy-decisions.md#connector-updates-profiles).

## Open questions for the maintainer

- **17:** are gaps in long Glooko histories acceptable for the beta? The newest day comes first; the log names the missing dates.
- **19:** on a return to the old site, does the catch-up keep its override, which shows its list and asks before it adds doses?
- **21:** the wait after wrong Nightscout passwords stays as on a single site for now, without a ceiling (maintainer's leaning, 2026-12-29).
  Open: should the same wrong password, sent again by one device, stop adding to the wait of the others at its address, on both modes?
- **22:** should one stored delivery secret be changeable without sending the others (BF-346)?
- **24:** should a removed or unknown link on a public site be treated as a visitor, as on a single site?
- **25:** should an acknowledgement on the phone also count while Pushover answers slowly, by a random code for that alarm? It needs a live
  check with Pushover.
- **26:** should a short pause of writes during a return be tried, so that fewer doses need a person?
- **27:** is a deletion on a followed site carried only when the source stored a replacement within 60 minutes? Built that way.
- **28:** does loading a time window run with the admin role's operator login? Built that way.

## Open points without a number

Findings and questions from the lanes. None is a decision.

- Over `rest:` a time window cannot be loaded.
- Stopped vendor sources are tried once more after each restart of the connector pool.
- The connector pool has no owner per tenant, so two members poll twice (BF-345).
- Whether a single site that follows another one gets the multitenant correction (BF-322, BF-323, BF-324).
