# Compatibility settings and defaults: what brings older behaviour back, and how defaults should move

*Contributor-facing reference, for maintainers, client authors and people who help operators. Living document,
current at 2026-12-26. Shipping release `v15.0.9` (`c6a0d8ed6`); 16.0.0 candidate `official/dev` `31137ec29`,
not tagged. §1 to §4 describe the code. §5 and §6 are **proposed**; the maintainer has not ruled on them.*

Labels: **R** = reproduced on 2026-12-26 at both commits ([how](#7-how-this-was-measured)); **read** =
read-derived from source, not run for this document. File paths are in cgm-remote-monitor at `31137ec29`.

Siblings: [releases of 2026](../../40-migration/release-impact-2026.md) ·
[upgrade and rollback](../../../releases/cgm-remote-monitor-16.0.0/upgrade-and-rollback.md) ·
[consumer compatibility](../../40-migration/consumer-compatibility.md) ·
[release notes](../../../releases/cgm-remote-monitor-16.0.0/release-notes.md).

## The answer

1. **No setting, or set of settings, turns 16.0.0 back into 15.0.9.** Settings restore some search, access and
   deleted-record behaviour. Nothing restores the new record checks, unit conversion or read-only refusals (§3).
2. **Most sites need none of them.** With default settings, all seven ordinary re-sends measured (API v1 and v3) left
   the same stored record as 15.0.9 (**R**).
3. **Four settings are true ways back** for one behaviour each: `API3_SETTINGS_STRICT_READ_ENABLED=false`,
   `QUERY_REGEX_REFUSE_UNSAFE=false`, `API3_REGEX_EXTRA_FIELDS` and `SOCKET_ALLOWED_ORIGINS`, the last two only for what
   you list. `WRITE_DELETED_RESEND=revive` is a way back on most paths, not all; and an API v3 treatment sent again
   without an `identifier`, as AndroidAPS first sends it, comes back even by default.
4. **Three settings look like ways back and are not.** `WRITE_RESEND` has no 15.0.9 value to choose, because the
   default already matches. `V1_LOCALIZED_TIMESTAMP_DIGITS=false` refuses what 15.0.9 stored.
   `WRITE_IDENTIFIER_INDEX=off` leaves an existing index enforced, and it stays enforced after going back to 15.0.9.
5. **A mistyped value can take the site down or be ignored**, depending on the setting (§4).

## 1. Settings that change compatibility behaviour in 16.0.0

"Restores 15.0.9?" is about the value in the second column. A setting is new in 16.0.0 unless its row names an earlier release.

### Records written again, edited or deleted

| Setting (default) | Older or other value | Restores 15.0.9? | What it does not restore | Test |
|---|---|---|---|---|
| `WRITE_DELETED_RESEND` (`stay`) | `revive` | **Mostly (R).** A deleted record uploaded again comes back: API v3 treatments and entries sent with their `identifier`, and API v1 treatments sent with their `_id`. **Exception:** an API v3 treatment sent again *without* an `identifier` comes back under the default `stay` too (R), by [decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md) (2026-10-30, so that AndroidAPS uploads do not stall); entries do not (R) | Socket: 15.0.9 kept the deleted record and added a second; `revive` brings back the one. A v1 treatment matched only by time and type: 15.0.9 kept one row; 16 keeps the deleted row and adds a live one under either value. No effect with `WRITE_RESEND=acknowledge` or `refuse` (read) | `write-resend.modes`, `write-intent.on-deleted` |
| `WRITE_RESEND` (`replace`) | none needed | **The default matches (R)** for v3 treatments, device status and food, and v1 treatments and entries | `merge-except-treatments`, `acknowledge` and `refuse` are new behaviours, not older ones. Under `acknowledge` and `refuse` a corrected amount sent as a re-send is **not stored** (R). Where 15.0.9 stored a duplicate, 16 stores one record under every value ([differential](../../../releases/cgm-remote-monitor-16.0.0/differential-8921ebaa2.md)) | `write-resend.modes`, `write-settings.resend` |
| `WRITE_DELETED_EDIT` (`ignore`) | none | **No (R).** 15.0.9 applied an API v1 `PUT` to a deleted treatment and it came back. 16 leaves it deleted: `ignore` answers 200, `refuse` answers 410 | The old edit-revives behaviour has no setting. **Do not use `refuse` with AndroidAPS 3.4 on the live connection**: it cannot read the refusal (BF-304) | `write-intent.on-deleted` |
| `WRITE_IDENTIFIER` (unset) | unset | **Partly (R).** Unset, API v3 still refuses a blank or numeric `identifier`, as 15.0.9 did | 15.0.9 stored `"undefined"` and a 300-character value as sent; 16 replaces them with a computed one (unset, `lenient`) or refuses (`strict`) | `write-intent.identifier-format`, `api.identifier-format` |
| `WRITE_IDENTIFIER_INDEX` (`try`) | `off`, `drop` | **`off`: only on a database that never had the index. `drop`: yes (R)** | After one start with `try`, `off` and a rollback to 15.0.9 both still refuse a second record with the same identifier (R) | `storage.identifier-index` |
| `WRITE_VALIDATION` (`off`) | `off` | **The default matches (R)** for a target whose low is above its high | `off` does not turn off the record checks of §3 | `api.treatments-write-validation` |
| `UUID_HANDLING` (`true`, since 15.0.7) | `true` | **Same in both (R)** | `false` drops the client's id: a delete by that id answers 200 and removes nothing (R, both releases) | `uuid-handling` |

### Reads, searches and live connections

| Setting (default) | Older or other value | Restores 15.0.9? | What it does not restore | Test |
|---|---|---|---|---|
| `API3_SETTINGS_STRICT_READ_ENABLED` (`true`) | `false` | **Yes (R).** A `readable` token reads a saved settings document by identifier (200; default 404) | Applies to every client with settings read, not one app. Listing and history need `api:settings:admin` in both releases (listing R) | `api3.settings-read-scope` |
| `QUERY_REGEX_REFUSE_UNSAFE` (`true`) | `false` | **Yes for patterns and flags (R)** | The 512-character cap (R), the time limit and the two-at-once limit stay | `api.regex-limits`, `api3.search` |
| `API3_REGEX_EXTRA_FIELDS` (unset) | `collection.field` | **Yes, for the fields listed (R)** | No wildcard. Grants no read access | `api.regex-limits` |
| `MONGO_USER_REGEX_MAX_TIME_MS` (`5000`), `MONGO_USER_REGEX_MAX_CONCURRENT` (`2`), `MONGO_SERVER_REGEX_MAX_TIME_MS` (`30000`) | larger number | **Loosens only** (read, `lib/server/safe-regex.js:6-7`) | Cannot be turned off: `0` means the default | `api.regex-limits` |
| `SOCKET_ALLOWED_ORIGINS` (empty) | the viewer's origin | **Yes, for that origin (R)** | 15.0.9 accepted every origin; there is no wildcard. Apps that send no origin were never affected (R) | `websocket.origin` |
| `STATUS_REQUEST_LIMIT` (`600`) | larger number | **In effect (R)**: with a very large value, 620 requests all answered 200 | `0` does not turn it off; it means 600 | `status-headers` |
| `API_V1_COUNT_LEADING_NUMBER`, `API_V1_COUNT_ZERO_WINDOW` (`true`, since 15.0.9) | `true` | **Same in both (R).** They keep what oref0 and GluPredKit send working | `false` answers 400 and an empty list, in both releases (R) | `api.count-parameter` |
| `V1_LOCALIZED_TIMESTAMP_DIGITS` (`true`) | `false` | **No (R).** For Arabic-Indic digits, 15.0.9 stored the treatment at the **server's receive time**; `true` stores the time sent; `false` answers 400 | Covers Arabic-Indic and Persian digits only, `created_at` only, on v1 treatments and activity (read, `lib/server/clinical-fields.js:132`) | `api.created-at-shape` |
| `UPLOAD_BODY_LIMIT` (`50mb`) | `1mb` | **No single value does (R).** 15.0.9 refused a 1.5 MB device status and accepted 1.5 MB of entries; one limit now covers both | Rarely wanted: the new default accepts more. `1mb` also refuses large entry uploads | `api.body-limits` |

### Access, proxies and display

All **read**, except where a linked record measured it.

| Setting (default) | Since | Compatibility role | Test |
|---|---|---|---|
| `TRUST_PROXY` (unset) | 15.0.9 | Unset keeps 15.0.9's resolution; unchanged in 16.0.0 by [decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md) (2026-12-21). `private` and `TRUST_PROXY_CLIENT_HEADER` are new in 16. Which value fits: [deployment matrix](../remedial/trust-proxy-deployment-matrix.md) | `client-ip` |
| `ALLOW_UNRESTRICTED_FRAME_EMBEDDING` (`true`) | 15.0.8 | `true` keeps older embedding; `false` limits framing to the site's own address | `server.security-headers` |
| `AUTH_DEFAULT_ROLES` (`readable`), `TREATMENTS_AUTH` (`on`, deprecated) | before 15.0.4 | Unchanged. `TREATMENTS_AUTH=off` adds `careportal` to the default roles, and both releases warn about it | `bootevent-readable-warning` |
| `AUTH_FAIL_DELAY` (`5000`) | before 15.0.4 | Same default. 16 also counts a wrong token at the token exchange; no setting undoes that | `authdelay` |
| `JWT_SIGNING_KEY_FILE` (unset) | 16 | Unset, the browser session key comes from the installed files, as in 15.0.9. Set, sessions can survive a new image | `env` |
| `API3_DEDUP_FALLBACK_ENABLED`, `API3_CREATED_AT_FALLBACK_ENABLED` (`true`), `API3_MAX_LIMIT` (`1000`), `API3_SECURITY_ENABLE` (`true`), `API3_AUTOPRUNE_*` (unset) | before 15.0.4 | Defaults unchanged. **Never use `API3_SECURITY_ENABLE=false` as a workaround**: it gives everyone full access | `env.api3`, `api3.limit` |
| `CONNECT_START_JITTER_MS`, `CONNECT_INTERVAL_JITTER_MS` (`0`) | with nightscout-connect | 16 also applies them to sites still using `BRIDGE_*` settings. Not in the README | `bridge-connect-compat` |
| `PREDICTIONS_MAX_SIZE` (`288`, 15.0.7), `API_V3_DATA_WARNINGS` (`false`, 16) | | Same default as 15.0.9; and an experimental reply header, off | `predictions-max-size-parity`, `env` |
| `THEME` (`immersive`) | 16 changes the default | `2014` or `classic` gives the 15.0.9 page layout. `default` now means `immersive`. A choice saved in a browser wins | `settings`, `modern-ui` |

`DEXCOM_BRIDGE_USE_LEGACY` was a way back in 15.0.8 and 15.0.9. In 16.0.0 it is ignored with a log line (read,
`lib/server/bridge-connect-compat.js`).

## 2. Which setting for which symptom

| After upgrading | First step | If the client cannot change yet |
|---|---|---|
| A follower app no longer receives app settings | Pair it again with a role that fits | `API3_SETTINGS_STRICT_READ_ENABLED=false` |
| A viewer on another address stops updating (**it also stops alarming**) | Set `SOCKET_ALLOWED_ORIGINS` to its exact address | the same |
| A saved search answers 400 | Simplify the pattern | `QUERY_REGEX_REFUSE_UNSAFE=false`, or list the field in `API3_REGEX_EXTRA_FIELDS` |
| Displays get 429 from status | Check `TRUST_PROXY` | raise `STATUS_REQUEST_LIMIT` |
| Something deleted does not come back when uploaded again | Expected, except for an API v3 treatment sent without an `identifier`, which does come back. Add it again as a new record | `WRITE_DELETED_RESEND=revive`; it counts again in insulin and carbs on board |
| An upload answers 400 naming a field | Fix the uploader | **none (§3)**. The refused record is missing, so alarms and totals that need it are affected |

## 3. Changes with no way back

Rows marked **R** gave the same result with the defaults and on the server carrying the loosening values of §7.

| Change in 16.0.0 | 15.0.9 | Label |
|---|---|---|
| `created_at` with no time-zone offset, or empty, is refused (400) | stored, converted to UTC or stamped with the server's time | **R** |
| Text that is not a number in a number field (`carbs`) is refused | stored without the field | **R** |
| Numeric text (`sgv: "123"`) is stored as a number | stored as text | **R** |
| Temporary targets sent in mmol/L are stored in mg/dL, labelled `mg/dl` | stored as sent | **R** |
| A write to a record marked read-only is refused (422 on the v1 path tried) | see [D2](../../../releases/cgm-remote-monitor-16.0.0/decisions.md) | **R** |
| Editing a deleted record does not bring it back | it came back | **R** |
| A pattern over 512 characters is refused | accepted | **R** |
| A profile row's two start times are stored equal; unreadable ones are refused | could differ (D-C3) | read |
| A dotted key that reaches inside a single-value field is refused | see D-C2 in the same record | read |
| Alarm snoozes are separate for highs and lows; IOB and COB older than 30 minutes are not shown as current | see the notes | read ([notes](../../../releases/cgm-remote-monitor-16.0.0/release-notes.md#some-alarms-and-displayed-values-change)) |
| Node and MongoDB floors; built-in Dexcom Share and CareLink bridges removed | see the notes | read ([notes](../../../releases/cgm-remote-monitor-16.0.0/release-notes.md#runtime-and-installation-changes-can-stop-your-site-starting)) |

The only way back for these is the previous release:
[upgrade and rollback](../../../releases/cgm-remote-monitor-16.0.0/upgrade-and-rollback.md).

## 4. What a mistyped value does

| Setting | Value tried | Result (**R**) |
|---|---|---|
| `WRITE_RESEND`, `WRITE_DELETED_RESEND`, `WRITE_IDENTIFIER_INDEX` | `merge`, `restore`, `false` | **The site answers 500 to every request, uploads included.** For `WRITE_RESEND` the reply named the setting and `/api/health` answered 503. **The server log does not name the setting**, and the process keeps running, where the README says the server does not start |
| `SOCKET_ALLOWED_ORIGINS`, `TRUST_PROXY` | a trailing slash; `yes` | The process exits and the log names the setting |
| `UPLOAD_BODY_LIMIT`, `STATUS_REQUEST_LIMIT` | `50 megs`; `0` | Starts with the default and logs a warning |
| `WRITE_VALIDATION`, `API3_SETTINGS_STRICT_READ_ENABLED`, `QUERY_REGEX_REFUSE_UNSAFE`, `V1_LOCALIZED_TIMESTAMP_DIGITS`, `MONGO_USER_REGEX_MAX_TIME_MS` | `rejct`, `no`, `no`, `0`, `0` | **Starts and logs nothing.** The default applies (read). An operator who writes `no` believes a way back is on when it is not |

## 5. Proposed plan for defaults

### Rules it follows

- The [versioning policy §5.4 and §5.7](../modernization/semver-and-release-versioning-policy-2026-09-15.md#57-compatibility-flags)
  (a draft awaiting adoption): a flag has a planned release for its flip, or is documented as permanent. A change that
  needs operator action waits 1 release and 90 days; one that can stop data arriving waits 2 releases and 180 days.
- A stricter default arrives only in a major. New options, warnings and notices may arrive in a minor.
- **Evidence before a flip, not only time.** The apps known to send the old shape have a fixed release, and the notice
  below has been in the field for the whole window.

This updates the assignments for these settings in the
[defaults calendar draft](../../60-research/modernization/defaults-calendar-2026-10-25.md) §3.3. That draft's other
rows, and its dates, stand.

### First, make use visible (16.1.0)

There is little evidence to decide on today: the two count shapes and localized digits each log one line per process,
and the other ways back leave no trace of being needed (read). Proposed:

1. Log the effective compatibility settings at start, and show them to admins on the status page.
2. Raise one admin notice when a tolerated old shape is used, naming the setting and the planned release. No values.
3. Warn on every unrecognised value, and write the boot error of §4 to the log.

### Then, setting by setting

| Setting | Proposal | Earliest | Evidence needed | Who notices a flip |
|---|---|---|---|---|
| `API_V1_COUNT_LEADING_NUMBER`, `API_V1_COUNT_ZERO_WINDOW` | Flip to `false`, then remove | 17.0.0; remove 18.0.0 | oref0 and GluPredKit releases that send valid counts. If neither has one, move the date | oref0 gets 400; **GluPredKit silently gets no data** |
| `V1_LOCALIZED_TIMESTAMP_DIGITS` | Keep `true` through 17.x, then flip | 18.0.0 | An xDrip+ release with the fix, two Nightscout releases and 180 days | xDrip+ on phones in those languages: **treatments go missing**, so insulin and carbs on board read low |
| `ALLOW_UNRESTRICTED_FRAME_EMBEDDING` | Flip to `false`. First add a way to list allowed sites | 17.0.0 | The list option shipped in 16.x; notice given | Pages that embed the site |
| `API3_SETTINGS_STRICT_READ_ENABLED` | Keep `true`; retire the `false` value | 18.0.0 | AndroidAPS's answer on a narrower permission (BF-152; decisions.md records the question as not started) | Followers paired by hand with a read-only role, and main phones on a hand-made role without settings admin |
| `QUERY_REGEX_REFUSE_UNSAFE` | Keep `true`; retire the `false` value | 17.0.0 | No reported search that needs it. In the pinned corpus only oref0's fixed pattern and the reports page's typed text use patterns (read) | Home-made reports |
| `WRITE_VALIDATION` | `log` by default, then `reject` | `log` 16.1.0; `reject` 17.0.0 | `log` lines from AndroidAPS, Loop, Trio and careportal sites show no legitimate target refused | Senders of impossible targets |
| `WRITE_IDENTIFIER` | Leave unset. Consider `strict` once v1 clients read per-item results | not planned | Apps shown to surface a refusal rather than retry forever | Apps sending placeholder ids |
| `WRITE_RESEND` | Keep `replace` permanently. Mark `acknowledge` and `refuse` as testing values: they drop corrected amounts | none | | |
| `WRITE_DELETED_RESEND`, `WRITE_DELETED_EDIT` | Keep the defaults. Keep `revive` until 17.0.0, then decide from use | decide at 17.0.0 | Reports from sites that set `revive` | |
| `UUID_HANDLING` | Keep `true` permanently; retire `false`, which loses the client's id | 17.0.0 | No site reports needing it | |
| `TRUST_PROXY` | No flip of the unset default in 16.x. The per-request private-peer default stays a post-16.0.0 proposal | not planned | [Deployment matrix](../remedial/trust-proxy-deployment-matrix.md) results per platform | A wrong flip can make every request redirect in a loop, **so data stops** |
| Limits, `SOCKET_ALLOWED_ORIGINS`, `WRITE_IDENTIFIER_INDEX`, `API3_REGEX_EXTRA_FIELDS`, `THEME` | Permanent settings, documented as such | none | | |

No "behave like 15.0.9" switch is proposed: §3 shows it could not keep its promise.

### Per-client quirks instead of site-wide loosening

A site-wide value loosens the rule for every client because one needs it. [D20](../tenancy/multitenancy-decisions.md#d20)
and [registration §16](spec/registration.md#16-version-scoped-quirks) describe the alternative: a quirk tied to a client
and version, recorded each time it is applied, and retired on evidence. **Only the hook exists** (read):

- `resendModeFor(env, client)` (`lib/server/write-settings.js:179`) returns the site value for every client. Its one
  caller has no client to pass (`lib/storage/write-intent.js:573-577, 590`), and only `WRITE_RESEND` has such a hook.
- How the server learns which app and version is writing is unspecified (registration rule Q2). API v1 uploaders often
  share one secret, and `enteredBy`, `app` and `device` are text the sender chooses.

Proposed limits:

1. Not before client registration ships. Never keyed on `enteredBy`, `app` or `device`.
2. Order: client quirk, then site value, then default. Each use recorded as `quirksApplied` (rule Q3).
3. **Write-shape quirks only** (re-send mode, localized digits, count shapes). Never permissions, read-only records,
   socket origins or pattern limits.
4. First candidates: xDrip+ localized digits and the two count shapes, because each has one known sender. Nobody is
   known to need a per-client `WRITE_RESEND`, so that hook gets no quirk until someone does.

## 6. Questions for the maintainer

| # | Question | Recommendation |
|---|---|---|
| 1 | Two defaults are stricter than their decision rows. `QUERY_REGEX_REFUSE_UNSAFE` was decided off (2026-10-21) and `API3_SETTINGS_STRICT_READ_ENABLED` off, strict later (2026-10-25). #8975 and #8974 turned both on (2026-12-16). Ratify? | **Ruled yes, 2026-12-27** ([decisions](../../../releases/cgm-remote-monitor-16.0.0/decisions.md)). Both have a working way back (R). The cost falls on followers paired by hand, and the upgrade guide covers them |
| 2 | Should an unknown `WRITE_*` value keep the whole site on an error page? | **Fix the log before the tag**: a one-line cause is missing. Keep the refusal, since guessing a write rule is worse |
| 3 | Should `WRITE_VALIDATION` refuse unknown values like the others? | **No, warn.** A typo should not take a site down |
| 4 | Adopt the 17.0.0 and 18.0.0 rows above as planned flips? | **Yes, as "not before" releases**, with the evidence column as a condition |
| 5 | Is `log` acceptable as the `WRITE_VALIDATION` default in a minor? | **Yes.** It stores everything and writes the rule's name, not values |

## 7. How this was measured

Date 2026-12-26, Node 22.24.0, MongoDB 7.0.50 in its own container, synthetic data. Each tree was a `git archive` of its
commit with its own `npm ci`. Each server ran with its own database and one set of settings, and stored records were
read back from the database.

- Ten servers: 15.0.9 and 16.0.0 with defaults, one 16.0.0 with the loosening values together
  (`WRITE_DELETED_RESEND=revive`, `QUERY_REGEX_REFUSE_UNSAFE=false`, `API3_SETTINGS_STRICT_READ_ENABLED=false`,
  `WRITE_IDENTIFIER_INDEX=off`, and the origin, extra-field, status and concurrency settings), five with the other
  `WRITE_*` modes, and both releases with the count and UUID settings off. 40 cases each.
- A second run covered twelve mistyped values, the index sequence (15.0.9, `try`, `off`, 15.0.9, `drop`, duplicate,
  `require`) and the `WRITE_VALIDATION` modes. A third, small run sent deleted API v3 records again with and without an
  `identifier`, on `31137ec29` with defaults.
- The controls are the default servers: each restored behaviour differs there and matches 15.0.9 with the setting on.

Retained evidence: `impact-2026-20261226/L4` and `verify` (local). **Not measured:** real apps, `TRUST_PROXY` behind real proxies, API v1
writes to device status, food, activity and profile, the pattern time and concurrency limits, multitenant roles,
browsers, and settings combined in ways not listed. How many sites use any of these settings is unknown.
