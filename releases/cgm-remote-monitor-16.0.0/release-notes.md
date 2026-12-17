# Nightscout 16.0.0 - release notes (DRAFT)

**Draft for maintainer review, 2026-12-16.** The single-tenant 16.0.0
candidate is `7c1ba8c08` on `dev`. The published release is **v15.0.9**.
The security fixes are merged on `dev`; final acceptance and staging review remain open.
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
This is not a guarantee that every future client feature works on older servers.

**Nightscout is not a medical device and nothing here is medical advice.**
These notes complement the generated changelog, which records what merged.
The [technical contents](contents.md) carry the full compatibility and known-defect
record. Final notes must be reconciled against the actual release tree, not
assumed complete from this draft.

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
Leftover bridge settings stop the site with a page naming replacements.
Dexcom Share is supported through Nightscout Connect; confirm your source's
replacement and configuration before upgrading.

Source installs need development dependencies to build browser bundles:
`npm ci --include=dev`, then `npm prune --omit=dev --ignore-scripts` after
the build. An initial production-only install no longer builds the browser
code. The provided Docker build handles the build/runtime split; its runtime
image contains no `npm` or `npx`. Third-party page plugins need upgrade testing.

### Some alarms and displayed values change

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
or reservoir level; before, that notification could be dropped. Sites that run
more than one Nightscout process can share snoozes between them with
`ALARM_SNOOZE_SHARING=on` on every process; it is off unless you turn it on.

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

`WRITE_IDENTIFIER_INDEX=try` attempts a unique identifier index at startup;
existing duplicate identifiers are reported as counts, not automatically deleted.
**Setting `off` does not remove an existing index.** `drop` removes it.
Back up first and rehearse rollback on a disposable deployment.

Operators and app authors should read the
[compatibility boundaries](../../docs/10-domain/nightscout-v16-ecosystem-deep-dive.md#compatibility-without-synchronized-client-releases)
before choosing non-default write settings. There is no single setting that
restores every 15.0.9 behavior.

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
  over a live connection.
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
  updating for up to a minute.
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
- Editing a treatment from a report, or in Classic or Modern, keeps its
  glucose units and its full time; a converted glucose value is only written
  back when you change it.
- A site without a basal profile keeps showing live readings with a notice;
  the Profile Editor link appears only for users who can change the profile.
  Settings list treatment add, edit and delete permissions separately. Modern
  no longer shows the glucose unit twice before the first delta.
- Distribution and Daily Stats start with bar charts. Each report remembers
  its own Bar or Pie choice and prints the selected style.
- Hourly Stats shows **Hourly basal adjustments (U)** from historical profiles
  and temporary basals. You can open it first. The report distinguishes
  unavailable history from zero adjustment. Day to Day uses the same totals
  with its basal chart hidden. Historical profile calculations in Day to Day
  and Loopalyzer retain the original profile information for later reports and edits.
- Calibrations matches meter readings to recent raw sensor signals, labels
  missing data and explains how it selects readings for the chart. Day to Day
  removes the overlapping black rings from connected readings in the OpenAPS
  view and keeps the hover details. [Merged report changes](https://github.com/nightscout/cgm-remote-monitor/pull/8907)

## Notes for people running sites and writing apps

Legacy API v1 replies remain the default. Requesting
`Nightscout-Write-Results: items` or `?results=items` opts into an item-results
envelope; an uploader must understand per-item outcomes before using it.
A successful HTTP batch response does not prove every item was stored.

`WRITE_VALIDATION` defaults to `off`; `log` and `reject` are optional.
**Most uploaders lose a refused record without showing an error.**
An unrecognized validation mode reads as `off`. Socket refusal/failure slots
under `reject` are experimental; test uploader retries before enabling rejection.
Unset `WRITE_IDENTIFIER` is not identical to explicit `lenient`; `strict` is
opt-in. API v3 refuses a client body `_id` with 400.

API v3 settings documents can now be read only with `api:settings:admin`, or
by the AAPS 4.0.0 paired role; other readers get 404, and `/api/v3/status`
reports the settings permission by the same rule. A follower that refreshes
settings with an ordinary read token stops receiving them. Give settings admin
only to clients trusted with every settings record;
`API3_SETTINGS_STRICT_READ_ENABLED=false` restores the previous reads for the
whole site while you change tokens. `/api/v3/status` now lists permissions
granted for one collection, for example `{"entries":"r","treatments":"cr"}`.

An expired token still gets HTTP 401, but renewing it no longer records a
failed sign-in or adds a delay, so AAPS and other clients no longer cause false
failed-login notices.

`DEBUG_LOGGING=true` includes uploaded records in logs, which can contain health
data. Normal write logs use summaries. Do not publish raw diagnostic logs or tokens.

The image command is `nightscout single`; SIGTERM/SIGINT now stop connections
cleanly. Under `restart: on-failure`, a SIGTERM not originating from `docker stop`
now exits successfully and can leave the container stopped. Custom entrypoints
must not prepend `node` to `nightscout single`. The command name for future
multitenant roles is `nightscout multitenant` (renamed from the reserved
`nightscout serve`; update experimental invocations); no multitenant role is enabled
in 16.0.0. This is not a production multitenancy release.

## Known issues and release acceptance still open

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

The [backfix register](../../docs/30-design/remedial/nightscout-backfix-register.md) records outstanding defects. Draft proposals
for controller registration, nonresident profiles, APNs background pushes and
new reports are not promised by these notes.

**Before final publication:** reconcile every operator-visible change and
unresolved defect with the tagged tree and verification record; add final
security notices, accepted residual risks, hosting/kernel caveats, backup/rollback
instructions, and maintainer approval. Record the runtime-floor policy waiver.
This draft is useful preparation, not a completed release sign-off.
