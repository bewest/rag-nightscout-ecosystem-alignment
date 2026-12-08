# DRAFT brief 02: journey walkthrough, scripted then with an agent

*Contributor-facing, revision 3 (2026-12-08). Claims are read-derived unless marked verified. The
brief has two phases, each with its own acceptance. Phase B starts only after Phase A is accepted
and decision 4 in `00-PROPOSAL.md` is taken.*

**Before starting:** confirm the head commits below and that this task is still open (brief 01's
skeleton exists at `tools/lab/ns-lab/`; brief 05's `observed-shapes` format is drafted or in
progress; no later brief supersedes this one). **Stop and report a
mismatch rather than reaching for the nearest thing that works.**

## Outcome

A strategy `journey` that boots the pull request's Nightscout with lab sites, replays chosen
client requests, and walks a chosen journey (J1–J6 of
`docs/60-research/remedial/journey-map-15.0.9.md`). It records a pass, fail or not-run verdict for
each step and takes a Playwright screenshot for every step a person checks by eye today.
Every run also emits `observed-shapes.json` (brief 05 format) from the requests the replayed clients
send and the responses they get. Phase B adds a testing agent that follows free-text instructions
in the browser, and a separate reviewer that gives its verdict. The strategy lives in the lab
(`tools/lab/ns-lab/strategies/journey/`) and reuses `tools/review/journey-lab/` (in the same tree if
decision 1 picks the alignment repo, from the pinned snapshot otherwise); nothing is added to
cgm-remote-monitor.

## Source heads

- alignment `main` `12cd85d11e`: `tools/review/journey-lab/` (lab.sh, journey.js, clients.js,
  household.js, fake-share.js, apns-log.js)
- cgm-remote-monitor `official/dev` `79144cbd006e1137bd776ffd56560debdf880e81`; `tests/browser/hooks.js`
  and `fixture.js` for the strict-origin browser setup to reuse
- osaid-review `61ecaf760e82422c54a5d68d0f398d0378086d82`: the Nocturne demo strategy
  (`webapp/fixtures/projects.demo.toml:256-290`) and Trio's agent fields (`webapp/config/projects.toml:46-120`)
- brief 01's lab skeleton; brief 05's artifact schema

## Authorized outside the worktree

Local Docker only (MongoDB, the PR server container, a recording proxy). Edits go under
`tools/lab/ns-lab/` and `tools/review/journey-lab/` in a worktree of the tooling repository on
`/mnt/data/nightscout-workspace/worktrees/alignment/<lane>`. **Nothing pushed.** Phase B: no model key is
created. Local agent runs use the session's own credentials, and only with synthetic sites.

## What has to change first (read-derived)

- **Node pin.** `lab.sh:33` and `probes/w2-instance.sh:21` default to Node 22.22.0. `official/dev`
  requires `^22.23.4 || ^24.22.1 || >=26.12.1` (`package.json:108`) and exits at start otherwise
  (`lib/server/runtime-policy.js:7-10`, `lib/server/server.js:26`). Read the floor from `engines`
  instead of pinning a version. `W2_NODE` already overrides it.
- **Install scripts.** `w2-instance.sh:29` runs `npm ci --ignore-scripts`. On `dev`, `npm ci` also
  builds the production bundle (`main.yml:272-273`). Check whether the pages load without it, and
  measure before relying on either.
- **No machine verdict.** A failed request prints ✗ but the exit status does not change
  (`journey.js:85-88`). Exit 1 means only an exception (`:543`) and exit 2 an unknown step
  (`:537`). Add `--json <file>`, writing one record per request and step:
  `{journey, step, site, request, status, ok, kind}`, where `kind` is `replayed`, `emulated` or
  `browser`. Exit 0, 1 or 2 with the meaning `tools/queue/gates/_gate.js` uses.
- **Emulated is not pass.** Steps marked "(emulated …)" predict what an app would decide
  (`journey-lab/README.md:90-92`, map §B6 `:522`). They are reported as `emulated` and never count
  toward `works`.

## Phase A: scripted journeys with screenshots (no agent)

- For each browser row in the README walkthrough tables (`README.md:99-224`), write a Playwright
  step. It opens a fresh context per identity (`tools/review/README.md:95-99`), performs the
  action, asserts what the "expect" column states where a DOM check exists, and takes a
  screenshot. A row with no reliable DOM check gets a screenshot and `not-run`. Never `pass`.
- Record `pageerror` events as failures (`tools/review/README.md:126-127`).
- Run the PR server in a container with no secrets. The lab's fake APNs and fake Dexcom Share
  servers run beside it.
- Bound the run: a journey choice selects only the sites it needs (README "The sites" table,
  `README.md:58-76`). Do not start all 15.

## Observed shapes (both phases)

- Put a recording reverse proxy between the replayed clients (and the browser) and each lab site.
  It logs method, path, query, auth style, request body, response status and body, per request,
  tagged with the `clients.js` builder, the journey step and the site.
- Edge-case runs (`scenario_class=edge`) drive the same proxy; the catalogue entry id becomes the
  observation's `scenario`.
- After the run, brief 05's extractor turns the log into `osaid-review-result/observed-shapes.json`:
  one observation per (client, scenario, collection, API version, method, path template), with
  field paths, types and value classes, never values. `clients[].source` is `replayed`, the commit
  is the `clients.js` evidence pin for that client, and `corpus_client` maps the builder to a
  `conformance/client-corpus/corpus.yaml` `clients[].id`.
- After the run, also read back the records each write produced (v1 and v3) and record their stored
  shape, so server-added fields are visible.
- The raw proxy log stays local (`artifacts/<lane>/<run>`); only the shape file goes in the
  artifact.

## Phase B: the agent

The agent gets the running sites, the screenshots tool and `agent_instructions`. It may only use
the browser and `lab.sh fire`/`status`, under a hard time stop. Its credential exists only in the
host step, never inside the PR container. It ends with notes and screenshots. A **separate,
memoryless reviewer** (a fresh model call that sees the step table, the screenshots and the agent's
notes, never its transcript) picks at most ten screenshots and proposes the verdict (patterns 5–6
in `00-PROPOSAL.md`). Under decision 5, an agent-only finding sets at most `inconclusive`.

## Fields (mirroring Nocturne's "Browser walkthrough" where it fits)

| input | type | choices / notes |
|---|---|---|
| `agent_instructions` | text, max 10000 | "What to check": numbered steps, the expected result, what to screenshot (Trio's wording, `projects.toml:47-51`). Phase B only (`show_if mode=agent`) |
| `mode` | choice | `scripted` (default), `agent` |
| `scenario_class` | choice | `common` (default): the journey map's everyday paths; `edge`: cases from brief 05's edge-case catalogue |
| `journey` | choice | `J1`…`J6`, `all`; with J1, a `path` choice A–G. `show_if scenario_class=common` |
| `edge_cases` | choice | catalogue groups from brief 05: `dedup`, `identifier`, `time` (timezone, `utcOffset`, clock skew), `units`, `batch` (order, size), `api-version`, `auth`, `all`. `show_if scenario_class=edge` |
| `clients` | choice | `loop`, `trio`, `aaps34` (v1 and v3), `aaps40-dev`, `xdrip`, `followers`, `nightscout-connect`, `all`. Replayed `clients.js` builders, except `nightscout-connect`, which is the real Node code the lab already runs against a fake Dexcom Share. A client with no builder for the chosen scenario is listed as not-run, never silently dropped |
| `dataset` | choice | `empty`, `14d`, `90d` (maps to the `rep-*` sites) |
| `units` | choice | `mgdl`, `mmol` |
| `browser` | choice | `chromium` (default), `firefox`, `webkit` (Nocturne's field) |
| `window` | choice | `desktop`, `phone` (Nocturne's field) |
| `compare_release` | bool | also run the same steps on 15.0.9 (`LAB_REF`, `up --ref`) |
| `agent_minutes`, `claude_model` | choice | as Trio's; Phase B only |

`pr_inputs`, `osaid_run` and the run name are the same as in brief 01.

## result.json mapping

| outcome | verdict |
|---|---|
| every replayed and browser step passes (emulated and not-run listed, not counted) | `works` |
| a replayed request or scripted browser assertion fails on the PR (and, with `compare_release`, passes on 15.0.9) | `broken` |
| the same step also fails on 15.0.9 | `inconclusive`, labelled "also on 15.0.9" |
| the lab cannot boot a site or seed it | `inconclusive` |
| agent-only finding | at most `inconclusive`, with its screenshot |

The run always exits 0 (`runs/results.py:37-39`). A run in which no step with an assertion ran is
`inconclusive`: sites booting is not a pass. `report.html` holds the step table and
screenshots as `data:` URIs, kept under 25 MB: use JPEG and downscale. `tested` follows brief 01.

## Acceptance

1. Phase A on unchanged `official/dev`, `journey=J4, clients=aaps-v3`: verdict `works`, with
   screenshots for J4 rows 5–6.
2. **Red control:** on a local branch, break one property a J4 step checks (for example, make the
   treatment delete leave the record counted). Expect verdict `broken`, the step named, and job
   exit 0. Revert it and see `works`.
3. An emulated step never turns a run `works` by itself. Check it with a run where only emulated
   steps run.
4. `observed-shapes.json` from acceptance run 1 validates against brief 05's schema, has at least
   one observation for `treatments` from `aaps-v3`, and carries the server sha, the `clients.js`
   pin and the scenario. **Red control:** change one field type in the `aaps-v3` treatment builder
   on a local branch (for example send `insulin` as a string); the next run's observation shows the
   new type and brief 05's differ reports `type-differs`. Revert it.
5. Phase B: a run whose `agent_instructions` asks for a check the lab cannot reach ends
   `inconclusive` and says why. An agent claim with no screenshot is rejected. The reviewer's
   verdict, not the agent's, is what `result.json` carries.

## Result to hand back

The worktree and branch, control outputs (verdict and exit status for each), one sample
`observed-shapes.json`, and what is still unmeasured. Write a handoff under
`/mnt/data/nightscout-workspace/artifacts/handoffs/`. Remove any containers you created.

## Autofill facts file outline (`autofill/crm-journey.md`, facts only)

1. **What a run does:** boots the PR build as lab sites (`AUTH_DEFAULT_ROLES=denied`, flag sets
   per app as in map §B1), seeds synthetic data, replays app requests copied from app source, then
   walks the browser steps.
2. **Where things are in Nightscout:** main page (chart, pills: IOB, COB, loop/OpenAPS, pump, ages),
   the careportal drawer and its event types, the Profile Editor, the admin page (subjects, tokens),
   Reports (Day to day, Daily Stats, Distribution, Hourly, Percentile, Weekly success, Treatments,
   Profiles, Loopalyzer), and the clock views.
3. **What the lab can reach:** replayed Loop, Trio, AAPS 3.4 (v1, v3) and 4.0-dev and follower
   requests; the real nightscout-connect against a fake Dexcom Share; a fake APNs log.
4. **What it cannot show:** a real app's import or accept decision (emulated only), delivery of a
   push to a phone, sound alarms, real CGM or pump hardware.
5. **What each choice means:** the journeys and paths in one line each; which `clients` set each
   journey needs; when `dataset` matters (J6 only); when `compare_release` is worth it (a suspected
   regression).
6. **Known issues not to re-report:** the README's list (`journey-lab/README.md` "Known issues").
