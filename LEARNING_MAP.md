# Agentic application learning map

2026-12-13 — reusable engineering checklist for future applications, independent of marketing. This is a requirements and lessons register, not a claim that all features work.

| Observation | Reusable rule | Acceptance check | Status |
|---|---|---|---|
| Connection failures were opaque | Provide a preflight connection test and editable model settings | Valid credentials succeed; invalid credentials give actionable redacted errors | Basic test exercised; negative tests pending |
| Invalid task dependencies stopped planning | Validate plans and feed precise errors back into bounded repair | Invalid plans never execute; repair or safe stop | Committed; live verification pending |
| Execute remains clickable | Disable duplicate submissions and enforce a single active run | Repeated clicks cannot launch another run; controls recover on failure | Pending |
| Technical spinner hides progress | Use business language, actual stage events, completed/current/pending work and heartbeat about every 30 seconds | Slow calls show waiting honestly, never fabricated progress | Pending |
| Duration is unknown | Show elapsed time, estimated range and revised ETA based on measured runs | Estimates disclose uncertainty; deadlines preserve partial results | Pending |
| Long waits disengage users | Aim for useful 5–10 minute milestones, with meaningful business decisions and approval gates | Users can review intermediate outputs, pause and resume without losing work | Pending; interval is a hypothesis |
| Long jobs need different interaction | Offer interactive or scheduled/unattended runs, with completion or intervention notifications | Durable checkpoints and explicit authorization; no unattended sensitive actions | Pending |
| Provider limits and costs are opaque | Track requests, tokens, quota where available, costs, retries and delays; enforce budgets | Rate limits and budget exhaustion produce clear safe outcomes | Pending |
| Model availability varies | Support free, paid and compatible local/cloud endpoints without circumventing provider limits | Connection tests and model-specific capabilities verified | Basic selection exists; broader verification pending |
| Prototype success is not reliability | Test planning, tool use, reflection, multi-agent coordination and failure recovery on representative cases | Regression tests and live evaluation evidence before declaring readiness | Pending |

## Reuse process
At the start of every new application, review this map and turn applicable rules into acceptance tests. For every new defect, record observation, root cause (or hypothesis), generalizable rule, fix, test evidence and status. Keep project-specific fixes separate from reusable principles. Promote verified patterns into shared components or starter templates; do not treat pending requirements as implemented.
