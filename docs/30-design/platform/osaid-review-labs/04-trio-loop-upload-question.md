# DRAFT brief 04 (exploratory): a question for trio-test-harness's owner

*Contributor-facing, revision 2 (2026-12-08). Claims are read-derived unless marked verified. The
harness belongs to its owner, and this is a question, not a plan. Nothing here is sent until the
maintainer decides to ask (decision 8 in `00-PROPOSAL.md`).*

**Before starting:** confirm the head commits below and that this task is still open (the question
has not already been asked or answered). **Stop and report a mismatch rather than reaching for the
nearest thing that works.**

## Outcome

A short, answerable question to the harness owner, listing the minimum hooks we would need and the
evidence they would give. If the owner says yes, a follow-up brief is written against their answer,
not this one.

## Source heads

- trio-test-harness `53ce29ca37c7eabaaff2b7e0a8f9428286112b3f` (local `externals/trio-test-harness`,
  verified; re-pinned from `c3c1bfe`, 103 commits behind). Read the owner's current `main` again
  before the question is sent.
- osaid-review `61ecaf760e82422c54a5d68d0f398d0378086d82` (Trio and Loop strategies,
  `webapp/config/projects.toml:15-410`)
- alignment `main` `12cd85d11e`: `tools/review/journey-lab/`, `docs/00-overview/QUALITY-SYSTEM.md:50-52`;
  brief 05's `observed-shapes` format

## Authorized outside the worktree

None. Read only. Do not open an issue, comment or message. The maintainer decides whether and how
to ask.

## Licence (verified: no `LICENSE` file at `53ce29ca`)

trio-test-harness is public on GitHub but has no licence. **We copy patterns, never code**: no
file, function or prompt from it goes into the lab. This brief describes the harness only by what
its owner would recognise by name.

## The facts

- The harness builds Trio or Loop from a pull request and drives it on the iOS Simulator with
  simulated devices. It composes the app pull request with submodule pull requests, runs a
  deterministic preset, then a sandboxed agent, then a separate reviewer that gives the verdict.
- **It never configures a Nightscout** (read-derived): onboarding taps "Skip
  Nightscout Setup", the planning skill tells agents Nightscout cannot be tested, and there is no
  URL or secret input and no server. QUALITY-SYSTEM states that no harness run yet configures a
  Nightscout (`QUALITY-SYSTEM.md:50-52`).
- It still emits no `osaid-review-result` artifact; osaid-review reads it through a bespoke
  `trio_harness` adapter.
- The journey lab's `clients.js` reproduces what Loop and Trio send, read from each app's source at
  cited revisions. Import and accept decisions are only emulated (journey map §B6,
  `journey-map-15.0.9.md:522-524`). Only a real app shows them: that is the gap.
- A lab Nightscout is small: one container plus MongoDB, a secret generated per run, synthetic data
  (journey lab `lab.sh up <site>`).

## The minimum hooks

1. **An input** `ns_lab=true` (or `ns_url` plus `ns_secret`), declared in the harness's one input
   validator and passed to scripts through `env`, like every other input.
2. **A disposable Nightscout started outside the agent sandbox**, by the harness host step, the way
   the harness already starts its simulated pump services: the release or pull-request build under
   test, MongoDB, a generated secret, synthetic data, reachable from the simulator only. The agent
   never sees the secret except through the app's own settings.
3. **Preseeded client Nightscout settings instead of "Skip Nightscout Setup"**: the app's Nightscout
   URL and secret written before launch (or entered by the preset), so the run does not depend on
   the agent typing them.
4. **A request-log artifact**: the lab Nightscout's requests and responses saved as a file beside
   the run's other output, in the spirit of the faketandem request log. Our extractor (brief 05)
   turns it into `observed-shapes.json`; the harness need not know that format.

## What those hooks would give us

- **Real client-code shapes per client commit × pump scenario**: the actual treatments,
  devicestatus, entries and profile documents Trio and Loop upload, the API version (v1 or v3) and
  the auth style, each tied to the app commit and the scenario. These enter the corpus as
  `basis: reproduced` (brief 05), replacing read-derived records.
- J1.A3/J1.A4 uploads and J1.D restore by a real app, turning emulated journey rows into reproduced
  ones; override and temp-target start and end records (J3.1–J3.2) compared with `clients.js`.
- Whether Nightscout's Loop remote commands reach the app's push handling. This needs the owner's
  view: APNs on the simulator may not be reachable.

## Coverage limit

The harness covers **iOS only: Trio and Loop**. AAPS, xDrip and the followers need an Android
lane, listed as future work in brief 06 and `99-OUT-OF-SCOPE.md`. AAPS's Nightscout SDK may run on
the JVM without a device (brief 06, first lane), which narrows but does not close that gap.

## The question (draft wording)

> Would you be open to an optional Nightscout step in trio-test-harness runs? The smallest version
> we can think of is four hooks: (1) an `ns_lab` input (or `ns_url`/`ns_secret`); (2) the host step
> starts a throwaway Nightscout with synthetic data and a per-run secret, outside the agent sandbox,
> as it does for the simulated pump services; (3) the app's Nightscout settings are preseeded
> instead of tapping "Skip Nightscout Setup"; (4) the Nightscout request log is saved as one extra
> file in the run's output, like the faketandem log. We would do the analysis on our side.
> Questions: (a) Is this acceptable on your self-hosted macOS workers, or only on a machine we
> provide? (b) Would you rather the Nightscout step live in your harness or in a separate action
> your workflow calls, which we would maintain? (c) Can the run's output carry that extra file
> without changing what osaid-review's `trio_harness` adapter reads?

## Acceptance for this brief

A one-page question, checked against the owner's current `main`, with every fact labelled
verified or read-derived. No individual is named: the harness is referred to by repository name and
its owner by role. No harness file paths or line numbers. It is handed to the maintainer.
