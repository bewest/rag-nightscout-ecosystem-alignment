# Running one single-tenant site as parallel replicas: census of per-process state

Status: PROPOSAL — out of scope for 16.0.0 and for current work; no code changes follow from this document until the maintainer accepts a design

Date: 2026-12-18 · Audience: contributors · Source: cgm-remote-monitor `official/dev` at `87128c87e` (confirmed with `git rev-parse --short official/dev`)

## 1. Current rule

A single-tenant Nightscout site runs as **one process**. That process keeps in-memory caches and
per-install key material. This is simple and idiomatic. Replicas-in-parallel for one site is not
supported, and no complexity is added to support it until a designed proposal with a full
input/output audit is accepted. Scale-out by more processes is a multitenant concern; its designs live in
[single-and-multitenant-architecture](../tenancy/single-and-multitenant-architecture.md),
[runtime-topology](../tenancy/runtime-topology.md),
[realtime-sharding-plan](../tenancy/realtime-sharding-plan.md) and the
[component contracts](../tenancy/contracts.md) (decisions outside them:
[decisions-in-force](../tenancy/decisions-in-force.md)). This brief does not restate them.

Two mechanisms on `official/dev` coordinated replicas of one site through MongoDB. Both are being
removed (maintainer, 2026-12-18) and are listed in [section 5](#5-removed-mechanisms-to-reconsider-under-an-accepted-design)
for reconsideration under an accepted design.

## 2. What this brief is for

It lists the process-local state a design would have to cover, so that a future proposal starts from
a complete inventory instead of discovering rows one incident at a time. It makes no recommendation
and chooses no option.

## 3. Census

All rows are **read-derived** at `87128c87e`; none was reproduced with N running processes. "Option"
is one phrase naming a family of designs, not a choice.

| # | State (file:line) | What diverges with N replicas behind a load balancer | Operator / user-visible effect | Option families |
|---|---|---|---|---|
| 1 | JWT signing key: `lib/server/enclave.js:30` reads `node_modules/.cache/_ns_cache/randomString`; `bin/postinstall.js:38-40` writes it with `bin/generateRandomString.js:2`; `signJWT` `:61`, `verify` `:79` | The key is generated per install. Replicas started from one built image share it; replicas installed or built separately (separate `npm install`, separate image builds) hold different keys, and a token signed by one fails verification on another | Token rejected as invalid on the next request that lands elsewhere; treated by the auth path as a failed sign-in, so it also feeds row 2; clients re-exchange repeatedly | Distribute one key to all replicas; sticky sessions; stateless opaque tokens in a shared store |
| 2 | Failed-login delay: `lib/authorization/delaylist.js:35` (`Map`), caps `:15-19` (`MAX_PEER_WAIT_MS = 250`), sweep `:234`; shared variant `lib/authorization/shared-peer-delay.js:15` (`auth_failed_peers`) | Each replica counts failures and delays separately; an attacker spreads attempts across N replicas for N times the budget. The shared variant couples replicas through MongoDB and falls back to local state when the database is slow | Brute-force protection weakens with N; or, with the shared variant, one proxy address delays other clients on every replica | Shared store; ingress-level limiting; sticky sessions |
| 3 | Data cache `ctx.ddata`: `lib/server/bootevent.js:324`; refresh via `ctx.dataloader.update` `:515`, `lib/data/dataloader.js:112,133` (`lastUpdated`) | Each replica loads and holds its own copy and refreshes on its own `tick` (`:527`) or `data-received` (`:532`). A write accepted by replica A is invisible to B until B reloads | Stale readings or treatments on a viewer pinned to B; deltas (`lib/data/calcdelta.js`) computed against different baselines | Shared change feed; short TTL refresh; sticky sessions; single writer with read replicas |
| 4 | In-process bus: `lib/bus.js:10` (`EventEmitter`), heartbeat `:34`; events `data-received`, `data-loaded`, `data-processed`, `notification`, `admin-notify` (`lib/server/bootevent.js:517-552`) | Events stay inside the emitting process. An upload handled by A does not wake B's loader, websocket or alarm evaluation | Missed live updates; alarms evaluated late on replicas that did not take the write | Shared pub/sub; change streams (optional transport only); poll |
| 5 | Alarm and notification state: `lib/notifications.js:22` (`active` Map), `:98` set, `:23` and `lib/shared-snoozes.js:20-66,104-119` (opt-in `ALARM_SNOOZE_SHARING`, #8501); `lib/server/bootevent.js:328-335` | Active alarm, ack and snooze live in one process. With sharing off, a snooze on A is unknown to B. With it on, B applies it only on its next evaluation, and only if B has the alarm active; if MongoDB is unreachable each replica applies a local snooze | Alarm sounds again early after a client switches replica (documented at `docs/upgrade-to-v16.md:249`); ack succeeds on one replica only | Shared store (what the opt-in does); leader election for evaluation; single evaluator |
| 6 | Push de-duplication: `lib/server/pushnotify.js:22-23` (`receipts` 1 h, `recentlySent` 15 min, `NotificationCache`); Pushover send `:139`; ack `:89` | Each replica has its own sent-cache, so each evaluates the same alarm and sends it. A Pushover ack callback reaches one replica, which may not hold the receipt | Duplicate pushes per alarm (up to N); acknowledgement from the phone does not cancel retries on the other replicas | Leader election for senders; shared dedupe store; single notifier |
| 7 | Loop / APNs notifications: `lib/server/loop.js:127-137` (provider created per send) and `lib/plugins/loop.js` | Every replica that sees the triggering event may send | Duplicate Loop remote notifications | Single writer / sender; shared dedupe |
| 8 | Socket.IO rooms and fan-out: `lib/server/websocket.js:178` (`DataReceivers`), `:203` (`clients` count from `watchers`); `lib/api3/storageSocket.js:116,137-157` (room per collection); `lib/api3/alarmSocket.js:43,312-324` (`ROOM`); `ackCredentials` WeakMap `:60` | Rooms and watcher counts are per process; `io.to(...)` reaches only sockets on this replica. Socket.IO polling transport needs the same replica for a whole handshake | Live updates and alarms reach only viewers on the replica that processed the event; connection upgrade failures without affinity; "clients" count wrong | Sticky sessions; Socket.IO adapter over shared pub/sub; shard by site |
| 9 | Socket re-authorization: `lib/server/socket-authority.js:32` (`tracked` Map), `:104` sweep | Tracks only sockets on this replica; a revocation or role change reaches other replicas only when each reloads (row 10) | A removed subject stays connected on other replicas until their next recheck | Shared invalidation signal; shorter recheck |
| 10 | Authorization subject and role cache: `lib/authorization/storage.js:19-20` (`roles`, `subjects`), `reload` `:269`, boot `lib/server/bootevent.js:272`; call site `lib/authorization/storage.js:324` | Edits through the admin UI on A reload A only | A new token works on A and is rejected on B; a revoked token still works on B | Shared invalidation; reload on TTL; read through per request |
| 11 | Settings, profile and status caches: `lib/server/profile.js`, `lib/server/write-settings.js`, `lib/settings.js`, `lib/display-settings.js` (loaded at boot into the process) | A settings or profile change on A is not seen by B until B restarts or reloads | Inconsistent thresholds, units or profile display between replicas | Reload on change signal; read through; restart on change |
| 12 | Rate limiters: `lib/api/status.js:33-38` (`MemoryStore`, `STATUS_REQUEST_LIMIT`, 600 / min), `lib/authorization/endpoints.js:37-38` (token exchange, 600 / min; removed with the #9013 revert) | Counters are per process, so the effective limit is N times the documented one (`docs/upgrade-to-v16.md:109,135` already says "on each process") | Quota larger than configured; limit hits depend on which replica answers | Shared store for `express-rate-limit`; ingress limit |
| 13 | Admin notifications: `lib/adminnotifies.js:5,17-27,35` (array filled from `bus 'admin-notify'`), `lib/api/adminnotifiesapi.js` | Each replica holds the notices it observed | The admin UI shows different notices depending on the replica; an unauthorized-access notice raised on A is invisible on B | Persist to the database; shared store |
| 14 | Timers and pollers: `lib/server/bootevent.js:577-582` (`nightscout-connect` actor, the vendor-account poller; started when `connect` is enabled); `lib/plugins/maker.js:130`; `lib/server/server.js:103` (startup all-clear); `lib/bus.js:34` | N replicas run N connectors: each polls the vendor account and each uploads | Duplicate vendor requests (account lock-outs, rate limits); duplicate or racing writes; N startup all-clear notices | Leader election; single-writer role; per-source lease |
| 15 | Other module-level mutable state | `lib/notifications.js:22` `active`; `lib/server/pushnotify.js:22-23`; `lib/storage/identifier-index.js`, `lib/storage/mongo-storage.js`, `lib/utils/reference-cache.js` and `lib/utils/debounce.js` hold timers and caches (each file holds `setInterval` / `setTimeout`); `lib/authorization/delaylist.js:24` (`KEY_SALT = crypto.randomBytes(32)` per process, so the shared and local digests of one client differ across replicas) | Not audited per row; each is a candidate for the same question | Needs the full audit this proposal asks for | Audit first |

Rows 1, 3, 4, 5 and 6 interact: a token bounced between replicas is rejected (1), the replica
that accepts it has an older view of the data (3, 4) and a different alarm state (5), and the
sign-in failures it produces raise the delay (2).

## 4. Statements on `official/dev` that imply replica support

Candidates for removal, or for a one-line "unsupported" mark, if the maintainer keeps the rule in
section 1. Each is read-derived (grep for `replica`, `processes`, `multiple instances`).

| Where | Text |
|---|---|
| `README.md:314` | `ALARM_SNOOZE_SHARING`: "Set to `on` on every process serving one site" |
| `README.md:393` | `TRUST_PROXY`: "Replicas sharing a MongoDB database and authentication collection prefix share this short delay ... limit that network peer to 300 sign-ins per minute" |
| `docs/upgrade-to-v16.md:23` | health check: "Avoid restarting every replica in response ..." |
| `docs/upgrade-to-v16.md:99-109` | "Check sign-ins behind a proxy": replicas share the delay; limit "across replicas"; token exchange limit "on each process" |
| `docs/upgrade-to-v16.md:135` | `STATUS_REQUEST_LIMIT` "on each Nightscout process" |
| `docs/upgrade-to-v16.md:249-251` | verification step 4 and section "Share snoozes across server processes" |
| `docs/meta/architecture-overview.md:343-344` | "No clustering support out of box"; sentence on `ALARM_SNOOZE_SHARING` across processes |
| `docs/data-schemas/alarmsnooze-schema.md:3-5` | "processes serving one Nightscout site share" |
| `docs/proposals/trusted-proxy-migration.md:107-118` | "Replicas using the ..." and strict per-client limit "across replicas" |
| `lib/api3/doc/alarmsockets.md:123` | ack behaviour under `ALARM_SNOOZE_SHARING=on` |
| `lib/authorization/shared-peer-delay.js` (whole file) and its call sites `lib/authorization/delaylist.js:120-138`, `lib/authorization/index.js:272,323` | database-shared peer delay (the file under revert; see section 1) |
| `lib/shared-snoozes.js`, `lib/storage/alarmStorage.js`, `lib/notifications.js:23,42,215,239,310`, `lib/server/bootevent.js:328-335`, `lib/server/env.js:207` | opt-in shared alarm snoozes (#8501) |

The rows for `shared-peer-delay.js`, `ALARM_SNOOZE_SHARING` and the snooze sharing code go with the two removals in
section 5, and so do `upgrade-to-v16.md:23` and `:249-251`. `architecture-overview.md:343` ("No clustering support out of box")
is accurate and stays.

Not replica claims, and left alone: MongoDB replica-set text in `README.md:823`, `docs/runtime-upgrade.md`,
`docs/test-specs/mongodb-replica-set.md` (database topology, not Nightscout processes).

## 5. Removed mechanisms to reconsider under an accepted design

The maintainer ruled on 2026-12-18 that single-site code does not coordinate replicas until a design
covering section 3 is accepted. Two mechanisms on `official/dev` were removed under that rule. Neither
was ever released (both merged after `v15.0.9`). Restoring either, in its old form or a new one, is a
work item of the design, never a separate change.

| Mechanism | Where it was | What it added | Why it came, and what it left uncovered |
|---|---|---|---|
| Shared failed-sign-in delay and proxy quota (#9013, merged as `87128c87e`) | `lib/authorization/shared-peer-delay.js`; call sites in `lib/authorization/{delaylist,index,endpoints}.js`, `lib/api3/security.js` | Collection `<prefix>failed_peers` with a TTL index; a read on each sign-in and a write after each failure, at the default `TRUST_PROXY`; HTTP 429 with `Retry-After: 60` after 300 attempts a minute from one network peer; a 600-a-minute limit per process on the token exchange | No issue or decision named; it reversed #9010's "local to each process; limit at the ingress". Reproduced on `87128c87e`: after failed guesses from other clients through the same proxy, a valid API secret was refused. Removed on branch `claude/revert-shared-peer-quota-20261218` (`b3d063e0a`), which keeps #9013's single-string credential check and its token-exchange delay. |
| Shared alarm snoozes (#8501, merged as `66df81dc4`) | `lib/shared-snoozes.js`, `lib/storage/alarmStorage.js`; wiring in `lib/notifications.js`, `lib/server/bootevent.js`, `lib/server/env.js`, the ack routes in `lib/api/notifications-api.js` and `lib/api3/alarmSocket.js` | Collection `alarmsnooze` (`MONGO_ALARMSNOOZE_COLLECTION`) with a TTL index; settings `ALARM_SNOOZE_SHARING` (off by default) and `ALARM_REFRESH_TIMEOUT_MS`; an asynchronous acknowledgement that could answer HTTP 503; alarm emission deferred behind a database read | Issue #8194: a site run as several Cloud Run instances re-sounded an alarm acknowledged on another instance; the reporter found one instance stops it. Uncovered by its own account: Pushover receipts stay with the sending process (census row 6), the receiving process must have the alarm active (row 5), and rows 3, 4 and 8 still diverge. Removed on branch `claude/revert-snooze-sharing-20261218` (`76a1894e2`), which keeps the high/low snooze changes merged before it. |

Operators who run more than one instance today, such as an autoscaling platform, should limit the site
to one instance. That is the supported topology and what stopped the #8194 symptom.

## 6. What an accepted design would have to contain

A proposal that the maintainer could accept lists, for the single-site case: the inputs and outputs
of every row above; which rows need a shared store, which need one writer, which need affinity;
the key distribution for row 1; the rollout and rollback path for an existing one-process
install, whose behaviour must not change; and the measurements that show N replicas behave like one.
It also says, for each mechanism in section 5, whether it returns in its old form, returns changed, or
is replaced.
It stays separate from the multitenant designs linked in section 1, which already answer many rows for
a different topology.

## 7. Not in this document

No option is recommended. Apart from the two removals in section 5, no code, queue item, register
entry or release record follows from it.
