# Client impact of the 16.0.0 write rule at `8921ebaa2`

**Current answer: [consumer compatibility](../../docs/40-migration/consumer-compatibility.md)**, on `31137ec29`. This page stays the
evidence for each upload shape at `8921ebaa2`; its xDrip+ row predates the Persian and Arabic-Indic digit fix (BF-275).

*Contributor-facing cross-reference, 2026-12-18. It covers every Nightscout client whose source this
workspace holds, judged against the clinical-field write rule (PR-D, `lib/server/clinical-fields.js`) and
the other single-site changes. Candidate `official/dev` = `8921ebaa2` (fetched 2026-12-18). Baseline
`v15.0.9` = `c6a0d8ed6`.*

Labels: **reproduced** means the shape was sent to both servers and the result read back. It was
built exactly as the cited client code builds it, with synthetic values. **read-derived** means the
client source was read and nothing was run. Every client-side claim (what an app sends) is
read-derived. Only server verdicts are reproduced.

## The answer

**For current versions of the maintained apps, 16 is backwards compatible with legitimate traffic,
with one exception: xDrip+ treatments from phones whose language writes non-Latin digits.**

- **What was tested.** 53 client-shaped writes plus the xDrip+ PUT went to both servers, over v1, v3
  and socket.
- **Major uploaders.** Every shape from the major uploaders was stored by 8921ebaa2 exactly as by
  v15.0.9, or with the documented harmless conversions. Those uploaders are AndroidAPS (3.4 socket
  and 4.x v3), xDrip+ (ASCII), Loop/NightscoutKit, Trio, xdripswift, nightguard, tconnectsync and the
  Share/CareLink/LibreLinkUp bridges.
- **Newly refused shapes.** 13 shapes are newly refused. All are outside the current mainstream:
  - an old or legacy version or path;
  - a small project's error path;
  - a 1-in-2000 timing edge;
  - one locale-dependent formatter in a major app.
- **Readers.** No reader breaks. The stored-differently changes help strict decoders that previously
  failed on numeric text.

**Limits of this answer:**

- **Sources not in this workspace.** Spike, Juggluco, Diabox, Gluroo, Sugarmate, the 600-series
  Android uploader, home scripts and IFTTT are not covered. Home-made scripts that send local times
  without an offset are the most likely real regression population, and it cannot be sized from
  here.
- **Built-in versus sidecar connectors.** The built-in connector (nightscout-connect running inside
  Nightscout) does not go through the rule at all (reproduced). The sidecar (the same tool run
  outside Nightscout, posting over HTTP) does go through it.
- **Older app versions.** Older app versions were judged from `git log` only, not run.
- **No user counts.** Nothing in this repository gives user counts. Prevalence below is a class
  taken from role, maintenance state and bundling, not a measured share.

## What changed for writers, in one paragraph

These are measured on the two servers, and agree with release-notes §"Some uploads are now refused
or stored differently".

**v1 already normalised times on 15.0.9.** v15.0.9 v1 already stored entries `dateString`/`sysTime`
and treatment/devicestatus `created_at` as UTC `…Z` with `utcOffset`, and already ran `Number()`
on treatment numbers (`v15.0.9 lib/server/entries.js:121-130`, `treatments.js:499-569`).

**What 16 adds:**

- **Refusals** that 15.0.9 absorbed silently:
  - On a time with no offset, or with non-ASCII digits or `null`, 15.0.9 stamped "now" or read the
    text as UTC.
  - Exponent or comma numbers, which 15.0.9 kept or dropped.
  - An entry `dateString`/`date` mismatch of 1 s or more, which 15.0.9 kept.
- **The same normalisation on more paths.** It now covers v3, the socket, profile, food and activity,
  where 15.0.9 stored text verbatim:
  - profile `mills` text becomes a number;
  - nightguard `date`/`mills` text becomes numbers;
  - activity and profile `created_at` become `…000Z`.

## Matrix: client × collection × transport

Verdicts:

- **unaffected**: stored as on 15.0.9.
- **harmless**: stored differently, and no reader is affected.
- **may affect readers**: stored differently in a way a reader could notice.
- **refused**: the record is not stored.

Raw outputs are in `/mnt/data/nightscout-workspace/artifacts/rc16-clients-20261218/` (local). The
replays are in `replay-android.txt`, `replay-ios-js.txt`, `replay-misc.txt` and
`replay-xdrip-put.txt`. The connector runs are in `inprocess-connect-*.txt` and `sidecar-connect-*`.
The single-site review's reproductions are cited as **REVIEW**: the handoff
`REVIEW-RC16-SINGLESITE-20261218.md`, with its probes `probe-output.txt` and `e2e*.js`.

Prevalence classes come from public facts in the clones (maintenance state, deprecation notices,
bundling in `package.json`), not counts:

- **major**: a flagship AID or CGM app, or the bundled connector.
- **moderate**: a maintained follower, bridge or report tool.
- **small**: a single-author or niche project.
- **legacy**: deprecated, unmaintained, or off the default path.

| client (commit) | collection · transport | shape (source) | 8921ebaa2 verdict | label | prevalence |
|---|---|---|---|---|---|
| AndroidAPS 4.x (`7e1d537d`) | entries, treatments, devicestatus, food, profile · v3 | integer `date`, `utcOffset` minutes, no `created_at` on treatments; profile `created_at`/`startDate` `…SSS0000Z` (`DateUtilImpl.kt:83`, `ProfileRepositoryImpl.kt:649-650`) | unaffected; profile `created_at` 7-digit fraction is rewritten to ms on v1 (harmless) | reproduced | major |
| AndroidAPS 3.x ≤3.4.2.6 (`315ce49e`, parent of NSCv1 removal) | treatments, entries, devicestatus · socket `dbAdd` | `created_at` `…SSSZ`; carbs `duration` in ms; profileJson as string (`BolusExtension.kt:19`, `NSClientService.kt:576`) | unaffected (identical stored fields) | reproduced | major (3.4 line still in the field) |
| AndroidAPS ≤3.3.2.1 on a non-Latin-digit locale | all · socket | `SimpleDateFormat(…, Locale.getDefault())` digits | refused, **and already refused by 15.0.9** ("Invalid data"), so not a regression | reproduced (server); digits reproduced on OpenJDK, not Android | legacy |
| xDrip+ (`1ed76004`) | entries · v1 POST | `dateString`/`sysTime` `+HHMM` with `Locale.US`; same instant as `date` (`NightscoutUploader.java:664,669`) | harmless (stored UTC Z, `utcOffset` 60, as 15.0.9) | reproduced | major |
| xDrip+ | treatments · v1 **PUT** | `created_at` `…ssZ` without ms (`DateUtil.java:22`); `sysTime` `+HHMM` | harmless (`sysTime` now stored UTC Z; 15.0.9 kept the `+0100` text) | reproduced | major |
| xDrip+ on a phone whose default locale writes non-Latin digits (fa, ar, bn, mr, ne, my…) | treatments · v1 PUT; activity · v1 POST | `new SimpleDateFormat(format)` without a Locale (`DateUtil.java:56`), giving e.g. `۲۰۲۴-۱۲-۱۸T۰۹:۵۹:۰۵Z` | **refused** (400). 15.0.9 stored the treatment stamped with the **receive time**, and stored the activity text verbatim | reproduced (server: `replay-xdrip-put.txt`, `replay-android.txt`); digit output reproduced on OpenJDK 21 (`jdk-simpledateformat-locale-digits.txt`), **Android ICU not measured** | subset of a major app |
| xDrip+ | devicestatus · v1 | `uploader` object, no time fields | unaffected | reproduced | major |
| Loop / NightscoutKit (`4ec9fd12`) | entries · v1 | fractional `date`, `dateString` seconds Z (`GlucoseEntry.swift:104`) | unaffected | reproduced (also REVIEW) | major |
| Loop / NightscoutKit | treatments · v1 | `created_at` seconds Z (`NightscoutTreatment.swift:107`); override with UUID `_id`; array `correctionRange` (undeclared field) | unaffected | reproduced | major |
| Loop / NightscoutKit | profile · v1 | `mills` decimal text (`ProfileSet.swift:145`) | harmless (now a number; all readers tolerant, see readers) | reproduced (also REVIEW) | major |
| Loop / NightscoutKit | devicestatus · v1 | `created_at` seconds Z; nested objects | unaffected | REVIEW | major |
| Trio (`0b29cd53`) | entries, treatments, devicestatus, profile · v1 | one ISO8601 encoder with fraction and Z (`Formatters.swift:21`); entry `date` rounded since `d7430219f` (2026-09-07), fractional before | unaffected; long Decimal `fat` stored as number | reproduced | major |
| xdripswift (`c268542e`) | entries · v1 | `…SSS'Z'` with en_US_POSIX/GMT (`Date.swift:49`) | unaffected | reproduced (REVIEW) | major |
| xdripswift | treatments · v1 POST/PUT | `eventTime` only, no `created_at` (`TreatmentEntry+CoreDataClass.swift:179`) | unaffected (`created_at` taken from `eventTime` on both) | reproduced | major |
| xdripswift ≤2.6.0 (before 2019-08-13) | entries, treatments | local `+HHMM` without a POSIX locale | passes the rule's offset test | read-derived | legacy |
| nightguard (`75404bd2`) | treatments · v3, v1 fallback | `date`/`mills` decimal text (`DateExtension.swift:58`); `carbs:null`, `insulin:null` | harmless (numbers; nulls dropped. 15.0.9 stored text and nulls) | reproduced | moderate |
| DiaBLE (`e6a909c8`) | entries · v1 | `dateString` seconds (ISO8601DateFormatter), `date` rounded ms (`Nightscout.swift:159-160`) | unaffected, except **refused** when the reading's fraction is ≥ .9995 s (`date` − `dateString` = 1000 ms) | reproduced (server); the frequency of such fractions and whether the formatter truncates are read-derived | small |
| tconnectsync (`7c4b2f4d`) | entries · v1 | `dateString` `%z` `-0400` (`parser/nightscout.py:90`) | harmless | reproduced | moderate |
| tconnectsync | treatments · v1 | `created_at` with a space separator and `-04:00` (`process_bolus.py:115`); `glucose` as `str(bg)` | harmless | reproduced (also REVIEW) | moderate |
| tconnectsync | profile · v1 | `startDate`/`created_at` isoformat with µs and `-05:00` (`update_profiles.py:213`) | harmless (`created_at` stored UTC Z with `utcOffset -300`; 15.0.9 kept the text) | reproduced | moderate |
| nightscout-connect, **built-in plugin** (npm 0.1.0, bundled in 16 `package.json:148`) | entries, treatments, devicestatus, profile · in-process `ctx.*.create` | every source (dexcomshare, librelinkup, minimedcarelink, glooko, nightscout) | **not subject to the rule.** A copied no-offset treatment and devicestatus were stored, and an entry `sgv` text stayed text | reproduced (`inprocess-connect-nightscout-source-result.txt`) | major (bundled) |
| nightscout-connect **sidecar**, `nightscout` source → v1 (`04102f9d`) | all · v1 | re-posts source documents verbatim (`lib/sources/nightscout.js:265`) | **refused** for records an old site stored verbatim (socket no-offset). A devicestatus batch with only such records failed with HTTP 400 on every poll | reproduced (`sidecar-connect-to-rc.log`) | small |
| nightscout-connect sidecar, minimedcarelink | treatments · v1 | raw CareLink `dateTime` (`minimedcarelink/index.js:99`) | refused **if** CareLink sends it without an offset; repo fixtures use Z | reproduced (server); the CareLink form is read-derived | small |
| nightscout-connect dexcomshare / librelinkup / glooko-sync | entries, treatments · v1 | `toISOString` of the same instant | unaffected | REVIEW + read-derived | via plugin: major |
| share2nightscout-bridge (`518c85c4`, deprecated) | entries · v1 | `date: wall`, `dateString: toISOString` (`index.js:248-249`) | unaffected; no longer bundled (16 uses nightscout-connect) | REVIEW | legacy |
| minimed-connect-to-nightscout (`57bb042c`, deprecated) | entries, devicestatus · v1 | `toISOString` (`transform.js:50,155`) | unaffected | REVIEW | legacy |
| nightscout-librelink-up (`bff2317f`) | entries · v1, v3 | v1 `toISOString`; v3 `date` only, no `dateString` | unaffected | reproduced (v3), REVIEW (v1) | moderate |
| glooko-nightscout-eu (`2b7fbc45`) | treatments · v1 | `…000Z`; **`null` or raw text when the Glooko time is missing or unparsable** (`glooko_uploader.py:31,92`) | normal path unaffected; error path **refused**, where 15.0.9 stamped the receive time | reproduced | small (single commit) |
| oref0 (`d219baf9`) | devicestatus · v1 | `created_at: new Date()` (`ns-status.js:168`) | unaffected | reproduced | legacy/moderate (rigs) |
| oref0 | treatments · v1 | `-05:00` offset; numbers as text (`lib/bolus.js:33`, `lib/temps.js:16`) | harmless; `"1e-7"`-style text is **refused** (no producing path found) | reproduced | legacy |
| oref0 Medtronic CGM (`mm-format-ns-glucose.sh:30`) | entries · v1 | naive `…SS.mmm` `dateString`, with `date` = wall time read as UTC | **refused** (no offset). 15.0.9 stored it **off by the rig's UTC offset** | reproduced (server); the shape reaching the step is read-derived (decocare and glucosetools are not cloned); not on the default setup path | legacy |
| oref0 `mm-format-ns-pump-history` | entries (`type: medtronic`) · v1 | `date` in seconds | refused (mismatch of 1 s or more); no caller in `bin/` | reproduced | legacy |
| oref0 pushover | devicestatus · v1 | `date` in seconds | unaffected (wrong unit on both) | reproduced | legacy |
| openaps (`bd9a8318`, last commit 2020) | entries via oref0 · v1 | naive `display_time` `dateString`, float `date` (`dexcom.py:450`) | **refused**. 15.0.9 stored the text as UTC (wrong by the host offset) | reproduced | legacy |
| cgmsim-lib (`c09f9c03`) | entries, treatments, devicestatus, activity · v1 | `toISOString`; `mills`; `utcOffset: 0`; `carbs:null`; log treatments with `dateString` and an `isf` object (`upload.ts:70,247`) | unaffected / harmless (nulls dropped) | reproduced | small (simulator) |
| Nocturne write-back (`ce9d55e3`) | entries, profile · v1 | System.Text.Json web defaults write `null` (`UpstreamIdentityJson.cs:23`; `Entry.cs:223`) | **refused** when `sysTime`/`created_at` (entries) or `created_at` (profile) is null; unaffected when populated | reproduced (server); whether written-back records have them empty is not measured | small |
| Nightscout careportal, Bolus Wizard, food editor | treatments, food · v1 | `formNumber` (decimal comma) | unaffected (fixed in 16's own client) | REVIEW | major |
| glooko2nightscout, xdrip-js, GluPredKit, LoopFollow, mobile-ios | — | no Nightscout collection writes | n/a | read-derived | — |
| LoopCaregiver (`23057183`) | remote commands | via the gestrich NightscoutKit fork `d63fb737` | **verified 2026-12-27**: reads and remote commands equal on 15.0.9 and `31137ec29` ([consumers](../../docs/40-migration/consumer-compatibility.md)) | — | moderate |

### Readers (consumer side)

Read-derived in full: decoders were read in nightguard, LoopFollow, LoopCaregiver/NightscoutKit,
nightscout-reporter, xDrip+ follower, xdripswift, Trio, AndroidAPS, GluPredKit and cgmsim-lib.

- **(a) Numeric text becomes numbers: no break, and several fixes.** Strict decoders that used to
  fail or skip on text now get numbers:
  - LoopFollow `ShareClientExtension.swift:23`;
  - NightscoutKit `GlucoseEntry.swift:158`;
  - xdripswift `FollowerBgReading.swift:28`;
  - Trio `RawFetchedProfile.swift:7` (`mills: Decimal`) and `BloodGlucose.swift:94`.

  Lossy decoders were already tolerant: nightguard, reporter, AAPS `NsSdkJson` (`isLenient`), and
  the xDrip+ follower's Gson. No reader declares a coerced top-level field as `String`.
- **(b) `''`, `null` and `false` are removed: no break.** Readers treat a missing key like null.
  - AAPS kotlinx `Double?`/`Long?` threw on `''` and `false` before.
  - Trio `find[carbs][$exists]` followed by a strict `Decimal` failed the whole fetch on a stored
    `carbs: ""`.

  16 removes both failures.
- **(c) Times stored as UTC Z on v3 and socket: no break.** Every reader parses Z. None reads local
  time from the text.
  - LoopFollow `NightscoutUtils.swift:277` strips any offset. A 15.0.9 socket record with `+01:00`
    was therefore misread, and is now correct.
  - Text-range filters on `dateString`/`created_at` now match records written through v3 and the
    socket: Trio `NightscoutAPI.swift:77`, NightscoutKit `NightscoutClient.swift:302`, GluPredKit
    `nightscout.py:88`.
- **(d) Refused records are missing.** This is the only reader-visible effect: no glucose point, no
  treatment, lower IOB/COB, and no alarm on Nightscout or on followers.
- **Unchanged.** A v3 entry sent with `date` only still has no `dateString` on both servers
  (reproduced). Trio is not exposed to that through its required `dateString` decoder: its own filter
  leaves such entries out, so the readings are missing on both (corrected 2026-12-27).

## Predicted regressions, ranked

Ranking is likelihood × population × clinical consequence. A refused glucose reading or treatment
means missing data and missing alarms.

1. **Home-made scripts and unlisted integrations sending local time without an offset, an epoch
   number, or `null` in `created_at`/`dateString`.**
   - **Status:** unverified, no source here.
   - **Likelihood:** high for that class. Python `datetime.isoformat()` on a naive datetime and
     `moment().format('YYYY-MM-DDTHH:mm:ss')` both produce this shape. The two legacy uploaders
     above do exactly this (reproduced).
   - **Population:** unknown.
   - **Consequence:** high. These are often glucose or treatment feeds.
   - **15.0.9 behaviour:** read the text as UTC (wrong by the offset) or stamped "now". 16 refuses
     the record.
2. **xDrip+ treatments (insulin, carbs) on phones whose language writes non-Latin digits.**
   - **Mechanism:** `DateUtil.java:56`. All versions since 2016-02-24 (`eb4a0275c`) through HEAD
     2026.10.23.
   - **Likelihood:** medium. The digit output was reproduced on OpenJDK 21 for fa-IR, ar-EG, ar,
     bn-BD, mr-IN, ne-NP and my-MM, and is unmeasured on Android ICU.
   - **Population:** the users of a major app with such a locale.
   - **Consequence:** high. PUT gets 400 and the treatment stays queued and retries. IOB/COB on
     Nightscout and followers miss it.
   - **15.0.9 behaviour:** stored it with the receive time, usually close for live uploads.
   - **Entries are unaffected:** they use `Locale.US`.
3. **Nocturne write-back to Nightscout.**
   - **Likelihood:** unknown, and depends on whether entries carry `sysTime`/`created_at`.
   - **Population:** small.
   - **Consequence:** high if all entries are refused, because the Nightscout mirror would get no
     glucose and follower alarms would go quiet.
4. **Sidecar nightscout-connect copying from an older site (`nightscout` source), or CareLink
   `dateTime` without an offset.**
   - **Population:** small. The bundled plugin is unaffected (reproduced).
   - **Consequence:** medium to high. Records 15.0.9 stored verbatim through the socket are
     refused, and a devicestatus batch made only of such records fails with HTTP 400 on every poll.
5. **glooko-nightscout-eu error path** (missing or unparsable Glooko time).
   - **Population:** small.
   - **Consequence:** medium (missing bolus or carbs). 15.0.9 placed them at the receive time.
6. **oref0 Medtronic Enlite CGM entries through `mm-format-ns-glucose`, and openaps Dexcom naive
   `dateString`.**
   - **Population:** legacy.
   - **Consequence:** 16 refuses the reading. 15.0.9 stored it **shifted by the UTC offset**, which
     already broke current-glucose alarms for non-UTC rigs. Net clinical change is small; the
     visible change is "missing" instead of "misplaced".
7. **DiaBLE** entries whose reading time has a fraction of .9995 s or more.
   - **Population:** small.
   - **Consequence:** one missing point roughly every 2000 readings, assuming uniform fractions
     (read-derived).
8. **Negligible:**
   - oref0 exponent-text numbers (no producing path found);
   - oref0 `type: medtronic` pump-history entries (not displayed, no caller);
   - AAPS ≤3.3 on non-Latin locales (already refused by 15.0.9).

## Version-range caveats

| client | range | what differs | verdict |
|---|---|---|---|
| AndroidAPS | ≤3.3.2.1 (SimpleDateFormat, default locale) · 3.4.0.0–3.4.2.6 (DateTimeFormatter, ASCII) · 4.0.0-beta1+ (manual, v3 only; v1 socket removed in `30fe4591a7`) | only locale digit behaviour | unchanged versus 15.0.9 in every range |
| xDrip+ | `created_at` without a Locale since 2016-02-24; UTC `…ssZ` since `fcca11ab7` (2017-01-17), before that `+0000`; entries `Locale.US` since 2016-11 | non-Latin digits in every version | see regression 2 |
| Trio | entry `date` fractional before `d7430219f` (2026-09-07) | fractional entry `date` | admitted (reproduced) |
| xdripswift | before 2.6.1 (2019-08-13): local `+HHMM`, no POSIX locale | offset present | accepted |
| nightguard | V3.6.0–V3.8.x: `…Z` from a DateFormatter with a manual shift; before V4.2.0: v1 only, `mills` a number, some bodies without `created_at` | all accepted; before V4.2.0 an unescaped `reason` could already make invalid JSON | unchanged |
| NightscoutKit, tconnectsync | clone history starts 2023-09 and 2025-12 respectively | older formats not visible | unverified |
| oref0 `mm-format-ns-glucose` | before `5cb8f922` (2019-02-27) `date` honoured the offset; after it, wall time is read as UTC | see regression 6 | — |

## Clients known to write to Nightscout without source here (unverified)

Spike (iOS, discontinued), Juggluco, Diabox, Gluroo, Sugarmate, the Medtronic 600-series Android
uploader, Glimp, IFTTT/Shortcuts/home scripts, and Tidepool-adjacent import tools. None was read, and
nothing in this repository gives their populations. Each is exposed only if it sends:

- a time without an offset;
- non-ASCII digits;
- `null` or `''` in `created_at`;
- an epoch number in a time field;
- a non-decimal number text;
- an entry whose `date` and `dateString` disagree by 1 s or more.

## Recommended actions

1. **Release notes** (`release-notes.md` §"Some uploads are now refused…"; a draft text change for
   the release owner, not applied here):
   - Say that the **built-in** connector (`CONNECT_SOURCE`) is not affected, and that the
     **standalone** nightscout-connect run outside Nightscout is. The current text says the
     pass-through connector source may be refused, which holds only for the sidecar (reproduced).
   - Add a named case: "**xDrip+ on a phone set to a language that writes dates in non-Latin digits
     (for example Persian or Arabic) may have its insulin and carb entries refused.**" Add it only
     after item 3 confirms it on Android.
   - Keep the home-scripts warning. It describes the largest unmeasured population.
2. **A lenient path is worth deciding together with BF-264.** Two transfer leniencies already exist
   in `normalize({transfer:true})`: an epoch number in a time field, and a fractional entry `date`.
   The open question is whether v1 creates should also read a time without an offset as UTC, which
   is 15.0.9's behaviour.
   - **In favour:** it removes regressions 1, 4, 5 and 6 back to their 15.0.9 behaviour.
   - **Against:** it keeps the silent wrong-time cases. That is a maintainer decision.
   - **Non-ASCII digits:** a separate narrow option is to transliterate Unicode decimal digits (`\p{Nd}`) to ASCII
     before parsing. That would restore xDrip+ with the correct time, where 15.0.9 used the receive
     time.
3. **Confirm the xDrip+ case on Android.** Run an emulator or device with fa-IR or ar-EG, upload one
   treatment to a scratch 16 site, and capture the PUT body. If confirmed, file it upstream with
   xDrip+ (`Locale.US` in `DateUtil.toISOString`) as well.
4. **Fix the wording of F2.** The v1 treatments Warning still blames `WRITE_VALIDATION` for
   clinical-field refusals (reproduced again here: `replay-ios-js.txt`, every treatments 400).
5. **Corpus additions made:**
   - **Totals:** 25 clients and 120 use records (was 18 and 96).
   - **New clients:** DiaBLE, minimed-connect, share2nightscout-bridge, nightscout-librelink-up,
     glooko-nightscout-eu, openaps and Nocturne. cgmsim-lib was given a pin.
   - **New time-form records:** 24, each naming the offset form (Z with or without ms, `+HHMM`,
     `+HH:MM`, a space separator, naive, a 7-digit fraction, or default-locale digits).
   - **Still not covered:** CareLink's real `dateTime` form, and the openaps
     `rezone` output.
6. **In-process connector parity (low, for the maintainer).**
   - **Behaviour:** the bundled connector stores entry `sgv` numeric text as text, while v1, v3 and
     the socket convert it (reproduced).
   - **Who notices:** only strict readers. Those readers already tolerated it on 15.0.9.

## Gate and clean-up record

- `make client-corpus-check` (repository) gives:
  `FAIL README.md summary is stale: run with --update-readme` /
  `FAIL: 25 clients, 120 uses, 287 evidence items`.
  - The only failure is the generated summary block in `conformance/client-corpus/README.md`. This
    lane was told not to edit that file.
  - On a scratch copy with the summary regenerated, `validate.py` gave
    `OK: 25 clients, 120 uses, 287 evidence items`.
  - On the same copy, `--verify` against the clones gave
    `OK: … (verified against pinned commits)`.
  - Whoever owns the README must run `python3 tools/client-corpus/validate.py --update-readme`.
- **Environment:**
  - container `rc16clients-mongo`, `mongo:7.0` with `--ulimit nofile=64000:64000`, server version
    read as **7.0.50**;
  - worktrees `rc16clients-rc` (8921ebaa2) and `rc16clients-v1509` (v15.0.9), each with `npm ci` and
    `npm run bundle`;
  - servers on 127.0.0.1:18771, 18772 and 18773 (the in-process connector).

  All were removed after the run. Kept: the scripts, inputs and outputs in the artifacts directory.
  To re-run `replay.js`, recreate the `rc16clients-rc` worktree with `node_modules` (socket.io-client
  is loaded from it).
