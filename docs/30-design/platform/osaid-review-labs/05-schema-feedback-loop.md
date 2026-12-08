# DRAFT brief 05: schema feedback loop (observed shapes, edge cases, differ, snapshot)

*Contributor-facing, 2026-12-08. Claims are read-derived unless marked verified (labels as in
`00-PROPOSAL.md`). Purpose: labs that exercise Nightscout drive schema definition forward. This
brief defines what a run records and how a recording becomes a pull request.*

**Before starting:** confirm the head commits below and that this task is still open (no later
brief supersedes this one; check the handoffs directory for a lane already running), and which
repository decision 1 in `00-PROPOSAL.md` chose. **Stop and report a mismatch rather than reaching
for the nearest thing that works.**

## Outcome

In `tools/lab/ns-lab/` on a local branch of the tooling repository:

1. `schema/observed-shapes.schema.json`, a JSON Schema for the artifact below, and a short format
   note beside it.
2. An extractor library that turns a request log (brief 02, brief 06) or matrix output (brief 03)
   into `osaid-review-result/observed-shapes.json`.
3. `edge-cases.yaml`, the edge-case catalogue below, as data that brief 02's `edge_cases` field
   and brief 06 read.
4. `./ns-lab shapes snapshot` and `./ns-lab shapes diff <observed-shapes.json>`, writing
   `shape-diff.json` and a section of `report.html`.

Lab runs never write to the alignment repository. Turning a finding into a pull request is a
separate, human-reviewed step (section "From finding to pull request").

## Source heads

- alignment `main` `12cd85d11e`: `conformance/client-corpus/corpus.yaml` (record shape in
  `conformance/client-corpus/README.md`, checker `tools/client-corpus/validate.py`),
  `specs/nsschema/{entries,treatments,devicestatus,profile}.model.json`,
  `specs/quirks/{entries,treatments,devicestatus,profile}.yaml` and `quirk.schema.json`,
  `specs/openapi/aid-{entries,treatments,devicestatus,profile}-2025.yaml`,
  `specs/openapi/upstream/cgm-remote-monitor/api-v1.yaml` and `api-v3.yaml` (copies of
  cgm-remote-monitor's swagger at `ca1652d6`), `tools/review/journey-lab/clients.js`,
  `docs/30-design/remedial/nightscout-backfix-register.md`
- cgm-remote-monitor `official/dev` `79144cbd006e1137bd776ffd56560debdf880e81`:
  `lib/server/swagger.yaml`, `lib/api3/swagger.yaml` (verified present)
- brief 01's lab skeleton

## Authorized outside the worktree

None beyond brief 01's (local Docker for a test run). Read-only use of `externals/`. **Nothing
pushed; no pull request opened.** A finding's pull request is drafted only under decision 7.

## The artifact: `observed-shapes.json`

One file per run, inside the `osaid-review-result` artifact. It records **types and value classes,
never values**: no glucose, insulin or carb amounts, no free text, no tokens, no secrets. Data is
synthetic anyway; this keeps the file small and safe to publish.

```jsonc
{
  "schema": "ns-lab/observed-shapes/1",
  "run": { "osaid_run": "…", "strategy": "journey|compare|client-code",
           "lab": { "repo": "<tooling-repo>", "sha": "<40 hex>" },
           "scenario_class": "common|edge", "started_at": "ISO-8601" },
  "server": { "repo": "nightscout/cgm-remote-monitor", "sha": "<40 hex>", "role": "pr|base",
              "version": "<from /api/v1/status>", "api_versions": ["v1", "v3"] },
  "snapshot": { "alignment_sha": "<40 hex>", "state": "current|stale|absent",
                "files": { "conformance/client-corpus/corpus.yaml": "<sha256>", "…": "…" } },
  "clients": [
    { "id": "aaps34-v3", "corpus_client": "androidaps",          // clients[].id in corpus.yaml
      "source": "replayed|real-code|synthetic",
      "repo": "AndroidAPS", "commit": "<40 hex>",                // the client commit
      "via": "tools/review/journey-lab/clients.js:<builder>"     // or the brief 06 driver
    }
  ],
  "observations": [
    { "id": "obs-0001", "client": "aaps34-v3",
      "scenario": "J2.3 | EDGE-ID-02 | <matrix cell id>",        // ties the shape to the scenario
      "collection": "treatments|entries|devicestatus|profile|food|settings|other",
      "api": "v1|v3|socket|internal",
      "method": "POST", "path_template": "/api/v3/{collection}",
      "auth": { "style": "secret|jwt|token-query|token-path|token-header|socket|none|internal",
                "outcome": "accepted|refused" },
      "query": [ { "name": "find[created_at][$gte]", "op": "$gte",
                   "value_type": "string-iso8601-fractional-Z" } ],
      "request": { "batch": { "is_array": true, "size_class": "1|2-50|51-1000|>1000" },
                   "fields": { "<path>": { "types": ["number"], "class": "…" } },
                   "nonscalar": ["boluscalc"] },
      "response": { "status": 201, "body_kind": "object|array|empty|text",
                    "fields": { "<path>": { "types": ["string"] } } },
      "stored": { "fields": { "<path>": { "types": ["…"] } },
                  "server_added": ["_id", "srvCreated", "srvModified", "identifier"] },
      "count": 3 }
  ]
}
```

`auth.style` uses the values `clients.js` already defines (`tools/review/journey-lab/clients.js:12-19`,
verified), plus `none` (anonymous) and `internal` (in-process, brief 03). Value types reuse the
corpus vocabulary where one exists (`string-iso8601-fractional-Z`, `timestamp-iso`, `uuid-string`;
`corpus.yaml` record shape). Field paths use dots and `[]` for array items, as the nsschema models
do (`boluscalc.foods[]._id`, `specs/nsschema/treatments.model.json`).

### Field-level detail per collection

`class` is the only place a value appears, and only as a token from a closed set.

| collection | fields always recorded (path → types, class) |
|---|---|
| **treatments** | `eventType` (class: the event type string, a closed vocabulary); time fields `created_at`, `date`, `mills`, `timestamp` (class: `iso-Z`, `iso-offset`, `iso-fractional`, `epoch-ms`, `epoch-s`); id fields `_id`, `identifier`, `id`, `syncIdentifier`, `pumpId`, `pumpSerial`, `NSCLIENT_ID` (class: `objectid-hex24`, `uuid`, `int`, `empty`, `null`); amounts `insulin`, `carbs`, `duration`, `rate`, `absolute`, `percent` (types only); `units`, `targetTop`/`targetBottom` with `units` class `mg/dl`/`mmol`; `enteredBy` (class: `present`); nonscalar paths such as `boluscalc.*` to depth 3 |
| **devicestatus** | `device` (class: prefix token, for example `openaps://`, `loop://`); `created_at`, `date`, `mills`; `utcOffset`; nonscalar subtrees `openaps`, `loop`, `pump`, `uploader`, `override`, `configuration` recorded as key paths with types to depth 4 (for example `openaps.suggested.reason → string`), never their values |
| **entries** | `type` (class `sgv`, `mbg`, `cal`, other); `sgv`, `mbg` (types only); `date` (class `epoch-ms`, fractional or not), `dateString` (time class), `sysTime`, `utcOffset`; `direction` (class: the trend vocabulary); `noise`, `filtered`, `unfiltered`, `rssi`; `device` (class: prefix token) |
| **profile** | `defaultProfile` (class `present`), `startDate`, `mills`, `created_at` (time class); `units` (class); `store` with profile names replaced by `<p1>`, `<p2>`; under each: `dia`, `timezone` (class: IANA or other), `units`, and `basal`/`carbratio`/`sens`/`target_low`/`target_high` as arrays of `{time, timeAsSeconds, value}` with their types and the array length class |

Every observation also records the **API version** (`api`), the **auth style**, the **client commit**
(through `client`) and the **scenario**, so each shape is traceable to a line of client code and a
step of a run.

## Edge-case catalogue (`edge-cases.yaml`)

Common cases are the journey map's everyday paths (J1–J6, `docs/60-research/remedial/journey-map-15.0.9.md`).
Edge cases are listed here with the corpus records and register entries that motivate them. Entries
whose defect is open on the shipping release are described by mechanism only; the lab carries the
exact inputs, the public text does not.

| id | group | mechanism exercised | cites |
|---|---|---|---|
| EDGE-DUP-01 | dedup | the same record re-sent (retry after a lost response) over v1, v3 and the socket | corpus `oref0-dedupe-delete`, `aaps-v1-socket-writes`; BF-09 (merged), BF-116 |
| EDGE-DUP-02 | dedup | two clients sending the same client-chosen identifier | BF-216 (open) |
| EDGE-ID-01 | identifier | a v1-created record read, edited and deleted through v3 by `identifier` | BF-109, BF-140, BF-145 |
| EDGE-ID-02 | identifier | `identifier` values that are empty, null, numeric or not strings | BF-142, BF-215 (open) |
| EDGE-ID-03 | identifier | delete by `_id` versus delete by a date `$in` list | corpus `trio-delete-by-id`, `xdripswift-delete-by-date-in`; QUIRK-ENTRIES-004, QUIRK-TREATMENTS-006 (`_id` not an ObjectId) |
| EDGE-TIME-01 | time | timestamps with and without offset, fractional seconds, epoch seconds versus milliseconds | QUIRK-ENTRIES-001 (fractional `date`), QUIRK-TREATMENTS-003 (ISO `timestamp`) |
| EDGE-TIME-02 | time | `utcOffset` disagreeing with the timestamp's offset; profile `timezone` not IANA | no quirk or corpus record yet: a candidate the lab would measure first |
| EDGE-TIME-03 | time | uploader clock ahead of or behind the server | BF-95; BF-181 (open) |
| EDGE-UNITS-01 | units | mmol/L values and targets on a mg/dL site and the reverse | BF-86, BF-118, BF-180 (open, safety-relevant); QUIRK-PROFILE-003 (four spellings of units) |
| EDGE-BATCH-01 | batch | array POSTs out of time order, and one bad item inside a batch | BF-116, BF-130 |
| EDGE-BATCH-02 | batch | large batches (size classes up to the clients' own limits) | corpus `limit` fields |
| EDGE-API-01 | api-version | the same logical write through v1 and v3, read back through the other | corpus records with both `transport` values |
| EDGE-AUTH-01 | auth | each auth style in `clients.js`, accepted and refused, including a read-only token attempting a write | `clients.js:12-19` |

The status of each BF entry is the register's, not this table's; read it there before quoting. A
new edge case is added with its mechanism and citation, never a recipe for a defect live on the
shipping release.

## Diff against the corpus and the specs

`./ns-lab shapes diff` matches each observation and classifies it. A class is reported, never a
gate by itself (no invented thresholds).

| against | match key | classes |
|---|---|---|
| `conformance/client-corpus/corpus.yaml` `uses[]` (only `source: replayed` or `real-code`) | `corpus_client` + `collection` + `transport` (= `api`) + endpoint (method, path template) | `matches`; `field-not-in-corpus` (observed request field absent from `write_fields`); `type-differs` (corpus type ≠ observed); `nonscalar-differs` (vs `nonscalar_writes`); `use-not-in-corpus` (no record for this client, collection, transport and endpoint); `corpus-not-observed` (informational: a record for an exercised scenario that the run did not see) |
| `specs/nsschema/<collection>.model.json` | field path | `undeclared-in-model`; `type-outside-model` (observed type not in the node's `types`) |
| `specs/quirks/<collection>.yaml` | the quirk's detector | an observation that a known quirk explains is tagged with its `QUIRK-…` id and not reported as new |
| `specs/openapi/aid-<collection>-2025.yaml` | operation and schema | `undocumented-field`, `type-outside-spec` |
| the **PR's own** `lib/server/swagger.yaml` (v1) and `lib/api3/swagger.yaml` (v3), read at the tested sha; the alignment copies in `specs/openapi/upstream/cgm-remote-monitor/` as a second reference | operation | `undocumented-status`, `undocumented-param`, `undocumented-response-field`, `documented-but-refused` (the document says the request is valid and the server refused it) |

Brief 03's `synthetic` observations are compared only with the models and quirks.

## Snapshot pinning

The differ always reads the sources from a snapshot, recorded in the artifact's `snapshot` block:
the alignment commit and a sha256 per file.

- **Alignment repo as the tooling repository:** the snapshot is the sparse checkout of the commit
  the workflow ran at; `alignment_sha` is that commit.
- **nightscout-deploy:** `./ns-lab shapes snapshot <alignment checkout>` copies the files into
  `tools/lab/ns-lab/snapshot/` with a `SNAPSHOT.json` naming the alignment commit and the hashes.
- **Refusing a stale snapshot, in both cases:** before diffing, the differ fetches the same paths at
  alignment `main` (`git ls-remote` plus `git archive`, or the GitHub contents API) and compares
  hashes. If any file differs, `snapshot.state` is `stale`, the diff is **not run**, and the report
  says which files moved. The observations are still emitted, because they do not depend on the
  snapshot. If `main` cannot be reached, the state is `absent` and the diff is not run either.
- A stale snapshot never changes the pull request's verdict; it only withholds the schema diff.

## From finding to pull request

1. **Reproduce.** A finding is a candidate until a second run at the same server sha and client
   commit shows the same observation. For a corpus addition, find the client source line at the
   client's pinned commit, as `conformance/client-corpus/README.md` "Adding a client use" requires.
2. **Alignment pull requests** (corpus, nsschema models, quirks, aid specs), drafted under decision
   7 in an alignment worktree: the record gets `basis: reproduced` (the corpus record shape allows
   it), evidence lines, and in `notes` the osaid-review run id, the lab sha, the server sha and the
   observation id. Run `python3 tools/client-corpus/validate.py --verify --externals <path>`,
   `make client-corpus-check` and `make schema-quirks-check`. The pull request title and body say
   `reproduced`. Adding a structured "observed in run" field to the corpus would be a separate
   change to `validate.py`; this brief does not make it.
3. **API-document pull requests to cgm-remote-monitor**: `undocumented-*` and `documented-but-refused`
   findings become fixes to `lib/server/swagger.yaml` or `lib/api3/swagger.yaml` on a branch from
   `official/dev`, following AGENTS.md §4's fix-branch rules. BF-169 (a v3 swagger statement about
   client-supplied `identifier`) is the precedent. After a merge, the alignment copies are refreshed
   with `tools/site/vendor_upstream_openapi.py`.
4. **A server defect, not a document error**, goes to the backfix register as a new `BF-` entry
   (allocated from its allocation line), described by mechanism if it is live on the shipping
   release.
5. Every pull request stays a draft until a person reviews it; agents never push.

## Acceptance

1. The schema validates a hand-written example for each of the four collections, and rejects one
   carrying a numeric value under `class` or any field named `secret` or `token` with a value.
2. The extractor, run on a recorded log from brief 02's acceptance run (or a fixture log built from
   `clients.js` descriptors), produces observations whose `client` commit equals the `clients.js`
   evidence pin for that client.
3. The differ on that output against a current snapshot: at least one `matches` per collection
   exercised (vacuity: zero observations or zero matches is reported as `inconclusive`).
4. **Red control (corpus):** in a scratch copy of the snapshot, change one `write_fields` type for a
   record the run exercises; the differ reports `type-differs` for that record. Restore and see
   `matches`.
5. **Red control (snapshot):** take a snapshot, then change `corpus.yaml` at the reference that
   stands in for `main` (a local bare repository); the differ reports `stale`, names the file and
   does not diff. Restore and see `current`.
6. **Red control (swagger):** remove one response code from a scratch copy of the PR's
   `lib/api3/swagger.yaml`; the differ reports `undocumented-status` for it.

## Result to hand back

The branch, the schema and catalogue files, control outputs, one sample `shape-diff.json`, and what
is still unmeasured. Write a handoff under `/mnt/data/nightscout-workspace/artifacts/handoffs/`.
