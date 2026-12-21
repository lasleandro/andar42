// Interpolation parameters of every message that has them. Written by hand: keep it in step with the
// catalogs (messages.test.ts fails when a placeholder and this file disagree).
export type MessageValue = string | number
export type MessageParameters = {
  "home.status.reason.unknown": { "code": MessageValue }
  "auth.tenant.goTo": { "office": MessageValue }
  "admin.members.access": { "email": MessageValue }
  "admin.members.removeGrant": { "role": MessageValue }
  "admin.members.addGrantTo": { "email": MessageValue }
  "admin.invitations.revokeOf": { "email": MessageValue }
  "admin.invitations.validUntil": { "date": MessageValue }
  "admin.projects.newCarteiraIn": { "project": MessageValue }
  "admin.desks.name": { "desk": MessageValue }
  "admin.desks.template": { "name": MessageValue }
  "admin.desks.save": { "desk": MessageValue }
  "panel.queue.due": { "date": MessageValue }
  "panel.entry.openDocument": { "name": MessageValue }
  "panel.candidates.chooseCase": { "code": MessageValue }
  "panel.candidates.chosen": { "code": MessageValue }
  "panel.deadlines.term": { "term": MessageValue }
  "panel.deadlines.date": { "kind": MessageValue }
  "panel.deadlines.reason": { "kind": MessageValue }
  "panel.deadlines.revision": { "revision": MessageValue }
  "panel.draft.unsourced": { "fields": MessageValue }
  "panel.draft.revision": { "revision": MessageValue }
  "panel.office.tasks": { "count": MessageValue }
  "panel.office.late": { "count": MessageValue }
  "panel.office.more": { "count": MessageValue }
  "panel.office.stalled": { "count": MessageValue }
  "panel.office.run.failed": { "run": MessageValue }
  "panel.office.run.suspended": { "run": MessageValue }
  "panel.office.handoff": { "from": MessageValue; "to": MessageValue }
  "panel.health.problems": { "count": MessageValue }
  "panel.health.run": { "run": MessageValue }
  "panel.health.alert": { "code": MessageValue }
  "panel.health.effect": { "run": MessageValue; "capability": MessageValue }
  "panel.health.acts": { "role": MessageValue }
  "panel.flow.titleOf": { "flow": MessageValue; "version": MessageValue }
  "panel.flow.run": { "run": MessageValue; "status": MessageValue }
  "auth.consent.title": { "client": MessageValue }
  "auth.consent.tenant": { "tenant": MessageValue }
  "panel.office.team.at": { "desk": MessageValue }
  "avatar.option": { "part": MessageValue; "number": MessageValue }
  "panel.list.removeView": { "name": MessageValue }
  "panel.list.count": { "shown": MessageValue; "total": MessageValue }
  "panel.case.nextStep": { "task": MessageValue; "desk": MessageValue }
  "admin.trail.case": { "id": MessageValue }
  "admin.connectors.assistants": { "count": MessageValue }
  "panel.network.total": { "count": MessageValue }
  "panel.network.edge": { "from": MessageValue; "to": MessageValue; "count": MessageValue }
  "panel.network.edgeApproval": { "from": MessageValue; "to": MessageValue; "count": MessageValue }
  "panel.network.handoff": { "from": MessageValue; "to": MessageValue }
  "panel.network.byPerson": { "name": MessageValue }
  "panel.network.byAgent": { "name": MessageValue }
  "admin.platform.suspendOf": { "name": MessageValue }
  "admin.platform.resumeOf": { "name": MessageValue }
  "admin.roles.functions": { "project": MessageValue }
  "admin.roles.people": { "count": MessageValue }
  "admin.roles.tasks": { "count": MessageValue }
  "admin.roles.holders": { "count": MessageValue }
  "admin.roles.diagram": { "role": MessageValue }
  "admin.roles.atDesk": { "desk": MessageValue }
  "admin.roles.after": { "decision": MessageValue }
}

export const messageParameterNames = {
  "home.status.reason.unknown": ["code"],
  "admin.members.access": ["email"],
  "admin.members.removeGrant": ["role"],
  "admin.members.addGrantTo": ["email"],
  "admin.invitations.revokeOf": ["email"],
  "admin.invitations.validUntil": ["date"],
  "admin.projects.newCarteiraIn": ["project"],
  "admin.desks.name": ["desk"],
  "admin.desks.template": ["name"],
  "admin.desks.save": ["desk"],
  "panel.queue.due": ["date"],
  "panel.entry.openDocument": ["name"],
  "panel.candidates.chooseCase": ["code"],
  "panel.candidates.chosen": ["code"],
  "panel.deadlines.term": ["term"],
  "panel.deadlines.date": ["kind"],
  "panel.deadlines.reason": ["kind"],
  "panel.deadlines.revision": ["revision"],
  "panel.draft.unsourced": ["fields"],
  "panel.draft.revision": ["revision"],
  "panel.office.tasks": ["count"],
  "panel.office.late": ["count"],
  "panel.office.more": ["count"],
  "panel.office.stalled": ["count"],
  "panel.office.run.failed": ["run"],
  "panel.office.run.suspended": ["run"],
  "panel.office.handoff": ["from", "to"],
  "auth.tenant.goTo": ["office"],
  "panel.health.problems": ["count"],
  "panel.health.run": ["run"],
  "panel.health.alert": ["code"],
  "panel.health.effect": ["run", "capability"],
  "panel.health.acts": ["role"],
  "panel.flow.titleOf": ["flow", "version"],
  "panel.flow.run": ["run", "status"],
  "auth.consent.title": ["client"],
  "auth.consent.tenant": ["tenant"],
  "panel.office.team.at": ["desk"],
  "avatar.option": ["part", "number"],
  "panel.list.removeView": ["name"],
  "panel.list.count": ["shown", "total"],
  "panel.case.nextStep": ["task", "desk"],
  "admin.trail.case": ["id"],
  "admin.connectors.assistants": ["count"],
  "panel.network.total": ["count"],
  "panel.network.edge": ["from", "to", "count"],
  "panel.network.edgeApproval": ["from", "to", "count"],
  "panel.network.handoff": ["from", "to"],
  "panel.network.byPerson": ["name"],
  "panel.network.byAgent": ["name"],
  "admin.platform.suspendOf": ["name"],
  "admin.platform.resumeOf": ["name"],
  "admin.roles.functions": ["project"],
  "admin.roles.people": ["count"],
  "admin.roles.tasks": ["count"],
  "admin.roles.holders": ["count"],
  "admin.roles.diagram": ["role"],
  "admin.roles.atDesk": ["desk"],
  "admin.roles.after": ["decision"],
} as const
