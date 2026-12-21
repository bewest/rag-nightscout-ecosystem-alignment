# Deployment scenarios and rig testing

*Contributor-facing living policy for multitenant experiments and rig tests: which experiment answers which question,
how concurrent experiments run, and where a restriction comes from. Packaging and run commands live in
`nightscout-deploy`; current claims live in the [work queue](../../../queue/work-queue.yaml) and the
[execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md). This document implements the documentation scope of MT-DOC-DEPLOY.*

## Choose the experiment

| Scenario | Purpose | Boundary |
|---|---|---|
| Existing single-tenant installation | Compatibility baseline for a selected rig/client | Existing MongoDB deployment and client configuration; `nightscout single` remains the default. |
| One-host synthetic Compose instance | Exercise separate services, browser/API/socket paths and tenant-local restore | The `nightscout-deploy` Compose binding with synthetic tenants and locally generated credentials. The November ed2 reference and its [cold functional acceptance](../../../reports/tenancy/operation-window-acceptance-2026-11-07/ed2-cold-accepted.json) are [archived](../../archive/tenancy/ed2-compose-runbook-2026-11-07.md); real-client, capacity and production admission have separate gates. |
| Headless client lab | Compare pinned clients against the admitted API surface | Follow the [binary client lab](../../../tools/lab/m4-client-binaries/README.md); its evidence does not establish every mobile device or every new source head. |
| Physical mobile or pump/CGM rig | Verify the chosen client, network path, upload/history and reconnect behavior | A separately recorded experiment using synthetic input. Device execution is not implied by source-pattern replay. |
| Nominal Kubernetes workload | Measure accepted writes, clinical completion, viewer delivery and restart behavior under the selected placement | [Candidate 5 discovery](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#candidate-5-qualification-and-nominal-discovery) identifies the fixture, measured point and admission limits. Failover and operator recovery require separate evidence. |

Every multitenant serving role runs the stock core image; the Compose and Kubernetes bindings, the edge and a tooling
image built from the stock image live in the sibling repository `nightscout-deploy`
([C7(12) serving image](contracts.md#c7-12-serving-image),
[deployment-plan contract](multitenancy-decisions.md#deployment-plan-contract)), and core keeps only the fixture its
own tests boot. Run current packaging from `nightscout-deploy`. The [service-process
decision](multitenancy-decisions.md#restore-service-processes) owns the deployment requirement. The [Kubernetes
binding](multitenancy-decisions.md#tanka-binding-parallel) uses Jsonnet in the deployment repository.

The [binding and public-name contract](deployment-bindings-and-public-names.md)
maps ordinary Kubernetes resources onto these logical roles without assuming
multi-host membership or a particular Ingress controller. Its candidate resource
layout and access-policy extensions need their own acceptance.

## Concurrent experiments and acceptance

Agents may run isolated synthetic branch experiments before the branch has full
acceptance, alongside implementation and other experiments. The maintainer's
[experiment decision](multitenancy-decisions.md#concurrent-branch-experiments)
governs this workflow. Acceptance qualifies a selected candidate and its claims;
it is not a prerequisite for discovering that candidate's faults.

| Run purpose | Execution prerequisites | Result boundary |
|---|---|---|
| Branch experiment or diagnosis | Identified source/image/instrument, synthetic input, owned resources, finite limits and focused checks for the changed path | Record failures, partial observations and unknown metrics independently. No capacity or release acceptance. |
| Performance comparison | Experiment prerequisites plus matched workload and declared host contention | Compare only compatible observations. Record setup, steady traffic, recovery and observer cost separately. |
| Candidate acceptance | Frozen coherent source/configuration plus applicable full, browser, clinical, isolation and recovery checks | Promote only the criteria actually measured on that candidate. |

Identify the exact harness used for the scenario. The [nominal candidate record](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#candidate-5-qualification-and-nominal-discovery) names the writer-driven controller and its retained evidence. The earlier [pgstream discovery entry](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#update--concurrent-branch-experiments-and-runner-reuse-2026-11-15) documents the November 15 instrument.

Give each concurrent lane its own worktree, project identity, database/state,
ports, networks and cleanup custody. Record contention on shared hosts. Reserve
a quiet host for a comparison that needs one; do not impose a global quiet-host
lock on diagnostics. Do not stop peer resources. Reuse immutable images and
qualified unchanged dependencies. Keep an active run on its original helper;
a new branch or helper version must not reset that run.

Within existing resource and spending authority, changing tenant count, rate or
duration needs a configuration change and applicable input checks, not another
human approval or full application campaign. Run the actual generated probe on
a tiny fixture before expensive seeding when its generator or remote environment
changes. Record focused controls on changed code; reuse unchanged evidence with
its original source attribution. Missing optional instrumentation, slow startup,
HTTP errors and expected saturation are findings, not automatic bans on collecting
other bounded observations. A missing essential oracle leaves the dependent claim
unmeasured. An intended outage or refusal stays confined to synthetic owned resources.

Stop for lost resource ownership, breached budget/deadline, credential exposure,
cross-tenant effects or a source mismatch that prevents identifying the experiment.
Preserve raw outputs and any valid observations even when a run stops. Never
convert a failed correctness check into accepted capacity. Keep independent
experiments running when one lane fails. Reusing a seeded fixture requires its
runtime owner's custody and finite deadline; record its existing history and use
new output metadata rather than overwriting a capture.

Remote provisioning has an additional tool-permission boundary. A source receipt
does not change Codex permissions. If automatic review rejects provisioning or
cleanup, retain the denial and resolve the supported approval path with the user;
do not cycle through new launch scripts or executors. A remote diagnostic must
qualify its own transport/environment, without repeating unrelated application
acceptance. Start with the smallest useful remote point and reuse that qualified
path for larger authorized configurations.

The maintainer has authorized routine private diagnostic image publication and
pulls at negligible cost, including the roughly $0.00067 storage example. Reuse
that [standing authority](multitenancy-decisions.md#routine-diagnostic-image-delivery)
for ordinary testing and repair images; do not request approval for each digest.
Keep source/image identity, measured transfer/storage, cache custody and cleanup
in the existing run record. This removes repeated image-delivery approval from
the experiment path.

### Application requirements and environment capabilities

Application correctness requires tenant/current authority and restore fences,
a durable recoverable receipt before acknowledgement, coherent cohorts, separate
accepted and clinically completed positions, actual due work, correct stock-client
output, and durable recovery. A passing reference deployment provides evidence
for those requirements within its measured source, workload and environment.

Single-host placement, one API in a discovery profile, a Unix Docker daemon,
Vault, a particular PostgreSQL image and selected quotas are properties of the
current instrument or reference deployment. They constrain tests that use them;
they are not universal application semantics. A parameter does not admit a new
topology. An unavailable provider, browser, HA rig or optional metric leaves the
dependent claim UNMEASURED while other bounded diagnosis may continue. Required
source, authority, isolation, receipt and clinical checks remain in force.

The [runner configuration contract](../../../tools/mt-bench/m7-joined/RUNNER.md#resolve-once-for-local-and-remote-discovery)
separates run purpose, source acceptance evidence and execution limits. Its
version-2 diagnostic receipts admit truthful PENDING or PASS source status without
capacity/release promotion. Legacy captures keep their original attribution.
Reuse unchanged module/source evidence with its identity and limits. Qualify a
changed remote transport with a small actual remote probe; do not repeat unrelated
application acceptance solely for a helper, configuration or environment change.

### Configurable limits and restrictions

Multitenant has no production deployment yet. Experiments establish
which configurations work. A reference profile, a measured workload and a future
production acceptance criterion have different scopes. Neither an unmeasured size
nor an unaccepted production profile is a reason to prohibit an otherwise identified,
owned, finite synthetic experiment.

| Restriction source | What it protects | How to vary an experiment |
|---|---|---|
| Application correctness | Tenant authority/isolation, durable receipts, clinical output, restore fences and recovery | Preserve the requirement. A deliberately broken synthetic control records failure; it cannot grant the dependent correctness or capacity claim. |
| Instrument capability | An implemented protocol, role roster, probe format or topology | Explain the unsupported path and extend it with focused controls. A one-Pod socket cohort does not establish a universal one-replica application limit. |
| Reference default | Example tenant/viewer/rate values, per-role sizing, nginx sizing or phase durations | Override through configuration within the implemented contract. A new size does not require a new profile name, image allowlist or population-specific wrapper. |
| Environment allocation | Actual local resources or Kubernetes placement, requests, quotas and phase peaks | Record local available memory at entry. Submit typical requests on Kubernetes and record actual placement or a scheduling event. See [scheduler decision](multitenancy-decisions.md#requests-typical-scheduler-decides). |
| Actual authority | Owned resources, approved spending/publication scope and finite cleanup custody | Stay within the existing authority. A configuration or diagnostic receipt does not enlarge it. Do not infer another approval requirement merely from a changed parameter. |
| Candidate acceptance | Promotion of a coherent source/configuration and its measured claims | Run the applicable acceptance once on the selected candidate after focused repair. Pending acceptance does not block independent discovery. |

Tenant count, offered rate, viewers and resource/phase budgets belong in the run
configuration. Setup, startup, ordinary traffic, drain and cleanup have separate
finite windows. Size them to the experiment; a small rig's timeout is not a product
deadline. An explicitly selected allocation replaces reference CPU/memory limits
when preparing a fresh fixture. Read back actual limits and identities after
application. Keep reference defaults and entered fixtures unchanged.

Use one resolved workload across local and Kubernetes paths. Record the placement
observed by the Kubernetes scheduler and the actual requests issued by the driver.
If a transport cannot execute a requested value, report the exact field, supported
path and extension needed before seeding. Do not silently downsize or rewrite the
request. Missing optional observations stay unknown; preserve independent useful
observations and the exact failure that limits each claim.

Preflight should show requested and effective values, their origin, affected phase
and configuration field. Reuse the existing runner's projection and validators.
For a standard comparison, reuse the seed, record each observation separately and
report the spread across the three repeats. Compare tenant populations at the
same aggregate offer and viewer count. For a rate sweep on a fixed population,
return to the initial rate to see whether the starting performance returns.
Report target, issued and achieved rates by operation alongside the product
verdict. The [repeat decision](multitenancy-decisions.md#repeated-standard-point)
sets the standard measurement window. The
[runner guide](../../../tools/mt-bench/m7-joined/RUNNER.md#finite-experiment-batches)
owns commands and accounting limits. Run catalogs and comparisons can consume the
same resolved values; they need no new executor or mandatory observability platform.

When adding a numerical bound, explain its source and override or implementation
extension in the existing contract. Keep representation/protocol limits where they
are required. Do not turn a conservative example into another hard-coded ceiling.
This explanation belongs with the configuration or capability change; it adds no
approval gate, separate reporting document or prerequisite for ongoing experiments.

## Deployment choices and fault domains

Tenancy, datastore, execution profile, process placement and host topology are independent choices. The supported
profiles are resident `single` on MongoDB and the multitenant roles on PostgreSQL with RLS; a storage port makes
another combination researchable, not supported. More processes improve operational separation, while a shared host,
PostgreSQL primary, Vault or edge can still fail every tenant that uses it: RLS isolates rows, not database uptime or
resource exhaustion. A container is packaging, not a tenant boundary. A tenant-local restore narrows the recovery
mechanism; production admission additionally needs the [production criteria](production-critical-path.md) on the
selected deployment.

The November one-host Compose runbook on core `deploy/` at `151de0248` (reference topology, disposable instance,
client connection, restore and failure scenarios, credential and recovery boundaries, stop and report) is
[archived](../../archive/tenancy/ed2-compose-runbook-2026-11-07.md).
