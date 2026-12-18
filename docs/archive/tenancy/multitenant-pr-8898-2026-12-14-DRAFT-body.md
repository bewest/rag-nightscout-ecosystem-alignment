<!-- DRAFT, not sent. #8898 body for the pile at 79a96ca3a. Prepared 2026-12-14 by lane EXIT-PACKET from
     contracts.md C7(11)/C7(12), cut-plan.md, exit-ratification-2026-12-14.md and the execution log. Figures quoted from
     the execution log unless marked. Post only after the maintainer pushes 79a96ca3a and settles E2/E6. -->

**Draft PR: multitenant Nightscout on PostgreSQL, working code and evidence. Not for merge.** This branch is the
working pile at `79a96ca3a`. It contains `official/dev` `79144cbd0`. It will be replaced by a series of reviewable PRs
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
Each open item was closed or deferred for this update
([ratification packet](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/exit-ratification-2026-12-14.md));
the deferrals are the [limits](#limits) below.

## Exit evidence

The design and implementation phase closes when E1–E6 hold (C7(11)).

| | criterion | result |
|---|---|---|
| E1 | one frozen core and deploy commit; afterwards only fixes for failures found under E2–E4 | core `79a96ca3a`, deploy `d6428e4`. Two commits joined after `efc6b883b`: an evaluator shutdown-ordering fix (a failure found under E2) and a treatment BG-fit optimization (joined under the rule that a significant like-for-like performance regression is an E2 failure; output identical). |
| E2 | 3k upgrade confirm passes the capacity gates | Paid 3,000-tenant run on `efc6b883b` (details below): every outcome gate passed; the failure-reason gate failed on 2 untyped lines from the evaluator's own shutdown, which `e87db52b0` fixes (its tests fail on `efc6b883b` and pass on `e87db52b0`). DRAFT: replace with the paid 3k on `79a96ca3a` (approved 2026-12-14, lane REQUAL-79A96). |
| E3 | full suite and prcheck once on the candidate | On `efc6b883b`: single-site tiers 0 failing (unit 4,467, integration 3,769, plus dom, dependency, core, harness and stress tiers); multitenant corpus 145 suites, 1,130 passing, 0 failing; prcheck OK. DRAFT: replace with the `79a96ca3a` rerun. |
| E4 | single-site differential against `official/dev` | 111 of 114 corpus requests identical; the 3 differences are one intended conversion (profile `mills` sent as numeric text is stored as a number). DRAFT: replace with the `79a96ca3a` rerun. |
| E5 | soak | DRAFT, per the maintainer's answer to packet Q2. |
| E6 | design ratified, open items closed or deferred | DRAFT: date of the maintainer's ratification. |

**The 3,000-tenant run** (DRAFT: keep as the previous run once the `79a96ca3a` run is in; 2026-12-10, core `efc6b883b`, deploy `d6428e4`, Kubernetes on DigitalOcean): a fresh fixture
restore of 39.9 M documents in 2,922 s, catch-up 31.2 s, then a steady window and a planned rolling restart.

- 79,124 of 79,124 accepted writes stored; 0 of 131,795 requests failed.
- Clinical output within 120 s of acceptance: passed. Steady window: evaluator output max 1,984 ms, socket frame max
  1,212 ms. Restart segment (reported, not gated): evaluator output max 16,383 ms, frame max 45,243 ms; 608 probes,
  0 late; post-restore catch-up alarms 299 of 299.
- Output scope, cross-tenant access and datastore health: passed.
- Evaluator lag (M1, from the evaluator's histogram) p99: steady 1.0–1.5 s, restart 4.9–12.1 s, none over 120 s.
- Restart settle: api 18.5 s, evaluator 163.2 s, connector 19.9 s, realtime 871.3 s. 0 pod restarts or OOM kills.
  Deleting the Vault pod: unsealed again after 45.2 s, no api request failed.
- Working set, median/max MiB over the restart: api 277/312, evaluator 2,810/3,786 (request 4,426), realtime
  1,253/1,676.

**Latency baseline.** This run's evaluator lag is slower than an earlier 3k run's (steady p95 247–424 ms against about
97 ms; p99 1.0–1.5 s against 0.14–0.21 s). A workstation lab on the same load attributes it to data shape, not code:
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

What a single-site operator or client can notice, with the PR in the series that will carry it.

1. **One clinical field contract on v1, v3 and the socket** [PR-D]: arrays or objects in declared scalar fields are
   refused; numeric text is stored as a number; empty, `false` and `null` are removed from numeric fields;
   `created_at`, `dateString` and `sysTime` must be ISO with an explicit offset and are stored as UTC ISO; an entry's
   `dateString` and `date` must agree within 1 s. In the client corpus only profile `mills` is affected (written by
   NightscoutKit, not read back).
2. A client-sent `utcOffset` is kept; a derived one is `0`, never `-0` [PR-D].
3. A fractional-millisecond numeric entry date is stored as sent and accepted as a v3 search bound [PR-D].
4. v1 treatments POST defaults `created_at` only when the key is absent [PR-D].
5. Numeric ids compare strictly in read matching [PR-D].
6. `UPLOAD_BODY_LIMIT` (default `50mb`); device status is no longer refused above 1 MB (BF-241) [PR-C].
7. Food and profile read or remove errors answer 500 instead of 200 with an empty body [PR-H].
8. Swagger (v1 and v3): `sgv` is a number [PR-D].
9. The data loader merges in linear time (BF-246) and applies its parallel treatment reads in a fixed order (BF-247);
   the treatment BG fit is computed once per call. No response changes (114 of 114 identical for the loader alone)
   [PR-B].
10. Optional OIDC sign-in with `ENABLE=oidc`; without it nothing changes, with a bad configuration the site shows the
    boot-error page [PR-F].
11. CLI help lists the multitenant commands; `healthcheck --endpoint/--socket` [PR-MT].
12. `.dockerignore` no longer excludes `.browserslistrc` [PR-MT or a tooling PR].
13. Failed writes and deletes: activity DELETE on a storage error answers 500, not 200 (BF-255); a failed treatment
    write is replied and not announced to sockets (BF-256); a device-status write failure stays an error for the route
    to classify (BF-257); a failed treatments or device-status delete answers 500 "Storage Error" [PR-H].
14. Boot builds one storage port with a MongoDB adapter; no response changes [PR-E].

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
7. **Rolling restarts are long at scale**: realtime settled in 871 s at 3k and 2,852 s at 10k. Sockets on a restarting
   slice wait while HTTP stays current; the stock web client and `socket.io-client` ignore `Retry-After`.
8. **Before a first operator**: metrics and alerts at the sizing thresholds, provisioning throughput, the connector
   share, a backup and restore drill on the provider, and a Vault runbook.
9. A genuine failure in an evaluator cycle that ends after its process began closing is reported by the next owner,
   not by the closing process.
10. **Tenant deletion is irreversible once confirmed**; an export taken before confirmation is the only copy.
11. **Follow-up PRs**: restore claims on session advisory locks, and a registry revision column in place of the
    trigger-maintained change log.
12. DRAFT: the soak statement, per packet Q2.

Out of scope: dynamic membership, multi-host restore and high availability. No release, merge or default enablement is
claimed.

## The series that replaces this PR

Each PR is rebuilt from this pile's final state, not by replaying its history. It is green on `official/dev` plus the
PRs before it, passes the single-site differential, and names any change a single site notices. Once a piece is cut,
its fixes go to its PR, not here.

| order | PR | contents |
|---|---|---|
| 1 | A | socket write handlers and settings parsing in their own modules (moves) |
| 1 | B | data loader (BF-246, BF-247) and the treatment BG fit; the loader part is already cut |
| 1 | G | test tiers: isolated per-file databases |
| 1 | H | small single-site fixes, BF-255..BF-257 |
| 2 | C | upload body limit (BF-241) |
| 2 | D | one clinical write contract on v1, v3 and the socket |
| 2 | E | storage port seam with its MongoDB adapter, and the other seams with single-site defaults |
| 3 | F | optional OIDC sign-in for a single site |
| 4 | MT | multitenant roles on PostgreSQL, as layered commits: the SQL baseline; the PostgreSQL storage adapter; lifecycle, registry, settings, secrets, authorization; the serve roles; owner and admin planes; legacy move and CLI; CI job (`multitenant-postgres` joins the required checks) and docs |

**Equivalence:** the series' final tree equals this pile's, excluding harness and tooling that stay out of core, and
every remaining difference is explained. Then one requalification (a kind shake-out and a 3k confirm) runs on that
tree, and this pile's evidence carries over. Plan: [cut plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/cut-plan.md).

## Records

- [Component contracts](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/contracts.md), [decisions in force](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/decisions-in-force.md)
- [Ratification packet](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/exit-ratification-2026-12-14.md)
- [Execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/execution-log.md) (rows from 2026-12-05 to 2026-12-13)
- [Cut plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/cut-plan.md)
