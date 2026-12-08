# DRAFT brief 03: paired-build comparison (PR against official/dev or 15.0.9)

*Contributor-facing, revision 3 (2026-12-08). Claims are read-derived unless marked verified. This
lane is re-based from the original plan; see "Why not run.sh".*

**Before starting:** confirm the head commits below and that this task is still open. **Stop and
report a mismatch rather than reaching for the nearest thing that works**, in particular if
`write-contract-matrix.js` does not boot `official/dev`.

## Outcome

A strategy `compare` that builds the pull request and a base, either `official/dev` or the 15.0.9
tag, and runs the same synthetic measurement against each. It reports every cell whose behaviour
differs, with a verdict a person can act on. It also emits `observed-shapes.json` (brief 05 format)
holding the stored-record shape of every cell for both builds. The strategy lives in the lab
(`tools/lab/ns-lab/strategies/compare/`) and calls `tools/qc/write-contract-matrix.js` (in the same
tree if decision 1 picks the alignment repo, from the pinned snapshot otherwise); nothing is added to
cgm-remote-monitor.

## Source heads

- alignment `main` `12cd85d11e`: `tools/qc/write-contract-matrix.js` (and `tools/qc/package.json`),
  `tools/review/` (seed.js, lib/nsprobe.js, probes/), `tools/queue/gates/_gate.js`
- cgm-remote-monitor `official/dev` `79144cbd006e1137bd776ffd56560debdf880e81`; 15.0.9
  `c6a0d8ed65637bc90d3090e6e7a0f752041c57fd`
- osaid-review `61ecaf760e82422c54a5d68d0f398d0378086d82`; brief 01's lab skeleton; brief 05's
  artifact schema

## Authorized outside the worktree

Local Docker only: one MongoDB container (`--ulimit nofile=64000:64000`) and fresh databases.
Worktrees via `git worktree add` of `official/dev` and the tag, under
`/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/<lane>`; lab edits in a worktree of the
tooling repository under `/mnt/data/nightscout-workspace/worktrees/alignment/<lane>`.
**Nothing pushed.**

## Why not `tools/review/run.sh` as the core (read-derived)

- Its probes are built to show that one fix works. Each has to have a `discriminates` arm that is
  red on BASE, or `compare()` refuses to pass (`tools/review/lib/nsprobe.js:76-125`). Against an
  arbitrary pull request and `dev`, which already holds those fixes, they report UNINFORMATIVE by
  design.
- Its states are pinned to September 2026 commits and branches (`run.sh:18-32`), and its table
  turns exit 2 into FAIL (`run.sh:58`).
- The README's direction is that the browser probes move into cgm-remote-monitor `tests/browser/`
  (`tools/review/README.md:133-140`). That suite now exists on `dev` (41 test files), and brief 01
  runs it.
- They still have one use: **ablation**. When a pull request says it fixes a defect that a probe
  covers, run that probe with BASE = the base build and CANDIDATE = the PR. The exit codes are
  0 = holds, 1 = does not, 2 = could not run (`tools/review/README.md:59-64`).

## The core: write-contract matrix

`write-contract-matrix.js` boots a build in-process from `WC_WORKTREE` and writes synthetic
records through v1, v3, the socket and in-process paths. It reads stored state from MongoDB and
drops its database at the end (`write-contract-matrix.js:1-30`). `--compare a.json b.json` prints
the differing cells and exits 0 when none differ and 1 otherwise (`:231-239`). Cells whose
liveness check fails are INVALID (`:28-30`).

First step, before any workflow: run it locally against `official/dev` and against 15.0.9, and
record the cell count, run time and any INVALID cells. `tools/qc/compat/v15.0.9-harness-guard.diff`
suggests some heads need a guard patch. If `dev` does not boot, stop and report.

## Observed shapes from the matrix

`write-contract-matrix.js` loads cgm-remote-monitor modules in-process rather than replaying HTTP
(read-derived), so its observations differ from brief 02's:

- `clients[]` has one entry, `{id: "write-contract-matrix", source: "synthetic", repo: "<alignment>",
  commit: <alignment sha>}`; no `corpus_client`. These observations say what each build **stores**
  for a given write path, not what a client sends, and brief 05's differ checks them only against
  `specs/nsschema/*.model.json` and `specs/quirks/`, never against the corpus.
- One observation per cell and build: `collection`, `api` from the cell's path (`v1`, `v3`,
  `socket`, `internal`), `auth.style` as the matrix sets it (record it as read from the matrix; if
  in-process paths bypass auth, write `internal`), `stored.fields` with types, and
  `stored.server_added`.
- `scenario` is the cell id; `server` names the build (PR or base) and its sha. A cell whose stored
  shape differs between builds appears twice with the same scenario, so the differ can show the
  shape change beside the `--compare` cell.

## Inputs

| input | type | notes |
|---|---|---|
| `target`, `head_sha`, `osaid_run` | pr_inputs | as in brief 01 |
| `base` | choice | `dev` (default: merge-base with `official/dev`), `release` (15.0.9) |
| `expect` | choice | `review` (default): differences are listed for a person; `no-change`: the PR says it changes no stored behaviour, so any difference is a failure |
| `scope` | choice | `all`, or a collection subset passed as `--only` (treatments, entries, devicestatus, profile, food) |
| `probe` | choice | optional ablation probe from `tools/review/probes/`; default none |

## result.json mapping

| outcome | verdict |
|---|---|
| `--compare` exit 0, no INVALID cells | `works` |
| exit 1, `expect=no-change` | `broken` |
| exit 1, `expect=review` | `inconclusive`, differing cells in the report (a difference may be what the PR intends) |
| the PR build fails to boot where the base boots | `broken` |
| INVALID cells, the base fails to boot, or the harness fails | `inconclusive` |
| ablation probe exit 0 / 1 / 2 | `works` / `broken` / `inconclusive` |

The run always exits 0 (`runs/results.py:37-39`). `report.html` holds the `--compare` output as a
table: cell, A, B. `tested`: the PR sha, the base sha, and the harness sha.

## Acceptance

1. `official/dev` against itself: exit 0, verdict `works`. This is the vacuity check: it shows the
   matrix produced cells. A zero cell count is `inconclusive`.
2. **Red control:** on a local branch from `official/dev`, change one stored-field behaviour on one
   write path (for example, drop a server-stamped field on v1 treatment create). With
   `expect=no-change`, see verdict `broken` and that cell named. With `expect=review`, see
   `inconclusive`. Job exit 0 both times. Revert it and see `works`.
3. 15.0.9 against `official/dev`: expect `inconclusive` with the known release-to-dev
   differences, which shows the comparison discriminates. Record the count.
4. Ablation: a probe whose discriminating arm is already green on the base reports
   UNINFORMATIVE, and the lab maps it to `inconclusive`, not `works`.
5. `observed-shapes.json` from run 1 validates against brief 05's schema and holds one observation
   per cell per build. In the red control of item 2, the dropped server-stamped field is absent from
   that cell's `stored.server_added` for the PR build and present for the base build.

## Result to hand back

The worktrees and branch, the first-step measurement (cell count, run time, INVALID cells for
`official/dev` and 15.0.9), control outputs, one sample `observed-shapes.json`, and what is still
unmeasured. Write a handoff under `/mnt/data/nightscout-workspace/artifacts/handoffs/`. Remove any
containers and worktrees you created.
