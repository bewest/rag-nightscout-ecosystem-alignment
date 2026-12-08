# Nightscout labs in osaid-review: proposal briefs

*Contributor-facing. Status: proposed (draft), 2026-12-08. Nothing here has been run; claims are
read-derived unless marked verified.*

[osaid-review](https://github.com/nightscout/osaid-review) offers pull requests of covered projects
for test strategies, run by tooling each project supplies from outside the osaid-review repository
(trio-test-harness does this for Trio and Loop). These briefs propose a `cgm-remote-monitor`
project whose tooling comes from this repository or nightscout-deploy, with labs that exercise
Nightscout uploads from real client code, in common cases, edge cases and journey-map scenarios,
and feed the observed request shapes back into schema definition.

Pins: osaid-review `61ecaf76` and trio-test-harness `53ce29ca` in `workspace.lock.json`.

| brief | subject |
|---|---|
| [00-PROPOSAL](00-PROPOSAL.md) | the case, tooling home, draft `projects.toml` block, trust model, decisions, sequencing |
| [01](01-ci-tiers-harness.md) | cgm-remote-monitor CI tiers against a pull request (no agent) |
| [02](02-journey-walkthrough.md) | journey-map walkthrough: scripted lab, screenshots, then an agent |
| [03](03-paired-build-compare.md) | paired-build write-contract comparison against `official/dev` |
| [04](04-trio-loop-upload-question.md) | a question to the trio-test-harness owner: Trio/Loop uploads to a lab Nightscout |
| [05](05-schema-feedback-loop.md) | observed request shapes diffed against the client corpus and `specs/` |
| [06](06-real-client-code.md) | uploads from real client code (AAPS `core/nssdk` on the JVM first) |
| [99](99-OUT-OF-SCOPE.md) | out of scope and never wired in |
