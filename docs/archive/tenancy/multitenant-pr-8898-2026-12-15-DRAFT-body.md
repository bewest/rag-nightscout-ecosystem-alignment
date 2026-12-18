<!-- DRAFT, not sent. #8898 body for the pile at 79a96ca3a after E6 ratification. Prepared 2026-12-15 by the pile
     coordinator from the 2026-12-14 draft, the execution log (E2 row 2026-12-14; E6 and dev-merge rows 2026-12-15) and
     contracts.md at 9fa3605050. Replace the whole description with this. -->

**Draft PR: multitenant Nightscout on PostgreSQL, working code and evidence. Not for merge.** This branch is the
working pile at `d523441da`: the qualified candidate `79a96ca3a` with `official/dev` `04b9e2cf4` merged in (see
[What happens next](#what-happens-next)). It will be replaced by a series of reviewable PRs
(below), and closed with links once that series reaches the same tree. A single-site MongoDB install does not run the
multitenant code; the changes a single site notices are listed in [Single-site changes](#single-site-changes).

## What it is

`nightscout multitenant <roles>` serves separate processes that share one PostgreSQL behind row-level security.

- `api` is the only writer of tenant data, through the existing v1/v2/v3 handlers. A write marks its tenant pending in
  the same transaction, then hints the owning evaluator; a slow sweep recovers missed hints.
- `evaluator` computes alarms and derived output in K slices with static hash ownership, one writer per slice. Each
  slice keeps every owned tenant's window resident (`NS_EVALUATOR_RESIDENT_MAX` bounds memory).
- `realtime` serves sockets in K slices. It reads the display window through a read-only, tenant-bound role, builds the
  frame with the shared `ddata` module, sends single-site deltas, and writes nothing: every socket write is forwarded to
  `api`.
- `tenant-admin` (the owner's listener), `admin` (the operator's plane, with a versioned REST API for provisioning,
  restore authority and tenant deletion) and `vcpool` (the connector pool).

Storage is one schema (`nightscout`) installed from eight plain SQL files (`migrations/postgres/0001-0008`), with about
15 group roles and their grants; the installer needs no superuser. Entries and treatments use typed columns plus one
`extras` column; device status keeps hot rows and one sealed row per tenant-day, folded by an hourly seal job. Each
tenant has its own credentials, settings, write clock and lifecycle; restore, export and deletion are per tenant while
other tenants keep running. A confirmed deletion erases the tenant's rows and destroys its keys and cannot be undone.

Deployment lives in [nightscout-deploy](https://github.com/nightscout/nightscout-deploy): a one-host Compose tree and a
Kubernetes binding with per-role workloads, a migration Job before serving, and 1k and 3k tiers.

## Design

The design is stated as eight component contracts, C1–C8: device-status stream, evaluator output and realtime delivery,
storage catalogue, record identity and the write contract, capacity and latency gates, isolation, process, and evaluator
memory ([contracts](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/contracts.md)).
The maintainer ratified C1–C8 as the frozen design on 2026-12-15; each open item was closed or deferred
([ratification packet](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/exit-ratification-2026-12-14.md));
the deferrals are the [limits](#limits) below.

## Exit evidence

On the candidate `79a96ca3a`, before the `dev` merge; the merge's own checks are in step 1 of [What happens next](#what-happens-next).

The design and implementation phase closes when E1–E6 hold (C7(11)).

| | criterion | result |
|---|---|---|
| E1 | one frozen core and deploy commit; afterwards only fixes for failures found under E2–E4 | core `79a96ca3a`, deploy `d6428e4`. Two commits joined after `efc6b883b`: an evaluator shutdown-ordering fix (a failure found under E2) and a treatment BG-fit optimization (joined under the rule that a significant like-for-like performance regression is an E2 failure; output identical). |
| E2 | 3k upgrade confirm passes the capacity gates | **Passed on `79a96ca3a`**, kind (20 tenants) and paid 3,000 tenants, 2026-12-14; every gate including the failure-reason gate (details below). |
| E3 | full suite and prcheck once on the candidate | **Passed on `79a96ca3a`**: single-site tiers 0 failing (unit 4,480, integration 3,769, dom 230, dependency 368, core 319, harness 126, stress 18); multitenant corpus 1,131 passing, 4 pending, 0 failing; prcheck OK. MongoDB 8.0.34, PostgreSQL 16.15, Node 22.23.4. |
| E4 | single-site differential against `official/dev` | **Passed on `79a96ca3a`**: 111 of 114 corpus requests identical; the 3 differences are one intended conversion (profile `mills` sent as numeric text is stored as a number). |
| E5 | soak | A multi-day soak on an earlier candidate (2026-12-04 to 12-06) found two day-2 faults (node memory starvation, Vault left sealed), both fixed in deploy and checked by targeted drills. No multi-day soak has passed on this candidate line (limit 12). |
| E6 | design ratified, open items closed or deferred | Ratified 2026-12-15. |

**The 3,000-tenant run** (2026-12-14, core `79a96ca3a`, deploy `d6428e4`, Kubernetes on DigitalOcean): a fresh fixture
restore of 39,896,096 documents in 3,177 s, then a steady window and a planned rolling restart with the Vault pod
deleted during the restart.

- 79,122 of 79,122 accepted writes stored; 0 of 131,795 requests failed; no failure-reason lines.
- Clinical output within 120 s of acceptance: passed. Steady window: evaluator output max 1,377 ms, socket frame max
  1,264 ms. Restart segment (reported, not gated): evaluator output max 13,732 ms, frame max 48,128 ms; 606 probes,
  0 late; post-restore catch-up alarms 299 of 299; 80,727 outputs covered.
- Output scope, cross-tenant access and datastore health: passed.
- Evaluator lag (M1, from the evaluator's histogram) p99: steady 0.84–1.32 s, restart 1.6–9.8 s, none over 120 s.
- Restart settle: api 19.2 s, evaluator 161.5 s, connector 20.9 s, realtime 850.7 s. 0 pod restarts or OOM kills.
  Deleting the Vault pod: unsealed again after 40.9 s.
- Working set max MiB: api 314, evaluator 3,814 (request 4,426), realtime 1,682.

The run before it (2026-12-10, core `efc6b883b`, same shape) passed every outcome gate but logged two untyped
failures from the evaluator's own shutdown; `e87db52b0` fixes them, and this run logged none. Nothing regressed
between the two runs.

**Latency baseline.** Evaluator lag on these runs is slower than on an earlier 3k run (2026-12-10: steady p95
247–424 ms against about 97 ms; p99 1.0–1.5 s against 0.14–0.21 s). A workstation lab on the same load attributes it to data shape, not code:
on full windows the CPU per completion is 50.4 ms on the pre-reduction pile, 54.9 ms on `e87db52b0` and 53.4 ms on
`79a96ca3a` (3–8 % below `e87db52b0` at matched history age), while the same tree on mostly empty windows, as the
earlier run had, costs 19.2 ms. Full windows cost 2.6–3.3 times the CPU; the largest single statement is the resident
treatments window read, 20.4 ms full against 3.0 ms stale. The lab does not reproduce the absolute p95/p99; that part
is attributed, from the run's pod CPU samples, to contention on the 3k node. These figures are the realistic baseline;
all are far inside 120 s, and latency percentiles are reported, not gated.

Earlier evidence on this line: a 10,000-tenant run on `0918c35bc` (2026-12-05) passed the capacity gates (540,185 of
540,185 writes stored; steady evaluator output max 570 ms, frame max 1,066 ms). It is the public benchmark, n = 1, not
an exit criterion.

## Single-site changes

What a single-site operator or client can notice, with the PR that carries it. Brackets naming a series letter are
provisional until the classification described in [What happens next](#what-happens-next).

1. **One clinical field contract on v1, v3 and the socket** [PR-D]: arrays or objects in declared scalar fields are
   refused; numeric text is stored as a number; empty, `false` and `null` are removed from numeric fields;
   `created_at`, `dateString` and `sysTime` must be ISO with an explicit offset and are stored as UTC ISO; an entry's
   `dateString` and `date` must agree within 1 s. In the client corpus only profile `mills` is affected (written by
   NightscoutKit, not read back).
2. A client-sent `utcOffset` is kept; a derived one is `0`, never `-0` [PR-D].
3. A fractional-millisecond numeric entry date is stored as sent and accepted as a v3 search bound [PR-D].
4. v1 treatments POST defaults `created_at` only when the key is absent [PR-D].
5. Numeric ids compare strictly in read matching [PR-D].
6. `UPLOAD_BODY_LIMIT` (default `50mb`); device status is no longer refused above 1 MB (BF-241) [already on `dev`:
   #8943, #8962].
7. Food and profile read or remove errors answer 500 instead of 200 with an empty body [PR-H].
8. Swagger (v1 and v3): `sgv` is a number [PR-D].
9. The data loader merges in linear time (BF-246) and applies its parallel treatment reads in a fixed order (BF-247);
   the treatment BG fit is computed once per call. No response changes (114 of 114 identical for the loader alone)
   [open: #8945, #8946].
10. Optional OIDC sign-in with `ENABLE=oidc`; without it nothing changes, with a bad configuration the site shows the
    boot-error page [PR-F].
11. CLI help lists the multitenant commands; `healthcheck --endpoint/--socket` [PR-MT].
12. `.dockerignore` no longer excludes `.browserslistrc` [PR-MT or a tooling PR].
13. Failed writes and deletes: activity DELETE on a storage error answers 500, not 200 (BF-255); a failed treatment
    write is replied and not announced to sockets (BF-256); a device-status write failure stays an error for the route
    to classify (BF-257); a failed treatments or device-status delete answers 500 "Storage Error" [PR-H].
14. Boot builds one storage port with a MongoDB adapter; no response changes [PR-E].
15. An entry `type` or treatment `eventType` sent as an object is refused with 400 by the field contract, with its
    message (`record: type must be a scalar value`) rather than `dev`'s (`Entry type must be a string`) [PR-D].

Kept as is on a single site: the v3 search order when no sort is given (multitenant orders by the date field first).

## Limits

1. **Device-status lookups by an unusual id**: a lookup by an id that is not an ObjectId, or whose time misses the
   stored day, scans that tenant's sealed days. It is counted by reason and not optimized until operator counts show it
   matters.
2. **Socket revocation** takes up to 45 s (the authorization recheck); HTTP sees a revocation at once. A single site
   never rechecks an open socket.
3. **No authorization cache**: each HTTP request reads its authority from PostgreSQL.
4. **v3 order without a sort** differs between modes (above).
5. **Sizing**: 10,000 tenants has no realtime tier default (it depends on the share of tenants watched at a restart,
   not yet measured); evaluator slices are sized at about 1,000 tenants or fewer; the 10k result is one run.
6. **Assumptions refitted from the first operator**: the follower share (10 %), and the PostgreSQL volume projection's
   dead space, migrated-history density and restore peak.
7. **Rolling restarts are long at scale**: realtime settled in 851 s at 3k and 2,852 s at 10k. Sockets on a restarting
   slice wait while HTTP stays current; the stock web client and `socket.io-client` ignore `Retry-After`.
8. **Before a first operator**: metrics and alerts at the sizing thresholds, provisioning throughput, the connector
   share, a backup and restore drill on the provider, and a Vault runbook.
9. A genuine failure in an evaluator cycle that ends after its process began closing is reported by the next owner,
   not by the closing process.
10. **Tenant deletion is irreversible once confirmed**; an export taken before confirmation is the only copy.
11. **Follow-up PRs**: restore claims on session advisory locks, and a registry revision column in place of the
    trigger-maintained change log.
12. **No multi-day soak has passed on this candidate line**; the earlier soak's two day-2 faults are fixed and checked
    by targeted drills.

Out of scope: dynamic membership, multi-host restore and high availability. No release, merge or default enablement is
claimed.

## What happens next

1. **`official/dev` is merged into this branch at checkpoints.** Done at `277835e75` (upload limits, socket and
   sign-in checks, query limits, translation path, AAPS meal retries, request shapes) and at `04b9e2cf4` (data loader,
   per-direction alarm snoozes and acks, bulk DELETE errors, settings read permission): where `dev` and this branch
   fixed the same thing differently, `dev`'s version is kept and the multitenant code fitted to it. Multitenant alarms
   and acks now follow the single-site model of #8976. The full suite, the single-site differential and a 20-tenant
   kind run passed on `88fb008da`; the alarm fixes after it (`d523441da`) touch only multitenant files, and the multitenant corpus passed again on them. The next merges come before slicing and before equivalence; the paid confirm waits
   for the series.
2. **Single-site pieces go through the 16.0.0 work while it is open.** Each single-site piece of this branch is
   classified as already on `dev`, in an open PR, or remaining. Only the remaining ones become new PRs, small and one
   theme each, like the 16.0.0 PRs. Pieces already in an open PR stay there; any difference from this branch is
   raised on that PR.
3. **One multitenant PR** then adds the tenancy pieces on that base, as layered commits: the SQL baseline; the
   PostgreSQL storage adapter; lifecycle, registry, settings, secrets, authorization; the serve roles; owner and admin
   planes; legacy move and CLI; CI job (`multitenant-postgres` joins the required checks) and docs. Multitenant is not
   required for 16.0.0; the target release is open, most likely the one after 16.0.0.
4. **Equivalence:** the series' final tree equals this branch's (with `dev` merged), excluding harness and tooling
   that stay out of core, with every remaining difference explained. One requalification (kind and a 3k confirm)
   runs on that tree, and this branch's evidence carries over. This PR is then closed with links.

Each PR is green on `dev` plus the PRs before it, passes the single-site differential, and names any change a single
site notices. Plan: [cut plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/cut-plan.md).

## Records

- [Component contracts](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/contracts.md), [decisions in force](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/decisions-in-force.md)
- [Ratification packet](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/exit-ratification-2026-12-14.md)
- [Execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/execution-log.md) (rows from 2026-12-05 to 2026-12-15)
- [Cut plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/cut-plan.md)
