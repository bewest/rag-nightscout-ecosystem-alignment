# SQL, migrations and tenant recovery architecture

*Living contributor reference. The storage design is read-derived from the [component contracts](contracts.md) at alignment `ffaaf008c6` (2026-11-30). The table names below were checked against `migrations/postgres/` on PR-MT #8994 (`claude/cut-pr-mt-20261217` @ `5e4019ebf`), merged to `official/dev` as `8921ebaa2` (2026-12-18). [Programme status](../../00-overview/PROGRAMME-STATUS.md) owns qualification.*

Start with [How multitenant Nightscout works](runtime-topology.md) for the path from an upload to a follower. This reference covers the PostgreSQL rows each component can read or write, which state survives a tenant restore, and when a catalogue change takes effect. The [database and component ownership page](../../../site/pages/multitenant-database-design.html) renders the ownership tables and diagrams.

## Supported database ownership contract

Nightscout owns one PostgreSQL schema, `nightscout`, created by numbered plain SQL migrations (`migrations/postgres/0001`–`0008` is the baseline; `official/dev` `8921ebaa2` adds the forward migrations `0009` and `0010`, and no merged file is edited, [C3(7)](contracts.md#c3-storage-catalogue)). Several trusted application processes share it. Each clinical writer goes through the tenant-aware API. Provisioning, migration and lifecycle tools use separate contracts and scoped credentials. External direct SQL writes are unsupported. Single-site Nightscout keeps its MongoDB store. [C2(1,4)](contracts.md#c2-evaluator-realtime) · [C6(1–7)](contracts.md#c6-isolation)

## Logical API, workers and admission

The public API handles REST and forwarded socket writes, applying the caller's authority to the tenant resolved from the request. A write commits clinical rows, the history clock and pending evaluator work together. After commit the API wakes the evaluator and sends a clock-changed hint to the tenant's realtime owner. A lost hint leaves the committed state available to the evaluator's recovery sweep and realtime's periodic clock check. [C2(1–5)](contracts.md#c2-evaluator-realtime) · [C4(5–6)](contracts.md#c4-record-identity-writes)

A clinical transaction binds one tenant. Forced row-level security (RLS) limits which rows its login can see or change. An unbound clinical read returns no tenant data. Serving roles use non-owner logins without RLS bypass. Realtime inherits a read-only window role, which can read the tenant's clinical data, profile and settings. Realtime builds a frame from that window as soon as it reads the committed change. The evaluator records completion separately and delivers eligible alarms through its notification handoff. [C6(1–3)](contracts.md#c6-isolation) · [C2(5–8)](contracts.md#c2-evaluator-realtime)

Trusted evaluator logins have a role-specific permissive policy on the operational tables named in C6(3). This lets a worker discover pending work and notification requests across its slice. Forced RLS and tenant policies remain in place. The grants allow reads on those tables and updates to specified checkpoint columns, keyed to the tenant of the originating read. Clinical reads and notification writes retain their tenant binding. [C6(3–4)](contracts.md#c6-isolation) · [C3(1)](contracts.md#c3-storage-catalogue)

## Component ownership and internal application APIs

| Component | Admitted reads | Owned state or operation |
|---|---|---|
| Public API | Tenant-bound clinical rows, current credentials, grants, settings and lifecycle generation | Authorizes and commits ordinary clinical writes, stamps history, marks pending work and persists an admitted alarm acknowledgement or snooze. |
| Evaluator | Work and due times for its tenants, bounded clinical windows, settings and suppression | Conditionally writes the checkpoint for the versions it evaluated. Owns durable notification requests and retry state. |
| Realtime | Write clock, checkpoint metadata and the watched tenant's display window through its read-only role | Holds current frames and subscriptions in process. Relays authorized socket mutations to the API and returns its result. |
| Tenant-admin | Current tenant management authority and owner configuration | Authenticates the owner on a separate listener and applies permitted settings and authority changes. |
| Operator and maintenance tools | Registry, tenant activity, generation and operation records under their scoped grants | Provision the tenant, suspend and drain it for replacement, preserve the audit record and activate after restore. The migration runner applies catalogue changes. |

Socket frames and alarms have independent delivery paths. Nightscout stores enough state for a restarted evaluator to recover its work and for realtime to rebuild a fresh frame. The checkpoint contains work versions, due time, delivery metadata and computed results. A watched tenant's window and browser frame live in the realtime process. [C2(1–9)](contracts.md#c2-evaluator-realtime) · [C6(3,5–7)](contracts.md#c6-isolation)

## Tables and their ownership

| Family | Tables or storage shape | What happens on read or restore |
|---|---|---|
| Tenant identity and labels | The registry maps a public name to a stable tenant UUID. `storage_tenant_keys` maps the UUID to an internal integer key. `storage_labels` scopes label values to a tenant and kind. | Clinical exports carry the UUID. Restore maps it to the deployment's key and reconstructs clinical rows under that binding. |
| Entries and treatments | `entries_rows` and `treatments_rows` use typed columns for queried fields and hot scalar values. An `extras` JSONB value carries remaining fields. | The API reconstructs the client document in Node. Indexes serve actual client queries such as time-window, identifier and modification-stamp reads. |
| Device status | One hot row per document. One compressed row per tenant and day beyond the hot horizon. | Evaluator and display windows read hot rows. A sealed day changed by a late write, edit, delete or restore is rewritten as a whole. |
| Other clinical collections | Profile, food, activity and settings retain their document layouts. | A clinical settings document and an owner's configuration have distinct identities and restore treatment. |
| History and evaluation | `tenant_write_clock` stores the history floor and delete stamp. `tenant_consumer_checkpoint` records work versions, delivery anchors, computed results and next due time. | Restore moves public history forward so clients can discover corrections. The changed generation makes old window and delivery state stale. |
| Authority, activity and lifecycle | Tenant authorities and credentials, operator policy, `tenant_activity`, lifecycle windows and audited operations. | Current authority and activity govern admission throughout recovery. Operational catalogues stay outside per-tenant export, restore and delete. |
| Notifications and suppression | Notification requests, producer state, delivery heads and tenant-wide alarm suppression. | Current eligibility, repeat timing and original suppression expiry govern delivery. Reconnecting a socket loads current display state. |

[C1(1–6), device status](contracts.md#c1-devicestatus-stream) · [C2(2,7–9), checkpoints and alarms](contracts.md#c2-evaluator-realtime) · [C3(1–5), storage layout](contracts.md#c3-storage-catalogue) · [C4(3,6), resends and history](contracts.md#c4-record-identity-writes) · [C6(5–7), lifecycle](contracts.md#c6-isolation)

### Device-status storage over time

**Read-derived from C1(2–5).** The hot horizon covers the longest of 72 hours, the evaluator window and the realtime display window. Sealing retains all ages. The hourly seal job folds hot rows into sealed days. [C1(2–5)](contracts.md#c1-devicestatus-stream)

```mermaid
flowchart TB
  Upload["Device-status upload"] --> Hot["Hot rows for the tenant"]
  Hot --> Window["Recent evaluator and display reads"]
  Hot -->|"Hourly seal job"| Sealed["One compressed row per tenant-day"]
  Sealed --> History["Date range and changed-day history reads"]
  Change["Edit, delete or late arrival for a sealed day"] -->|"Rewrite the affected day"| Sealed
```

The scheduled fold runs hourly, spreads daily work by tenant and permits one run at a time. A missing future partition routes writes to the default partition and degrades maintenance health. The job drops an emptied partition only after checking emptiness under its transaction lock, with a short lock timeout and jittered retry. [C1(3)](contracts.md#c1-devicestatus-stream) · [C7(9), spreading load](contracts.md#c7-round-process)

<a id="history-clock-and-insertion-counter-serve-different-contracts"></a>

### Record identity and the history clock

Clinical time describes when a measurement or treatment happened. The tenant write clock orders server modifications for v3 history. A physical delete from a display-window domain stamps the clock at transaction end and moves the delete floor, so a watched window can re-read and discard a removed record. Client resend matching uses the declared per-collection keys. Where multiple matches can exist, `resend_order` selects the earliest insertion. Entries de-duplicate on date and type. [C4(1–7)](contracts.md#c4-record-identity-writes)

For device-status cleanup by date without a lower bound or record ID, the multitenant write contract orders matches oldest first and deletes up to the existing resolve cap. The returned count tells the operator how many records were removed. Repeating the operation continues with the remaining matches. [C4(8), device-status delete](contracts.md#c4-record-identity-writes)

<a id="kubernetes-scalability-smell-test"></a>

## Upgrade and readiness sequence

The deployment applies the catalogue through a migration Job before rolling out serving processes. Each serving role checks the expected schema version and its own dependencies. Tenants warm in the background with bounded concurrency. A suspended or misconfigured tenant can stay unavailable while other tenants serve. Migrations are forward-only: each schema change after the `0001`–`0008` baseline is the next numbered migration, tested from the previous catalogue; nothing is changed in place. Serving roles never migrate: a role whose migration ledger is not at the head its code expects refuses to serve ([C6(1)](contracts.md#c6-isolation)). The single-site startup path is separate and unchanged. [Deployment and startup decisions](decisions-in-force.md#platformapplication-boundary-startup-and-simplification) · [C2(7)](contracts.md#c2-evaluator-realtime) · [C3(7–8)](contracts.md#c3-storage-catalogue)

For a change in replica count, include each process’s bounded pools in the connection budget. The deployment sizes PostgreSQL for their sum, side connections, reserved slots and headroom. The API can scale behind a Service. Evaluator and realtime use separate StatefulSet counts and change their tenant slices at a planned restart. [C5(3,6)](contracts.md#c5-capacity-latency)

## Write transaction and restore transaction boundaries

**Read-derived from C6(5–6).** Restore fences the affected tenant by generation. A writer takes that tenant's transaction lock, reads the generation and checks it again before commit. A read may omit the lock only in a read-only REPEATABLE READ transaction that checks generation in the same snapshot. Other tenants can continue to serve throughout a tenant restore. [C6(5–6)](contracts.md#c6-isolation)

```mermaid
sequenceDiagram
  participant M as Private maintenance role
  participant P as PostgreSQL
  participant R as Realtime
  M->>P: Suspend tenant and advance generation
  M->>P: Drain admitted writes under tenant lock
  M->>P: Replace tenant data and advance public history
  M->>P: Activate tenant
  R->>P: Read generation before serving refreshed window
  P-->>R: Changed generation requires full window read
```

Core exports tenant data using COPY and a digest manifest. Restore retains the tenant ID, current authority and the live history floor. It publishes corrections and deletions through v3 history. A clone receives a new ID and new secrets. After a generation change, realtime discards the old window and the evaluator makes a full bounded read. A restore interrupted after a commit can require an audited resume. The deployment owns whole-installation backup, rollback and secret custody. [Recovery decisions](decisions-in-force.md#restore-and-recovery) · [C2(9)](contracts.md#c2-evaluator-realtime) · [C6(5–7)](contracts.md#c6-isolation) · [C8(1)](contracts.md#c8-evaluator-memory)

## Scope and evidence

The component contracts define the adopted design. Runtime measurements describe their stated build and topology. The [November 7 restore acceptance family](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) records separate-process and one-host Compose recovery, including continuity for tenant B during tenant A's restore. Its fixed participant protocol belongs to that capture. The [November 16 integration report](../../../reports/tenancy/pgstream-idiomatic-2026-11-14/README.md#streamlined-runtime-integration--2026-11-16) retains the stream-fed measurements.

The [November 7–24 SQL reference](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/7b8bfd46505b2be3f4121ad3f04e7b8b5165114c/docs/30-design/tenancy/sql-and-migration-architecture.md) retains the inspected migrations, identity and privilege details, per-tenant ordinal and writer census, all original diagrams and their evidence pins. The [tenancy archive](../../archive/tenancy/README.md) indexes retained material. For current deployment qualification, use [Programme status](../../00-overview/PROGRAMME-STATUS.md).
