# Upgrade and rollback compatibility: 15.0.9 and 16.0.0

*Contributor-facing reference for maintainers and people who help operators. Living document, current at 2026-12-26.
Compared: `v15.0.9` (`c6a0d8ed6`, shipping) and the 16.0.0 candidate `official/dev` `31137ec29` (merged, not tagged).
Operator steps are in the product's [upgrade guide](https://github.com/nightscout/cgm-remote-monitor/blob/31137ec29/docs/upgrade-to-v16.md);
this page records what the data does. For this release pair it replaces the rollback parts of the
[September upgrade-path draft](../../docs/40-migration/operator-upgrade-path-2026-09-15.md).*

Labels: **R** = reproduced on 2026-12-26 ([how](#how-this-was-measured)). **read** = read from source at the two commits.
"Send again" means the uploader repeats an upload, for example because it never saw the reply.

Siblings: [releases of 2026](../../docs/40-migration/release-impact-2026.md) ·
[consumers](../../docs/40-migration/consumer-compatibility.md) ·
[settings and defaults](../../docs/30-design/platform/compatibility-settings-and-defaults.md).

## The answer

1. **The same database works in both directions (R).** 15.0.9 → 16 → 15.0.9 → 16 on one database: every step started,
   every page opened with no script error (Chrome's block on
   automatic sound aside), and each version read back the other's records unchanged.
2. **Upgrading rewrites no stored record (R).** 16 adds one unique index to each of seven collections. Old
   records keep their old form until something writes them again.
3. **The risk in a rollback is uploads that are sent again, not reads.** An AndroidAPS bolus, or
   carb entry of 12 g or more, stored by 16 can be stored a second time by 15.0.9, so insulin or carbs are **counted twice** (R).
   Its automatic small boluses (SMB) are not affected (R).
4. **The index stays after a rollback, and 15.0.9 does not know about it.** It prevents duplicates from simultaneous
   uploads, but an upload that reuses an identifier fails, and the rest of its batch can fail with it (R).
5. **Restore the old settings together with the old image.** `TRUST_PROXY=private`, which the upgrade guide offers, stops
   15.0.9 from starting (R).
6. **Do not run both versions on one database.** Each saw the other's new glucose reading late on its live display: up to
   52 s in this run (R).

## Upgrade: 15.0.9 to 16.0.0

| Area | What happens | Label |
|---|---|---|
| Stored records | None changed at start. API v1 and v3 lists, and v3 history for six collections, were identical before and after | R |
| Older mistakes | Not repaired. A target sent in mmol/L that 15.0.9 stored without units ([BF-194](../../docs/30-design/remedial/nightscout-backfix-register.md)), glucose stored as text, and profile times out of step (BF-300) stay as they are | R |
| Lost AndroidAPS meal part | 15.0.9 can store one record where AndroidAPS sent a bolus and carbs for the same moment. 16 cannot rebuild the lost part. If the app sends both again, 16 stores the missing one | R |
| Index | `identifier_unique` is built on entries, treatments, devicestatus, profile, food, activity and settings. Where records already share an identifier, that collection is reported as `blocked` and runs without it; the site starts | R |
| Access tokens | The same token works, if `API_SECRET` is unchanged | R |
| Signed-in sessions | End: the old session is answered 401. A client that keeps its access token signs in again | R |
| Browser settings | Kept (title, units and other saved choices). A saved `default` theme now shows the immersive page | R |
| Page cache | The new version's files replace the old ones after a load or two, with no clearing | R |

Also required, and not re-measured here: Node, the retired Dexcom and MiniMed bridges, viewer addresses and proxies
([release notes](release-notes.md#read-this-before-upgrading)).

## Rollback: 16.0.0 to 15.0.9

### What 16 stores, and what 15.0.9 does with it

"Control" is the same sequence with 15.0.9 in every step, so a difference is caused by having run 16.

| Record written by 16 | 15.0.9 reads it | 15.0.9 receives it again | Control |
|---|---|---|---|
| **AndroidAPS bolus and carbs at the same moment** (API v3) | Yes, as two records | **Stores a duplicate.** Sending the bolus adds a second bolus. Sending the carbs then overwrites that copy, which leaves the carbs twice (R) | One record, one part lost |
| **One AndroidAPS bolus, or one carb entry of 12 g or more** (API v3, event type `Meal Bolus`) | Yes | **Stores a duplicate**, with nothing else at that moment (R). SMBs and smaller carb entries (other event types) match, with no duplicate (R) | Updates the stored record (read) |
| Other API v3 records: target, note, glucose, device status, profile, food, settings | Same | Updates the stored record; no duplicate (R) | Same |
| Loop, Trio, xDrip+, careportal and socket treatments | Same | Updates or matches the stored record; no duplicate (R) | Same |
| API v1 device status, food, profile and activity | Same | Adds a second copy (R) | Same: 15.0.9 always does this |
| Glucose sent as text, stored as a number | Same | One record, with text again (R) | Stored as text |
| Target sent in mmol/L, stored in mg/dL with units | Same | **Overwrites 126/108 mg/dL with 7/6 and no units** (R) | Always stored as 7/6 (BF-194) |
| Profile, row times in step | Same | API v3 and socket: the app's out-of-step time comes back (R). API v1: adds a profile, as before | Never corrected |
| Treatments with the placeholder identifier `null` | Two records, no identifier | 16's two stay. The new copies overwrite an older record that still has the placeholder (R) | One record, overwritten each time |
| Deleted through API v3 | Hidden, still deleted | **Comes back** (R) | Same: 15.0.9 always does this |
| Marked read-only | Same | API v3: change and delete refused, 422 (R). API v1: a change is accepted again (R), so the lock no longer protects the record on every path ([D2](decisions.md)) | Same |

Editing by identifier (`PATCH`) and editing through API v1 (`PUT`) worked on records 16 had written (R).

**Who meets the duplicate.** AndroidAPS sends every bolus except an SMB, and carbs of 12 g or more, as `Meal Bolus` (read,
`BolusExtension.kt` and `CarbsExtension.kt` at `7e1d537d4`). 16 gives that type a new kind of identifier, which 15.0.9 does not
recognise (`lib/api3/shared/operationTools.js`). AndroidAPS keeps the identifier it was given, so only uploads whose reply was lost around the
switch are exposed (read). AndroidAPS 4.0.1 and `dev` do the same (read). The site counts such a record twice (R). An AAPSClient ignores a second
bolus that has pump ids but adds carbs twice (read), and deleting by the first identifier leaves the other copy (R). The upgrade guide links the same
[limit](https://github.com/nightscout/cgm-remote-monitor/blob/31137ec29/docs/runtime-upgrade.md#meal-uploads-through-api-v3).
Compare insulin and carbs with the pump or app before relying on the site's insulin and carbs on board.

### The index that stays

15.0.9 has no setting for it and does not mention it in its log until an upload fails.

| Upload to 15.0.9 | Index left in place | Index removed first | Label |
|---|---|---|---|
| Everything in the table above, and 31 fresh uploads | Works | Same result | R |
| The same new record sent three times at once, 20 rounds (API v3) | 20 stored, 40 answered 500, **no duplicate** | 60 answered 201, **40 extra copies** | R |
| API v1 glucose batch whose first record reuses an identifier | **500, none of the 3 stored** | 3 stored | R |
| API v1 glucose, 3 records with the same placeholder identifier | 500, 1 of 3 stored | 3 stored | R |
| API v1 device status, 2 records sharing an identifier | 500, 1 of 2 stored | 2 stored | R |
| API v1 profile copied with its identifier and a new start date | 500, not stored | Stored | R |
| Socket treatment with a stored identifier and another time | **Empty reply, not stored** | Stored | R |

No app in the [client corpus](../../conformance/client-corpus/README.md) is known to reuse an identifier for a second
record (read). Home-made scripts and unlisted apps are unknown. An app that repeats a failed batch unchanged never gets
past it, so **new glucose stops arriving and alarms that need it do not sound**.

**Size and hosting.** On 210,000 synthetic glucose records with identifiers the index took 9 MB and 0.4 s to build, after a
1 s duplicate check (R, MongoDB 8.0.40). Atlas's free tier has 0.5 GB for data and indexes together, and
[ignores `allowDiskUse`](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/), so on a very large collection the check runs out of memory (R at
1,050,000 records with disk use off, not at 210,000). Then, as for any build error, the log says so and the site runs without the index (read).
Azure Cosmos DB is not a supported database; its request-unit API creates unique indexes
[only on empty collections](https://learn.microsoft.com/en-us/azure/cosmos-db/mongodb/indexing), so the same path would apply (read). Neither
service was run.

To remove the index, start 16 once with `WRITE_IDENTIFIER_INDEX=drop` and then roll back; this removed all seven (R).
`off` leaves it enforced. A collection that was `blocked` never had it, so 15.0.9 behaves as before there (R).

### Settings

| Setting left from 16 | On 15.0.9 | Label |
|---|---|---|
| `TRUST_PROXY=private` | **Does not start**; the log names the setting. A hop count or address list works in both | R (`private`, `1`) |
| `JWT_SIGNING_KEY_FILE` | Ignored: sessions from 16 are answered 401 even with the same file | R |
| `UPLOAD_BODY_LIMIT` | Ignored: a 3 MB device status that 16 accepted is answered 413 | R |
| `THEME=2014` | Accepted. In-range readings are grey, but out-of-range ones are coloured, unlike `default` | read |
| `WRITE_*`, `PALETTE`, `READINGS`, `SOCKET_ALLOWED_ORIGINS`, `STATUS_REQUEST_LIMIT` | Ignored. 15.0.9 again accepts what 16 refused, including viewers on any address | R (starts), read |

No environment name that 15.0.9 reads was reused for something else (read, comparison of `lib/server/env.js`).

### Sessions, browsers and extra collections

- **Sessions.** Everyone signed in on 16 signs in again after the rollback, and people signed in on 15.0.9 do so again
  after the next upgrade (R). A key file carries sessions between copies of 16 only: one survived a restart of 16 (R).
- **Browsers.** 15.0.9 opened normally in a browser that had used 16, including one with the `reserved` theme saved (R).
  Saving settings in 15.0.9 replaces the theme choice.
- **Collections.** An ordinary site gains none (R). OIDC sign-in adds `auth_human_authority` and `auth_human_sessions`, and
  `scripts/treatment-history.js --apply` uses `nightscout_history_repairs`. 15.0.9 ignores all three (read).
- **OIDC people** lose their sign-in on 15.0.9. Keep the API secret or a token (read).
- **Multitenant roles** use PostgreSQL and have no rollback without a backup ([release notes](release-notes.md#notes-for-people-running-sites-and-writing-apps)).

## The second upgrade

Starting 16 again found all seven indexes `present` and changed nothing (R). Duplicates and overwritten targets made during
the rollback **stay**; 16 does not repair them (R). Sending a bolus again that 15.0.9 had lost to the same-moment carbs stores it (R).

If the index was dropped and 15.0.9 then stored shared identifiers, those collections come back `blocked` (R: four of seven
here). The log names `tools/identifier-duplicates.js`, but the Docker image does not contain it: the
`Dockerfile` copies only three files from `scripts/` and nothing from `tools/` (read).

## Database server

| Step | Result | Label |
|---|---|---|
| 15.0.9 on MongoDB 5.0.32 → 16 on 6.0.27, same volume | Works. Feature compatibility version (FCV) stays 5.0 | R |
| Back to 15.0.9 **and** 5.0.32, same volume | Works, because FCV was still 5.0 and the server was stopped cleanly | R |
| Forward again to 16 on 6.0.27 | Works | R |
| 15.0.9 on MongoDB 7.0.50, after 16 | Works | R |

The guide's advice stands: roll back the app and keep the database server. After FCV is raised to 6.0, starting 5.0.32 on
those files is not possible without MongoDB's own downgrade steps (not measured).

## Both versions at once

| | Lists by API | Live value, page and alarm input |
|---|---|---|
| 16 writes, 15.0.9 reads | at once | 52 s |
| 15.0.9 writes, 16 reads | at once | 4 s |

One reading each way (R). The other process learns of a write only at its next 60-second reload (read), so expect up to
about a minute. A token created on 15.0.9 was refused by a 16 that was already running (R). Snoozes are not shared, so both can alarm
(read, [census](../../docs/30-design/platform/single-site-replicas-proposal-2026-12-18.md)). Stop the old process before
starting the new one.

## Rollback checklist additions

The guide's [rollback section](https://github.com/nightscout/cgm-remote-monitor/blob/31137ec29/docs/upgrade-to-v16.md#if-you-need-to-roll-back)
already covers pausing writes, backup, image and probe. These results add:

1. Before upgrading, let uploaders finish, so that few uploads are waiting. Do the same before rolling back.
2. Put back the 15.0.9 settings, and `TRUST_PROXY` first.
3. Sign in again everywhere, and check that each follower and alarm display receives a new reading.
4. Search the 15.0.9 log for `identifier_unique`. If it appears, an uploader is being refused: see
   [the index](#the-index-that-stays).
5. Compare the last day's boluses, carbs and temporary targets with the pump or app.

## Questions for the maintainer (proposed)

1. **Should the index be dropped before every rollback?** Decided 2026-12-26: no. Drop it only when the 15.0.9 log shows
   `identifier_unique` ([decisions](decisions.md)).
2. **Should the guide name the `TRUST_PROXY=private` and index effects?** *Recommendation: yes, two sentences in its rollback
   section.* Today it says only "restore the app configuration" and "check indexes".
3. **Should the image include `tools/identifier-duplicates.js`?** *Recommendation: yes*, or change the log line. An operator
   on Docker cannot run the tool the log names.

## How this was measured

Synthetic data, one workstation, 2026-12-26. Trees by `git archive`, each with its own `npm ci`; Node 22.24.0 for both.
Default settings except `ENABLE`, a short `AUTH_FAIL_DELAY`, and where stated.

- **Sequence.** Each step sent 31 uploads through API v1, API v3 and the socket, shaped like Loop, Trio, xDrip+, AndroidAPS
  and careportal records. After the rollback, 15.0.9 received all of 16's uploads again, 31 new ones and ten edits and
  identifier reuses. Replies, record counts, stored documents, indexes and reads were compared.
- **Three runs of the sequence** on MongoDB 7.0.50: with 16 in steps 2 and 4; the 15.0.9-only control; and with `drop` before the
  rollback. The first was repeated on 7.0.50, and again with 5.0.32 and 6.0.27 alternating on one volume. The differences were the same each time.
- **Pages.** Chrome with one kept browser profile: dashboard, reports, profile, food, admin tools and a clock.
- **Single AndroidAPS records** (one bolus, one SMB, carbs of 15 g and 8 g, each alone at its moment): a separate small run on
  MongoDB 7.0.50, stored by 16 and sent again to 15.0.9 (`../verify/`).
- Counts of simultaneous uploads and the live-value delays come from one run each.

Retained locally: `/mnt/data/nightscout-workspace/artifacts/impact-2026-20261226/l2/` (scripts, results, logs, screenshots).

**Not covered:** real apps and phones, push delivery, alarm timing, Docker images and hosting platforms (servers ran from source), MongoDB 8,
replica sets and Atlas, a large or old real database, index build time, OIDC, nightscout-connect and the retired bridges
across a rollback, and rolling back to anything older than 15.0.9. How many sites will roll back is unknown.
