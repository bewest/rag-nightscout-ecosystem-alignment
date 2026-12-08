# DRAFT brief 01: lab skeleton and cgm-remote-monitor CI tiers

*Contributor-facing, revision 3 (2026-12-08). Claims are read-derived unless marked verified (see
`00-PROPOSAL.md` for the labels). No agent is needed inside the run.*

**Before starting:** confirm the head commits below and that this task is still open (check
`/mnt/data/nightscout-workspace/artifacts/osaid-review-20261208/` and the handoffs directory for a
later brief or a lane already running), and which repository decision 1 in `00-PROPOSAL.md` chose
(the alignment repo or nightscout-deploy). If decision 1 is still open, work in an alignment
worktree: the layout below is the same in either repository. **Stop and report a mismatch rather than
reaching for the nearest thing that works.**

## Outcome

The lab skeleton at `tools/lab/ns-lab/` on a local branch of the tooling repository (decision 1),
with the `ci` strategy working locally. The lab lives outside cgm-remote-monitor; nothing is added
to that repository. It has:

- an entry point `./ns-lab job run -f name=value ... --output <dir>` that follows osaid-review's
  `local_process` contract (`osaid/webapp/drivers/local_process.py:5-18`, verified): inputs as
  `-f name=value`, a `steps.json` kept current in `<dir>`, each top-level file or folder in
  `<dir>` an artifact, exit 0 as success;
- one input validator module that refuses undeclared inputs, used by the entry point and by the
  workflows (pattern 3 in `00-PROPOSAL.md`);
- a strategy table and a generator that writes `.github/workflows/ns-lab-crm-ci.yml` (a thin
  caller) and `.github/workflows/ns-lab-run.yml` (the reusable workflow), with a `--check` mode that
  fails on drift (pattern 1). Lab workflows are their own files; `ci.yml` is not touched. Inputs
  reach scripts only through `env` (pattern 2). The workflow uses a sparse checkout of the tooling
  repository (`tools/lab/ns-lab/` and, for later briefs, `tools/review/journey-lab/`, `tools/qc/`,
  `conformance/client-corpus/`, `specs/`): the alignment repo's `.git` is 1.3 GB;
- a result writer that always produces an `osaid-review-result/` folder in `<dir>` meeting
  `externals/osaid-review/docs/result-contract.md`, and a report builder. Briefs 02, 03 and 05
  reuse the skeleton (input parsing, PR checkout, result writer, report builder).

## Source heads

- osaid-review `61ecaf760e82422c54a5d68d0f398d0378086d82` (contract, drivers,
  `projects.example.toml`)
- cgm-remote-monitor `official/dev` `79144cbd006e1137bd776ffd56560debdf880e81`, read with
  `git show`, never checked out in `externals/`
- alignment `main` `12cd85d11e`

## Authorized outside the worktree

A worktree of the tooling repository under `/mnt/data/nightscout-workspace/worktrees/alignment/<lane>`
(or `worktrees/deploy/<lane>` for nightscout-deploy). Local
Docker only: a MongoDB container started with `--ulimit nofile=64000:64000`, never the local mongod
on 127.0.0.1:27017 (AGENTS.md §4). A scratch copy of osaid-review (not in `externals/`) for
`check_config` and a local-mode run. **Nothing pushed, no repository created on GitHub, no App
created, no change to `ci.yml` or any existing workflow.** The new `ns-lab-*.yml` files exist only
on the local branch; the maintainer decides when they are pushed, after decision 1's precondition
(for the alignment repo, the `ci.yml` site-job fix).

## Inputs

| input | from | meaning |
|---|---|---|
| `target` | `{pr.url}` | the pull request; fetch `refs/pull/<n>/head` from `nightscout/cgm-remote-monitor`. The target repository is parsed from the URL, not assumed, so one lab serves several projects |
| `head_sha` | `{pr.head_sha}` | if the fetched head differs: verdict `inconclusive`, `tested` records the sha actually tested |
| `osaid_run` | `{run.id}` | in `run-name: "crm ci: ${{ inputs.osaid_run }}"`, so a 204 dispatch can be matched (`match_run_name`; driver notes `drivers/github_workflow.py:11-22`) |
| `tiers` | field | `affected` → `npm run test:affected -- --since <merge-base with dev>` (default is `--last 10`, `scripts/test-select.js:180`; fetch enough history); `smoke` → `npm run test:smoke`; `browser` → `npm run test:browser`; `all` → the tiers in `main.yml:109,170` |
| `mongo` | field | `5.0`, `8.0` or `both`, run one after the other. The result artifact name must be unique, so a matrix would need an aggregate step |
| `browser` | field | `NIGHTSCOUT_TEST_BROWSER` for the browser tier, inside the `mcr.microsoft.com/playwright:v1.63.0-noble` image (`main.yml:248,284`) |

Mirror `main.yml` setup where it matters: Node from `engines` (`^22.23.4 || ^24.22.1 || >=26.12.1`,
`package.json:108`), `ubuntu-22.04` for MongoDB 8.0 in the generated workflow (`main.yml:39-43`),
`HOME=/root` and `safe.directory` in the browser container (`main.yml:274-283`).

## No secrets where the pull request runs

Locally: the pull request's install and tests run in a container with no host credentials mounted
and no tokens in its environment. In the generated workflow: `permissions: {}` (or
`contents: read`), `persist-credentials: false`, no `secrets.*` and no env tokens anywhere in the
job. The pull request's `npm ci` runs its own install scripts, so every later step is untrusted.
The result step only reads files earlier steps wrote.

## result.json mapping

| run outcome | verdict | notes |
|---|---|---|
| every selected tier exits 0 and ran at least one test | `works` | summary names tiers, Node, MongoDB, browser, test counts |
| a pull request step fails (install, build, a test) | `broken` | summary names the step and the first failing tests |
| a lab step fails (MongoDB not up, PR fetch fails, head moved) | `inconclusive` | summary says which; never `works` |
| a tier selects or runs zero tests | `inconclusive` | "no tests ran"; a started server is not a pass (pitfall in `00-PROPOSAL.md`) |

- Every test step records its own exit status and does not stop the run. A final step always
  writes `result.json`, `report.html` (self-contained: inline CSS, no scripts) and `comment.md`.
- **The run exits 0 in every case above**, locally and in the workflow. osaid-review reads results
  only after a `success` conclusion (`runs/results.py:37-39`).
- `tested`: `[{"repo": "nightscout/cgm-remote-monitor", "sha": "<40-hex tested>"}]` first, then
  the tooling repository and its sha. Do **not**
  copy the contract example's `$GITHUB_REPOSITORY` into the first entry (`result-contract.md:47`):
  the run page compares the entry for the pull request's repository (`results.py:152-163`).

## Acceptance

1. `result.json` validates against the contract: schema 1, verdict in the set, full shas. Check it
   by reading `webapp/adapters/osaid_review_result.py`, or with a short local script.
2. On an unchanged `official/dev` head with `tiers=smoke, mongo=8.0`, through `./ns-lab job run`:
   verdict `works`, exit 0, `steps.json` complete.
3. **Red control:** on a local branch, a one-line change that breaks a smoke-tier assertion, same
   inputs. Expect verdict `broken`, the failing test named, and exit **0**. Revert it and see
   `works` again.
4. Harness control: point `mongo` at a port nothing listens on. Expect `inconclusive`, never
   `works`.
5. An undeclared input (`-f nope=1`) is refused by the validator before anything runs.
6. The generator's `--check` passes; edit one generated workflow by hand and see it fail; restore.
   The generated workflows contain no `${{ inputs.` inside any `run:` block (a grep that is red
   when one is added by hand).
7. The draft TOML block from `00-PROPOSAL.md` passes `check_config` in the scratch copy of
   osaid-review, and one local-mode run through the `local_process` runner shows the result on the
   run page. Optionally run the generated workflow with `act`. Report command output as measured;
   the `github_workflow` dispatch itself stays unmeasured until App B exists.

## Result to hand back

The worktree and branch, the lab tree, control outputs (verdict and exit status for each), and
what is still unmeasured. Write a handoff under `/mnt/data/nightscout-workspace/artifacts/handoffs/`.
Remove any containers you created.
