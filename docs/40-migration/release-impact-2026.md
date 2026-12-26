# cgm-remote-monitor releases of 2026: what each one changed

*Contributor-facing reference: for maintainers, client authors and people who help operators choose a version.
Living document, current at 2026-12-26. Releases are compared as tags from the 2025 baseline `15.0.3`
(`91cd60103`, 2025-05-08) to `v15.0.9` (`c6a0d8ed6`); the 16.0.0 candidate is `official/dev` `31137ec29`,
not tagged. **Read-derived** (release notes, tagged source, upstream issues and PRs) unless marked
**reproduced**.*

**Short answer.** A site on any 15.0.x release should move to **15.0.9**: it is the current release, it
carries security fixes that apply to 15.0.8 and earlier, and no intermediate release has to be installed on the
way (no release asks for one and none has a data migration step). A source install needs Node 20 or later first. An
existing Compose site on MongoDB 4.4 keeps its database image, or follows MongoDB's own upgrade path. 16.0.0 is not
released.

Related: [16.0.0 upgrade and rollback](../../releases/cgm-remote-monitor-16.0.0/upgrade-and-rollback.md),
[consumer compatibility](consumer-compatibility.md),
[compatibility settings and defaults](../30-design/platform/compatibility-settings-and-defaults.md).

## Summary

| Release | Date | Node (declared; Docker image) | MongoDB (driver; CI-tested; Compose image) | What it mainly is | Advice |
|---|---|---|---|---|---|
| 15.0.3 (baseline) | 2025-05-08 | 14 or 16; 16.16.0 | 3.7.3; 4.4, 5.0, 6.0; 4.4 | baseline | move to 15.0.9 |
| 15.0.4 | 2026-02-28 | 16 or later; 22 | 3.7.3; 4.4, 5.0, 6.0; 4.4 | Node 22 | **skip**: Heroku and Linux builds fail |
| 15.0.5 | 2026-03-01 | 16 or later; 22 | same | first build fix | **skip**: build fix incomplete |
| 15.0.6 | 2026-03-03 | 16 or later; 22 | same | build fix | move to 15.0.9 |
| 15.0.7 | 2026-04-29 | 20 or later; 22 | 5.9.2; 4.4, 5.0, 6.0; 4.4 | new database driver, record ids | **skip** to 15.0.9 |
| 15.0.8 | 2026-09-04 | 20 or later; 22 | 5.9.2; 4.4, 5.0, 6.0; 5.0.32 | maintenance, connector, sanitising | **skip** to 15.0.9 |
| **15.0.9** | 2026-10-21 | 20 or later; 22 | 5.9.2; 4.4 deprecated, 5.0 and 6.0 supported; 5.0.32 | security and fixes | **current release** |
| 16.0.0 (candidate) | not released | `^22.24.0 \|\| ^24.24.0 \|\| >=26.15.0`; 24.24.0 | 7.10.0; 5.0 to 8.0 supported; 6.0.27 | modernisation | wait for the tag |

Floors are from `package.json`, `package-lock.json`, `Dockerfile`, `docker-compose.yml` and the CI matrix at
each tag. Releases 15.0.4 to 15.0.9 start-check only for Node 16 or later (`lib/server/bootevent.js`), so the
declared floor of 20 in 15.0.7 to 15.0.9 is not enforced at start. For 15.0.4, 15.0.5 and 15.0.6, the `15.0.x`
and `v15.0.x` tags name the same commits.

## 15.0.4, 15.0.5, 15.0.6: Node 22

**Operator.** The Docker image moves from Node 16 to Node 22. 15.0.4 changes the mg/dL per mmol/L factor from
18.018018018 to 18.01559 (`lib/constants.json`), so a converted value can round differently by one step, and
adds A1c estimates to Daily Stats. 15.0.5 and 15.0.6 change only packaging and the two bridge packages.

**API client.** No API route change found: 15.0.4 changes nothing under `lib/api` or `lib/api3`, and 15.0.5 and
15.0.6 change nothing under `lib/`.

**What broke.**

| Problem | Releases | Fixed in |
|---|---|---|
| Heroku and Linux builds fail on a macOS-only package ([#8435](https://github.com/nightscout/cgm-remote-monitor/issues/8435)) | 15.0.4, 15.0.5 | 15.0.6 (bridge packages republished) |
| `LANGUAGE=es` stops the server at start: the Spanish translation file is not valid JSON (file **reproduced**; [#8448](https://github.com/nightscout/cgm-remote-monitor/issues/8448)) | 15.0.3 to 15.0.6 | 15.0.7 |
| Loop temporary overrides cannot be updated or deleted: their UUID `_id` is treated as a database id ([#8450](https://github.com/nightscout/cgm-remote-monitor/issues/8450)) | 15.0.6 and earlier | 15.0.7 |
| Runtime errors against MongoDB 8 ([#8446](https://github.com/nightscout/cgm-remote-monitor/issues/8446)) | 15.0.6 and earlier | 15.0.7 |
| Some mmol/L tooltips show mg/dL ([#8418](https://github.com/nightscout/cgm-remote-monitor/issues/8418)) | 15.0.6 and earlier | 15.0.7 |

## 15.0.7: new database driver and record identity

**Operator.** MongoDB driver 3.7 to 5.9, declared Node floor 20. Restores Traditional Chinese, adds limits for
large prediction arrays and pool settings. [Release](https://github.com/nightscout/cgm-remote-monitor/releases/tag/v15.0.7).

**API client.** A UUID sent as `_id` is moved to `identifier` and the server assigns its own `_id`
(`UUID_HANDLING`, default `true`; `false` strips it). Array POSTs are accepted across the v1 collections. A
malformed `_id` answers 400 on activity, food, device status and profile.

**What broke or stayed broken.**

| Problem | Releases | Fixed in |
|---|---|---|
| Records that 15.0.6 or earlier stored with their own 24-character `_id` are not found, edited or deleted by that id (BF-102) | 15.0.7, 15.0.8 | 15.0.9 ([#8758](https://github.com/nightscout/cgm-remote-monitor/pull/8758)) |
| Admin Tools "delete old documents" reports "undefined records deleted"; the delete itself runs ([#8483](https://github.com/nightscout/cgm-remote-monitor/issues/8483)) | 15.0.7 | 15.0.8 |
| Reports put data on the wrong day with a `GMT+4` style timezone ([#8461](https://github.com/nightscout/cgm-remote-monitor/issues/8461)) | 15.0.7 and earlier | 15.0.8 |
| Docker container unreachable because the server binds to Docker's `HOSTNAME` ([#8407](https://github.com/nightscout/cgm-remote-monitor/issues/8407)) | 15.0.7 and earlier | 15.0.8 |

## 15.0.8: maintenance, connector and sanitising

**Operator.** [Release notes](https://github.com/nightscout/cgm-remote-monitor/releases/tag/v15.0.8). Dexcom
`BRIDGE_*` settings are served by Nightscout Connect by default (`DEXCOM_BRIDGE_USE_LEGACY=true` keeps the old
bridge in this release and 15.0.9). Date-range delete tools in Admin Tools, an opt-in webhook plugin,
`API_SECRET_FILE`, `NIGHTSCOUT_HOSTNAME`, `ALLOW_UNRESTRICTED_FRAME_EMBEDDING` (default `true`). The Compose
example moves MongoDB 4.4 to 5.0.32: an existing 4.4 data directory needs MongoDB's own upgrade path.

**API client.** Batches are capped at 10,000 documents. Invalid payload shapes are refused. Free text is
sanitised before it is stored, so what a client reads back can differ from what it sent.

**What broke or stayed broken.**

| Problem | Releases | Fixed in |
|---|---|---|
| Source builds under npm 12 (Heroku) fail because a dependency is a download address; workaround `NPM_CONFIG_ALLOW_REMOTE=root` ([#8600](https://github.com/nightscout/cgm-remote-monitor/issues/8600)) | 15.0.8 | 15.0.9 |
| Connector debug logging fills the log quota of some hosting platforms ([#8714](https://github.com/nightscout/cgm-remote-monitor/issues/8714)) | 15.0.8 | 15.0.9 |
| A CareLink "no reading" marker is stored as glucose 0, and the simple high and low alarms are not evaluated while it is newest (BF-85) | 15.0.8 and earlier | 15.0.9 |
| A failed v1 treatments query stops the server (BF-107, [#8675](https://github.com/nightscout/cgm-remote-monitor/issues/8675)) | 15.0.8 and earlier | 15.0.9 |
| A token whose subject was deleted stops the server, again after each restart until it expires (BF-171, [#8225](https://github.com/nightscout/cgm-remote-monitor/issues/8225)) | 15.0.8 and earlier | 15.0.9 |
| Two treatments at the same moment are stored as one (BF-121) | 15.0.8 and earlier | 15.0.9, partly (see its known issues) |
| `LANGUAGE=sl` stops the server at start ([#8662](https://github.com/nightscout/cgm-remote-monitor/issues/8662)) | 15.0.3 to 15.0.8 | 15.0.9 |

## 15.0.9: security and fixes (current release)

**Operator.** [Release notes](../../releases/cgm-remote-monitor-15.0.9/release-notes.md) list it all. The ones
people notice: the live connection now checks read permission, so `AUTH_DEFAULT_ROLES=denied` covers it;
silencing an alarm with a token needs `notifications:*:ack`; new or corrected alarms (insulin age URGENT, mmol/L
thresholds read one by one, pump suspended); new `TRUST_PROXY` (unset behaves as before); error replies carry
less detail.

**API client.** Unlisted v1 query operators answer 400. `count=0` without a date range returns the default
number of records. Records AndroidAPS marks deleted stop counting. Records written through v1 or the socket now
appear in API v3 history.

**Reported after release.**

| Problem | State |
|---|---|
| The web page fails to sign in with a restricted access token ([#8829](https://github.com/nightscout/cgm-remote-monitor/issues/8829)); the reporter's 15.0.7 worked | **open**; not reproduced by maintainers; nonblocking for 16.0.0 |
| An expired session token raises a failed-login notice and delay, about every 8 hours with AndroidAPS ([#8900](https://github.com/nightscout/cgm-remote-monitor/issues/8900)) | merged for 16.0.0 ([#8973](https://github.com/nightscout/cgm-remote-monitor/pull/8973)) |
| Treatments report shows bolus calculator or meter glucose in mg/dL on a mmol/L site ([#8919](https://github.com/nightscout/cgm-remote-monitor/issues/8919)) | merged for 16.0.0 ([#8939](https://github.com/nightscout/cgm-remote-monitor/pull/8939)) |
| The Bolus Wizard Preview and Careportal Bolus Wizard mix profile and display units (15.0.9 known issue) | merged for 16.0.0 |

**Open on 15.0.9 and on the candidate**, not admitted to 16.0.0 yet ([path to the tag](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md), item 3b):

- A reading of 39, shown as LOW, raises no low alarm and ends one that is active (BF-298).
- An active glucose alarm ends as if glucose had recovered when readings stop (BF-299).
- A decimal comma typed in a dose field can be dropped, so `7,5` becomes `75` (BF-303). Check the amount shown
  before saving or sending it. In Firefox the field can be left empty, so the amount is missing.

Keep the alarms on the CGM and pump themselves switched on. Nightscout is a secondary display. For other open
defects see the [register](../30-design/remedial/nightscout-backfix-register.md).

## 16.0.0 (candidate, not released)

- **Can stop a site from starting:** Node outside the floor; MongoDB 4.2 or older; a legacy `BRIDGE_*` or
  `MMCONNECT_*` setting that conflicts with `CONNECT_SOURCE`, or MiniMed without `CONNECT_COUNTRY_CODE`; wrong
  OIDC settings (only if OIDC is turned on). The two legacy bridges are removed; their settings are otherwise
  carried over to Nightscout Connect.
- **Changes what is stored or accepted:** one rule for time and number fields on v1, v3 and the socket, with no
  switch. A refused record is missing from displays and alarms, and many apps show no error.
- **Changes what is seen:** alarm snoozes are separate for high and low; new default theme; IOB and COB show
  missing and old values differently.
- **Upgrade paths tested:** from 15.0.9. A direct upgrade from an older release is not covered by the upgrade
  guide or the 16.0.0 comparisons.

Detail: [release notes (draft)](../../releases/cgm-remote-monitor-16.0.0/release-notes.md),
[upgrade and rollback](../../releases/cgm-remote-monitor-16.0.0/upgrade-and-rollback.md),
[consumer compatibility](consumer-compatibility.md),
[settings and defaults](../30-design/platform/compatibility-settings-and-defaults.md).

**Wait before upgrading** until you have checked: home-made scripts that write to the site (time without an
offset is refused), viewers on another web address (`SOCKET_ALLOWED_ORIGINS`), followers that read API v3
settings, and the database version.

## Not known

- How many sites run each release. No figure exists in this workspace.
- Whether the upstream issue tracker reflects everything that broke; community chat and support groups were not
  read.
- Which MongoDB versions below 4.4 each 15.0.x release works against; CI did not test them.
- Build and start of 15.0.3 to 15.0.8 were not re-run for this document.

This document supersedes, for what has shipped, the version ladder in
[operator upgrade path (2026-09-15)](operator-upgrade-path-2026-09-15.md), which plans separate releases that
16.0.0 combines.
