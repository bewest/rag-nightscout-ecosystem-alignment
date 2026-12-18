# Tenancy topology plates

*Contributor reference to historical drawings. The [current write-to-follower diagram](../../../30-design/tenancy/runtime-topology.md#from-an-upload-to-a-follower) shows independent evaluation, socket updates and REST reads. Current placement is described in [Deployment bindings](../../../30-design/tenancy/deployment-bindings-and-public-names.md#what-a-kubernetes-binding-must-preserve).*

| Retained plate | Scope of the drawing |
|---|---|
| [One-host topology, SVG](accepted-one-host-topology.svg) · [PNG](accepted-one-host-topology.png) | **November 7 measurement reference.** The ed2 cold Compose/UI/restore and c23 native separate-role restart results have distinct source builds. The synthetic public origin used HTTP and Vault used TLS. [Operation-window acceptance records](../../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) |
| [Private internal API composition, SVG](current-internal-api-topology.svg) · [PNG](current-internal-api-topology.png) | **November 10 source reading.** The separate role-private listeners and operator plane describe the named integration sources. The earlier #8898 source `b70ad83f` still used separate contract listeners. [Internal-listener evidence](../../../../reports/tenancy/internal-listener-2026-11-10/README.md) · [Admin evidence](../../../../reports/tenancy/admin-lifecycle-2026-11-10/README.md) · [Earlier joined acceptance](../../../../reports/tenancy/m6b-join-2026-11-10/b70ad83f-acceptance/README.md) |
| [Fixed-roster network topology, SVG](proposed-fixed-roster-network-topology.svg) · [PNG](proposed-fixed-roster-network-topology.png) | **Historical proposal.** The plan assigned explicit participant endpoints to both REST replicas and pictured a direct maintenance call to each. [Captured expansion plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/selectable-endpoints-and-api-scaling-plan.md) · [Current generation fence, C6(5–6)](../../../30-design/tenancy/contracts.md#c6-isolation) |
| [Pgstream runtime topology, SVG](current-stream-runtime-topology.svg) · [PNG](current-stream-runtime-topology.png) | **November 16 source reading.** The XID cohorts, raw journal and delivery checkpoints described core `5e112547b31252ec428747c821d3cd1b3684ce2b`. [Archived communication guide](../pgstream-communication-2026-11-16.md) · [Integration report](../../../../reports/tenancy/pgstream-idiomatic-2026-11-14/README.md#streamlined-runtime-integration--2026-11-16) |

The [activity diagram](../../../30-design/tenancy/multitenancy-decisions.md#tenant-activity-states-diagram) shows the difference between pause and suspend. The [authority diagram](../../../30-design/tenancy/multitenancy-decisions.md#authority-split-diagram) identifies the root, owner and operator audiences. The [notification handoff](../../../30-design/tenancy/evaluator-realtime-communication.md#notification-intents-retries-and-alarm-handoff) describes the path for alarms.

Re-render from the repository root:

```bash
python3 tools/site/render_tenancy_topologies.py --png
python3 tools/site/render_tenancy_topologies.py --check
```

The [renderer](../../../../tools/site/render_tenancy_topologies.py) uses Python's
standard library for SVG and installed ImageMagick for PNG previews. These are
repo-native vector diagrams. Rendering does not run application services or
establish deployment acceptance.

`--check` is read-only and compares the deterministic SVGs against the renderer's
expected output. It does not assert PNG freshness or runtime correctness; render
with `--png` and visually inspect the previews after a figure change. Corrections to a retained plate update the renderer and its SVG/PNG pair together.
