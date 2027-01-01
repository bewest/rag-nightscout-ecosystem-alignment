# cgm-remote-monitor 16.0.0: known issues and what to include

*For maintainers and reviewers. Living document, 2027-01-01, on the candidate `official/dev` `bcf2f7299`. It sorts the
open defects by whether they should hold the tag. The [register](../../docs/30-design/remedial/nightscout-backfix-register.md)
holds the evidence for each `BF-` entry; the [path to the tag](path-to-tag.md) holds the state of the work.
Private security items are not listed or counted here: they are item 3 of the path to the tag.*

**Tiers are recommendations; the maintainer rules on each.** Ruled in on 2026-12-27: BF-315, BF-266, BF-276, BF-314 (notice only), BF-265 and BF-318, all built on the small fixes branch. "New" means 15.0.9 does not have it.

## How the tiers are chosen

1. **Include:** new since 15.0.9 and able to affect dosing, alarms or stored data; or a safety fix that is small, built and tested.
2. **Include if ready at the freeze:** small, but the tag does not wait for it.
3. **Follow in 16.0.x:** also in 15.0.9 and rare, or too large to add to a candidate about to be frozen.

A change that alters when alarms sound, or how every site stores data, does not enter this late.

**2026-12-31: merged.** [#9044](https://github.com/nightscout/cgm-remote-monitor/pull/9044) (`fe371d314`) brought in everything marked "merged" in sections 1 and 2. State and tests: item 3k of the
[path to the tag](path-to-tag.md). The fixes for BF-348, BF-324 and BF-358 are in [nightscout-connect #89](https://github.com/nightscout/nightscout-connect/pull/89), not merged.

## 1. Include in 16.0.0

| Issue | What a person notices | New? | Fix |
|---|---|---|---|
| **BF-367** WebSocket library | Someone who can reach a site can keep the server busy, so readings and alarms stop meanwhile. The advisories are public since 2026-12-31 | no | merged ([#9047](https://github.com/nightscout/cgm-remote-monitor/pull/9047)): `ws` 8.23.4. Item 3m of the path to the tag |
| **BF-311, BF-312** Loop remote commands | One carbs or bolus command can be sent to the phone more than once; a command that arrived can be reported as failed, which invites a second one. Current Loop versions ignore the automatic repeat (read), but not a second command sent by hand | BF-311 yes | merged; needs a check on a phone |
| **Dependency advisories** (item 3d) | nothing; not reached as far as read | published since | merged |
| **BF-304, BF-306, BF-307, BF-275** | AndroidAPS 3.4 cannot read the answer to a refused live update; a mistyped setting is not named; a tool is missing from the image; some phone digits are refused | yes | merged |
| **BF-308** profile editor | `0,85` is saved as 0 | no | merged |
| **BF-315** profile editor, absorption rate | `20,5` is saved as 205, so carbs on board read too low | no | merged |
| **BF-303** dose fields | `7,5` can become `75` | no | merged ([#9037](https://github.com/nightscout/cgm-remote-monitor/pull/9037)); phone keyboard and Safari check left |
| **BF-298** low alarm at 39 | A reading of 39 (LOW) raises no low alarm | no | merged ([#9031](https://github.com/nightscout/cgm-remote-monitor/pull/9031)) |
| **BF-321** | A treatment entered during a LOW is drawn at the last higher reading; an announcement can be graded too low | no | merged: one character, the same family as BF-298 |
| **BF-353** decimal comma elsewhere | In the report treatment editor, report targets, food editor and Careportal durations a decimal comma is misread; "1,5 hours" becomes 15 hours | no | merged, with BF-303 |
| **BF-366** decimal protein, fat or duration | One treatment typed with a decimal there stops AndroidAPS 3.4 from loading treatments from Nightscout | no | merged: the Careportal and the report treatment editor round to whole grams and minutes |
| **BF-266** OIDC fallback role | Only sites that turn on OIDC and set a fallback role: an administrator's role is accepted, everyone who can sign in then gets it, and nothing says so | yes | merged: the site does not start with a fallback role that goes beyond reading. No released site depends on it yet |
| **BF-320** Docker Compose database | Only for an operator who replaces their Compose file, or its `mongo` line, with the newer one, on data that began on MongoDB 4.4 (example files up to 15.0.7): the database does not start until it is prepared. The data is intact. Pulling Nightscout never changes the database, and Nightscout 16 runs on 4.4 as best effort | yes | merged: text in the upgrade guide and a comment in `docker-compose.yml` |
| **BF-276** DiaBLE | About 1 reading in 2,000 is refused | yes | merged |
| **BF-309** | Clearing a number in an app can leave the old one | yes | merged: `null` in an update clears the number. Only AndroidAPS in development is known to send it, for food |

## 2. Include if ready at the freeze

| Issue | What a person notices | New? | Fix |
|---|---|---|---|
| **BF-314** (with BF-67, BF-86) alarm thresholds | A threshold that cannot be right weakens or removes an alarm, and nothing on screen says so | no | merged. **Notice only**: alarms behave as today. Using the default threshold instead is a later, announced change |
| **BF-319** Pushover | When Pushover takes over 10 seconds to answer, acknowledging an alarm on the phone does not snooze Nightscout, and the phone rings again about every minute | yes | merged: 30 seconds, as one number |
| **BF-265** | A warning names a setting that is off | yes | merged |
| **BF-318** Admin Tools translations | In eight languages, a question or description for a deletion names another collection | no | merged; needs native speakers, and Crowdin must get the same text or it returns ([#9035](https://github.com/nightscout/cgm-remote-monitor/issues/9035)) |
| [#9036](https://github.com/nightscout/cgm-remote-monitor/pull/9036) | Hourly Stats averages lose their decimal in mmol/L | no | merged ([#9036](https://github.com/nightscout/cgm-remote-monitor/pull/9036)) |
| **CI image source** (item 3g) | nothing; fewer failed CI runs | n/a | merged |

## 3. Follow in 16.0.x

| Issue | What a person notices | New? | Why it can wait |
|---|---|---|---|
| **BF-371** split view | An address set for the split view can be run as part of the site itself, when it is not an ordinary web address. Only someone who sets the site's settings, or who runs the service, can set these addresses. Use only web addresses that you trust there | no (15.0.9: read) | built on a local branch; not merged or released. Which release gets it is not decided |
| **BF-378** a reading dated far ahead | A glucose reading with a date in the future, for example from a wrong clock on the uploading device, stays the "newest" reading for watch faces and apps that use `/pebble` or the list of readings, until that date comes or someone deletes it. Newer readings arrive but are listed below it, and an app that only asks whether anything changed may be told that nothing has. Nightscout's alarms skip such a reading until its time. **What to do:** check the time of the reading, not only the number, and keep the sensor app's or receiver's alarms on. Delete it in Admin Tools: under "Remove future items from mongo database", "Find and remove entries in the future", press "Remove entries in the future" and confirm (you need to be signed in). It removes every reading dated after now, up to 288 at a time, and no longer finds one whose date has passed. Then correct the clock of the device that sent it, and check that current readings show | no (15.0.9: read) | rare: such a reading was not seen in the data searched, which does not show that it cannot happen. A limit of 5 minutes ahead is being built for after 16.0.0; it is not in 16.0.0 |
| **BF-348** Dexcom Share | When Dexcom ends a session early, a site that reads Dexcom Share gets no readings, so no low or high alarms, for up to a day; a restart brings them back | no | same on 15.0.9; since 15.0.8 it also covers sites with the older `BRIDGE_*` settings. Needs a nightscout-connect release. Built, in nightscout-connect #89, open. Proposed: into 16.0.0 if released before the freeze, else the first 16.0.x. Not ruled. 15.0.9 can still select the older bridge, which signs in again after a refused read (read); 16.0.0 has removed it |
| **BF-324** following another site | A site that copies from another Nightscout site gets no glucose readings, so no low or high alarms, while the other site fails to answer for treatments, device status or profiles, and often for about half an hour after | no | same or worse on 15.0.9; built with BF-348, same release |
| **BF-358** following a site that reads Glooko | A site that copies from a Nightscout site which reads Glooko gets no readings after a restart, so no low or high alarms from them, once it has run for about 8 hours (calculated). It does not recover by itself, and restarting does not help | no | same on 15.0.9; built with BF-348 and BF-324, same release |
| **BF-323** following another site | A site that copies from another Nightscout site misses insulin and carbs entered late or with an earlier time, for good | no | same on 15.0.9; needs a nightscout-connect release |
| **BF-349, BF-350** following another site | The copy keeps treatments that were later corrected or deleted, and after a stop of about three days misses the oldest ones | no | same on 15.0.9. A replaced amount was run on single sites; deletions and the three-day stop were read. With BF-323 |
| **BF-354** following another site | On the copy, a meal or dose dated ahead counts twice, so carbs or insulin on board read too high, if an app replaced that entry at the source | no | same on 15.0.9; the source site is right. The fix changes how every site stores treatments, so it needs its own review. Proposed for 16.0.x or later, not ruled |
| **BF-351, BF-352** IFTTT | An alarm that IFTTT refuses, for example for a wrong key, counts as sent; "All Clear" is sent more often than intended | no | same on 15.0.9 |
| **BF-322** following another site | A site that copies from another Nightscout site loses the carbs of meals entered with a pre-bolus time, so carbs on board read too low there | no | some correct themselves in about 5 minutes, others stay wrong. The independent review advises 16.0.x: the simple fix could leave carbs on board too high, and its narrower proposal has not run the test suite |
| **BF-310** bolus calculator | One food without carbs makes the carbs of all foods count as 0 g | no | no known app stores such a food. Built; first in line |
| **BF-302** | Rates start an hour off after a clock change | no | two days a year; the next change in Europe and North America is in March. Built |
| **BF-305, BF-316** reports | A filtered report can stop, or leave out days beyond 1,000 matches, without a message | no | BF-305 is built |
| **BF-299** ([#9032](https://github.com/nightscout/cgm-remote-monitor/pull/9032)) | An alarm ends as if glucose had recovered when readings stop | no | changes when alarms end on every site; the maintainer leans to waiting |
| **BF-95** | An uploader clock that runs ahead delays the stale-data alarm | no | needs a design decision |
| **BF-52** | An age reminder is lost if the server is down during its 20 minutes | no | deferred by the maintainer |
| **BF-212** (rest) | A moved carb or insulin part can be counted twice after an app uploads again | no | the main fix is merged; the rest needs a design |
| **BF-181** | One record dated in the future shifts the change times of later ones | no | effect on apps not measured |
| **BF-274** | Records from the built-in connector skip the new write rule | yes | no loss against 15.0.9; a larger change |
| **BF-264** | Some old-format records are refused when an old site is copied through the API | yes | the refusal is intended; the migration path is open |
| **BF-267** | Low OIDC hardening | yes | low |
| **BF-313** | The phone's push token is written to the server log when a Loop push fails | no | follows BF-311, same lines |
| **BF-288** | Some wrong tokens are not slowed down | no | the counting rule is not decided |
| **BF-164** | Records written outside API v3 are not announced on its live connection | no | may be intended; a question to the AndroidAPS authors comes first |
| **BF-44, BF-45, BF-49, BF-74, BF-78, BF-81, BF-149, BF-159, BF-184, BF-187, BF-188, BF-196 to BF-199, BF-208, BF-317** | Display, settings, error code and documentation defects | no | low, or documentation |

**Multitenant roles are beta.** Their open items (BF-263, BF-268 to BF-273) and the parity work follow the tag, by the maintainer's
decision. None affects a single site. Keep the admin and internal listeners off public networks, and limit sign-ins at the proxy.

More were found on 2026-12-28, all `reproduced` on `31137ec29` with synthetic data and all `open`. They come from the limited
rights of the multitenant connector, so single sites are not affected by this cause. Text for people who run or use the multitenant beta:

> - **Glooko on multitenant (beta): readings can stop and not come back by themselves.** The connector cannot remove its old progress records.
>   After about 100 of them, which can be reached within a day, the next restart of the connector service leaves it unable to read for that
>   person. No new readings arrive, so Nightscout cannot raise a low or high alarm for them until an operator removes those records.
>   Before that, the connector reports a write error at almost every poll although readings arrive. Do not rely on multitenant Nightscout
>   with Glooko for alarms until this is fixed. Keep the alarms of the sensor or pump on.
>   The same can happen to a multitenant site that follows a Nightscout site which itself reads Glooko.
> - **Glooko on multitenant (beta): a corrected bolus can change back.** A bolus that somebody deleted can return at the next update, and one that
>   somebody changed can get Glooko's amount again. Insulin on board can then be wrong. Check it against the pump.
> - **Glooko on multitenant (beta): no readings while the connector cannot read its own progress records after a restart.** Nightscout cannot raise a
>   low or high alarm from new readings until it can. Keep the alarms of the sensor or pump on.
> - **Glooko on multitenant (beta): two pump notes can stand for the same time.** They hold no insulin or carbs. The log shows a refused request at each update.
> - **Multitenant (beta) and separately run connectors: a deleted bolus can come back after a restart.** This can happen when the connector cannot read
>   the newest stored data as it starts. Insulin on board can then read too high.
> - **A multitenant site (beta) that follows another Nightscout site does not take over changes to an existing profile.** A new profile
>   arrives, but an edited one is refused, and nothing on the page says so. The site keeps the old basal rates, ratios, targets and insulin
>   action time, so insulin and carbs on board can be wrong. Look at the original site for them.
> - **Multitenant (beta): after a site was paused or suspended, its pages may stop updating.** A page that was left open keeps showing the old
>   glucose reading in its normal colour and does not say that it has stopped. Pages opened after the site is started again show "---". New
>   readings are still stored. Whoever runs the service has to restart the realtime service after starting the site again. Then reload
>   every open page. Until then do not rely on those pages for readings or alarms. Keep the alarms of the sensor or pump on.
> - **Multitenant (beta): turning a data source on or off with only `ENABLE` or `DISABLE` may do nothing at first.** Readings may not start, or
>   a source that was turned off may still be read. It takes effect when the connector service restarts, or when the site's data source
>   settings are saved again.

These are BF-355 (the Glooko items) and BF-356 in the register. The last two are BF-368 and BF-369, found 2026-12-31, reproduced on `31137ec29`; BF-368 also on `fe371d314`, where the code of BF-369 was read; the maintainer decided on 2026-12-31 that they follow the tag with the other multitenant fixes. The deleted bolus after a restart is BF-359; it has another cause, a failed read, and is planned after 0.1.2. **When Nightscout pins nightscout-connect 0.1.2, remove the first two Glooko items** (readings that stop at
100 records, and corrected boluses that change back): `e40554fc7` cures both, `reproduced` on a tenant of `31137ec29`. The other two stay true with 0.1.2.
The time to 100 records (about 8 hours with something new every 5 minutes) is calculated, not run. The multitenant
Glooko core fix is proposed for the first 16.0.x: its second review found a new fault, which is being corrected. The profile fix needs a decision about the connector's rights and is proposed for after 16.0.0.

One more was found on 2026-12-31: BF-370, `open`, reproduced on the parity branch (`796db8896`) with synthetic data; the same limits are on
`bcf2f7299` (read). It affects only multitenant sites. Which release gets the fix is not decided. Text for people who run or use the multitenant beta:

> - **Multitenant (beta): a site with a very large amount of recent data gets no alarms, its pages stop updating, and Nightscout does not tell you.**
>   - **What you would see.** A page that was already open keeps showing the last glucose reading it received, in its normal colour. After about
>     15 minutes it warns that the reading is old. A page you open then shows `---` and no message. Nightscout raises no low alarm and no alarm
>     for missing readings. A high alarm was not tested; do not count on one.
>   - **Which sites.** Ordinary single-person Nightscout sites are not affected. A multitenant site (one service running many people's sites) is
>     affected when its recent data passes 8 MiB (about 8 million bytes) or 10,000 records. Most sites are well below this. A site set to keep two days of pump
>     and app status (the setting `DEVICESTATUS_DAYS=2`) can pass it when a phone app uploads very often. From how the apps work, we expect that Trio
>     with a sensor that reads every minute can do this. Two apps uploading to one site, or an app that keeps sending again, might also.
>   - **What to do.** Have another way to get glucose alarms that does not depend on Nightscout, such as the alarms of the sensor app, receiver
>     or pump, and keep it turned on. If your site has `DEVICESTATUS_DAYS` set to 2, ask whoever runs the service to set it to 1 (the normal
>     value). The site then looks back over one day of pump and app status instead of two. Afterwards, check that new readings appear. This is
>     not medical advice; ask your care team if you are unsure how to set up your alarms.
>   - **For whoever runs the service.** The evaluator logs one line, `entered failure: code=EVALUATOR_ACQUISITION_REFUSED` or
>     `code=EVALUATOR_WINDOW_REFUSED`. Neither names the cause, these codes can have other causes, and the realtime service logs nothing. With
>     `NS_METRICS=true`, watch `nightscout_evaluator_failing_tenants` and `nightscout_evaluator_cycle_failures_total`. The
>     `NightscoutEvaluatorPendingOldest` and `NightscoutRealtimePendingOldest` alerts of nightscout-deploy should fire after about 4 minutes
>     (worked out from the rules, not run). They do not name the site; the log line does. The health checks stay green.
>   - A fix with higher limits, and a log line that says which limit was met, is built on a development branch. It is not in 16.0.0, and which release
>     will have it is not decided. There will still be a limit.

Two more were found on 2026-12-31: BF-374 and BF-376. Both affect only multitenant sites. Fixes are being built and are not in 16.0.0.
BF-374 was `reproduced` on the parity branch (`796db8896`) with synthetic data; the same limit on `bcf2f7299` is read. BF-376 was `reproduced`
in part (the open dashboard and the split view, on local branches); the sign-in box and the clock are read. Text for people who run or use the multitenant beta:

> - **Multitenant (beta), for whoever moves a site: with 1,000 or more stored profiles, the comparison cannot check the profiles, and the switch goes ahead anyway.**
>   Profiles hold basal rates, carb ratios, correction factors (insulin sensitivity) and glucose targets.
>   - **What you would see.** The comparison is red. After following (the period when the new site keeps copying from the old one) it is also red
>     for a reason of its own, so a red result looks normal and does not tell you whether the profiles match. The step that switches the site
>     (`route-multitenant`) still reports success. The same limit applies to foods (read in the code, not run).
>   - **What to do: check the profiles by hand before switching.** Ask both the old site and the new one for `/api/v1/profile/current` (the profile
>     record with the latest start date) and for `/api/v1/profile.json?count=20` (the 20 latest; the Profile Editor loads the same number). Use the
>     site's API secret. Before the switch, ask the new site on its internal address and send the site's host name with the request, as the
>     comparison does. Compare every named profile in those records: which one is the default, start date, basal rates, carb ratios, correction
>     factors, targets, insulin action time (DIA), carb absorption rate, units and time zone. Do this as close to the switch as you can, because a
>     profile edited on the old site during following does not arrive on the new one. This does not check older records. If anything differs, or
>     you cannot read both sites, do not switch.
> - **Multitenant (beta): when a site is paused or suspended, its pages do not say so, and no alarms come from Nightscout.** Whoever runs the
>   service can pause or suspend a site. A paused site still stores new readings; a suspended site refuses them.
>   - **What you would see.** A dashboard that was already open keeps showing its last glucose number in the normal colour, until its own warning
>     that the reading is old. A page opened afterwards may ask you to sign in and refuse the correct password, or show no reading. Do not
>     expect a low or high alarm from Nightscout.
>   - **What you can do.** Look at the time of the reading, not only the number. Keep the alarms of the sensor app or receiver turned on. Ask
>     whoever runs the service whether the site is paused or suspended. This is not medical advice; ask your care team if you are unsure how to
>     set up your alarms.

## What people running a site should know at the tag

Text for the release notes, to be cut down to whatever is still true at the tag. It covers problems that also exist in 15.0.9.

> - **Check your alarm thresholds after upgrading.** `BG_HIGH`, `BG_TARGET_TOP`, `BG_TARGET_BOTTOM` and `BG_LOW` are read as mg/dL unless your site is set to
>   mmol/L. A value in the wrong unit, or with text in it, can weaken or turn off an alarm. Keep the alarms on your phone or receiver on as well.
> - **An alarm can end when readings stop.** About 10 minutes after the last reading Nightscout may show an All Clear although glucose has
>   not recovered. The alert for missing data follows, by default after 15 minutes.
> - **Check your profile if you type decimals with a comma.** Earlier versions could save a wrong number in the profile editor. Look at the basal rates,
>   ratios, targets and the carbs absorption rate.
> - **On the two days a year the clocks change,** Nightscout shows and calculates with profile rates an hour off after the change. Your pump follows its own clock.
> - **In the bolus calculator, check that the carbs match the foods you chose.** A food saved without carbs can make the total 0.
> - **If your site copies its data from another Nightscout site,** the copy can miss insulin or carbs that were entered late, with an earlier time, or
>   with a pre-bolus time. Insulin and carbs on board can then be wrong on the copy, and nothing on the page says so. Use the original site to check
>   treatments, and insulin and carbs on board. 15.0.9 does the same.
>   If the original site reads Glooko, readings on the copy can also stop after a restart and stay away. Do not rely on the copy for alarms.
> - **Loop remote commands:** if Nightscout says it is not known whether a command arrived, check Loop before you send it again.

## Limits of this list

- It comes from the register, the queue and the open pull requests on 2026-12-27. Entries that only concern tests or CI are left out.
- BF-19 to BF-27 and BF-66 still read "open" in the register but describe an earlier multitenant and PostgreSQL design. Its files and settings
  (`pgCollection`, `tenant-middleware`, `TENANCY_MODE`) are not on `31137ec29` (read). Whether today's design has any similar defect was not checked for this page.
- BF-18 (a larger read batch when a query limit is 0) was not re-measured. Its file is on the candidate; `lib/server/count.js` and
  `lib/server/profile.js` now treat a limit of 0 separately (read).
- Not covered by any entry: what the open checks may still find (live phones, uploaders, report totals, hosting, canary; items 4 to 11).
- Browser issue [#8829](https://github.com/nightscout/cgm-remote-monitor/issues/8829) (restricted tokens) stays open and does not block, by the maintainer's decision.
