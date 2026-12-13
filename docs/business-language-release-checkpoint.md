# Mandatory release checkpoint: business-language UX

Applies to every feature and release, across marketing and future business domains.

- Users must be able to complete their work without understanding the underlying technology. Communicate in the user's domain vocabulary only.
- Never expose agent names, model responses, tokens, API calls, stack traces, retry counts or orchestration jargon in ordinary user-facing screens, notifications, approvals, errors or reports. Keep technical diagnostics in a separate developer-only interface.
- Show actual business activity, completed deliverables, next steps, meaningful blockers and reliable completion estimates. Do not invent progress or clutter the screen with elapsed seconds or generic updates.
- Express monetary costs in USD, clearly distinguishing estimates, confirmed spend, remaining approved budget and proposed additional spend. Separate work costs from advertising or other external expenditure. If cost is unknown, say so; never imply zero cost without evidence.
- Continue within authorized scope and budget; pause before exceeding either. Approval requests must explain business purpose, expected benefit, estimated cost and maximum authorized additional expenditure. Never treat budget approval as permission for unrelated external actions.
- Explain failures by business impact, preserved work and actionable choices.

## Release acceptance checks

- [ ] Nontechnical user can complete the workflow without knowing the implementation.
- [ ] All visible labels, messages, approvals, notifications, exports and errors use domain language.
- [ ] Progress is grounded in actual work and meaningful milestones.
- [ ] Costs and approvals use dollars, with estimates and actuals distinguished.
- [ ] Budget limits are enforced; unknown costs cannot silently bypass them.
- [ ] Technical diagnostics are isolated from ordinary user experience.

A release fails this checkpoint if any applicable check fails. This document defines requirements; implementation and automated verification are pending.
