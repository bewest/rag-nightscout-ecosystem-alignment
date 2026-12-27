# Consumer compatibility: Nightscout apps against the 2026 releases

*Contributor-facing reference, for maintainers, app authors and people who help operators. Living document, current
at 2026-12-26. Servers compared: `15.0.3` (`91cd60103`, 2025), 15.0.6, 15.0.7, 15.0.8, `v15.0.9` (`c6a0d8ed6`, shipping)
and the 16.0.0 candidate `official/dev` `31137ec29` (not tagged). 15.0.4 and 15.0.5 were not run: they serve the same API as
15.0.6 ([releases](release-impact-2026.md#1504-1505-1506-node-22)).*

Labels: **R** = reproduced on 2026-12-26 by sending the request to the servers ([how](#how-this-was-measured)).
**R-lab** = reproduced by the parallel compatibility run on `31137ec29`, recorded as
[R31](../30-design/remedial/rc-16.0.0-integration-record.md#r31---compatibility-re-run-on-31137ec29-2026-12-26). **read** = read-derived from source at the commit named. **No app was run.** What an app sends, and
what it does with a reply, is always **read**.

This is now the current answer on clients. It replaces the conclusions of
[client-impact-8921ebaa2](../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md), which stays the
evidence for each upload shape. Siblings: [releases of 2026](release-impact-2026.md) ·
[upgrade and rollback](../../releases/cgm-remote-monitor-16.0.0/upgrade-and-rollback.md) ·
[settings and defaults](../30-design/platform/compatibility-settings-and-defaults.md).

## The answer

1. **Old apps on 16.0.0: the main ones keep working without an update.** The usual uploads and reads of AndroidAPS, Loop, Trio,
   xDrip+, xDrip4iOS, nightguard and oref0 gave the same result as on 15.0.9, or a documented harmless change (**R**).
2. **New apps on an old server: they work back to 15.0.3 for what was tried** (**R**), with older defects as the
   price. The upgrade that helps clients most is to **15.0.9**, not 16.0.0 ([table](#what-each-release-step-changed-for-apps)).
3. **At risk on 16.0.0:** home-made scripts that send a time without an offset, xDrip+ on phones that write Bengali,
   Devanagari or Burmese digits, viewers on another web address, AndroidAPS followers paired by hand, and an AndroidAPS
   **main phone** whose role was made by hand without settings admin ([below](#androidaps-main-phone-on-a-hand-made-role)).
4. **A refusal is rarely visible to the user.** Depending on the app, a refused record is dropped, or it holds up
   everything queued behind it. Either way, glucose, insulin or carbs are missing on Nightscout and its followers, and
   alarms that need them do not sound ([table](#what-each-app-does-when-the-server-refuses)).
5. **The last security merge (#9027) touches no known app's normal traffic.** One reply shape needs a decision:
   AndroidAPS 3.4 cannot read a refused live-connection update ([below](#androidaps-34-and-a-refused-update)).

## What each release step changed for apps

All **R** unless marked. "Same" means the same status and the same stored result.

| Step | What changed | Who gains or loses |
|---|---|---|
| 15.0.3 → 15.0.6 | Nothing in the 39 probes | nobody |
| → **15.0.7** | A Loop override sent again after a change, and its delete, answer 200 and work. Before, both answered 500 and the override stayed | **Loop** gains. **xDrip+ and others that choose their own 24-character `_id`** lose: records stored by 15.0.6 or earlier are not found by that id until 15.0.9 (BF-102, read) |
| | An entries upload to `/api/v1/entries` with no `Accept` type is answered in JSON. Before: tab-separated text | nobody known; scripts that parse the reply |
| → 15.0.8 | Nothing in these probes. Free text is cleaned before storage, batches are capped at 10,000 (read) | nobody known |
| → **15.0.9** | A treatment AndroidAPS deleted no longer appears in API v1 lists | every v1 reader: insulin and carbs no longer counted after a delete |
| | Careportal and other v1 records appear in API v3 history | **AndroidAPS** receives caregiver entries |
| | Bulk delete by a list of dates answers 200 and deletes. Before: 500, nothing deleted | **xDrip4iOS** |
| | An unreadable `count` answers 400 (before: rows). `count=0` with no dates returns rows (before: none). An unknown entry id answers 200 with an empty list (before: 500) | scripts; no known app sends these ([15.0.9 survey](../../reports/consumer-impact-15.0.9/lab-results.md)) |
| | An old login whose token was deleted answers 401 (before: 403) | AndroidAPS and nightguard renew on either (read) |
| → **16.0.0** | A time without an offset is refused: v1 entry and treatment, API v3, socket | **home-made scripts**, a few legacy tools |
| | `created_at` as a number is refused | scripts |
| | Numbers sent as text are stored as numbers; empty numbers are left out | strict readers gain |
| | Persian and Arabic-Indic digits are stored at the event time. Before: at the time of receipt | **xDrip+** on those phones gains |
| | A 1.5 MB device status batch and a 150 KB food upload are accepted. Before: 413 | uploaders of very large records. Loop gains little: 50 full statuses are about 0.1 MB (R) |
| | A live connection ends after its token is deleted: designed for 30 s, measured under 40 s. Before: it kept receiving data | followers on a rotated token stop: check each one |
| | A settings document read by a token without settings admin answers 404. Before: 200 | hand-paired **AAPSClient**, and an **AndroidAPS** main phone on a hand-made role ([way back](../30-design/platform/compatibility-settings-and-defaults.md#reads-searches-and-live-connections)) |
| | API v3 status reports settings permissions as granted (`cru`). Before: `r` for the same role | AndroidAPS 4.0.1 no longer needs its workaround |
| | Search patterns with more than three open wildcards answer 400; excess simultaneous ones answer 503 with `Retry-After: 1` | the reports page, home-made reports |

## Known apps on 16.0.0

Prevalence is a class from the app's role and maintenance state, not a count: **major**, **moderate**, **small**,
**legacy**. "Read at" is the commit the app's behaviour was read from.

| App (read at; newest release) | Class | Old app on 16.0.0 | New app on an older server |
|---|---|---|---|
| **AndroidAPS 4.x** (4.0.1 `9c8787bc0`, latest release; `dev` `459aff312`) | major | Same: 21 treatment shapes, re-send, edit, delete, profile, device status, settings (**R**). A client paired by hand with a read-only role misses settings, not glucose. `dev` clears a food's fat, protein, energy or glycemic index with a `null`, which 16.0.0 ignores (BF-309) | Pairing a client phone (role, token, permission check, settings) worked on every release (**R**). Below 15.0.9 caregiver entries do not reach it |
| **AndroidAPS 3.4.x** (`598e2eb39` = 3.4.2.6) | major, declining | Same over the live connection (**R**). Its API v3 plugin was run with 4.x shapes only. See [refused updates](#androidaps-34-and-a-refused-update) | Not applicable |
| **Loop** (3.14.16, latest release; Nightscout pins unchanged since 3.14.9; `dev` = 3.17.0, not released) | major | Same (**R**), and better when a reply was lost: a re-sent dose or carb entry is answered with its `_id` (BF-165), so later edits and deletes reach the site. On 15.0.9 they are skipped (server R, app rule modelled) | Overrides cannot be changed or deleted on 15.0.6 or older (**R**) |
| **Trio** (1.1.0 `3491b2b12`, latest release; 1.0.2 `0b29cd534`; `dev` `acacc2ee0`) | major | Same: glucose, carbs, delete by id, carb read (**R**). Better for 1.1.0 when a reply was lost: 15.0.9 names no `_id`, and 1.1.0 then refuses remote boluses for up to 6 hours (ids R, refusal read) | Same on every release (**R**), with 1.1.0's lookup by `id` and date (**R** on 15.0.9 and 16.0.0) |
| **xDrip+** (`1ed76004`; upload files identical in the 2026-12-22 nightly) | major | Same for entries, treatments and follow (**R**). Localized digits: next section | Same (**R**), apart from BF-102 on 15.0.7 and 15.0.8 |
| **xDrip4iOS** (`c268542e`; sync code reworked by 7.4.0, partly re-read) | major | Same (**R**) | Bulk delete fails on 15.0.8 or older (**R**) |
| **LoopFollow** (`4a74b781`; 9.0.0 request code re-read) | major | Live connection with a token works (**R**). Reads only | Same (**R**) |
| **nightguard** (`75404bd2`; 4.7.0 partly re-read) | moderate | Text times and empty numbers are now stored cleanly (**R**) | Stored as text, as before (**R**) |
| **LoopCaregiver** (`23057183`) | moderate | Same: reads, and remote overrides, boluses and carbs. The pushed content is equal (**R**, Apple's service stubbed) | Same on 15.0.9 (**R**) |
| **nightscout-connect**, built in | major | Not checked by the new record rule ([BF-274](../30-design/remedial/nightscout-backfix-register.md)) | Not applicable |
| **nightscout-connect**, run separately (`04102f9d`; 0.1.1 re-read) | small | Refused when it copies old records without an offset; the same window is retried | Its filters work on every release (**R**) |
| tconnectsync (`7c4b2f4d`; upload files identical in 3.0.3), nightscout-librelink-up (`bff2317f`) | moderate | Same (shapes reproduced at `8921ebaa2`) | read: ordinary v1 requests |
| nightscout-reporter (`518d61fb`), GluPredKit, GlycemicGPT, nightscout-cgm-skill | small to moderate | Readers only; no request expected to fail (read) | read: ordinary v1 reads |
| oref0 (`d219baf9`) | legacy | Its pattern search and its `count=N?token=` form work (**R**). An unchanged profile is uploaded once, not every run (**R-lab**). Naive Medtronic CGM times are refused | Same (**R**) |
| DiaBLE, cgmsim-lib, glooko-nightscout-eu, Nocturne write-back, openaps, the two retired bridges | small or legacy | See the [shape matrix](../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md#matrix-client--collection--transport) | not known |

**Not readable here, so unknown:** Spike, Juggluco, Diabox, Gluroo, Sugarmate, the Medtronic 600-series uploader,
Glimp, IFTTT and Shortcuts, home scripts, and import tools. Home scripts are the likeliest to break: Python's
`datetime.isoformat()` on a plain local time gives exactly the refused shape.

## What each app does when the server refuses

All **read**, at the [client corpus](../../conformance/client-corpus/README.md) commits. "Holds the queue" means later records of that kind wait behind the refused one.

| App | 400 | 422, 429 or 5xx | One record refused inside a 200 reply | Does the user see it? |
|---|---|---|---|---|
| AndroidAPS v3, glucose and treatments | **Dropped for good**: logged and marked done (`NSClientV3Plugin.kt`). A 410 holds the queue instead, up to 4.0.1; fixed in `dev` (read) | **Holds the queue** and retries | not applicable (one record per request) | NSClient log only |
| AndroidAPS v3, device status and profile | Holds the queue and retries | same | not applicable | log only |
| AndroidAPS 3.4 live connection | Add: waits 60 s, stops, retries later. Update: next section | same | not applicable | log only |
| Loop | **Holds the queue**: the same batch (up to 1,000) is sent again. Pump events that are not doses are dropped. `dev` also drops a device status whose upload fails (read) | same | **Treated as uploaded** (stored with the id `NA`) | no |
| Loop, deleting an override | An error leaves the override queue stuck until Loop restarts (`NightscoutService.swift:167-185`) | same | not applicable | no |
| Trio | Everything waiting of that kind (sent in batches of 100) stays waiting and is sent again at the next upload, for 24 hours; older rows are never sent. Deletes are not retried by the uploader | same | **Treated as uploaded**. 1.1.0 then treats a refused dose as unknown to remote senders for up to 6 hours | no |
| xDrip+ glucose | **Holds the queue**: the whole batch is retried every cycle | same | Treated as uploaded | optional notice after about 24 h |
| xDrip+ treatments | **Holds the queue**: the oldest is sent first every cycle, so **no later treatment arrives** either. Entries still waiting after 7 days are deleted (`UploaderQueue.java`). Glucose continues | same | not applicable (one per request) | no: only in xDrip+'s log (`NightscoutUploader.java`) |
| xDrip+ follow, device status | Any 4xx stops device status reads for 6 hours | retried | not applicable | no |
| xDrip4iOS | Holds the glucose batch; treatments retried at every sync | same | Not matched to a stored record, so sent again | trace only |
| LoopFollow (reads) | Retries every 10 s, uses Dexcom Share if set up | same | not applicable | failure banner |
| nightguard | Shows an error and keeps the last value on screen | same | not applicable | yes |
| nightscout-connect | Holds the window, backs off, retries | same, honours `Retry-After` | Not detected | server log |
| oref0 | **Dropped**: the upload script never checks the status | same | Dropped | no |
| tconnectsync, glooko-nightscout-eu | The run stops and the same record blocks the next run | same | Not detected | log only |
| cgmsim-lib, share2nightscout-bridge, minimed-connect | **Dropped** | same | Dropped | log only |

**Advice for app authors.** Check each item of a reply, not only the status. On 16.0.0 a refused item has a
`refused` member and no `_id` (**R**), and the reply carries a `Warning` header. Do not retry a 400 or 422 unchanged,
let later records pass, and tell the user. The header `Nightscout-Write-Results: items` gives a clearer reply on
16.0.0; every older release **ignores it and answers the usual list** (**R**), so read the reply's shape rather than assuming it.

## What #9027 adds, by app

- **Read-only records (D2).** No app source read here sets `isReadOnly: true`; AndroidAPS always sends `false`
  (read). A locked record is refused on API v1 (400 when every item of a POST is refused, 422 on PUT and DELETE by id; a delete by search skips it) and on
  a socket add, where `813db2c64` accepted the write. API v3 already answered 422 (**R-lab**). If a script locks
  records, AndroidAPS v3 (422) and Loop (400) would hold their queues on such a record, as AndroidAPS already does on 15.0.9.
- **Profile start times (D-C3).** Loop, Trio, tconnectsync and oref0 write both times equal, so nothing changes for them
  (read; oref0 **R-lab**). Rows whose two times differ are accepted and corrected; only a row with no readable
  start is refused (**R-lab**).

  | Reads the text `time` | Reads `timeAsSeconds` |
  |---|---|
  | Nightscout, **AndroidAPS 3.4** (`BlockExtension.kt:89-98`) | Loop, LoopFollow, xDrip4iOS, GluPredKit, Trio 1.1.0 when it imports a profile, **AndroidAPS 4.x** (text only if the seconds are 0 or missing) |

  So **the two AndroidAPS generations can apply a different start time from the same stored profile**. Profiles saved
  before the upgrade stay unequal until they are saved again: open the profile editor, check each row, and save.
- **Search patterns (D9 and the limits).** Among the apps read, only oref0 sends a pattern, and it is accepted (**R**). If two
  other pattern searches are running, oref0 gets a 503 it does not check, and sends its last 24 hours of pump history again;
  the server should match those to the stored records (read). In the reports page, the notes and event type filters have no
  failure handling (`reportclient.js:368-419`): on a 400 or 503 the report does not finish and says nothing (read).
- **Dotted keys (D-C2).** No app source read here sends one under a single-value field (read, client corpus). Keys under
  `boluscalc`, `openaps` and profile `store` still work (**R-lab**). A dotted update of a profile row's `time` must also
  send its `timeAsSeconds`, or it is refused (**R-lab**).

## AndroidAPS 3.4 and a refused update

Register: BF-304.

- **Mechanism.** 15.0.9 answers every accepted live-connection update with an object, `{"result":"success"}`. 16.0.0
  answers a **refused** one with a list (**R**). AndroidAPS 3.4.2.6 converts the reply to an object outside its error
  handling (`NSUpdateAck.kt:30`), and the socket library passes such an error on (`EventThread.java`). The error is
  uncaught, which on Android normally stops the app (read, **not run on a phone**).
- **When it can happen with default settings.** Not with current uploads: ASCII times, no locks. AndroidAPS 3.3.2.1
  or older on a phone that writes other digits is refused (**R** for the server's reply); 15.0.9 accepted the same update.
  An identifier already held by another record, or a locked record, also gives a list.
- **With other settings.** `WRITE_DELETED_EDIT=refuse` makes it reachable by an ordinary edit of a deleted record (read).
  Do not use that value on a site with AndroidAPS 3.4 on the live connection.
- AndroidAPS 4.x has no such path.

## xDrip+ and localized digits

| Digits the phone writes | 15.0.9 | `31137ec29` |
|---|---|---|
| Persian, Arabic-Indic | stored at the time of receipt | stored at the event time |
| Bengali, Devanagari (Marathi, Nepali), Burmese | stored at the time of receipt | **refused (400): the treatment is missing, and so are those queued behind it** (read), and insulin and carbs on board read low |

All **R** for the server. That Android writes these digits is measured for Persian and Arabic only (BF-275). For the
other three it was seen on desktop Java, not on Android. Glucose readings are not affected. The current xDrip+ nightly still
has the unfixed formatter (`DateUtil.java`, read).

## AndroidAPS main phone on a hand-made role

AndroidAPS uploads only if the site's status shows full permission on every collection, settings included, **or** its live
connection is up (`DataSyncRunner.kt:34`, `ApiPermissions.kt`, read at 4.x). On 16.0.0 a role such as
`api:*:create, api:*:read, api:*:update, api:*:delete` shows `cud` for settings, where 15.0.9 showed `crud` (**R**).

- **Versions 3.4 and 4.0.x** have the live connection on by default. They upload while it is up and wait while it is down.
- **`dev`** has it off by default on a main phone, so uploads stop. Only the app's log says why: "No write permission".
- **Not affected:** the `admin` role and `api:*:*`. Adding `api:settings:admin` to the role is enough (**R**).
- **Way back:** `API3_SETTINGS_STRICT_READ_ENABLED=false`.

## Defects in the apps, on any Nightscout version

For the app teams; none is a reason to hold 16.0.0. None was run on a phone.

| App | Defect | State |
|---|---|---|
| **Loop**, released and `dev` | Reply ids are matched to doses by position, but some doses are not sent. After one of those, deleting a dose can remove **a different one** from Nightscout, and insulin on board there is wrong (code read, rule modelled) | [NightscoutService #53](https://github.com/LoopKit/NightscoutService/pull/53), open |
| **Trio** | Carbs entered in Nightscout and deleted in Trio stay on Nightscout, because Trio deletes by an id it made itself (**R** on the server). Trio would fetch and count them again (read) | not reported by us |
| **Loop `dev`** | An unchanged profile is not uploaded again, so remote commands fail after a site's database is replaced, until a setting changes (read) | not reported by us |
| **AndroidAPS** up to 4.0.1 | A 410 stops the upload queue (read) | fixed in `dev` |

## Before upgrading a site to 16.0.0

1. List everything that writes to the site. Test each home-made script on a test site first.
2. Update AndroidAPS, Loop, Trio and xDrip+. This is not required, but newer versions handle refusals better.
3. Pair AndroidAPS followers through the app, not with a hand-made read-only role. If the main phone uses a role made by hand,
   add `api:settings:admin` to it.
4. After upgrading, check that a new reading and a new treatment from **every** source arrive on Nightscout **and** on each
   follower. Keep the CGM app's or pump's own alarms on: Nightscout is a secondary display.

## Questions for the maintainer

| # | Question | Recommendation |
|---|---|---|
| 1 | Should a refused `dbUpdate`, `dbUpdateUnset` or `dbRemove` answer an object with `result` (and `refused` inside) instead of a list? | **Yes, before the tag.** The refusal stays. AndroidAPS 3.4 would then read it; like any failed update on 15.0.9, it would mark the update done |
| 2 | Should the digit translation (BF-275) cover every Unicode decimal digit? | **Yes, before the tag**, still only for `created_at` on v1 treatments and activity. It extends the 2026-12-18 decision, which names two scripts. If you prefer proof first, check one Android emulator in Bengali |
| 3 | Should the reports page say when a filter search is refused or busy? | **Yes, small fix**; it can wait for 16.0.x |

## How this was measured

- **Trees:** `git archive` of the six commits, each with its own `npm ci`; no browser bundle was built. Node 16 for 15.0.3, 22.24.0 for
  the rest. One MongoDB 5.0.32 container, one database per server. Default settings with `careportal`, `iob` and `cob` enabled.
- **Requests:** 39 client-shaped probes, then 3 on the socket and connector filters, the AndroidAPS 4.0.1 pairing sequence, and 5 digit
  scripts (15.0.9 and `31137ec29` only). Shapes come from the [client corpus](../../conformance/client-corpus/README.md) and the app
  sources named above. Synthetic data.
- **Limits:** one database version, no app run, no browser. No restricted default roles, so
  [#8829](https://github.com/nightscout/cgm-remote-monitor/issues/8829) (web page with a restricted token) was not examined. Newer app releases were
  compared only in their main Nightscout files.
- **Evidence (local):** `/mnt/data/nightscout-workspace/artifacts/impact-2026-20261226/l3/`.
- **Added 2026-12-27:** Loop, Trio and AndroidAPS, released and development versions, against 15.0.9 and `31137ec29` on MongoDB 8.0.34,
  with upgrade and rollback on one database. Reports: `/mnt/data/nightscout-workspace/artifacts/rc16-aid-20261227/`.
