# 16.0.0 candidate `8921ebaa2`: measured differences from 15.0.9 and from pre-merge `dev`

*Contributor-facing. Measured 2026-12-18 on the workstation, synthetic data only, single site. Every
difference below is classified; the method and limits are at the end. Raw results are retained
outside Git (see [retained evidence](#retained-evidence)).*

## Trees and environment

| tree | commit | role |
|---|---|---|
| 15.0.9 | `c6a0d8ed6` (tag `v15.0.9`) | shipping release |
| pre-merge `dev` | `87128c87e` (merge of #9013) | `dev` just before the multitenant series |
| candidate | `8921ebaa2` (merge of #8994) | `official/dev` at measurement (`git rev-parse --short official/dev` after fetch: `8921ebaa2`) |

Each tree is a detached worktree with its own `npm ci` (no `node_modules` shared between trees).

| | measured |
|---|---|
| Node | v22.24.0, all labs, all trees (the 16.0.0 engine floor; 15.0.9 accepts it) |
| MongoDB, HTTP differential and request labs | 8.0.34 (`db.version()`), one tmpfs container per lab, `--ulimit nofile=64000:64000` |
| MongoDB, write-contract matrix | 7.0.50 (`db.version()`), one tmpfs container per tree, same ulimit. The November comparison used 7.0.43; 15.0.9's driver predates 8.0 |
| settings | defaults; the matrix sets `WRITE_IDENTIFIER_INDEX=off` on `87128c87e` and `8921ebaa2` only, as the November comparison did on merged `dev`, so identity cells can seed deliberate duplicates (not the release default) |

## Results by lab

| lab | comparison | compared | identical | differ | (a) | (b) | (c) | (d) | (e) | (f) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. HTTP differential (Gate 1, corpus replay) | `87128c87e` → `8921ebaa2` | 114 requests | 111 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| 1. HTTP differential (Gate 1, corpus replay) | 15.0.9 → `8921ebaa2` | 114 requests | 111 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| 2. write-contract matrix | `87128c87e` → `8921ebaa2` | 4,916 cells | 4,914 | 2 | 0 | 2 | 0 | 0 | 0 | 0 |
| 2. write-contract matrix | 15.0.9 → `8921ebaa2` | 4,910 cells (6 set aside) | 2,105 | 2,805 | 2,570 | 128 | 0 | 107 | 0 | 0 |
| 3b. field and time-format requests | `87128c87e` → `8921ebaa2` | 41 requests | 21 | 20 | 6 | 13 | 0 | 0 | 1 | 0 |
| 3b. field and time-format requests | 15.0.9 → `8921ebaa2` | 41 requests | 21 | 20 | 6 | 13 | 0 | 1 | 0 | 0 |

Classes: (a) intended supported change, (b) intended refusal of an unsupported shape, (c) quirk retained
deliberately, (d) bug eliminated, (e) remaining bug or issue, (f) regression. (c) counts *differences*;
retained quirks measured as identical are listed [below](#c-quirks-retained-measured-as-identical).
**No regression (f) was measured.** One remaining issue (e) was reproduced.

### Lab 1: HTTP differential (Gate 1), single site

`tools/join-gates/http-differential.js --candidate-mode single-site`, client corpus at
`conformance/client-corpus/corpus.yaml` `284c4f3100` (96 uses, 84 with a request shape, 114
requests). Both comparisons differ in the same 3 requests and in one field only, at 6 places:

| request | field | before | candidate | class | where it is decided |
|---|---|---|---|---|---|
| `nightscoutkit-profile-write#64 POST /api/v1/profile` (reply) | `[0].mills` | `"…"` (text) | number | (a) | release notes, "Stored differently" (profile `mills`); cut-plan §6.1 |
| `state profile v1` | `[2].mills` | text | number | (a) | same |
| `state profile v3` | `result[4].mills` | text | number | (a) | same |

This matches the earlier run on the series before its last update (111 of 114, the same 3). 15.0.9 and
`87128c87e` answer the corpus identically: the 3 differences are the series' own change. The first
attempt of the `dev` comparison ended `GATE_ERROR ECONNREFUSED` before any request (setup); the
immediate re-run completed and is the one reported.

### Lab 2: write-contract matrix

`tools/qc/write-contract-matrix.js` (`7b24de5351`) with `--batch`, as the November comparison
(`tools/qc/compat/README.md`); 15.0.9 with `tools/qc/compat/v15.0.9-harness-guard.diff` applied (no
`lib/server/storage-reads` on that tree), and its six `ws idread-fail` cells set aside as before.
Two runs per tree, each on its own MongoDB container, the three trees in parallel (2026-12-18 19:22Z to
20:18Z). **Repeatability:** each tree's run 2 differs from its run 1 in 0 cells outside `cache`/`wire`
(cache/wire only: 15.0.9 110, `87128c87e` 31, `8921ebaa2` 32). Comparing the run-2 pins gives the same
cells as run 1: `87128c87e` → candidate 2 cells, 15.0.9 → candidate 2,811 including the 6 set-aside
cells (2,805 without them). Every tree has 4,916 cells and no INVALID (liveness) cell.

**Prediction, written before the runs:** each tree's repeat differs only in `cache`/`wire`; 15.0.9 →
candidate about the 2,803 cells of November plus clinical-field and failed-write cells; `87128c87e` →
candidate tens of cells, all in clinical-field normalisation or failed-write replies. **Result:** the
series moved 2 cells, both clinical-field; the count was over-predicted because the matrix sends
well-formed bodies, which the clinical-field rule leaves unchanged. Nothing outside the predicted
groups moved.

**`87128c87e` → `8921ebaa2` (the series):**

| cell | before | candidate | class | basis |
|---|---|---|---|---|
| `entries v1 resend-oid` | seed `200 [1 _id]`, stored with an ObjectId | seed `400`, `record: _id must be a scalar value`, nothing stored | (b) | cut-plan §6.1 (an object in a declared scalar field is refused) |
| `treatments v1 resend-oid` | same | same | (b) | same |

The form sends `_id` as Extended JSON `{"$oid": "<24 hex>"}`. Reproduced with a minimal synthetic POST
per collection (`repro/oid-v1.json`): on all three trees API v1 devicestatus, food, activity and
profile already refused that `_id` (`400 Invalid _id format`), and API v3 and the socket refused it for
entries and treatments; the candidate makes API v1 entries and treatments refuse it too. No corpus
client sends `{"$oid"}`. See clarification K5.

**15.0.9 → `8921ebaa2`:** 2,801 of the 2,805 differing cells have exactly the after-value of the
November comparison (15.0.9 → merged `dev` `497d08c94`) and keep its group and verdict
(`releases/cgm-remote-monitor-16.0.0/compat/groups.yaml`). The other 4 are the 2 series cells above
and 2 that moved on `dev` after `497d08c94`:

| cell | 15.0.9 | candidate (same on `87128c87e`) | class | basis |
|---|---|---|---|---|
| `devicestatus v1 batch-storage-fail-mid` (and `+results`) | `500`, body `{status,message,description}` "Mongo Error" | `500`, body `{status,message}` "Storage Error" | (d) | BF-257 (merged #8942) |

The extra write operation on item 0 of those two cells (`writes 0:1` → `0:2`) was already on
`497d08c94` and is in November's group (a) "No value change"; the stored record is the same.

Class mapping of the November groups (cells): (a) intended supported change: f identifier format 1,886,
b duplicate avoided 407, q reply only 59, p new profile, identifier dropped 57, g shared identifier pick
48, a write path only 47, d1 deleted stays deleted 28, d2 21, c2 socket re-send now written 11, d3 6
(2,570). (b) intended refusal: s API v3 client `_id` refused 102 (100 from `dev`, 2 from the series), r
refused where stored 26 (BF-170) (128). (d) bug eliminated: e error now answered 64, r0 error becomes
refusal 20, tt Temporary Target units 12 (BF-194), bt socket batches 9, BF-257 2 (107). The groups e, r0
and bt name no BF id in `groups.yaml`.

### Lab 3: client corpus

`make client-corpus-check`: `OK: 18 clients, 96 uses, 237 evidence items`.

**Replay.** Gate 1 *is* the corpus replay: it sends every use with a recorded `METHOD /api/...` shape
(84 of 96). The 12 it skips, mapped:

| use | transport | covered by | |
|---|---|---|---|
| `aaps-v1-socket-writes` | socket `dbAdd`, `dbUpdate`, soft delete as `dbUpdate isValid:false` | matrix `ws` cells `create`, `update`, `softdelete`, `resend-*` on treatments, entries, devicestatus, profile, food | covered (synthetic bodies, not AAPS's own) |
| `ns-client-socket-edits` | socket `dbAdd`/`dbUpdate`/`dbUpdateUnset`/`dbRemove` treatments | matrix `ws` treatments `create`, `update`, `tt-unset-*`, `harddelete` | covered |
| `ns-client-loadretro` | socket read | none here | not covered |
| `ns-dataloader-entries`, `-treatments`, `-devicestatus`, `-activity-profile-food` | in-process reads | none here directly; Gate 1's state reads use the same stored data | not covered |
| `glupredkit-reads`, `cgmsim-lib-reads`, `oref-digital-twin-reads`, `nightscout-cgm-skill-reads` | v1 reads, census only (no value types) | their operators are replayed for other clients (`created_at` `$lte` in 9 requests, `dateString` bounds in 6, `date` `$lte` in 1, `eventType` equality in 9) | operators covered |
| `glycemicgpt-reads` | v1 reads incl. `find[_id][$gt]` cursor pagination | probe `repro/idgt.json`: 2 of 2 newer records returned on all three trees | covered by probe |

**3b. Field and time-format requests.** The corpus records value types coarsely (`string-iso8601`),
and the replay writes every time as `toISOString()`, so Gate 1 cannot see the clinical-field rule's
time and number checks. A request lab (`harness/timefmt-lab.js`, 41 single-item writes through API v1
and API v3, each at its own instant, stored state read from MongoDB) sends the shapes real uploaders
use and the edge shapes the rule names:

| shape | 15.0.9 | `87128c87e` | candidate | class |
|---|---|---|---|---|
| entry `dateString`/`sysTime` `2026-12-17T10:00:00.123-0800` (xDrip+ `SimpleDateFormat …SSSZ`, `NightscoutUploader.java:664`) | stored, UTC ISO, `utcOffset -480` | same | same | identical |
| `-08:00`, `+05:30`, space separator with offset, no milliseconds with `Z` | stored | same | same | identical |
| treatment `created_at` with `-0800` (v1) and `date` with `-0800` (v3) | stored | same | same | identical |
| entry `sgv: "120"`; entry `date: "<ms>"`; profile `mills: "<ms>"`; v3 treatment `carbs: "15"` | stored as text (the entry with a text `date` was not returned by the lab's API v1 reads) | same | stored as numbers | (a) ×4 |
| `utcOffset` derived as `-0` (entry with no `dateString`; v3 treatment with `Z`) | `-0.0` stored | same | `0` | (a) ×2, cut-plan §6.2 |
| `dateString` or `created_at` with no offset (v1 entry, v1 treatment with and without ms, v3 treatment) | stored, read as UTC | same | 400 | (b) ×4 |
| entry `dateString` date only; RFC 2822 text | stored | same | 400 | (b) ×2 |
| entry `dateString` 2 s from `date` | stored | same | 400 | (b) |
| entry `sgv: [120]`; treatment `notes: ["a"]` | stored | same | 400 | (b) ×2 |
| treatment `carbs: "abc"` | stored with `carbs` dropped | same | 400 | (b) |
| v1 treatment `created_at: ""` or `null` | stamped with server time | same | 400 | (b) ×2 |
| v1 treatment `created_at: <epoch ms number>` | converted to ISO, stored | same | 400 `created_at must be an ISO 8601 date string` | (b), clarification K1 |
| treatment `eventType: ["Meal Bolus"]` | **500 "Mongo Error"** | 400 | 400, plus a `Warning` header | (d) vs 15.0.9 (`declared-types-trusted`, on `dev` before the series); (e) vs `87128c87e`, see E1 |
| `insulin` `""`, `null`, `false` (v1); `carbs: "15"` (v1); `duration: "30"` (v1) | field removed / converted | same | same | identical |
| devicestatus nested `-0800` times; `uploaderBattery: "80"` | stored as sent | same | same | identical (nested and undeclared fields are outside the rule) |

## (e) remaining issues and (f) regressions

| id | class | what | mechanism | evidence |
|---|---|---|---|---|
| E1 | (e) | An API v1 treatments upload refused by the clinical-field rule carries `Warning: 299 - "N of M treatments refused by WRITE_VALIDATION; …"` although `WRITE_VALIDATION` is unset (off). An operator or app author reading the header looks for a setting that is not on. Entries use the generic wording (`N of M entries refused`). No stored-data effect. | `lib/api/treatments/index.js:190-201` (`validationWarning`) names WRITE_VALIDATION for every refused slot except rules `identifier-format` and `resend`; rule `clinical-field` is not excluded. | **reproduced** on `8921ebaa2` in 8 of 8 refused API v1 treatment cases of lab 3b (`timefmt/run1.json`); `87128c87e` sends no Warning for its one comparable refusal (`eventType` array) |

No (f): no request or cell a corpus client sends changed outside a named decision; every corpus shape
in Gate 1 answers as on 15.0.9 apart from profile `mills`, and xDrip+'s `-0800` time text is accepted
unchanged.

## (c) quirks retained, measured as identical

| quirk | measured | decided in |
|---|---|---|
| an API v3 search without `sort` keeps the existing (insertion) order on a single site | Gate 1: every v3 read identical on all three trees | cut-plan §6 ("Not a change, a kept difference"; C4(7) date-first order is multitenant only) |
| a numeric entry `date` with a fractional millisecond is stored as sent | lab 3b `e-date-frac`: identical on all three trees | cut-plan §6.3 |
| two API v1 treatments with the same `created_at` and `eventType` land in one record | seen in an invalid first pass of lab 3b (`timefmt/run0-invalid-shared-instant*`), identical on all three trees | long-standing API v1 treatments upsert; the deciding record was not traced in this pass |

## Clarification items (supported or not is not said)

| id | behaviour (measured unless marked) | proposed wording |
|---|---|---|
| K1 | v1 treatment `created_at` sent as a number (epoch milliseconds) was converted by 15.0.9 and is refused by 16.0.0 | add to "Refused": "A `created_at` sent as a number instead of date-and-time text (for example `1734451200000`)." |
| K2 | "Stored differently" reads as if 15.0.9 stored times as sent. Measured on API v1 POST, 15.0.9 already stored `created_at`, `dateString` and `sysTime` as UTC ISO with `utcOffset`, already dropped `""`/`null`/`false` from treatment `insulin`, and already turned treatment `carbs: "15"` into 15. What is new: text numbers in entries (`sgv`, `date`), profile `mills` and API v3 treatments become numbers; a derived `utcOffset` is `0`, never `-0`. | "Stored differently: a number sent as text is now stored as a number in every write path (before, entries, profiles and API v3 stored the text). Times were already stored in UTC through API v1; this now applies to every path." (Check the socket path before adopting; this lab measured v1 and v3.) |
| K3 | The rule is applied by the API v1, API v3 and socket handlers, not by the storage layer: in-process writers (the bundled nightscout-connect, Share bridge and MiniMed Connect plugin) are not checked. *Read-derived:* `clinical-fields.normalize` is called only from `lib/api/shared/batch-reply.js:118,159`, `lib/api3/shared/operationTools.js:214`, `lib/server/socket-write-handlers.js:328,598` (and restore/archive tooling). | "The rule applies to records sent to Nightscout over its APIs and live connections. Data that Nightscout's built-in connectors write is not checked." Plus a note that nightscout-connect's CareLink source passes the vendor's `dateTime` text into `created_at` (`lib/sources/minimedcarelink/index.js:99-130`, nightscout-connect `04102f9`); when run standalone against API v1 those treatments are refused if that text has no offset. Its format is not in the source: measure before release. |
| K4 | "number field" means a top-level field the API schema declares as a number: devicestatus `uploaderBattery: "80"` stays text. | "…in a field the API documentation declares as a number (for example `sgv`, `carbs`, `insulin`, `mills`)." |
| K5 | API v1 entries and treatments now refuse an `_id` sent as an object (Extended JSON `{"$oid": …}`), as v1 devicestatus, food, activity and profile, API v3 and the socket already did. | add `_id` to the "a list or a group of values where one value belongs" examples, or a contributor note in the API changes. |
| K6 | Offsets without a colon (`-0800`, xDrip+'s format) and a space instead of `T` are accepted. | in "Refused", after "(`Z`, or for example `+01:00`)": "`+0100` without the colon is also accepted". |
| K7 | A failed API v1 write answers 500 "Storage Error" for device status but still 500 "Mongo Error" with a `description` member for entries and treatments (matrix `batch-storage-fail-mid`). Cut-plan §6.13 names "Storage Error" only for deletes. | say which wording apps see for a failed write, or align the three; no stored-data effect. |

## Limitations

- Single site only; no multitenant role was started. MongoDB 7.0.50 (matrix) and 8.0.34 (other labs);
  the 5.0 floor was not run.
- The matrix runs with `WRITE_IDENTIFIER_INDEX=off` on the two 16.0.0 trees, a measurement accommodation
  carried over from November; the default `try` index is covered by November's separate batch lanes,
  not re-run here.
- Inherited classification: 2,801 cells keep November's verdicts because their candidate values equal
  the merged-`dev` `497d08c94` values November classified; they were not re-judged one by one.
- Lab 3b covers 41 hand-chosen shapes over API v1 and API v3 POST; socket and update/PATCH paths for
  the same shapes, and the in-process writers (K3), were not sent.
- The corpus replay synthesises bodies from recorded value types, not from captured client traffic;
  no client application ran. Socket reads, the data loader and `loadRetro` (5 uses) are not covered.
- One run of Gate 1 per comparison (deterministic replay; the matrix carries the repeat).

## Commands

```bash
# trees
git -C externals/cgm-remote-monitor-official worktree add --detach /mnt/data/nightscout-workspace/worktrees/rc16diff-<tree> <commit>
(cd /mnt/data/nightscout-workspace/worktrees/rc16diff-<tree> && npm ci)
# lab 1 (harness copy: container name prefix rc16diff-, --ulimit nofile=64000:64000; diff retained)
node harness/http-differential.js --candidate <cand tree> --reference <ref tree> --corpus corpus.json --out <dir> --candidate-mode single-site
# lab 2, per tree, twice (run1, run2), one mongo:7.0 container per tree
WC_WORKTREE=<tree> WC_MONGO=mongodb://127.0.0.1:<port> [WRITE_IDENTIFIER_INDEX=off] node harness/wcm.js --batch --out matrix/<run>/<tree>.json
python3 harness/matrix-analyze.py      # repeatability, both diffs, November inheritance
# lab 3
make client-corpus-check
node harness/timefmt-lab.js <port> timefmt/run1.json v1509=<tree> dev87128=<tree> cand8921=<tree>
node harness/oid-repro.js <port> repro/oid-v1.json ...;  node harness/idgt-probe.js <port> repro/idgt.json ...
```

Machine-readable counts: `releases/cgm-remote-monitor-16.0.0/compat-8921ebaa2/`.

## Retained evidence

`/mnt/data/nightscout-workspace/artifacts/rc16-differential-20261218/` (local, outside Git): harness
copies and their diffs, Gate 1 `results.json` and logs for both comparisons, the six matrix pins and
logs, `matrix/analysis.json`, lab 3b requests, replies and MongoDB dumps, the reproductions, and the
environment files.
