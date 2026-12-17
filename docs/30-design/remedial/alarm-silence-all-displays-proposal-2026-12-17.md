# Silence every display from a page that is not signed in — proposal

*Maintainer-facing proposal, 2026-12-17. Status: proposal; the recommended option is `fixed` on
local branch `feat/alarm-silence-role` `e36a64d9a` (off `official/dev` `2dede47bf`), not pushed,
not merged. Single-tenant first; multitenant notes at the end.*

## The question

Households put Nightscout on several ambient displays (wall tablets, a bedside page, a kitchen
screen). Operators expect a silence on any of them to quiet all of them. On the 16.0.0 candidate
it often does not. Can "a readable page silences every display" come back, by default or behind a
switch?

**Answer: yes, with one built-in role and no change to alarm logic.** Measured below. The
recommendation is an opt-in role named in `AUTH_DEFAULT_ROLES`, not a new environment flag and not
a change of default.

## How the behaviour changed

| release | who can silence every display | source |
|---|---|---|
| ≤ 15.0.1 | any connected page, no permission check | `14.2.6:lib/server/websocket.js:136`, `15.0.0:lib/api3/alarmSocket.js:80` (read) |
| 15.0.2 (Oct 2023) | a web page holding `notifications:*:ack` (API secret, admin token) | `1fa6af412`, `0fbacfd3f` (read) |
| 15.0.9 | the same rule for native socket clients (BF-76) | `012f16237`, PR #8745 |
| 16.0.0 candidate, 2026-10-25 | unchanged; a page without the permission now stays quiet for the chosen time instead of re-alarming within a minute | #8816 `b1dce5e81` |
| 16.0.0 candidate, 2026-12-16 | holders of the permission, **and** only when the silence matches the server's current alarm (group, level, direction, duration within the alarm's `ALARM_*_MINS`, not already snoozed); otherwise "Snoozed on this device only" | #8976 `5e3b5bf3b`, #8501 `66df81dc4` |

Two separate causes therefore produce "one display silenced, the others keep sounding":

1. **The page has no `notifications:*:ack`** (any page not signed in on a `readable` site). In
   force since 15.0.2. This proposal addresses it.
2. **#8976 refuses a permitted silence** that does not match the current alarm. New in the
   candidate. See [the second cause](#the-second-cause-refusals-for-permitted-pages).

## Measurements

Targeted socket tests on `official/dev` `2dede47bf`, Node 24.24.0, MongoDB 7.0.50 (dedicated
container). Two pages connect to `/alarm` the way the web page does before anyone signs in
(`subscribe {secret: null}`); an urgent low is raised; page one silences; the test records the
server's reply and whether page two receives `clear_alarm`.

| `AUTH_DEFAULT_ROLES` | subscribe `ack` | silence reply | page two cleared | tree |
|---|---|---|---|---|
| `readable` (control) | `false` | `{success: false}` | no | candidate and branch |
| `readable lab-silencer`, a role stored with `notifications:*:ack` | `true` | `{success: true}` | yes | candidate, **no code change** |
| `readable silence-alarms` (built-in role) | `true` | `{success: true}` | yes | branch `e36a64d9a` |
| `readable silence-alarms` with the role line removed (red control) | — | test fails | — | branch, role removed |

Neighbouring suites on the branch, one process, clean database: `api3.alarm-socket.ack`,
`api3.alarm-socket.security`, `api3.alarm-logging`, `authorization-reload-boundary`,
`api3.security`, `notifications`, `notifications-api`, `websocket.loadretro-authorization` and the
new `api3.alarm-socket.silence-all`: **118 passing, 0 failing**. `scripts/test-tiers.js check`: ok.
ESLint clean. The full suite was not run (targeted lane; it runs once at the candidate freeze).

## Options

| | option | change | default behaviour | reaches the old behaviour |
|---|---|---|---|---|
| A | restore the default: `readable` gains `notifications:*:ack`, or the shipped `AUTH_DEFAULT_ROLES` becomes `readable silence-alarms` | 1 line | **changes** for every `readable` site | everywhere, unasked |
| **B** | **built-in `silence-alarms` role, opt in through `AUTH_DEFAULT_ROLES` (recommended)** | 1 role line + docs + test | unchanged | for sites that name it |
| C | dedicated switch, e.g. `ALARM_SILENCE_FROM_ANY_PAGE=on`, granting ack to anyone who may read | new setting, checks in socket **and** HTTP paths, docs, tests | unchanged | for sites that set it |
| D | documentation only: create a role on the admin page and name it in `AUTH_DEFAULT_ROLES` | docs | unchanged | works today (measured, row 2) |

### Weighing

**Complexity.** B is the smallest change that ships the capability: one entry in
`storage.defaultRoles` (`lib/authorization/storage.js`). Every enforcement point already asks for
`notifications:*:ack` (socket `lib/api3/alarmSocket.js:77`, HTTP
`lib/api/notifications-api.js:23`) and already resolves an anonymous caller through the default
roles (`authorization.recheck`, `resolveAnonymous`), so no alarm, socket or client code changes.
C adds a second authorization concept beside roles that must be wired into both enforcement
points and kept in step with them. D needs no code but asks an operator to create a database
record by hand, which few will find.

**Idiomatic expectations.** Nightscout already expresses "what visitors may do without logging
in" as role names in `AUTH_DEFAULT_ROLES` (`readable careportal` is the precedent for letting
anonymous visitors write). B follows that idiom exactly, appears in the same README list, and can
also be given to a subject so that only chosen tablets (opened with that subject's token) may
silence. C is a feature flag in the colloquial sense but not in Nightscout's idiom (`ENABLE`
lists plugins; permissions are roles). A is idiomatic but changes a security-relevant default.

**Backwards compatibility.** B and C change nothing unless the operator opts in. A silently
re-grants silencing to everyone holding the site address, and because default roles are added to
every subject's roles (`lib/authorization/index.js:394`), also to every read-only token: exactly
the property BF-76 removed in 15.0.9. A stored role named `silence-alarms` replaces the built-in
one (`storage.reload`), as for every built-in role, so an operator who already made one keeps it.

**Forward compatibility.** A built-in role name becomes a stable contract once released;
renaming it later strands operators' settings. Pick the name now (see open points). The role
composes with #8976 bounds and #8501 sharing: an anonymous silence is still limited to the
longest `ALARM_*_MINS` entry of the active alarm and, with `ALARM_SNOOZE_SHARING=on`, is shared
across processes like any other.

**Architecture and design.** Authorization stays one mechanism (roles → shiros → one check per
action); the alarm engine keeps one notion of a permitted acknowledgement. No new state, setting,
table or process. Per machinery admission, the one new item (a role) names the operator behaviour
it serves.

**What the operator gives away with B (the safety trade-off).** Anyone who has the site's
address can silence alarms for up to the configured maximum, and a silence also cancels pending
Pushover emergency deliveries (`lib/server/pushnotify.js:44-45`, read), so caregivers' phones stop
too. Silencing over HTTP is a `GET` (`/api/v1/notifications/ack`); with the role on, it needs no
credential, so a link or an embedded image on another page can trigger it (read-derived, not
run). These are the pre-15.0.2 properties, which is what is being asked for; the README and
upgrade notes on the branch say so in plain words. Option "give the role to a subject and open
each tablet with its token" keeps the household behaviour without the anonymous exposure and is
documented alongside.

## Recommendation

Adopt **B**. Keep the shipped default (`readable`) as it is. Document both ways to use it:
`AUTH_DEFAULT_ROLES=readable silence-alarms` for a household that accepts anonymous silencing,
or the role on a subject whose token opens each ambient display.

The branch carries: the role (`lib/authorization/storage.js`), README role list, CHANGELOG
"Added", the upgrade note under "Check alarm snoozes" (`docs/upgrade-to-v16.md`), requirement
row REQ-AUTHZ-001h, and `tests/api3.alarm-socket.silence-all.test.js` (control, stored-role and
built-in arms).

## The second cause: refusals for permitted pages

Measured with two pages signed in with the API secret (same lab):

| step | reply | page two |
|---|---|---|
| warning low, then urgent low; page one silences at the **warning** level | `{success: false}` | still sounding |
| page one silences the **urgent** | `{success: true}` | cleared |
| page two silences after that | `{success: false}` | — |

The first refusal is a narrow race (the page normally switches to the urgent before anyone taps)
and refusing a warning silence for an urgent alarm is defensible. The third is the one a household
will meet: two people tap at once, everything is already quiet, and the second page shows
"Snoozed on this device only. Other devices may still sound." That message is wrong in this case.
**Proposed follow-up, not on the branch:** treat a silence of an episode that is already silenced
at that level and direction as success (idempotent), so the message appears only when other
displays really may still sound.

## Open points for the maintainer

1. Option B, and whether it belongs in 16.0.0 or the next release.
2. The role name: `silence-alarms` on the branch (operator word "silence"); alternatives
   `alarm-ack`, `notifications-ack`.
3. Whether to take the idempotent-silence follow-up for the second cause.
4. `docs/audits/security-audit.md:150` in cgm-remote-monitor lists `readable` as holding
   `notifications:*:ack`; the control arm measures that it does not. Correct the audit row.

## Multitenant

Same behaviour as single tenant: the role is part of the built-in list every tenant resolves, and
`AUTH_DEFAULT_ROLES` is per tenant. Whether a tenant owner may set it is the per-setting policy's
decision (read, not checked against the current contracts).

## Branch and commands

Local only; nothing has left the machine.

```
worktree  /mnt/data/nightscout-workspace/worktrees/alarm-silence-role
branch    feat/alarm-silence-role  e36a64d9a  (base official/dev 2dede47bf)
push      git -C <worktree> push bewest feat/alarm-silence-role
PR        gh pr create -R nightscout/cgm-remote-monitor -B dev -H bewest:feat/alarm-silence-role
```

Before a PR: merge the then-current `official/dev`, re-run the suites above, then
`tools/review/prcheck/prcheck.sh`.
