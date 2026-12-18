The branch moved from `624dc585` to `366fc1b83` (fast-forward), and the description is updated to cover everything since `0392acf9`. Summary:

- **Storage:** one PostgreSQL layout per collection. Device status is a hot/sealed stream per tenant. Entries and treatments are written in chunks, and re-sends match `official/dev`.
- **Roles:** the api is the only writer. The evaluator and realtime run in K slices with static ownership, one writer per tenant. A K change is one apply.
- **Operations:** a tenant registry with bulk provisioning on the operator API, per-tenant import from a single-site MongoDB, a migration Job instead of start-up screens, boot that waits for PostgreSQL, and a Kubernetes binding in nightscout-deploy.

On Kubernetes, one run at 3,000 tenants (evaluator K 6, realtime K 3) passed all six capacity gates. 70,103 of 70,103 accepted writes were stored, and clinical output stayed within 120 s in the steady window. Steady-window evaluator output p95 was 356 ms, and the socket frame p95 was 2.67 s. The weak spot is a planned rolling restart: a realtime slice of about 1,000 tenants took up to about 6 min to prime. Its socket viewers waited during that time, while HTTP stayed current. That is reported and accepted for now.

Still a draft, and not cut for review against `dev`. Design comments are welcome, especially on the write path (single writer, pending mark plus hint) and the evaluator's owner lock.
