# DRAFT: out of scope for the osaid-review cgm-remote-monitor project

*Contributor-facing, 2026-12-08, revision 2, read-derived unless marked verified.*

## Multitenant harnesses: not now

`tools/mt-bench/*`, `tools/lab/multitenant-rest-preview/` and `tools/review/freeze-suite.sh` stay out.

- *(Superseded 2026-12-18: the multitenant series merged to `dev` for 16.0.0 as alpha/beta roles, [decision](../../../../releases/cgm-remote-monitor-16.0.0/decisions.md); the harnesses below stay out for the reason given in the next bullet.)* The upstream plan was deferred until the multitenant requirements are evidenced (alignment
  `b1a3d51a24`, 2026-12-02).
- *(Superseded 2026-12-18: 16.0.0 ships the multitenant roles as alpha/beta; release-facing items now go in `releases/cgm-remote-monitor-16.0.0/`, AGENTS.md §2.)* Multitenant work stayed out of releases until a release shipped a multitenant role.
  A PR-testing service for `nightscout/cgm-remote-monitor` tests what operators install.
- Whole-system multitenant runs belong on the Kubernetes test venue, not GitHub-hosted runners
  (tenancy contract C7(4)).

Revisit this when a multitenant role is proposed for a release. If decision 1 picks nightscout-deploy
as the tooling repository, the lab's workflows there still test what operators install, not its
#8898 multitenant pin.

## Future work, not briefed in this round

- **An Android lane** for the AAPS 3.4 app, xDrip and the followers (LoopFollow is iOS; nightguard
  and others are listed in `conformance/client-corpus/corpus.yaml`), on an Android emulator.
  trio-test-harness covers only Trio and Loop on iOS (brief 04); brief 06's JVM lane covers only
  AAPS's 4.0-dev NS SDK, because at the 3.4 pin `nssdk` is an Android library (verified, brief 06).
- **NightscoutKit alone on macOS** (brief 06 lane D): it imports HealthKit, so not on Linux.
- **A Nocturne "API comparison" strategy** wrapping `tools/lab/nocturne-parity/` (`00-PROPOSAL.md`).

## Never wired in: these hold real data

| path | why |
|---|---|
| `tools/nsprobe/` | aggregate probes a data holder runs on **their own real data**, on their machine (`tools/nsprobe/README.md:3-6`). Its design is that the data never leaves the holder. Not to be confused with `tools/review/lib/nsprobe.js`, a synthetic two-instance comparison helper that brief 03 may use |
| `externals/ns-data` | real patient data (`tools/review/README.md:68-72`) |
| `externals/ns-parquet` | the same, as parquet stores. The journey map's phase-2 plan fits behaviour from them, and the fitted parameters stay local (`journey-map-15.0.9.md` §B6) |

A strategy runs pull request code that anyone on the access team chose to run, on shared runners,
and its artifacts can be read by anyone signed in to osaid-review. Real data in any input, fixture,
seed or report would publish it. Every harness uses synthetic data generated at run time (`seed.js`,
`household.js`, `clients.js`).

## Stale: do not adopt

| path | why |
|---|---|
| `conformance/e2e-nightscout/` | Playwright specs meant to be copied into cgm-remote-monitor. `tests/browser/` on `dev` replaces them (41 test files) |
| `tools/kotlin-nightscout-tests/`, `tools/swift-nightscout-tests/` | simulations written in this repository, not real client code, hard-coded to the #8447 worktree (e.g. `Tests/OverrideUploadTests.swift:12,31,225`; `BolusUploadTest.kt`), not current `dev`. Real client code is brief 06 |
| `tools/review/run.sh` as a regression suite | states pinned to September 2026 branches (`run.sh:18-32`). Only its probes survive, as ablations (brief 03) |
| `tools/lab/rc-soak/` | 10–50 minute A/B soaks of a release candidate. Too long for a per-PR strategy. It stays a release-time tool |
