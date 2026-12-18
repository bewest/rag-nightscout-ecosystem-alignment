# Multitenant draft PR handoff

The CRM branch is ready to publish as a **draft for review of the bounded slices**, not as a claim that M1–M3 production acceptance is complete.

| Item | Value |
|---|---|
| CRM worktree | `externals/work/crm-multitenant-20261102` |
| Branch | `workspace/multitenant-20261102` |
| Base | `official/dev` (`61eb3733`) |
| Proposed head | `a19b549c` |
| Target | `nightscout/cgm-remote-monitor:dev` |
| Push remote | `bewest` (`bewest/cgm-remote-monitor`) |
| PR title | `Add dormant PostgreSQL and tenant-control-plane slices` |
| PR body | [`multitenant-draft-pr-body-2026-11-02.md`](multitenant-draft-pr-body-2026-11-02.md) |

The branch contains 23 commits and 69 changed files relative to `official/dev`. It has a local, uncommitted modification to `tests/dependency-overrides.test.js`; that change is **not included** in the proposed PR head. Review it separately; do not stage it as part of this publication.

## Publish commands

No push or PR creation has been performed. After reviewing the branch and confirming the local worktree change is intentionally excluded, run:

```bash
cd /home/bewest/src/rag-nightscout-ecosystem-alignment/externals/work/crm-multitenant-20261102
git status --short --branch
git diff --check official/dev...HEAD
git log --oneline --reverse official/dev..HEAD
git push -u bewest workspace/multitenant-20261102
gh pr create \
  --repo nightscout/cgm-remote-monitor \
  --base dev \
  --head bewest:workspace/multitenant-20261102 \
  --draft \
  --title "Add dormant PostgreSQL and tenant-control-plane slices" \
  --body-file /home/bewest/src/rag-nightscout-ecosystem-alignment/docs/archive/tenancy/multitenant-draft-pr-body-2026-11-02.md
```

The acceptance boundary and remaining M1/M2/M3 gates are recorded in the [delivery dashboard](multitenant-delivery-dashboard-2026-11-10.md) and [roadmap](multitenant-delivery-roadmap-2026-11-02.md#m1-m2-code-slices-and-acceptance-2026-11-02).
