# Programme status — cgm-remote-monitor

*Contributor guide, updated 2026-12-21. The release contents identify the 16.0.0 candidate on
`official/dev`. The tenancy execution log records the separate multitenant candidates. Tables on
this page come from the [work queue](../../queue/README.md).*

## The three horizons

| Work | Where it stands | Where to review it |
|---|---|---|
| 16.0.0 release | `official/dev` is `813db2c64` (2026-12-21): the multitenant series, #9016 and ten later merges (#9017 BF-275, the beta docs #9019, the connector 0.1.1 pin #9025, the session signing key #9026, and report and v1 batch fixes); merged, not released. CI passed on `647768306` and the extended CI on `31b41e897`; on `813db2c64` it was running when read. #8824 is approved by a maintainer and waits on its checks. The tree is not frozen; #9012, #9014 and #9015 wait for 16.0.x. Canary sites report no noticeable change so far for Loop, or for Trio as far as seen (maintainer, 2026-12-18). OIDC sign-in and the multitenant roles ship as beta. The [path to the tag](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md) lists what is open, including extended CI, the rollback rehearsal, live alarms, uploaders, access, reports, hosting and the canary. | [16.0.0 contents](../../releases/cgm-remote-monitor-16.0.0/contents.md) · [testing notes](../../releases/cgm-remote-monitor-16.0.0/testing-notes.md) |
| Remedial | `v15.0.9` is the shipping tag. Check the affected version and the fix location on each defect before describing operator exposure. | [Backfix register](../30-design/remedial/nightscout-backfix-register.md) · [15.0.9 contents](../../releases/cgm-remote-monitor-15.0.9/contents.md) |
| Multitenant development | The series #8989, #8991, #8992, #8993 and #8994 is merged to `dev` (2026-12-18, `8921ebaa2`), ships in 16.0.0 as beta roles (maintainer decision, 2026-12-18) and is not released. The merged head `bfbe811da` has a tree equal to #8994's tested head; measured before the merge on `fca0d0f1a`: full suite exit 0, kind C5(1) PASS, Gate 1 111/114 with the 3 profile `mills` differences dispositioned, and on `5a57584e4` a prepaid 200 and a paid 3k C5(1) PASS (execution log). The 24 h soak on `420f91b11` ended C5(1) UNMEASURED (controller out of memory after the drain). BF-263 (multitenant sign-in delay) is open, after the release. #8898 (the pile) is closed with links by the maintainer. | [Component contracts](../30-design/tenancy/contracts.md) · [decisions in force](../30-design/tenancy/decisions-in-force.md) · [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) |

<!-- BEGIN GENERATED: horizons -->

| horizon | parcels | items | claimed `not-started` | claimed waiting on a person |
|---|---|---:|---:|---:|
| **Remedial** | `phase0`, `register-open`, `docs-truth` | 261 | 48 | 10 |
| **Modernization** | `release-train` | 62 | 10 | 3 |
| **Multitenant** | `tenancy`, `platform` | 207 | 44 | 4 |
| | **total** | **532** | **102** | **17** |

<!-- END GENERATED: horizons -->

<a id="status-words-merged-is-not-released"></a>

## Reading defect status and operator exposure

The register uses **open** for an outstanding defect, **fixed** for a repair on a branch,
**merged** for a repair integrated into application `dev`, and **released** for a repair in
a tag operators install. The table groups queue items by recorded exposure. One item can
cover several defect IDs. The affected versions and evidence are in the
[register](../30-design/remedial/nightscout-backfix-register.md).

<!-- BEGIN GENERATED: operator-exposure -->

| id | claimed state | defect |
|---|---|---|
| `ADV-ALARM` | `released` | GHSA-8849 - /alarm broadcasts to the whole namespace (BF-75, BF-76) |
| `ADV-CONFIG` | `needs-decision` | The readable-by-world warning, the careportal role, and the two settings behind both (BF-7 |
| `ADV-DDATA-SCOPE` | `merged-upstream` | adv/ddata-1600 - /api/v2/ddata withholds collections the caller cannot read (BF-253, GHSA- |
| `ADV-PUSHOVER-LOGS` | `merged-upstream` | adv/l5-1600 - Pushover receipts and recipient keys kept out of server logs (BF-254, GHSA-q |
| `ADV-RETRO` | `released` | GHSA-gjhc - loadRetro serves devicestatus to any socket (BF-79) |
| `ADV-SOCKET-AUTHORITY` | `merged-upstream` | adv/l2-1600 - sockets act on current permission; close at exp and on revocation (BF-252, G |
| `ADV-SOCKET-READONLY` | `merged-upstream` | adv/qc7h-1600 - socket update, unset and remove honour the read-only flag (BF-250, GHSA-qc |
| `ADV-STATUS-SECRETS` | `merged-upstream` | adv/secrets-1600 - websocket status filters settings as REST does (BF-251, GHSA-9f89, GHSA |
| `ADV-XSS-META` | `needs-decision` | GHSA-5mrq + GHSA-mjp4 - both closed in 15.0.8; metadata is wrong (BF-73, BF-74) |
| `BFQ-04` | `released` | BF-04 - the v1 operator allowlist - superseded by P0-K |
| `BFQ-09` | `merged-upstream` | BF-09 - socket dedup truthiness skips a falsy value |
| `BFQ-10` | `released` | BF-10 - mongod fatal-asserts at Docker's default nofile=1024 |
| `BFQ-100` | `released` | BF-100 - devicestatus, food and activity store a hex _id as a string |
| `BFQ-101` | `released` | BF-101 - API v3 id filters miss records stored with a string _id |
| `BFQ-102` | `released` | bf/object-id-consistency - one rule for a record's own hex _id across profile, devicestatu |
| `BFQ-103` | `released` | BF-103 - a split drag stores the old time, so IOB and COB ignore the move |
| `BFQ-107` | `released` | BF-107 - a failed treatments query ends the Nightscout process on 15.0.8 |
| `BFQ-111` | `released` | BF-111 - find[_id][$in] misses records stored with a string _id, for reads and bulk delete |
| `BFQ-112` | `released` | BF-112 - an auth subject created with a hex _id is stored as a string and cannot be delete |
| `BFQ-114` | `released` | BF-114 - an AAPS open-ended loop disable keeps loop and pump alerts off after the loop is  |
| `BFQ-115` | `released` | BF-115 - an entry or treatment with an unusable _id is stored with it, and one such value  |
| `BFQ-117` | `released` | BF-117 - an API v3 DELETE of a record stored twice leaves one copy valid; on #8758 v3 read |
| `BFQ-118` | `released` | BF-118 - on an mmol site, targets set without BG_HIGH are never converted, so low alarms c |
| `BFQ-119` | `released` | BF-119 - PUMP_WARN_ON_SUSPEND never raises a suspended-pump warning (issue #5622) |
| `BFQ-120` | `released` | BF-120 - the clock view shows an old reading as current when its data fetch fails (issue # |
| `BFQ-121` | `released` | BF-121 - two carb entries at the same time are stored as one, and the carbs of one are los |
| `BFQ-122` | `released` | BF-122 - records written, changed or deleted through API v1 never appear in API v3 history |
| `BFQ-123` | `released` | BF-123 - an AndroidAPS Profile Switch percentage is ignored in the basal, ISF and carb rat |
| `BFQ-125` | `released` | BF-125 - IFTTT Maker alarm events use translated level names; a failed call re-sends every |
| `BFQ-126` | `released` | BF-126 - an authorization subject without a name ends the server at every boot (issue #711 |
| `BFQ-127` | `released` | BF-127 - clock views opened from the menu are blank for a token viewer on a site that deni |
| `BFQ-128` | `released` | BF-128 - /pebble on an mmol site returns the delta in mmol when mg/dL is asked for (issue  |
| `BFQ-129` | `released` | BF-129 - GET /api/v1/entries/<id> for an id that names no entry answers 500 |
| `BFQ-133` | `released` | BF-133 - the COB pill's last-carbs detail can name an older carb entry than the newest one |
| `BFQ-134` | `released` | BF-134 - every Loop remote command leaves an APNs connection and a heartbeat timer open |
| `BFQ-136` | `released` | BF-136 - API v3 refuses an AndroidAPS write that lands on a record written through v1 (Fie |
| `BFQ-137` | `merged-upstream` | BF-137 - with more than one IFTTT Maker key, an alarm's Maker calls run out of order and a |
| `BFQ-142` | `released` | BF-142 - API v3 DELETE answers 404 for a record whose stored identifier is 0 or an array,  |
| `BFQ-145` | `merged-upstream` | BF-145 - API v3 PATCH and PUT by the shown id miss a record whose identifier is null, "" o |
| `BFQ-146` | `released` | BF-146 - API v3 treatments are held in the server's memory without mills: a late or edited |
| `BFQ-147` | `released` | BF-147 - two package.json overrides hold ajv and request's form-data inside published advi |
| `BFQ-149` | `not-started` | BF-149 - the Day to Day report draws a cancelled or replaced temp target or override for i |
| `BFQ-152` | `merged-upstream` | BF-152 - API v3 settings are admin-only through search and history, readable by identifier |
| `BFQ-154` | `blocked` | BF-154 - node-forge 1.4.0 (pinned in overrides) is inside an advisory range with no fixed  |
| `BFQ-156` | `merged-upstream` | BF-156 - API v3 auto-prune never handles its delete's result; a failed delete ends the pro |
| `BFQ-157` | `merged-upstream` | BF-157 - a treatment's glucose bubble is placed as mg/dL when its units are spelled mmol/L |
| `BFQ-159` | `merged-upstream` | BF-159 - the main page sometimes leaves for the Profile Editor while a profile exists, wit |
| `BFQ-160` | `merged-upstream` | BF-160 - the clock designer's link target is written with curly quotes |
| `BFQ-161` | `merged-upstream` | BF-161 - braces 3.0.3 (direct dependency) is inside a stack-exhaustion advisory with no fi |
| `BFQ-163` | `merged-upstream` | BF-163 - compression 1.8.1 (every response) is inside a high memory-leak advisory fixed in |
| `BFQ-164` | `blocked` | BF-164 - writes outside API v3 never reach the v3 storage socket |
| `BFQ-165` | `merged-upstream` | BF-165 - a treatment re-send matched by its fallback key is answered without _id |
| `BFQ-166` | `merged-upstream` | BF-166 - a profile re-sent with its own _id answers 500 |
| `BFQ-168` | `released` | BF-168 - the context chart's window sometimes cannot be dragged back to now |
| `BFQ-169` | `merged-upstream` | BF-169 - API v3's swagger says clients must not supply identifier, but the server keeps a  |
| `BFQ-170` | `merged-upstream` | BF-170 - API v3 stores a client's 24-hex body _id as a string, in the case sent |
| `BFQ-172` | `merged-upstream` | BF-172 - the Bolus Wizard Preview mixes the profile's units with the display units (#8819  |
| `BFQ-173` | `merged-upstream` | BF-173 - the Careportal Bolus Wizard mixes the profile's units with the display units, a k |
| `BFQ-174` | `merged-upstream` | BF-174 - the bolus calculator's profile picker is ignored; every value comes from the acti |
| `BFQ-180` | `merged-upstream` | BF-180 - a careportal temp target on an mmol/L site is converted to mg/dL twice when the h |
| `BFQ-181` | `not-started` | BF-181 - one future srvModified pins the shared write clock ahead, across restarts |
| `BFQ-183` | `merged-upstream` | BF-183 - the API v3 storage socket logs the supplied credential on a failed authorization |
| `BFQ-184` | `not-started` | BF-184 - API v3 /status apiPermissions reports only wildcard permissions |
| `BFQ-186` | `merged-upstream` | BF-186 - API v3 logs a whole record when a client's identifier differs from the computed o |
| `BFQ-187` | `not-started` | BF-187 - an entries pattern segment over the braces parser's input limit answers 500, not  |
| `BFQ-188` | `not-started` | BF-188 - with no client bundle the server exits at boot with an unexplained module error |
| `BFQ-190` | `merged-upstream` | BF-190 - an alarm on a page without a current reading cannot be silenced from the page |
| `BFQ-191` | `merged-upstream` | BF-191 - a stored treatment can stop the server process, and keeps doing so after a restar |
| `BFQ-193` | `merged-upstream` | BF-193 - the realtime socket and other write paths log every record written through them |
| `BFQ-194` | `merged-upstream` | BF-194 - API v1 drops the units of a temp target with no glucose value, so mmol/L targets  |
| `BFQ-195` | `merged-upstream` | BF-195 - a stale profile is pushed over the socket after a profile re-send |
| `BFQ-196` | `not-started` | BF-196 to BF-199 - API v1 error paths and the README's read window, found by PR #8858's ro |
| `BFQ-204` | `merged-upstream` | BF-204 - API v2 data-snapshot route returns the live 48 hours, not data framed at the requ |
| `BFQ-205` | `merged-upstream` | BF-205 - same-timestamp records are ordered differently between in-memory loads |
| `BFQ-206` | `merged-upstream` | BF-206 - a device IOB without a timestamp is dated by the server clock |
| `BFQ-207` | `merged-upstream` | BF-207 - sensor age keeps the earliest of a same-hour burst of Sensor Starts; the newest i |
| `BFQ-208` | `not-started` | BF-208 - an API v1 delete by a non-hex _id can answer 200 and announce a removal while not |
| `BFQ-209` | `merged-upstream` | BF-209 - two identical treatments sent over the socket within 2 s are stored as one, even  |
| `BFQ-210` | `closed` | BF-210 - a socket treatment without an amount is matched to a stored one that has one (clo |
| `BFQ-211` | `merged-upstream` | BF-211 - a delete by query in one collection empties all three in-memory caches |
| `BFQ-212` | `in-progress` | BF-212 - a chart-drag split leaves two treatments with one client identity; a re-send can  |
| `BFQ-213` | `merged-upstream` | BF-213 - the URGENT pump reservoir alarm is refused when the level comes from reservoir_le |
| `BFQ-214` | `merged-upstream` | BF-214 - a device-status delete by query leaves its cache empty until the next heartbeat |
| `BFQ-217` | `merged-upstream` | BF-217 - an override with no reservoir value throws in the pump plugin |
| `BFQ-219` | `merged-upstream` | BF-219 - a v1 treatments batch with a preBolus answers with more items than were sent |
| `BFQ-220` | `merged-upstream` | BF-220 - a duplicate _id inside a v1 batch answers 5xx after the items before it are store |
| `BFQ-221` | `merged-upstream` | BF-221 - a v1 treatment PUT reaches open pages up to about a minute late |
| `BFQ-222` | `merged-upstream` | BF-222 - API v3 autoPrune can leave pruned records in the server's cache |
| `BFQ-223` | `merged-upstream` | BF-223 - a saved API secret the site refuses blocks a valid ?token= link |
| `BFQ-224` | `merged-upstream` | BF-224 - a v1 filter with a plain value under the date field (find[created_at]=<ISO>) answ |
| `BFQ-226` | `merged-upstream` | BF-226 - an API v3 autoPrune of more than one record empties the type's cache with no relo |
| `BFQ-227` | `merged-upstream` | BF-227 - a late or repeated Pushover receipt callback answers 500 |
| `BFQ-241` | `merged-upstream` | BF-241 - one upload limit, UPLOAD_BODY_LIMIT, for entries, treatments and device status |
| `BFQ-242` | `merged-upstream` | BF-242 - notifications router parsers cap activity and food uploads at 100 KB |
| `BFQ-243` | `merged-upstream` | BF-243 - with SECURE_CSP=true the CSP report parser refuses API uploads over 100 KB |
| `BFQ-244` | `merged-upstream` | BF-244 - API v3 answers 500 for oversized or malformed request bodies |
| `BFQ-245` | `merged-upstream` | BF-245 - profile and food uploads capped at 1 MB; bring them under UPLOAD_BODY_LIMIT |
| `BFQ-246` | `merged-upstream` | BF-246 - linear mergeProcessSort in the shared dataloader (16.0.0) |
| `BFQ-247` | `merged-upstream` | BF-247 - preserve treatment history across parallel read orders |
| `BFQ-248` | `merged-upstream` | BF-248 - API v3 history continuation keeps records that share the page boundary's stamp |
| `BFQ-258` | `merged-upstream` | BF-258 - a secret or token that is not text is a failed sign-in, not a thrown exception |
| `BFQ-259` | `merged-upstream` | BF-259 - authorization.resolve without a client address calls back only when given a callb |
| `BFQ-260` | `merged-upstream` | BF-260 - reserved object names in request input never reach a property assignment; wrongly |
| `BFQ-261` | `merged-upstream` | BF-261 - the Docker image's browser bundle is built for the supported-browser list |
| `BFQ-285` | `merged-upstream` | BF-285 - create-by-identifier paths replace a read-only record (BF-250 residual) |
| `BFQ-286` | `merged-upstream` | BF-286, BF-287 - resource exhaustion on readable and unauthenticated paths |
| `BFQ-288` | `in-progress` | BF-288 - a wrong token in the query string or body is not counted as a failed sign-in |
| `BFQ-291` | `merged-upstream` | BF-291 to BF-294 - advisory fixes on dev that had no register row |
| `BFQ-298` | `merged-upstream` | BF-298 - a reading of 39, shown as LOW, raises no low alarm and ends an active one |
| `BFQ-299` | `in-flight-upstream` | BF-299 - an active glucose alarm ends as if glucose had recovered when the readings stop |
| `BFQ-300` | `merged-upstream` | BF-300, BF-301 - profile start times: one start per entry, and editor rows off the half ho |
| `BFQ-301` | `in-progress` | BF-302 - schedule start is an hour off on clock-change days |
| `BFQ-303` | `merged-upstream` | BF-303, BF-308 - a decimal comma is misread: dose fields (7,5 becomes 75) and the profile  |
| `BFQ-305` | `in-progress` | BF-305 - a report does not finish, silently, when a filter search is refused or busy |
| `BFQ-310` | `in-progress` | BF-310 - one food without carbs makes the bolus calculator count 0 g for every food |
| `BFQ-312` | `merged-upstream` | BF-312 - the reply to a Loop remote command says when it may still have arrived |
| `BFQ-313` | `not-started` | BF-313 - a failed Loop push logs the phone's push device token |
| `BFQ-314` | `merged-upstream` | BF-314 - an alarm threshold that cannot be right turns alarms off without telling the oper |
| `BFQ-315` | `merged-upstream` | BF-315 - a decimal comma in the profile editor's carbs absorption rate stores ten times th |
| `BFQ-316` | `not-started` | BF-316 - a filtered report can leave out days without saying so |
| `BFQ-317` | `not-started` | BF-317 - the API v2 summary gives the basal schedule wrong on clock-change days |
| `BFQ-318` | `merged-upstream` | BF-318 - in four languages the question before deleting old treatments names another colle |
| `BFQ-321` | `merged-upstream` | BF-321 - the page skips a reading of 39 when it places a treatment or grades an announceme |
| `BFQ-322` | `not-started` | BF-322 - a followed site loses the carbs of a meal with a pre-bolus time |
| `BFQ-323` | `not-started` | BF-323 - a followed site misses treatments entered late or with an earlier time |
| `BFQ-324` | `in-flight-upstream` | BF-324 - a followed site gets no readings while the source fails to answer for anything el |
| `BFQ-348` | `in-flight-upstream` | BF-348 - a Dexcom session that ends early stops the readings for up to a day |
| `BFQ-351` | `not-started` | BF-351, BF-352 - IFTTT refusals count as sent, and the All Clear limit has no effect |
| `BFQ-354` | `not-started` | BF-354 - a treatment sent again with its _id and a new identifier is stored twice |
| `BFQ-358` | `in-flight-upstream` | BF-358 - a copy of a site that reads Glooko gets no data after a restart |
| `BFQ-359` | `not-started` | BF-359 - a connector stores old data again when it cannot read the newest record at its st |
| `BFQ-367` | `merged-upstream` | BF-367 - the WebSocket library lets a visitor keep the server busy; public advisories, fix |
| `BFQ-371` | `in-progress` | BF-371 - the split view frames an address of any scheme |
| `BFQ-373` | `not-started` | BF-373 - pebble with a count of -1 and one reading is a server error |
| `BFQ-378` | `in-progress` | BF-378 - a reading dated far ahead stays the newest reading |
| `BFQ-40` | `released` | BF-40 - $exists is not read as a boolean on dev; fixed by bf/coercion |
| `BFQ-46` | `merged-upstream` | BF-46 - eleven API v3 variables bypass env.js, one family deletes data |
| `BFQ-47` | `released` | BF-47 - an ordinary subject edit destroys stored fields, on today's release |
| `BFQ-52` | `blocked` | BF-52 - an age reminder whose 20-minute window passed without a check was never sent |
| `BFQ-67` | `not-started` | BF-67, BF-86 - alarm thresholds quietly changed, or quietly kept when they cannot work |
| `BFQ-69` | `released` | BF-69 - the Bolus Wizard quick-pick chooser is built once, from nothing |
| `BFQ-71` | `closed` | BF-71 - any dateString key drops the default date window, and the window is not a control |
| `BFQ-72` | `merged-upstream` | BF-72 - an unauthenticated $regex can spend minutes of database CPU |
| `BFQ-87` | `released` | BF-87 - the root qs override holds the connector below its range and pins the server's que |
| `BFQ-90` | `released` | BF-90 - an alarm at a page with no reading throws in the client |
| `BFQ-91` | `released` | BF-91 - connector capture mode cannot find trace-axios for two sources |
| `BFQ-92` | `merged-upstream` | BF-92 - a page with no glucose reading never presents a server alarm, including device ala |
| `BFQ-93` | `merged-upstream` | BF-93 - food changes never reach an open page |
| `BFQ-95` | `needs-decision` | BF-95 - an uploader clock running ahead delays the stale-data alarm |
| `BFQ-98` | `released` | BF-98 - the connector reuses a reader subject without roles, so the BF-89 fix does not rep |
| `BFQ-99` | `released` | bf/profile-object-id - a profile posted with its own _id is stored as an ObjectId, and str |
| `BFQ-CAP01` | `not-started` | CAP-01 - Nightscout cannot be served from a sub-path |
| `BFQ-CONNECTOR` | `gate-not-met` | BF-42, BF-43 - master pins the leaking connector, with a violated axios override |
| `BFQ-ENV` | `needs-decision` | BF-48, BF-49, BF-50, BF-51 - four ways the configuration surface lies |
| `BFQ-MINIMED` | `not-started` | BF-44, BF-45, BF-85 - MiniMed ingestion divergences and the CareLink zero reading |
| `CONVERGE-RULES` | `done` | Storage backend rules converge: failed activity DELETE answered, only stored writes announ |
| `RT-PR-8815` | `released` | #8815 - a bearer token whose subject was deleted is refused instead of stopping the server |

<!-- END GENERATED: operator-exposure -->

## Where the work stands

Each cell counts manifest claims. Run the relevant item gate before acting on a claim.
An item marked `in-flight-upstream` has been handed to upstream. An item marked
`gate-not-met` has an outstanding measurement. A skipped gate supplies no passing result.

<!-- BEGIN GENERATED: state-matrix -->

| parcel | `not-started` | `in-progress` | `gate-not-met` | `ready-to-push` | `blocked` | `in-flight-upstream` | `merged-upstream` | `released` | `needs-decision` | `done` | `unsettled` | `closed` | `answered` | total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `phase0` | 3 |  |  |  |  |  |  | 18 |  | 1 |  |  |  | **22** |
| `release-train` | 10 | 2 | 1 |  |  |  | 26 | 15 | 3 | 1 |  |  | 4 | **62** |
| `register-open` | 38 | 9 | 1 | 1 | 3 | 4 | 95 | 58 | 5 | 1 |  | 5 |  | **220** |
| `tenancy` | 36 | 8 |  |  | 6 |  | 9 |  | 2 | 10 | 1 | 90 | 7 | **169** |
| `docs-truth` | 7 |  | 1 |  |  |  |  |  |  | 11 |  |  |  | **19** |
| `backfix2` |  |  |  |  |  |  |  | 2 |  |  |  |  |  | **2** |
| `platform` | 8 | 2 |  |  |  | 1 | 2 |  |  | 25 |  |  |  | **38** |

<!-- END GENERATED: state-matrix -->

<a id="the-two-constraints-neither-of-them-engineering"></a>

## Review and publication

The queue names the reviewer or reviewer group for each item. The maintainer owns
upstream publication. Pushing application `dev` or `master` can publish a development
or release image. The release record identifies the tag available to operators.

<!-- BEGIN GENERATED: reviewer-load -->

| the item is waiting for | items | share |
|---|---:|---:|
| Maintainer | 465 | 87% |
| SECURITY reviewer | 23 | 4% |
| Maintainer + a second human | 18 | 3% |
| SAFETY reviewer | 17 | 3% |
| Unassigned | 4 | 1% |
| Whoever edits it next | 3 | 1% |
| Upstream reviewers | 2 | 0% |
| **total** | **532** | |

<!-- END GENERATED: reviewer-load -->

For items awaiting a person, see [review and decision routing](NEEDS-A-HUMAN.md).
For the gate and source evidence behind an individual review, start with
[reviewer onboarding](REVIEWER-ONBOARDING.md).

## How to check any of this yourself

```bash
make queue-status                 # run static and unit gates
make queue-status ID=RT-16-RELEASE
make queue-check                  # validate records, generated views and links
```

The [roadmap](ROADMAP.md) gives the order of work. The
[definition of done](DEFINITION-OF-DONE.md) and [document control](DOCUMENT-CONTROL.md)
describe how evidence is retained.

<!-- BEGIN GENERATED: provenance -->

*Generated from `queue/work-queue.yaml` by `tools/queue/emit_views.py`. Manifest `measured_at` **2026-12-18**, against cgm-remote-monitor-official `85ae1bf4d` and this repository at `0e45ffe0`. Every state above is a **claim** about what the gates will say &mdash; `make queue-status` is the measurement.*

<!-- END GENERATED: provenance -->
