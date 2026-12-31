# Nightscout 16.0.0 - release notes (DRAFT)

**Draft for maintainer review, 2026-12-18; updated 2026-12-31.** `dev` is at `1bc00a1a8` (2026-12-31);
the commit to be tagged is not yet fixed. The published release is **v15.0.9**.
The security fixes, including the last crash and security fixes ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027)), and the closeout fixes ([#9044](https://github.com/nightscout/cgm-remote-monitor/pull/9044)) are merged on `dev`. Final acceptance and staging review remain open.
[Candidate and what merged into it](contents.md#candidate)

Nightscout 16 modernizes both the backend and frontend: shared storage and write
contracts, more consistent record identity and re-send handling, refreshed
runtime dependencies and browser bundles, and a responsive dashboard. It also includes reporting, notification and interoperability fixes.
It is **not** an automated-insulin-delivery algorithm upgrade, and it does not
require all connected apps to release together.

Nightscout 16 is designed to preserve interoperability with existing clients
without coordinated client upgrades. New item-result replies are opt-in.
Identity, re-send, deletion and unit-handling fixes have documented behavior
changes; non-default strict/rejection settings need separate client checks.
Some record shapes that were never supported are now refused for every site
([see below](#some-uploads-are-now-refused-or-stored-differently)); check
home-made scripts and older app versions before upgrading.
This is not a guarantee that every future client feature works on older servers.

**Nightscout is not a medical device and nothing here is medical advice.**
These notes complement the generated changelog, which records what merged.
The [technical contents](contents.md) carry the full compatibility and known-defect
record. Final notes must be reconciled against the actual release tree, not
assumed complete from this draft.

## Two beta features, off unless you turn them on

Nightscout 16 includes two **beta** features: [sign-in through an identity
provider (OIDC)](#optional-sign-in-through-an-identity-provider-oidc-beta) and the
[multitenant roles](#notes-for-people-running-sites-and-writing-apps). They are
included so that people can preview them and send feedback. You do not need either
one to upgrade. Their settings and behaviour may change in a later release, so try
them on a test site, not your only site.

Building them meant reorganising code that **every** site uses, such as the write
paths and storage. That code is not optional, and using it on ordinary sites is
how the project gains confidence in it. Check your uploads, displays and
alarms after upgrading even if you leave both beta features off.

## Read this before upgrading

### Runtime and installation changes can stop your site starting

Node must satisfy `^22.24.0 || ^24.24.0 || >=26.15.0`, raised for the December
Node.js security releases. This does not mean every version newer than 22.24.0 is
accepted: Node 23, 25 and earlier 26 versions are outside that range. The image
uses Node 24.24.0; a Docker site needs the rebuilt image, and a source install
needs a supported Node before upgrading.

MongoDB 5.0 through 8.0 is the supported/tested range. Driver 7 can start on
4.4, but 4.4 is unsupported and untested; the identifier index is built so it
no longer conflicts with API v3's index there. MongoDB 3.6, 4.0 and 4.2 no longer
serve data; the boot error page names the version and minimum.
Compose changes its default from MongoDB 5.0.32 to 6.0.27: follow the upstream
[runtime upgrade guide](https://github.com/nightscout/cgm-remote-monitor/blob/79144cbd006e1137bd776ffd56560debdf880e81/docs/runtime-upgrade.md),
including database upgrade steps and backup/restore, rather than treating it
as an ordinary image-only update. The v16 upgrade checklist
(`docs/upgrade-to-v16.md` in the release) separates an app-only upgrade, which
keeps your current database image, from the database step, and describes
rollback.

The legacy built-in Dexcom Share and MiniMed CareLink bridges are removed.
Their old settings (`BRIDGE_*`, `MMCONNECT_*`) are carried over to Nightscout
Connect when it starts. The site stops with a page saying why if they conflict
with a different `CONNECT_SOURCE`, or if MiniMed has no `CONNECT_COUNTRY_CODE`.
Dexcom Share is supported through Nightscout Connect; confirm your source's
replacement and configuration before upgrading.

Nightscout Connect (nightscout-connect 0.1.1) changes what happens when a
source cannot sign in or is set up wrongly:

- **Dexcom Share stops after three refused sign-ins**, or at once if Dexcom
  says the account is locked, and logs one line saying so. It no longer keeps
  trying all day, which could lock your Dexcom account. It does not start again
  by itself: until you correct the user name or password and restart the site,
  no new glucose readings arrive in Nightscout. Check your Dexcom Share details
  before upgrading, and keep another way to see glucose, such as the Dexcom app.
- Sites that still use the old bridge settings now apply
  `CONNECT_START_JITTER_MS` and `CONNECT_INTERVAL_JITTER_MS` if you set them, so
  many sites restarted together no longer all sign in at the same moment.
- **Glooko:** a `CONNECT_GLOOKO_TIMEZONE_OFFSET` that is not a number of hours
  (for example `PST`) now stops the Glooko import with a message, instead of
  storing every record at the wrong time. Set `CONNECT_GLOOKO_TIMEZONE` (for
  example `America/Los_Angeles`, which follows daylight saving time) or a number
  such as `-8`. Glooko users whose sensor uploads a reading every minute now
  receive data.
- Reading another Nightscout site (`CONNECT_SOURCE=nightscout` with its API
  secret): the secret is no longer sent on to a different address when the
  source site redirects. If you think it may have been exposed, change the
  source site's `API_SECRET`.
- Dexcom Share and Nightscout-site requests now give up after 30 seconds instead
  of waiting indefinitely, so a connection that gets no answer is given
  up and tried again.
- **Do not rely on a copy of another Nightscout site as your only source of
  alarms.** While the original site has trouble sending treatments, device
  status or profiles, the copy can stop receiving glucose readings too, and then
  it cannot warn about a low or a high. Readings can take half an hour or more to
  return after the original site recovers. If the original site reads Glooko,
  readings can also stop when the copy restarts, including the restart for this
  upgrade, once it has run for about 8 hours or longer. They do not come back by themselves, and another restart does not help:
  use the original site instead. Version 15.0.9 does the same. An open
  Nightscout page warns about old data by default; Pushover and IFTTT do so only
  if you set `TIMEAGO_ENABLE_ALERTS=true`. A copy that has not received any
  readings gives no such warning. Keep alarms on at the original site or in your
  glucose app.
- **Dexcom Share:** if Dexcom ends Nightscout's session early, readings can stop
  for up to a day, so Nightscout cannot warn about a low or a high. This includes
  sites that still use the old `BRIDGE_*` settings. Version 15.0.9 does the same. If readings stop while your
  Dexcom app still shows them, restart Nightscout, and keep the alarms on in your
  Dexcom app.

Source installs need development dependencies to build browser bundles:
`npm ci --include=dev`, then `npm prune --omit=dev --ignore-scripts` after
the build. An initial production-only install no longer builds the browser
code. The provided Docker build handles the build/runtime split; its runtime
image contains no `npm` or `npx`. Third-party page plugins need upgrade testing.

### Docker Compose database: check before upgrading MongoDB

Updating Nightscout does not change your MongoDB version, and Nightscout 16 still
runs on an unchanged MongoDB 4.4 server as best effort. This concerns you only if
you replace your `docker-compose.yml`, or its `mongo` image line, with the new
example, which selects MongoDB 6.0.27. MongoDB 6 does not start on data that was
first set up with MongoDB 4.4 (the example up to 15.0.7) until one database
setting is changed, even if you run MongoDB 5.0 now. The data is kept. Back up and
follow "Compose database: check before moving to MongoDB 6" in the upgrade guide,
and keep another way to see glucose and get alarms meanwhile.

### Numbers typed with a comma

`7,5` and `7.5` now both mean 7.5 wherever you type insulin, carbs, glucose, a
target or a profile value, whatever your browser's language. Earlier
versions could read `7,5` as 75 or 7 on some pages, and "1,5 hours" as 15 hours.
Text that could mean two numbers, such as `1,000`, is not saved, and a message
names the field. For a long duration type `1440 min`, not `1,440 min`. Check the
numbers in the confirmation before you confirm. **If you type decimals with a comma, check your profile once:**
basal rates, ratios, targets and the carbs absorption rate may have been saved
wrong by an earlier version. If something looks wrong, talk to your care team
before you change it. Past treatments saved with a wrong amount are not corrected
either, and reports still count them: look for insulin or carbs far larger or
smaller than you gave.

Protein and fat are now saved in whole grams, and durations in whole minutes, when
you type them in the Careportal or the treatment editor in reports. AndroidAPS 3.4
cannot load treatments with decimals there. Insulin and carbs keep their decimals.
As before, the food editor drops the decimals of carbs, fat, protein and energy
(7,5 g is saved as 7 g), and the bolus calculator counts carbs you type in whole
grams.

### Some alarms and displayed values change

A reading of 39 mg/dL (2.2 mmol/L), shown as LOW, now raises the low alarm.
Earlier versions skipped it. With the usual thresholds this is the urgent low
alarm. A treatment entered beside such a reading is now drawn at it.

**Check your alarm thresholds after upgrading.** When the server starts, an admin
notice and the server log name each of `BG_LOW`, `BG_TARGET_BOTTOM`,
`BG_TARGET_TOP` and `BG_HIGH` that cannot be right: not a number, out of range or
out of order. Such a value can weaken or remove an alarm. The notice does not
change the thresholds in use: sign in as an admin, read it, correct the setting and
restart. Until then, rely on the alarms of your other devices.

Nightscout now waits at most 30 seconds for Pushover to answer. If no answer
arrives in that time, acknowledging the alarm on your phone may not snooze it in
Nightscout, and it may be sent again.

Each Loop remote command is sent to the phone once. Nightscout now says whether a
command was refused, was not sent, or may still arrive. If it says it is not known
whether Loop received the command, check Loop before you send it again.

A page showing `---` can now present device and other non-glucose alarms.
For sites with `PUMP_ENABLE_ALERTS`, pump alarms use Loop's reported severity
and text: "No Insulin", "Pod Expired" and Medtronic "Signal Loss" now alarm,
which they never did. Warn people receiving notifications before upgrading;
verify delivery, acknowledgement, cancellation and alarm settings on your setup.
Do not infer phone delivery from a passing automated test.

Snoozing a high alarm no longer silences a low alarm, and the other way round,
on the dashboard, the server and push notifications. A snooze cannot be longer
than the time configured for that alarm. A dashboard that can only snooze
itself says so, because other devices may still sound. After upgrading,
snooze a high, then check a low still sounds, and the reverse. A pump suspension or
an urgent stale-data alert is now sent even when the pump reports no battery
or reservoir level; before, that notification could be dropped.
Run one Nightscout process per site: alarm state and snoozes are not shared
between processes.

The Bolus Wizard Preview and Careportal Bolus Wizard correct mixed display/profile
unit handling, and the calculator uses the profile selected by its caller.
Zero temporary basals, cancels and zero amounts are retained by the corrected
socket duplicate check. Temporary Targets are stored in mg/dL labelled `mg/dl`,
including targets uploaded with mmol/L labels. These fixes can change stored
or displayed results; review the [testing guide](testing-notes.md) for your
units and connected apps. This is not advice about insulin dosing; discuss
questions about therapy with your care team.

The IOB and COB pills change how they treat missing and old values. A pump
that reports zero insulin on board now shows 0, where 15.0.9 could show the
bolus estimate or nothing. A value measured more than 30 minutes ago is no
longer shown as current, even inside a fresh upload, and a COB pill with no
current value is hidden instead of keeping its last number. Each tooltip shows
how old the value is. After upgrading, compare the pills with the looping app
during a gap in uploads.

### Record identity is clearer, but not identical to 15.0.9

Re-sends recognized by identity normally replace the live stored record:
omitted fields can be removed. Explicit edits and API v1/in-process entries have
path-specific rules. Default `WRITE_DELETED_RESEND=stay` keeps identity-matched
deleted records deleted instead of recreating them.
**One exception:** a treatment sent again through API v3 without an `identifier`,
as AndroidAPS first sends it, comes back, and counts again in insulin and carbs
on board. What each setting does and does not restore is in
[compatibility settings](../../docs/30-design/platform/compatibility-settings-and-defaults.md).

`WRITE_IDENTIFIER_INDEX=try` attempts a unique identifier index at startup;
existing duplicate identifiers are reported as counts, not automatically deleted.
`node tools/identifier-duplicates.js report` lists them; the Docker image includes it.
**Setting `off` does not remove an existing index.** `drop` removes it.
Back up first and rehearse rollback on a disposable deployment.

**If you go back to 15.0.9**, your records stay readable ([measured](upgrade-and-rollback.md)), but:

- **Check insulin and carbs against your pump or app.** If AndroidAPS sends an entry
  again after the change, 15.0.9 can store it twice. This applies to every
  bolus except an SMB, and to carbs of 12 g or more, so
  insulin on board or carbs on board can read too high. Let uploads finish
  before you upgrade and before you go back. A second upgrade does not remove
  the extra records.
- **Put your old settings back first.** `TRUST_PROXY=private` stops 15.0.9 from
  starting.
- Everyone signs in again. Access tokens keep working. Check that every follower
  and alarm display receives a new reading.
- If uploads fail and the 15.0.9 log names `identifier_unique`, start 16.0.0
  once with `WRITE_IDENTIFIER_INDEX=drop`, then go back again.
- Do not run both versions on one database at the same time: each can show the
  other's new readings up to a minute late.

Operators and app authors should read the
[compatibility boundaries](../../docs/10-domain/nightscout-v16-ecosystem-deep-dive.md#compatibility-without-synchronized-client-releases)
before choosing non-default write settings. There is no single setting that
restores every 15.0.9 behavior.

### Some uploads are now refused or stored differently

Nightscout now applies one rule to the time and number fields of every record,
whether an app sends it through API v1, API v3 or a live (socket) connection.
Before, most of these values were stored exactly as sent. This applies to every
site; there is no setting to turn it off.

**Refused** (the record is not stored):

- A list or a group of values where one value belongs, for example in `sgv`,
  `insulin`, `carbs`, `duration`, `type`, `eventType`, `enteredBy` or `device`.
  Fields meant to hold structured data (such as a loop's predictions, bolus
  calculator details or a profile's settings) are unchanged.
- Text that is not a number in a number field (a field the API documentation
  declares as a number, for example `sgv`, `carbs`, `insulin` or `mills`), such
  as `"abc"` in `carbs`. Fields it does not declare as numbers are not checked:
  a device status `uploaderBattery` of `"80"` stays text.
- A time in `created_at`, `dateString` or `sysTime` that is not a full date and
  time with an explicit time-zone offset (`Z`, or for example `+01:00`; `+0100`
  without the colon is also accepted, as is a space instead of `T` between the
  date and the time). A time without an offset, or a date with no time, is
  refused.
- A `date` or `mills` that is not a number of milliseconds (API v3 still
  converts the date formats it documents), or a profile `startDate` that is not
  a readable date.
- A glucose entry whose `dateString` and `date` are more than one second apart.
- A treatment or a device status with an empty or `null` `created_at`, sent
  through any API (v1, v3 or a live connection). Before, Nightscout stamped it
  with the current time; a record with no `created_at` at all still gets the
  current time.
- A `created_at` sent as a number instead of date-and-time text (for example
  `1734451200000`, milliseconds since 1970). 15.0.9 converted it on API v1;
  16.0.0 refuses it.
- An `_id` sent as an object (for example `{"$oid": "..."}`) on API v1 entries
  and treatments. The other collections, API v3 and the live connection already
  refused it.
- A profile with a basal, carb ratio, sensitivity or target row whose start time
  cannot be read: `time` is not clock text such as `"06:30"`, and
  `timeAsSeconds` is missing or not a whole minute of the day.

**Stored differently:**

Measured on API v1, 15.0.9 already stored `created_at`, `dateString` and
`sysTime` in UTC (universal time) with the offset kept in `utcOffset`, already
left an empty value, `false` or `null` out of a treatment's `insulin`, and
already turned a treatment `carbs` of `"15"` into 15. What is new in 16.0.0:

- A number sent as text, such as `"1.5"`, is stored as the number 1.5 in every
  write path, and apps reading it back get a number. Before, entries (`sgv`,
  `date`), profiles and API v3 treatments stored the text. For example a
  profile's `mills` is now returned as a number where it was returned as text.
  The rule covers fields the API documentation declares as numbers.
- A profile row holds its start time twice, as text (`time`) and as seconds
  (`timeAsSeconds`). Both are now stored equal, and if one is missing it
  is added, so an app can read back a field it did not send. Before, moving a row in the
  profile editor changed only the text, and an app that reads the seconds could
  use the old time. Nightscout itself reads the text, so what it shows does not
  change. Profiles saved before the upgrade are corrected when they are next
  saved: if other apps read your profile from Nightscout, open the profile
  editor, check each row, and save it.
- The profile editor can now edit a profile with a row that does not start on a
  half hour, such as 06:15. Before, such a row showed no time, and changes to the
  rows after it could be lost.
- An empty value, `false` or `null` in a number field is left out instead of
  being stored, through API v1, v3 and the socket (API v1 treatments already did this for
  `insulin`). In an update (API v3 `PATCH` or the socket's `dbUpdate`), `null` removes the number,
  and an empty value or `false` leaves it as it is. A `null` for `date`, `mills` or
  `utcOffset` is ignored, and `PATCH` stores a cleared `duration` as 0.
- Times are stored in UTC through API v1, v3 and the socket, with the offset kept in
  `utcOffset`, so local times still display correctly. The moment in time does
  not change. A `utcOffset` worked out by Nightscout is now `0`, not `-0`.
- The API documentation now lists `sgv` (the glucose value) as a number.
- In stored text, a `<![CDATA[` section is read up to its first `>`, and text after
  more than 1,000 unclosed HTML elements is dropped. Ordinary notes do not change.

The rule applies to records sent to Nightscout over its APIs and live
connections. Data written by the built-in connector running inside it (the
nightscout-connect plugin, which also reads Dexcom Share and MiniMed CareLink) is
not checked (BF-274).

**Who is affected.** The maintainers checked the
[survey of what current open-source Nightscout apps send](../../conformance/client-corpus/README.md)
and found that the current open-source uploaders do not send these shapes. That
check reads each app's source code; it is not a test of every app against a
server. **Home-made scripts, older app versions, spreadsheets or other
integrations that write to Nightscout may be affected.**

**What you would notice.** A refused record is simply missing: a glucose reading
does not appear on the dashboard, in reports or on follower apps, or a
treatment (insulin, carbs, a temporary target) does not appear, and insulin and
carbs on board calculated by Nightscout can show less than was really given or eaten. **Alarms that depend on a missing
reading or treatment do not sound on Nightscout or on follower apps that read
from it.** The app that sent it is answered with HTTP 400 and a message naming the
field, for example `record: created_at must be an ISO 8601 date string with an
explicit UTC offset`. When an API v1 upload of several records has only some of
them refused, the answer is still HTTP 200 (success), with a `Warning` header and
a `refused` member on each refused record, so **many apps will not report an
error at all.**

**Copying data from an older site.** Records that an older Nightscout (15.0.9
or earlier) stored or accepted may be refused when they are copied into a 16
site through the API, for example a time with no offset, a number in `created_at`,
an empty `created_at`, or a value such as `6,8` in a glucose field. This matters
for any tool that reads an old site and re-sends its records over the API, including the
nightscout-connect `nightscout` source when it runs as a separate program. The same source running inside
Nightscout (as a plugin) is not refused. A refused record in a
mixed batch can be dropped without an error showing in the app. To move a whole
site, restore a database dump (`mongodump` and `mongorestore`) instead of
sending the records through the API; that route does not apply this rule. If you
must copy through the API, test with a sample first and compare record counts on
both sites afterwards. Whether to add an import path that accepts these older
shapes is a maintainer decision still open (BF-264).

**What to do.** Before upgrading, list everything that uploads to your site and
make sure each app is a current version. Test any home-made script or other
integration on a test site first. After upgrading, check that new readings and
treatments from every source appear, and look in each app's log or upload status
for HTTP 400 errors. If something is missing, update or fix the uploader;
uploads that were refused are not stored and must be sent again.

### Uploads, searches and live connections have new limits

- **Upload size.** One setting, `UPLOAD_BODY_LIMIT` (default `50mb`, at most
  `1gb`), now sets the largest glucose, treatment, device-status, profile and
  food upload. Device status, profile and food were limited to 1 MB, so a large
  Loop batch could be refused. Activity and food uploads over 100 KB, and any
  upload over 100 KB on a site with `SECURE_CSP=true`, are accepted again. A
  value Nightscout cannot read logs a warning and keeps `50mb`. Do not set it
  below what your uploaders send. A reverse proxy or host may have its own limit.
- **Searches.** A search pattern over 512 characters is refused (HTTP 400). A
  search that takes longer than 5 seconds is stopped and answers HTTP 503
  "Query took too long" (`MONGO_USER_REGEX_MAX_TIME_MS` changes the time). A
  `/times` or `/slice` pattern nested more than 10 levels is refused. Ordinary
  searches, including the documented one-day queries, are unaffected. Search
  patterns that could run slowly are now refused by default (HTTP 400);
  `QUERY_REGEX_REFUSE_UNSAFE=false` turns that check off for the whole site. For a
  case-insensitive API v1 filter, write a character class such as `[SM]+`
  rather than `(S|M)+`. API v3 pattern searches work only on the documented text
  fields of each collection; `API3_REGEX_EXTRA_FIELDS` adds your own fields.
  A pattern with more than three open-ended wildcards (such as `.*`), or with a
  flag other than `i` or `m`, is refused. At most two pattern searches run at the
  same time; another one answers HTTP 503 at once with "Retry-After", so try
  again a second later (`MONGO_USER_REGEX_MAX_CONCURRENT` changes the number).
- **Live connections follow the current token.** When a token or role is
  removed, or a token expires, a live connection loses access within 30 seconds.
  The web page reconnects by itself with its renewed token. **If you revoke or
  rotate a token, any follower app or display using it stops updating:** check
  that everyone who relies on alarms or a follower view has a working token
  after you change one.
- **Live updates come only from the site's own address.** A browser page
  served from another address, such as a separate viewer site, no longer gets
  live updates unless that exact address is listed in `SOCKET_ALLOWED_ORIGINS`.
  The site's own dashboard keeps its live updates behind an HTTPS proxy that
  changes the host name, in current browsers, even when the proxy does not
  forward the public host name. A plain-HTTP site behind such a proxy still
  needs the proxy to forward it. Phone apps are not affected. **A viewer that stops updating also stops alarming:**
  open each external viewer after upgrading and confirm a new reading arrives.
- **Less is sent where it is not needed.** The live status no longer includes
  settings marked secret, matching `/api/v1/status`. `/api/v2/ddata/at` returns
  only the data the token may read. Pushover log lines no longer show receipts or
  recipient keys. Records an app marked read-only cannot be changed or removed
  through any API or live connection; the write is refused. A delete by search
  skips them.
- **Sign-in.** A password or token sent in an unexpected form is refused as a
  failed sign-in. A request that repeats the token in its address, or sends
  several, is refused.
- **Status requests are limited.** `/api/v1/status` (in every format) now
  answers at most 600 requests a minute from one address, per Nightscout
  process; beyond that it answers HTTP 429 and says when to retry. Uploads,
  live updates and other API calls are not limited. `STATUS_REQUEST_LIMIT`
  changes the number. **If your site is behind a proxy, check `TRUST_PROXY`
  first:** if Nightscout sees every visitor as the proxy's address, they all
  share one limit, and displays or follower apps that check status may stop
  updating for up to a minute. New in 16: `TRUST_PROXY=private` trusts proxies on
  private networks without counting hops, and `TRUST_PROXY_CLIENT_HEADER` names
  the header your platform writes the visitor's address into. Use the header
  only if your platform replaces a copy sent by the visitor.
- **Malformed requests.** Some requests that caused a server error (HTTP 500)
  now answer HTTP 400 with the reason, for example an unsupported sort order, a
  record field whose name starts with `$`, several records sent where one is
  expected, or an invalid field in a `/times` or `/slice` search. API v3
  answers HTTP 400 for malformed JSON and 413 for an upload over the size
  limit. Apps that send ordinary uploads and searches see no change.
- **Storage failures are reported.** When the database fails, food, profile
  and activity reads and deletes answer HTTP 500 instead of an empty success,
  and the cause is written to the server log. A treatment write that failed is
  no longer shown on open pages and follower displays as if it were saved.

### AAPS meals and other fixes

Separate insulin and carbohydrate entries that AAPS uploads for the same moment
without client IDs stay separate records. An upload Nightscout cannot match to
one record is refused with HTTP 400 and an admin notice ("Meal upload needs
review") instead of overwriting a record; check the notice if AAPS reports an
upload error after upgrading. [AAPS meal changes](https://github.com/nightscout/cgm-remote-monitor/pull/8938)
Nightscout finds its translation files whatever folder it is started from.

## Fixes and optional improvements

The merged work fixes report counting and daylight-saving handling, dose-label
rounding, notification/live-update behavior and late or duplicate Pushover
callbacks. The new Statistics Summary/AGP report and glucose-distribution
report additions are described in [contents.md](contents.md).

The glucose pentagon/PGR withholding rules are "implementation guards, not
validated clinical PGR thresholds"; PGR is a research metric and the numerical
checks "do not constitute third-party clinical validation". It is a report
figure, not a treatment recommendation; talk to the care team before acting on it.

### Dashboard and reports

Three display settings choose how the dashboard looks. None of them changes
thresholds, units, alarms, alarm sounds, calculations or permissions.

- **`THEME`** (default `immersive`): **Immersive** is the responsive dashboard
  with every reading coloured by its range. **Reserved** is the same dashboard
  with grey readings; colour appears only when something needs attention (an
  alarm, a warning or urgent value, stale data). Reserved is not a quieter alarm
  mode. **2014** is the original Classic page as 15.0.9 drew it.
- **`PALETTE`** (new, default `standard`): `standard` (green, yellow, red),
  `blue-orange` (easier to tell apart with red-green colour blindness),
  `high-contrast` (for low vision) or `teal-violet` (easier to tell apart with
  blue-yellow colour blindness). It applies under every theme and in reports.
  Urgent readings also carry a ring, so urgent never depends on colour alone.
- **`READINGS`** (new, default `dots`): readings drawn as `dots`, a `line`
  through every reading, or `both`. The 2014 page always draws dots.

**What existing sites notice:** `THEME=default`, `colors` or no theme shows the
immersive dashboard; set `THEME=2014` (or `classic`) for the original page.
`THEME=colorblindfriendly` becomes immersive with the blue-orange palette, so
in-range readings that were grey are blue. The finger-stick check marker is no
longer always red: grey under Reserved and 2014, coloured by its range under
Immersive. A choice saved in the browser still takes precedence; **Reset, and
use defaults** returns to the site's settings. `SHOW_SECONDS` remains optional.

- Distribution shows Below, In Range and Above totals for the selected range,
  counted before rounding so they add up. The default 70–180 mg/dL range now
  counts 180 as in range; a custom range still puts its upper limit in High.
  **Distribution now opens on 70–180 mg/dL (3.9–10 mmol/L)** instead of your site's own targets, which are
  80–180 mg/dL unless you changed them. The same readings can therefore show a different percentage in range than in 15.0.9.
  Choose the custom range to use your targets. Daily Stats still uses your targets, so the two reports can differ.
- Editing a treatment from a report, or in Classic or Modern, keeps its
  glucose units and its full time; a converted glucose value is only written
  back when you change it.
- A site without a basal profile keeps showing live readings with a notice;
  the Profile Editor link appears only for users who can change the profile.
  Settings list treatment add, edit and delete permissions separately. Modern
  no longer shows the glucose unit twice before the first delta.
- Distribution and Daily Stats start with bar charts. Each report remembers
  its own Bar or Pie choice and prints the selected style.
- Hourly Stats keeps the decimal of each hour's average on mmol/L sites. Before,
  3.9 could show as 3.
- Hourly Stats shows **Hourly basal adjustments (U)** from historical profiles
  and temporary basals. You can open it first. The report distinguishes
  unavailable history from zero adjustment. Day to Day uses the same totals
  with its basal chart hidden. Historical profile calculations in Day to Day
  and Loopalyzer retain the original profile information for later reports and edits.
- Calibrations matches meter readings to recent raw sensor signals, labels
  missing data and explains how it selects readings for the chart. Day to Day
  removes the overlapping black rings from connected readings in the OpenAPS
  view and keeps the hover details. [Merged report changes](https://github.com/nightscout/cgm-remote-monitor/pull/8907)
- **Insulin totals on busy days.** Reports used to read at most 1,000
  treatments per day, so on a day with more, older boluses and temporary
  basals could be left out of the totals without warning. They now read up to
  10,000; above that the report says which day it cannot show instead of
  showing a wrong total.
- **Combo (extended) boluses in Day to Day and Week to Week.** The immediate
  part was added to the extended rate as if both were units, so a 4 U bolus
  split over 30 minutes showed 6 U. The extended part is now counted over the
  time it runs, split across days where it crosses midnight. This changes what
  the reports show only; insulin on board and the Bolus Wizard are unchanged.
  Totals for those days will differ from 15.0.9: the new figure is the
  corrected one.

**Admin Tools in eight languages.** In Bulgarian, Chinese (Simplified), Dutch,
French, Hebrew, Italian, Portuguese (Brazil) and Spanish, some deletion texts named
the wrong data, so a confirmation could ask about device status and delete
treatments. The texts now name what the task deletes.

### Optional sign-in through an identity provider (OIDC), beta

**This is a beta feature, included for preview and feedback.**
A site can now let people sign in through an identity provider: a separate
sign-in service, such as one an organisation already uses, that confirms who
someone is. Nightscout talks to it with the standard called OpenID Connect
(OIDC). The site's own list then says which roles each signed-in person gets,
so people do not need the API secret or a shared token to use the site.

**It is off unless you turn it on.** Without `oidc` in `ENABLE`, nothing changes
and no provider is needed. Your API secret and existing tokens keep working
either way. To turn it on, add `oidc` to `ENABLE` and set the `OIDC_` settings
described in `docs/oidc-sign-in.md` (read it on GitHub; the Docker image does not
include it): the provider's
address and client registration, the site's own HTTPS address, a cookie key,
a signing key, and the list of people with their roles. A person who is not on
the list is refused unless you set `OIDC_FALLBACK_ROLES`. **If the settings are
incomplete or wrong, the site does not start and shows the boot error page**
until they are fixed. Try it on a test site first, and keep a way to sign in
with your API secret.

**Use `OIDC_FALLBACK_ROLES` with care.** It gives its roles to everyone the
provider signs in who is not on your list. If anyone can open an account at your
provider, that is anyone. Leave it unset and list people by name, or give it a
read-only role such as `readable`: the site does not start if a fallback role
allows more than reading, and acknowledging alarms counts as more. The provider's
verification of an email address is trusted when you list people by email.

## Notes for people running sites and writing apps

Legacy API v1 replies remain the default. Requesting
`Nightscout-Write-Results: items` or `?results=items` opts into an item-results
envelope; an uploader must understand per-item outcomes before using it.
A successful HTTP batch response does not prove every item was stored.

`WRITE_VALIDATION` defaults to `off`; `log` and `reject` are optional.
**Most uploaders lose a refused record without showing an error.**
An unrecognized validation mode runs as `off`, and the server log says so. A
mistyped value in another `WRITE_*` setting makes the site answer every page and
upload with an error until you correct it, so no readings arrive meanwhile; the
log and the error page name the setting. Settings that take only `on`, `off`,
`true` or `false` ignore anything else, such as `yes`, and the log now names them.
Socket refusal/failure slots
under `reject` are experimental; test uploader retries before enabling rejection.
Unset `WRITE_IDENTIFIER` is not identical to explicit `lenient`; `strict` is
opt-in. API v3 refuses a client body `_id` with 400.

API v3 settings documents can now be read only with `api:settings:admin`, or
by the AAPS 4.0.0 paired role; other readers get 404, and `/api/v3/status`
reports the settings permission by the same rule. A follower that refreshes
settings with an ordinary read token stops receiving them. Give settings admin
only to clients trusted with every settings record;
`API3_SETTINGS_STRICT_READ_ENABLED=false` restores the previous reads for the
whole site while you change tokens. **Two setups made by hand need a change:**
an AAPSClient with a read-only token must be paired again from the main phone, and
the role of an AndroidAPS main phone needs `api:settings:admin`. Without it, its
uploads wait whenever its live connection is down, and stop if that connection is
turned off in the app. The upgrade guide has the
details. `/api/v3/status` now lists permissions
granted for one collection, for example `{"entries":"r","treatments":"cr"}`.

An expired token still gets HTTP 401, but renewing it no longer records a
failed sign-in or adds a delay, so AAPS and other clients no longer cause false
failed-login notices.

**Staying signed in across upgrades.** Each installation makes its own key for
signing browser sessions, so replacing the image could end everyone's browser
session, and the dashboard kept retrying the refused session. A single site can
now set `JWT_SIGNING_KEY_FILE` to a file holding a random key of its own
(different for each site, mounted read-only on every copy of the site). Keep
it the same across upgrades. 15.0.9 ignores it, so going back to 15.0.9 ends
sessions. Without it nothing changes. The
first time you set it, when you change the key, or when you roll back to an
image using another key, everyone signs in again. If the file is set but cannot
be used, the site does not start, and the error does not show the key. A
refused browser session now stops retrying and asks you to sign in. After
setting or changing the key, check that your phone apps and uploaders still
send data.

With `WRITE_RESEND` set to acknowledge or refuse (not the default), a reading
sent twice in the same upload no longer overwrites the first one.

`DEBUG_LOGGING=true` includes uploaded records in logs, which can contain health
data. Normal write logs use summaries. Do not publish raw diagnostic logs or tokens.

The image command is `nightscout single`; SIGTERM/SIGINT now stop connections
cleanly. Under `restart: on-failure`, a SIGTERM not originating from `docker stop`
now exits successfully and can leave the container stopped. Custom entrypoints
must not prepend `node` to `nightscout single`.

**A single site runs as before, apart from the changes listed in these notes.**
The multitenant series moved code a single site uses into shared modules: the
live-connection write handlers, the settings parser, and one storage interface
with MongoDB behind it. In a side-by-side comparison of 114 recorded requests
against `dev` without the series, 111 answers were identical; the 3 that differ
are the profile `mills` value now returned as a number (see
[refused or stored differently](#some-uploads-are-now-refused-or-stored-differently)).
Re-measured on the candidate `8921ebaa2`: Gate 1 answers 3 of 114 requests
differently (the profile `mills` as a number), the same against 15.0.9 and
against `dev` before the merge; in the write matrix the series changed 2 of
4,916 cells (the `{"$oid": ...}` refusal above); no regression was found
([differential-8921ebaa2.md](differential-8921ebaa2.md)).

For app authors, the clinical-field rule in detail: a refused item on an API v1
batch gets the existing refused slot (`refused: { status: 400, message, rules }`
with rule `clinical-field`); the whole request answers 400 only when every item
is refused. API v3 answers 400 for the record. On a live connection, `dbAdd`
answers a list with one object per item; a refused `dbUpdate`, `dbUpdateUnset` or
`dbRemove` answers one object,
`{ result: 'Refused', refused: { status, message, rules } }`. An entry `date` with a
fraction of a millisecond is stored as sent and accepted as an API v3 search
bound. A client-sent `utcOffset` is kept on API v3 and the socket; on API v1 it
is derived from the record's time text, as in 15.0.9, and a derived offset is
never `-0`.

**Multitenant roles (beta).** 16.0.0 includes `nightscout multitenant
<role>`: one installation serving many separate Nightscout sites ("tenants"),
each with its own data and settings, for organisations that run sites for many
people. It stores data in PostgreSQL (a database server different from
MongoDB; tested with PostgreSQL 16) and needs its own deployment and
configuration: see "Multitenant roles" in the release's `README.md`, which
links the settings reference and the API preview contract.
Nothing runs unless you start a role and configure it; a role with a missing or
refused setting exits without starting, and never falls back to a single site
or to MongoDB. **These roles are beta, included for preview and feedback: not yet recommended for sites
people rely on for alarms.** In particular, a multitenant site sends no push alarms: Pushover, IFTTT Maker and
Loop notification settings are not offered per site, so alarms show only on open Nightscout pages and follower
apps that raise their own. Their database layout is set by numbered
migrations (`nightscout migrate up`); later releases change it only by adding
forward migrations, with no step that undoes one: back up a multitenant database
before upgrading it, because going back to an older release means restoring
that backup. A single site does not use PostgreSQL and is not affected by this.
Keep the admin listener and the internal listener off any shared or reachable
network: they do not check who connects, so the network is their only protection
(BF-268, BF-269); that includes not pointing metrics scraping at the internal
listener on a network other programs can reach. Set `TRUST_PROXY` to your
ingress addresses, not `true` (BF-272).

Every installation, single sites included, now installs the libraries the new
features need: `pg` and `pg-copy-streams` (PostgreSQL), `@prometheus-io/client`
(metrics), `openid-client` and `jose` (OIDC sign-in); `csv-parse` moves from the
development to the runtime dependencies. With what these libraries bring in, 22 packages are added to the
install (about 9 MB); none changes the version of a package already installed. A source install gets them from
`npm ci` as usual; the Docker image already contains them. `nightscout help` lists new commands for multitenant operators: `admin`,
`legacy-catchup`, `load`, `compare` and `migrate` (PostgreSQL only), and
`healthcheck` accepts `--endpoint` and `--socket` (not yet listed in `nightscout help`). On a single site
without PostgreSQL these commands stop with a usage or configuration error and touch no database.

## Known issues and release acceptance still open

The open defects, sorted by whether they should hold the tag, and draft text for people running a site are in
[known issues](known-issues.md). Reconcile this section with that page when the tree is frozen.

Restricted-token browser issue nightscout/cgm-remote-monitor#8829 is
**nonblocking by maintainer decision**. Its reporter reports failure on dev;
neither maintainer reproduced it, and the maintainer reports working DIY and
production/service environments. It remains open for environment-specific
follow-up, not claimed fixed.

The BF-72 and BF-161 fixes are merged on `dev`; the final combined-tree checks
and the coordinated release-time disclosure remain pending. BF-248 (an
incremental API v3 history reader can miss records at a page boundary) is fixed
for records that share a time. Nightscout gives each record it saves its own
time, so a larger group (500 or more records with the same time, more than
AAPSClient 4.0.0 asks for at once) comes only from data written some other way,
such as an import. If one is found, Nightscout shows an admin notice and flags
the page with the `Nightscout-History-Incomplete` header; an app that does not
read the header can skip the rest of that group.
`node scripts/treatment-history.js` reports affected records and can reissue
them so the app downloads them again. Take a backup and stop Nightscout first;
other connected apps also see the reissued treatments as updates. The upgrade
guide gives the steps. Live Pushover/APNs, cohort outcomes,
upgrade/rollback and final-candidate quiet-period acceptance are not closed by
24-48 hours of informal use alone.

**Multitenant roles do not yet slow down failed sign-ins (BF-263).** A single
site makes a client wait after a wrong API secret or token; the multitenant API
answers every failed attempt at once. This is to be fixed after the release, by
maintainer decision. It does not affect single sites. An organisation trying the
multitenant roles should limit sign-in attempts at the proxy in front of them.
The same missing delay applies to the token exchange route, the admin tools and
the live-connection sign-in of the multitenant roles; none affects single sites.

**Other open items found in the release candidate review (2026-12-18).** None is in
15.0.9. For single sites: records older sites stored may be refused when copied
through the API (BF-264), and a few low hardening items with OIDC on (BF-267). For multitenant roles only: the admin and internal
listeners have no sign-in of their own (BF-268, BF-269); database safeguards for
some background roles and device-status partitions are missing (BF-270);
API-secret fingerprints stored in the database can be guessed offline by anyone
who obtains a backup (BF-271); `TRUST_PROXY=true` is accepted (BF-272); minor
hardening notes (BF-273). From the check of client apps' source code (see
[consumer compatibility](../../docs/40-migration/consumer-compatibility.md)): xDrip+ treatments from phones whose
language writes other digits, such as Persian, Arabic, Bengali, Devanagari or Burmese, are accepted (BF-275).
Set `V1_LOCALIZED_TIMESTAMP_DIGITS=false` to require ASCII digits on those writes.
Records stored by the connector running inside Nightscout are not normalised the way API writes are
(BF-274).

The [backfix register](../../docs/30-design/remedial/nightscout-backfix-register.md) records outstanding defects. Draft proposals
for controller registration, nonresident profiles, APNs background pushes and
new reports are not promised by these notes.

**Before final publication:** reconcile every operator-visible change and
unresolved defect with the tagged tree and verification record; add final
security notices, accepted residual risks, hosting/kernel caveats, backup/rollback
instructions, and maintainer approval. Record the runtime-floor policy waiver.
This draft is useful preparation, not a completed release sign-off.
