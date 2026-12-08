# DRAFT: Nightscout labs in osaid-review (a `cgm-remote-monitor` project)

*Contributor-facing proposal, 2026-12-08, revision 3. Status: proposed (draft). Nothing was run. Two labels:
**verified** means the fact was checked directly in the named file, or with `git`, this session or
in the exploration notes; **read-derived** means it is inferred from reading code and has not been
exercised. Unlabelled claims about behaviour are read-derived. Heads: osaid-review
`61ecaf760e82422c54a5d68d0f398d0378086d82` and trio-test-harness
`53ce29ca37c7eabaaff2b7e0a8f9428286112b3f` (both verified); cgm-remote-monitor `official/dev`
`79144cbd006e1137bd776ffd56560debdf880e81` (verified), last release 15.0.9
`c6a0d8ed65637bc90d3090e6e7a0f752041c57fd`; alignment `main` `12cd85d11e`; nightscout-deploy
`d86237940414ebba4bf5fc88a64d09ea1e1a6e73` (local checkout, verified). Paths: `osaid/` =
`externals/osaid-review`, `crm/` = cgm-remote-monitor at `official/dev`. The exploration notes behind
this revision are local and not committed.*

## Purpose

Labs that **exercise Nightscout to align on compatibility issues and drive schema definition
forward.** A run boots the build under test, has clients talk to it, and records two things: a
verdict for the pull request, and the shapes the clients actually sent and received. Clients are
of two kinds: **replayed** requests built from cited client source (`tools/review/journey-lab/clients.js`),
and **real client code**: the clients' own upload code driven against the lab (brief 06, and
brief 04 for Trio and Loop on iOS).

The shapes feed the alignment repository's sources of truth: the client corpus
(`conformance/client-corpus/corpus.yaml`), the schema models (`specs/nsschema/*.model.json`), the
quirks registry (`specs/quirks/*.yaml`), the alignment OpenAPI documents
(`specs/openapi/aid-*-2025.yaml`) and cgm-remote-monitor's own API documents
(`crm/lib/server/swagger.yaml`, `crm/lib/api3/swagger.yaml`; copies in
`specs/openapi/upstream/cgm-remote-monitor/`). The loop is brief 05: briefs 02, 03 and 06 emit an
`observed-shapes.json` artifact; a differ compares it with a pinned snapshot of those sources and
refuses a stale one; a person or agent turns each confirmed difference into a draft pull request
labelled `reproduced`, to the alignment repository (corpus, models, quirks) or to cgm-remote-monitor
(swagger). **Lab runs never write to the alignment repository.**

A person starting a run chooses three things (fields in briefs 02 and 06): the **scenario class**
(common cases from the journey map, or edge cases from the catalogue in brief 05), the **client
set** (Loop, Trio, AAPS 3.4 or 4.0-dev, xDrip, followers, nightscout-connect), and replayed or
real client code where both exist.

## Opportunity, ranked

1. **Re-run cgm-remote-monitor's own CI tiers on demand** (brief 01). The tiers are already headless
   (`crm/.github/workflows/main.yml:109,170,212,285`). A maintainer re-runs a pull request's tests
   against one Node/MongoDB pair or browser without pushing. No agent. It also builds the lab
   skeleton the other briefs reuse.
2. **A journey walkthrough with screenshots, then with an agent** (brief 02). Browser steps of the
   journey lab are checked by a person today (`tools/review/journey-lab/README.md:99-102`), and no
   test covers the site-first path (journey map §B6, `journey-map-15.0.9.md:524`). Emits observed
   shapes from replayed client requests.
3. **A paired-build comparison**, the pull request against `official/dev` or 15.0.9 (brief 03).
   Emits stored-record shapes for both builds.
4. **The schema feedback loop** (brief 05): the artifact format, the edge-case catalogue, the
   differ, snapshot pinning, and the path from a finding to a pull request.
5. **Real client code** (brief 06): AAPS's own Nightscout SDK on the JVM first, then the other
   lanes listed there.
6. **Static agentic review** with the existing `nightscout` tier preset
   (`osaid/os-aid-review-kit/templates/tiers/nightscout.toml`). Config-only, never runs tests
   (`osaid/docs/agentic-review.md:97-105`).
7. **Exploratory:** real Trio/Loop builds uploading to a lab Nightscout through trio-test-harness
   (brief 04). A question to the harness owner first.

## Who supplies the tooling

osaid-review expects each project to supply its own test tooling from outside the osaid-review
repository; trio-test-harness is the example for Trio and Loop. The tooling also lives **outside
the application repository**: nothing in these briefs adds a workflow, an App or lab code to
`nightscout/cgm-remote-monitor`. We supply ours from an existing repository, **the alignment repo
or nightscout-deploy**. Either works with osaid-review: the `github_workflow` runner needs only a
repository with `workflow_dispatch` workflows and an App B (Actions read/write, Metadata read)
installed on it (`osaid/docs/adding-a-strategy.md` §2). One tooling repository can serve several
osaid-review projects (verified: the Trio and Loop projects name the same harness repository and
connection, `osaid/webapp/config/projects.toml:139-140,337-338`). Because `tested` must name the
pull request's repository (`osaid/webapp/runs/results.py:152-163`), the target repository is an
input. The lab code goes in one directory, `tools/lab/ns-lab/`, in whichever repository is chosen.

### Alignment repo

- **For:** the corpus, the specs, `tools/review/journey-lab/` and `tools/lab/nocturne-parity/` are
  in the same tree. A run checks out one commit and reads all of them, so no snapshot can drift.
  The schema feedback loop is the purpose, and its sources live here.
- **Against, verified: `ci.yml`'s dispatch reaches the site publish.** `.github/workflows/ci.yml:16`
  declares `workflow_dispatch`, and the `site` job's condition (`:77`) admits
  `workflow_dispatch` on `main`; the job has `contents: write` (`:81`) and the
  `SITE_PSEUDONYM_KEY` secret (`:102,114`) and pushes `gh-pages` (`:123`). Actions write is what
  App B holds, so App B could start a site publish. **Required before App B is installed**, one
  of: drop `workflow_dispatch` from the `site` job's `if` so it runs on push only, or move the
  publish into its own workflow with no dispatch trigger. That change is to the alignment repo's
  CI and is the maintainer's to make; these briefs do not make it. Residual, low harm: Actions
  write can also re-run an earlier site run, which republishes the same commit.
- **Also:** the repository belongs to a personal account (trio-test-harness is also in one). Its
  `.git` is 1.3 GB (verified, `du`), so lab runs use a sparse checkout of `tools/lab/ns-lab/`,
  `tools/review/journey-lab/`, `tools/qc/`, `conformance/client-corpus/` and `specs/`. Lab
  workflows go in their own files, `.github/workflows/ns-lab-*.yml`, never in `ci.yml`. CI's
  `python -m compileall -q tools/` (`ci.yml:35`) compiles any lab Python.

### nightscout-deploy

- **For:** owned by the nightscout org; public (verified, pushed 2026-12-05; the lock file's "local
  scaffold until published" description is stale); no workflows today (verified: no
  `.github/workflows/` in the local checkout at `d8623794`); its Compose bindings
  (`bindings/compose/`) suit bringing a lab up.
- **Against:** its scope is multitenant deployment and its pin is the #8898 multitenant head, while
  this service tests what operators install (`99-OUT-OF-SCOPE.md`). Its planned deploy and registry
  workflows would each need a GitHub environment with required reviewers, so that App B cannot
  dispatch them. The schema sources live in alignment, so the lab would carry a snapshot pinned
  from alignment and refuse a stale one (brief 05); every corpus or spec change then needs a
  snapshot refresh before a run uses it.

### Fallback

A new dedicated repository in the nightscout org, only if neither existing repository can take it.

**Recommendation: the alignment repo, after the `ci.yml` fix**, because the schema feedback loop is
the purpose and its sources live there. The trade-off: App B on a personal-account repository that
also publishes the site, made safe only by the `ci.yml` change, against an org-owned repository
whose sources would be one snapshot step away. Decision 1 is the maintainer's.

## One lab, several projects

- **cgm-remote-monitor** (this proposal): strategies `ci` (01), `journey` (02), `compare` (03),
  `client-code` (06).
- **Nocturne "API comparison"**: osaid-review's demo fixture sketches such a strategy for the
  Nocturne project (`osaid/webapp/fixtures/projects.demo.toml:293`, beside a "Browser walkthrough"
  at `:257`). The lab can serve it by wrapping `tools/lab/nocturne-parity/` (a diff of the two
  projects' OpenAPI documents plus one probe set run against both servers, synthetic data).
  Read-derived change needed: `nocturne-parity/run.sh` refuses any commit not in `PINS`, so a
  pull-request strategy passes the commit under test as an input and records it in `tested`, with
  the `PINS` pair kept as the reference. Not briefed in this round.

## Patterns adopted from trio-test-harness

trio-test-harness is public but has no licence (verified: no `LICENSE` file at `53ce29ca`). **We
copy patterns, never code.** The lab takes these general practices from it:

1. **Workflow variants generated from one table**, with a check that fails on drift. For the lab:
   one strategy table generates `.github/workflows/ns-lab-*.yml` around one reusable workflow.
2. **Inputs reach scripts only through `env`**, never `${{ inputs.x }}` inside a `run:` script, so
   free-text fields such as `agent_instructions` cannot inject shell.
3. **One input validator** shared by the workflows and the local entry point, refusing undeclared
   inputs.
4. **A primary pull request.** The cgm-remote-monitor pull request names the run and is the first
   `tested` entry; an optional client pull request (brief 06) is secondary.
5. **Deterministic steps first, the agent second** (brief 02 Phase A, then Phase B).
6. **A separate reviewer gives the verdict**, seeing the step table, screenshots and agent notes but
   not the agent's transcript; decision 5 still caps an agent-only finding at `inconclusive`.
7. **A green job is not a pass.** osaid-review reads results only after a `success` conclusion
   (`results.py:37-39`), so every lab job exits 0 and carries `broken` in `result.json`.

**Pitfall to avoid:** never write `works` from a step that only proves a server or app started.
`works` needs at least one assertion that can fail; zero tests, cells or observations is
`inconclusive`.

## Config-only, or code in osaid-review

- **Config-only:** the project block, the App B connection, every strategy whose lab emits an
  `osaid-review-result` artifact (`osaid/docs/adding-a-strategy.md` §5), autofill facts files, the
  `review` preset. A `projects.toml` change is reviewed like code
  (`osaid/webapp/config/projects.toml:1-4`).
- **Code, only if wanted later:** a result per journey step, a separate media store instead of one
  `report.html` (25 MB cap, `osaid/docs/result-contract.md`), or a non-GitHub runner backend. No
  brief needs one. `observed-shapes.json` rides inside the `osaid-review-result` artifact;
  osaid-review ignores it (read-derived) and brief 05's differ reads it.
- **Obligations that follow from osaid-review's code:** results are collected only from a run that
  concluded `success` (`results.py:37-39`); `local_process` treats exit 0 as success
  (`osaid/webapp/drivers/local_process.py:18`, verified). So every lab run exits 0 and puts `broken`
  in the verdict. A cancelled or timed-out run yields no result. The first `tested` entry names
  `nightscout/cgm-remote-monitor` and the head sha; the contract's Actions example uses
  `$GITHUB_REPOSITORY` (`result-contract.md:47`), which would name the tooling repository instead.

## DRAFT `[projects.cgm-remote-monitor]` block

```toml
# DRAFT, not reviewed. Keys per osaid/webapp/config/projects.example.toml.
[connections.ns-lab]                 # App B: Actions r/w + Metadata read on the tooling repo only
description = "Starts Nightscout lab runs on the tooling repository"

[projects.cgm-remote-monitor]
name = "Nightscout (cgm-remote-monitor)"
root = "nightscout/cgm-remote-monitor"
base_branch = "dev"
discover = "none"
forks = false                        # refuses PRs opened IN a fork repo; see trust model
access = [{ team = "nightscout/<crm-testers>" }]   # DECISION 2

[projects.cgm-remote-monitor.review]
preset = "nightscout"
auto = false
comment = false

[projects.cgm-remote-monitor.strategies.ci]
label = "Nightscout test tiers"
summary = "Runs the pull request's own test tiers (affected, smoke, browser) against a chosen MongoDB and browser."
only_roles = ["root"]
result = "osaid_review_result"

[projects.cgm-remote-monitor.strategies.ci.pr_inputs]
root = { target = "{pr.url}", head_sha = "{pr.head_sha}", osaid_run = "{run.id}" }

[[projects.cgm-remote-monitor.strategies.ci.fields]]
input = "tiers"
label = "Tiers"
type = "choice"
default = "affected"
choices = [
  { value = "affected", label = "Tests near the changed files" },
  { value = "smoke",    label = "A sample of every tier" },
  { value = "browser",  label = "Browser tests" },
  { value = "all",      label = "Every tier (slow)" },
]

[[projects.cgm-remote-monitor.strategies.ci.fields]]
input = "mongo"
label = "MongoDB"
type = "choice"
default = "8.0"
choices = [{ value = "5.0", label = "5.0 (oldest supported)" }, { value = "8.0", label = "8.0 (newest)" }, { value = "both", label = "Both" }]

[[projects.cgm-remote-monitor.strategies.ci.fields]]
input = "browser"
label = "Browser"
type = "choice"
default = "chromium"
show_if = { tiers = ["browser", "all"] }
choices = [{ value = "chromium", label = "Chromium" }, { value = "firefox", label = "Firefox" }, { value = "webkit", label = "WebKit" }]

[projects.cgm-remote-monitor.strategies.ci.runners.actions]
driver = "github_workflow"
runs_on = "GitHub-hosted runners, through the tooling repository"
typical_minutes = [10, 40]
max_per_user = 10
connection = "ns-lab"
repo = "<tooling-repo>"              # DECISION 1: the alignment repo or nightscout/nightscout-deploy
workflow = "ns-lab-crm-ci.yml"       # generated from the lab's strategy table
ref = "main"
job = "test"
match_run_name = "crm ci: {inputs.osaid_run}"
inputs = ["target", "head_sha", "osaid_run", "tiers", "mongo", "browser"]

# For lab development on one machine (osaid-review in local mode); same entry point
[projects.cgm-remote-monitor.strategies.ci.runners.local]
driver = "local_process"
label = "This computer"
runs_on = "This computer's Docker, through a checkout of the tooling repository"
typical_minutes = [10, 40]
max_per_user = 4
directory = "~/src/<tooling-checkout>/tools/lab/ns-lab"
directory_env = "NS_LAB_DIR"
command = ["./ns-lab", "job", "run"]
input_flag = "-f"
output_flag = "--output"
```

Strategies `journey` (02), `compare` (03) and `client-code` (06) follow the same pattern.

## Trust model

- **App B** has only Actions read/write and Metadata read, installed only on the tooling repository
  (`adding-a-strategy.md` §2; Trio's precedent, `projects.toml:11-12`). Before it is installed, no
  workflow there that holds a write permission or a secret may be dispatchable: the `ci.yml` fix
  for the alignment repo, environments with required reviewers for nightscout-deploy's future
  workflows. App A must also be installed on `nightscout/cgm-remote-monitor` to read its pull
  requests.
- **Access is the only control** on whose code runs on whose machines
  (`adding-a-strategy.md:12-19`). Use a team, not `permission = "write"`, which is not yet checked
  against real GitHub (`adding-a-project.md:39-43`).
- **`forks = false` covers less than it sounds.** It refuses a pull request opened in a fork
  repository (`osaid/webapp/pulls/views.py:285-296`). A pull request into
  `nightscout/cgm-remote-monitor` from a contributor's fork is still offered, with a warning
  (`runs/flow.py:85`). Most cgm-remote-monitor pull requests come from forks. The team decides what
  to run after reading the changes.
- **No secrets where the pull request runs.** Lab workflows declare `permissions: {}` or
  `contents: read`, `persist-credentials: false`, and no `secrets.*` in any step that builds or runs
  the pull request. Brief 02's agent credential stays outside the pull request's process space.
- **Synthetic data only**: seed scripts, `household.js`, the `clients.js` request builders and
  brief 06's generated payloads. Nothing reads `externals/ns-data`, `ns-parquet` or `tools/nsprobe`
  (`99-OUT-OF-SCOPE.md`). `observed-shapes.json` records types and value classes, not values.

## Decisions for the maintainer

1. **Which repository supplies the tooling.** (a) **The alignment repo, after the `ci.yml` fix**
   (site job on push only, or publish in its own workflow without dispatch); sparse checkout;
   `.github/workflows/ns-lab-*.yml`. (b) nightscout-deploy: org-owned, no workflows yet; needs
   environments with required reviewers on its future deploy and registry workflows and a pinned
   alignment snapshot. Fallback, one line: a new org repository. **Recommend (a).**
2. **Who may start tests.** A small new testers team or the maintainers team. **Recommend a small new
   team, widened once brief 01 has run on real fork pull requests.**
3. **Whose machines.** GitHub-hosted runners (no cost for public repositories, no internal network);
   self-hosted runners would run fork code on owned hardware. The `local_process` runner is for lab
   development only. **Recommend GitHub-hosted.**
4. **Agent credential and autofill (brief 02).** A model key costs money per run, and autofill sends
   the diff to Anthropic (`adding-a-strategy.md:24-26`). **Recommend agent runs off by default; on
   after brief 02 Phase A, with `max_per_user` at 5 or fewer.**
5. **What an agent-only judgement may say.** **Recommend:** only scripted checks set `broken`; an
   agent-only finding, as judged by the separate reviewer, sets at most `inconclusive`, with its
   screenshot.
6. **Static review preset on or off.** **Recommend on, with `auto = false`.**
7. **Who turns schema findings into pull requests (brief 05).** Lab runs only emit artifacts.
   **Recommend:** an agent in an alignment worktree drafts the pull request labelled `reproduced`, a
   person reviews it, the maintainer pushes; nothing is automatic.
8. **Whether to ask the trio-test-harness owner (brief 04).** **Recommend asking after brief 02
   Phase A has produced one `observed-shapes.json`, so the question can show what the hooks would
   feed.**

## Sequencing

1. Decisions 1 and 2. If (a), the maintainer's `ci.yml` change lands before anything else is
   installed.
2. Brief 01 on a local branch of the chosen repository: the `tools/lab/ns-lab/` skeleton, `ci`, the
   generated workflow, run locally; the project block validated with `check_config`.
3. App B, the team, App A on cgm-remote-monitor; the `actions` runner goes live for `ci`.
4. Brief 05 (format, catalogue, differ, snapshot) beside brief 03, brief 02 Phase A and brief 06's
   AAPS lane; each emits `observed-shapes.json` from its first accepted run.
5. Decision 4, then brief 02 Phase B.
6. Decision 8, then brief 04. Android device lanes are future work (brief 06, `99-OUT-OF-SCOPE.md`).

## Corrections to the exploration notes (read-derived unless marked)

- The CI jobs run `scripts/test-tiers.js` tiers and `test-ci`, not `test:affected` or `test:smoke`;
  those are `package.json` scripts (`crm/package.json:70-71`) absent from `main.yml`.
  `test:affected` defaults to the last 10 non-merge commits (`scripts/test-select.js:180`), so the
  lab passes `--since <base>` with enough history.
- `tests/browser/` on `official/dev` holds 53 files, 41 of them `*.test.js`, not 52 tests.
- The MongoDB matrix is a 5.0/8.0 diagonal plus two retained 6.0 cells and 8.0.29
  (`main.yml:55-80,186`).
- The journey lab's Node 22.22.0 (`journey-lab/lab.sh:33`) is outside `^22.23.4`
  (`package.json:108`); the server exits at start on an unsupported Node
  (`lib/server/runtime-policy.js:7-10`, `server.js:26`).
- `results.py:36-38` should read `:37-39`.
- `forks = false` does not stop fork-head pull requests into the root.
- `tools/review/run.sh` probes cannot compare an arbitrary pull request with `dev`
  (`tools/review/lib/nsprobe.js:76-125`, `run.sh:18-32`); brief 03 uses
  `tools/qc/write-contract-matrix.js --compare`.
- **Stale facts fixed (verified):** nightscout-deploy is public and has no workflows; one harness
  repository serves several projects (Trio and Loop share one, `projects.toml:139-140,337-338`);
  trio-test-harness is pinned at `53ce29ca`.
- **Superseded in this revision:** the first draft's option of a workflow inside cgm-remote-monitor;
  revision 2's "incubate in alignment, extract to a dedicated repository" and its "no App on the
  alignment repo" (replaced by the `ci.yml` fix as a precondition).
