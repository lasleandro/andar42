// Interpolation parameters of every message that has them. Written by hand: keep it in step with the
// catalogs (messages.test.ts fails when a placeholder and this file disagree).
export type MessageValue = string | number
export type MessageParameters = {
  "home.status.reason.unknown": { "code": MessageValue }
  "offices.openOf": { "office": MessageValue }
  "offices.administerOf": { "office": MessageValue }
  "offices.confirmSuspend": { "office": MessageValue }
  "offices.confirmResume": { "office": MessageValue }
  "admin.members.access": { "email": MessageValue }
  "admin.members.removeGrant": { "role": MessageValue }
  "admin.members.addGrantTo": { "email": MessageValue }
  "admin.invitations.revokeOf": { "email": MessageValue }
  "admin.invitations.validUntil": { "date": MessageValue }
  "admin.projects.newCarteiraIn": { "project": MessageValue }
  "admin.projects.version": { "version": MessageValue }
  "admin.projects.missing": { "kinds": MessageValue }
  "admin.builder.canvas": { "flow": MessageValue }
  "admin.builder.problems": { "count": MessageValue }
  "admin.builder.inspector": { "node": MessageValue }
  "admin.builder.removeCondition": { "n": MessageValue }
  "admin.builder.removeComparison": { "n": MessageValue }
  "admin.builder.libraryFlow": { "flow": MessageValue; "library": MessageValue; "version": MessageValue }
  "admin.projects.automation.title": { "project": MessageValue }
  "admin.projects.automation.counts": { "rule": MessageValue; "person": MessageValue; "corrected": MessageValue }
  "admin.projects.models.title": { "project": MessageValue }
  "admin.projects.models.default": { "model": MessageValue }
  "admin.projects.models.spent": { "step": MessageValue; "model": MessageValue; "calls": MessageValue; "input": MessageValue; "output": MessageValue }
  "admin.model.checkOf": { "model": MessageValue }
  "admin.model.removeOf": { "model": MessageValue }
  "admin.builder.condition": { "n": MessageValue }
  "admin.builder.field.ref": { "n": MessageValue }
  "admin.builder.runStatus": { "status": MessageValue; "outcome": MessageValue }
  "admin.builder.filesChanged": { "files": MessageValue }
  "admin.builder.refused": { "details": MessageValue }
  "admin.builder.published": { "version": MessageValue }
  "admin.builder.draftOf": { "version": MessageValue }
  "admin.builder.revision": { "revision": MessageValue }
  "admin.builder.addingAfter": { "node": MessageValue; "exit": MessageValue }
  "admin.builder.exitGoesTo": { "exit": MessageValue }
  "admin.builder.addAfterExit": { "exit": MessageValue }
  "admin.builder.insertOn": { "exit": MessageValue }
  "admin.builder.removeLink": { "exit": MessageValue }
  "admin.builder.form.removeOf": { "name": MessageValue }
  "admin.builder.form.knownRoles": { "roles": MessageValue }
  "admin.builder.form.transitionsFrom": { "state": MessageValue }
  "admin.builder.form.sample": { "phrase": MessageValue }
  "admin.builder.form.missingWords": { "keys": MessageValue }
  "admin.builder.form.flowWords": { "flow": MessageValue }
  "admin.builder.form.typeWords": { "type": MessageValue }
  "admin.builder.form.removeRow": { "n": MessageValue }
  "panel.draft.save": { "noun": MessageValue }
  "panel.event.draft.prepared": { "noun": MessageValue }
  "panel.event.draft.written": { "noun": MessageValue }
  "panel.event.draft.linked": { "noun": MessageValue }
  "panel.case.noDraft": { "noun": MessageValue }
  "admin.builder.removedNodes": { "nodes": MessageValue }
  "admin.builder.changeCounts": { "added": MessageValue; "removed": MessageValue; "changed": MessageValue; "routes": MessageValue; "words": MessageValue }
  "admin.builder.tasksHint": { "tasks": MessageValue }
  "admin.builder.settings.missingFor": { "steps": MessageValue }
  "admin.builder.settings.readBy": { "steps": MessageValue }
  "admin.builder.settings.identity": { "key": MessageValue; "version": MessageValue }
  "admin.builder.settings.addSection": { "section": MessageValue }
  "admin.templates.draft": { "version": MessageValue }
  "admin.templates.openDraft": { "version": MessageValue }
  "admin.templates.newDraft": { "version": MessageValue }
  "admin.templates.onlyFor": { "name": MessageValue }
  "admin.installations.upgradeTo": { "version": MessageValue }
  "admin.installations.withdrawOf": { "name": MessageValue }
  "admin.installations.typeTenant": { "name": MessageValue }
  "admin.installations.confirm.install": { "template": MessageValue; "version": MessageValue; "name": MessageValue }
  "admin.installations.confirm.upgrade": { "name": MessageValue; "version": MessageValue }
  "admin.installations.confirm.undo": { "name": MessageValue }
  "admin.installations.confirm.withdraw": { "name": MessageValue }
  "admin.labels.field": { "word": MessageValue }
  "admin.labels.reset": { "word": MessageValue }
  "admin.labels.preview.decided": { "term": MessageValue }
  "admin.labels.preview.tasks": { "name": MessageValue }
  "panel.queue.due": { "date": MessageValue }
  "panel.list.capped": { "count": MessageValue }
  "panel.board.shown": { "shown": MessageValue; "total": MessageValue }
  "panel.entry.openDocument": { "name": MessageValue }
  "panel.candidates.chooseCase": { "code": MessageValue }
  "panel.candidates.chosen": { "code": MessageValue }
  "panel.deadlines.term": { "term": MessageValue }
  "panel.deadlines.date": { "kind": MessageValue }
  "panel.deadlines.reason": { "kind": MessageValue }
  "panel.deadlines.revision": { "revision": MessageValue }
  "panel.objects.page": { "page": MessageValue }
  "panel.draft.unsourced": { "fields": MessageValue }
  "panel.draft.revision": { "revision": MessageValue }
  "panel.office.tasks": { "count": MessageValue }
  "panel.office.late": { "count": MessageValue }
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
  "auth.consent.builder.title": { "client": MessageValue }
  "auth.consent.tenant": { "tenant": MessageValue }
  "panel.office.team.at": { "desk": MessageValue }
  "avatar.option": { "part": MessageValue; "number": MessageValue }
  "panel.list.removeView": { "name": MessageValue }
  "panel.list.count": { "shown": MessageValue; "total": MessageValue }
  "panel.case.nextStep": { "task": MessageValue; "desk": MessageValue }
  "admin.trail.case": { "id": MessageValue }
  "admin.connectors.assistants": { "count": MessageValue }
  "panel.network.handoff": { "from": MessageValue; "to": MessageValue }
  "panel.network.byPerson": { "name": MessageValue }
  "panel.network.byAgent": { "name": MessageValue }
  "panel.network.actions": { "count": MessageValue }
  "panel.network.queue": { "count": MessageValue }
  "panel.network.group": { "count": MessageValue }
  "panel.network.task.decided": { "count": MessageValue }
  "panel.network.task.open": { "count": MessageValue }
  "panel.network.task.more": { "title": MessageValue; "count": MessageValue }
  "panel.network.touch.count": { "verb": MessageValue; "count": MessageValue }
  "panel.network.touch.failed": { "count": MessageValue }
  "panel.network.handoffCount": { "count": MessageValue }
  "panel.network.hidden": { "count": MessageValue }
  "panel.network.place": { "system": MessageValue; "place": MessageValue }
  "panel.network.words.task": { "person": MessageValue; "title": MessageValue; "summary": MessageValue }
  "panel.network.words.write": { "place": MessageValue; "count": MessageValue }
  "panel.network.words.read": { "place": MessageValue; "count": MessageValue }
  "panel.network.words.failed": { "text": MessageValue; "count": MessageValue }
  "panel.network.words.arrival": { "place": MessageValue; "count": MessageValue }
  "panel.network.words.queue": { "count": MessageValue }
  "panel.network.words.handoff": { "count": MessageValue; "to": MessageValue }
  "panel.network.words.handoffApproval": { "count": MessageValue; "to": MessageValue }
  "panel.network.panel.label": { "name": MessageValue }
  "panel.network.panel.open": { "count": MessageValue }
  "panel.network.panel.queue": { "count": MessageValue }
  "panel.network.panel.count": { "text": MessageValue; "count": MessageValue }
  "panel.network.following": { "code": MessageValue }
  "admin.roles.functions": { "project": MessageValue }
  "admin.roles.people": { "count": MessageValue }
  "admin.roles.tasks": { "count": MessageValue }
  "admin.roles.holders": { "count": MessageValue }
  "admin.roles.diagram": { "role": MessageValue }
  "admin.roles.atDesk": { "desk": MessageValue }
  "admin.roles.after": { "decision": MessageValue }
  "panel.office.seat.person": { "name": MessageValue; "station": MessageValue }
  "panel.office.seat.agent": { "name": MessageValue; "kind": MessageValue; "station": MessageValue }
  "panel.office.seat.station": { "station": MessageValue }
  "panel.office.seat.openDesk": { "desk": MessageValue }
  "panel.office.move.what": { "name": MessageValue; "from": MessageValue; "to": MessageValue; "project": MessageValue }
  "panel.office.move.after": { "from": MessageValue; "to": MessageValue; "name": MessageValue }
  "panel.office.move.carteira": { "name": MessageValue }
  "panel.office.move.separation": { "name": MessageValue; "other": MessageValue; "to": MessageValue }
  "panel.office.move.lastPerson": { "from": MessageValue }
  "panel.office.move.already": { "name": MessageValue; "to": MessageValue }
  "panel.office.move.done": { "name": MessageValue; "to": MessageValue }
  "admin.platform.removeOperator": { "email": MessageValue }
  "admin.teamProfile.entry": { "list": MessageValue; "position": MessageValue }
  "admin.teamProfile.remove": { "name": MessageValue }
  "admin.teamProfile.add": { "list": MessageValue }
  "admin.profile.profession": { "name": MessageValue }
  "admin.profile.seniority": { "name": MessageValue }
  "admin.desks.agent": { "name": MessageValue }
  "panel.events.new": { "count": MessageValue }
  "panel.events.sentence.phrase": { "actor": MessageValue; "phrase": MessageValue }
  "panel.events.sentence.received": { "term": MessageValue; "actor": MessageValue }
  "panel.events.sentence.routed": { "actor": MessageValue; "task": MessageValue; "to": MessageValue }
  "panel.events.sentence.assigned": { "task": MessageValue; "to": MessageValue; "reason": MessageValue }
  "panel.events.sentence.assignedBy": { "actor": MessageValue; "task": MessageValue; "to": MessageValue }
  "panel.events.sentence.taken": { "actor": MessageValue; "task": MessageValue }
  "panel.events.sentence.reassigned": { "actor": MessageValue; "task": MessageValue; "to": MessageValue }
  "panel.events.sentence.released": { "task": MessageValue; "to": MessageValue }
  "panel.events.sentence.decided": { "actor": MessageValue; "task": MessageValue; "decision": MessageValue }
  "panel.events.sentence.escalated": { "actor": MessageValue; "to": MessageValue }
  "panel.events.sentence.generic": { "actor": MessageValue; "verb": MessageValue; "object": MessageValue }
  "panel.assign.with": { "name": MessageValue }
  "panel.assign.otherPerson": { "name": MessageValue }
  "panel.office.room.nearSeat": { "name": MessageValue }
  "panel.office.encounter.label": { "name": MessageValue }
  "panel.inbox.buttonUnread": { "count": MessageValue }
  "panel.inbox.arrived": { "count": MessageValue }
  "panel.inbox.atDesk": { "agent": MessageValue }
  "panel.inbox.compose.title": { "name": MessageValue }
  "panel.inbox.compose.forDesk": { "agent": MessageValue; "station": MessageValue }
  "panel.inbox.compose.count": { "count": MessageValue; "max": MessageValue }
  "panel.inbox.compose.sent": { "name": MessageValue }
  "panel.inbox.compose.forPerson": { "name": MessageValue }
  "panel.office.activity.noTasks": { "name": MessageValue }
  "panel.office.activity.desk": { "desk": MessageValue; "tasks": MessageValue; "stalled": MessageValue }
  "panel.office.area.open": { "station": MessageValue }
  "panel.office.area.lead": { "station": MessageValue }
  "panel.office.area.empty": { "station": MessageValue }
  "panel.office.area.more": { "count": MessageValue }
  "reports.updated": { "time": MessageValue }
  "reports.tile.open": { "title": MessageValue }
  "reports.hours": { "hours": MessageValue }
  "reports.coverage.deadline_not_yet_due": { "count": MessageValue }
  "reports.coverage.deadline_revised": { "count": MessageValue }
  "reports.coverage.project_without_binding": { "count": MessageValue }
  "reports.coverage.case_without_arrival": { "count": MessageValue }
  "reports.coverage.task_without_assignment": { "count": MessageValue }
  "reports.team.open": { "name": MessageValue }
  "reports.items.title": { "title": MessageValue }
  "reports.items.count": { "shown": MessageValue; "total": MessageValue }
  "admin.assistants.peopleCount": { "count": MessageValue }
  "admin.assistants.allowSwitch": { "assistant": MessageValue }
  "admin.assistants.ack.title": { "assistant": MessageValue }
  "admin.assistants.ack.text": { "assistant": MessageValue }
  "admin.assistants.panel.intro": { "assistant": MessageValue }
  "admin.assistants.panel.leaves": { "assistant": MessageValue }
  "admin.assistants.panel.people": { "count": MessageValue }
  "admin.assistants.panel.since": { "date": MessageValue }
  "admin.assistants.panel.setupPlatform": { "assistant": MessageValue }
  "admin.assistants.panel.open": { "assistant": MessageValue }
  "auth.copy.label": { "label": MessageValue }
  "auth.connected.where": { "date": MessageValue; "tenant": MessageValue }
  "auth.connected.open": { "client": MessageValue }
  "panel.health.summary.daily": { "day": MessageValue }
  "panel.health.summary.weekly": { "day": MessageValue }
  "admin.connectors.mcpTools": { "enabled": MessageValue; "total": MessageValue }
  "admin.assistants.tools": { "enabled": MessageValue; "total": MessageValue }
  "admin.mcpTools.count": { "enabled": MessageValue; "total": MessageValue }
  "admin.mcpTools.who": { "action": MessageValue; "roles": MessageValue }
  "admin.mcpTools.switch": { "tool": MessageValue }
  "admin.platform.assistants.editOf": { "name": MessageValue }
  "admin.platform.assistants.confirmOfficesOff": { "offices": MessageValue; "connections": MessageValue; "name": MessageValue }
  "admin.platform.assistants.reach": { "offices": MessageValue; "connections": MessageValue }
  "admin.platform.assistants.redirectsOf": { "name": MessageValue }
  "admin.platform.assistants.confirmName": { "name": MessageValue }
  "admin.platform.assistants.setupOf": { "name": MessageValue }
  "admin.platform.assistants.disableOf": { "name": MessageValue }
  "admin.platform.assistants.enableOf": { "name": MessageValue }
  "admin.platform.assistants.disableInUse": { "offices": MessageValue; "connections": MessageValue }
  "admin.platform.assistants.notice": { "name": MessageValue; "who": MessageValue; "when": MessageValue; "added": MessageValue; "removed": MessageValue }
}

export const messageParameterNames = {
  "home.status.reason.unknown": ["code"],
  "admin.members.access": ["email"],
  "admin.members.removeGrant": ["role"],
  "admin.members.addGrantTo": ["email"],
  "admin.invitations.revokeOf": ["email"],
  "admin.invitations.validUntil": ["date"],
  "admin.projects.newCarteiraIn": ["project"],
  "admin.projects.version": ["version"],
  "admin.projects.missing": ["kinds"],
  "admin.builder.canvas": ["flow"],
  "admin.builder.settings.missingFor": ["steps"],
  "admin.builder.settings.readBy": ["steps"],
  "admin.builder.settings.identity": ["key", "version"],
  "admin.builder.settings.addSection": ["section"],
  "admin.builder.problems": ["count"],
  "admin.builder.inspector": ["node"],
  "admin.builder.removeCondition": ["n"],
  "admin.builder.removeComparison": ["n"],
  "admin.builder.libraryFlow": ["flow", "library", "version"],
  "admin.projects.automation.title": ["project"],
  "admin.projects.automation.counts": ["rule", "person", "corrected"],
  "admin.projects.models.title": ["project"],
  "admin.projects.models.default": ["model"],
  "admin.projects.models.spent": ["step", "model", "calls", "input", "output"],
  "admin.model.checkOf": ["model"],
  "admin.model.removeOf": ["model"],
  "admin.builder.condition": ["n"],
  "admin.builder.field.ref": ["n"],
  "admin.builder.runStatus": ["status", "outcome"],
  "admin.builder.filesChanged": ["files"],
  "admin.builder.refused": ["details"],
  "admin.builder.published": ["version"],
  "admin.builder.draftOf": ["version"],
  "admin.builder.revision": ["revision"],
  "admin.builder.addingAfter": ["node", "exit"],
  "admin.builder.exitGoesTo": ["exit"],
  "admin.builder.addAfterExit": ["exit"],
  "admin.builder.insertOn": ["exit"],
  "admin.builder.removeLink": ["exit"],
  "admin.builder.form.removeOf": ["name"],
  "admin.builder.form.knownRoles": ["roles"],
  "admin.builder.form.transitionsFrom": ["state"],
  "admin.builder.form.sample": ["phrase"],
  "admin.builder.form.missingWords": ["keys"],
  "admin.builder.form.flowWords": ["flow"],
  "admin.builder.form.typeWords": ["type"],
  "admin.builder.form.removeRow": ["n"],
  "panel.draft.save": ["noun"],
  "panel.event.draft.prepared": ["noun"],
  "panel.event.draft.written": ["noun"],
  "panel.event.draft.linked": ["noun"],
  "panel.case.noDraft": ["noun"],
  "admin.builder.removedNodes": ["nodes"],
  "admin.builder.changeCounts": ["added", "removed", "changed", "routes", "words"],
  "admin.builder.tasksHint": ["tasks"],
  "admin.templates.draft": ["version"],
  "admin.templates.openDraft": ["version"],
  "admin.templates.newDraft": ["version"],
  "admin.templates.onlyFor": ["name"],
  "admin.installations.upgradeTo": ["version"],
  "admin.installations.withdrawOf": ["name"],
  "admin.installations.typeTenant": ["name"],
  "admin.installations.confirm.install": ["template", "version", "name"],
  "admin.installations.confirm.upgrade": ["name", "version"],
  "admin.installations.confirm.undo": ["name"],
  "admin.installations.confirm.withdraw": ["name"],
  "admin.labels.field": ["word"],
  "admin.labels.reset": ["word"],
  "admin.labels.preview.decided": ["term"],
  "admin.labels.preview.tasks": ["name"],
  "panel.queue.due": ["date"],
  "panel.list.capped": ["count"],
  "panel.board.shown": ["shown", "total"],
  "panel.entry.openDocument": ["name"],
  "panel.candidates.chooseCase": ["code"],
  "panel.candidates.chosen": ["code"],
  "panel.deadlines.term": ["term"],
  "panel.deadlines.date": ["kind"],
  "panel.deadlines.reason": ["kind"],
  "panel.deadlines.revision": ["revision"],
  "panel.objects.page": ["page"],
  "panel.draft.unsourced": ["fields"],
  "panel.draft.revision": ["revision"],
  "panel.office.tasks": ["count"],
  "panel.office.late": ["count"],
  "panel.office.stalled": ["count"],
  "panel.office.run.failed": ["run"],
  "panel.office.run.suspended": ["run"],
  "panel.office.handoff": ["from", "to"],
  "offices.openOf": ["office"],
  "offices.administerOf": ["office"],
  "offices.confirmSuspend": ["office"],
  "offices.confirmResume": ["office"],
  "panel.health.problems": ["count"],
  "panel.health.run": ["run"],
  "panel.health.alert": ["code"],
  "panel.health.effect": ["run", "capability"],
  "panel.health.acts": ["role"],
  "panel.flow.titleOf": ["flow", "version"],
  "panel.flow.run": ["run", "status"],
  "auth.consent.title": ["client"],
  "auth.consent.builder.title": ["client"],
  "auth.consent.tenant": ["tenant"],
  "panel.office.team.at": ["desk"],
  "avatar.option": ["part", "number"],
  "panel.list.removeView": ["name"],
  "panel.list.count": ["shown", "total"],
  "panel.case.nextStep": ["task", "desk"],
  "admin.trail.case": ["id"],
  "admin.connectors.assistants": ["count"],
  "panel.network.handoff": ["from", "to"],
  "panel.network.byPerson": ["name"],
  "panel.network.byAgent": ["name"],
  "panel.network.actions": ["count"],
  "panel.network.queue": ["count"],
  "panel.network.group": ["count"],
  "panel.network.task.decided": ["count"],
  "panel.network.task.open": ["count"],
  "panel.network.task.more": ["title", "count"],
  "panel.network.touch.count": ["verb", "count"],
  "panel.network.touch.failed": ["count"],
  "panel.network.handoffCount": ["count"],
  "panel.network.hidden": ["count"],
  "panel.network.place": ["system", "place"],
  "panel.network.words.task": ["person", "title", "summary"],
  "panel.network.words.write": ["place", "count"],
  "panel.network.words.read": ["place", "count"],
  "panel.network.words.failed": ["text", "count"],
  "panel.network.words.arrival": ["place", "count"],
  "panel.network.words.queue": ["count"],
  "panel.network.words.handoff": ["count", "to"],
  "panel.network.words.handoffApproval": ["count", "to"],
  "panel.network.panel.label": ["name"],
  "panel.network.panel.open": ["count"],
  "panel.network.panel.queue": ["count"],
  "panel.network.panel.count": ["text", "count"],
  "panel.network.following": ["code"],
  "admin.roles.functions": ["project"],
  "admin.roles.people": ["count"],
  "admin.roles.tasks": ["count"],
  "admin.roles.holders": ["count"],
  "admin.roles.diagram": ["role"],
  "admin.roles.atDesk": ["desk"],
  "admin.roles.after": ["decision"],
  "panel.office.seat.person": ["name", "station"],
  "panel.office.seat.agent": ["name", "kind", "station"],
  "panel.office.seat.station": ["station"],
  "panel.office.seat.openDesk": ["desk"],
  "panel.office.move.what": ["name", "from", "to", "project"],
  "panel.office.move.after": ["from", "to", "name"],
  "panel.office.move.carteira": ["name"],
  "panel.office.move.separation": ["name", "other", "to"],
  "panel.office.move.lastPerson": ["from"],
  "panel.office.move.already": ["name", "to"],
  "panel.office.move.done": ["name", "to"],
  "admin.platform.removeOperator": ["email"],
  "admin.teamProfile.entry": ["list", "position"],
  "admin.teamProfile.remove": ["name"],
  "admin.teamProfile.add": ["list"],
  "admin.profile.profession": ["name"],
  "admin.profile.seniority": ["name"],
  "admin.desks.agent": ["name"],
  "panel.events.new": ["count"],
  "panel.events.sentence.phrase": ["actor", "phrase"],
  "panel.events.sentence.received": ["term", "actor"],
  "panel.events.sentence.routed": ["actor", "task", "to"],
  "panel.events.sentence.assigned": ["task", "to", "reason"],
  "panel.events.sentence.assignedBy": ["actor", "task", "to"],
  "panel.events.sentence.taken": ["actor", "task"],
  "panel.events.sentence.reassigned": ["actor", "task", "to"],
  "panel.events.sentence.released": ["task", "to"],
  "panel.events.sentence.decided": ["actor", "task", "decision"],
  "panel.events.sentence.escalated": ["actor", "to"],
  "panel.events.sentence.generic": ["actor", "verb", "object"],
  "panel.assign.with": ["name"],
  "panel.assign.otherPerson": ["name"],
  "panel.office.room.nearSeat": ["name"],
  "panel.office.encounter.label": ["name"],
  "panel.inbox.buttonUnread": ["count"],
  "panel.inbox.arrived": ["count"],
  "panel.inbox.atDesk": ["agent"],
  "panel.inbox.compose.title": ["name"],
  "panel.inbox.compose.forDesk": ["agent", "station"],
  "panel.inbox.compose.count": ["count", "max"],
  "panel.inbox.compose.sent": ["name"],
  "panel.inbox.compose.forPerson": ["name"],
  "panel.office.activity.noTasks": ["name"],
  "panel.office.activity.desk": ["desk", "tasks", "stalled"],
  "panel.office.area.open": ["station"],
  "panel.office.area.lead": ["station"],
  "panel.office.area.empty": ["station"],
  "panel.office.area.more": ["count"],
  "reports.updated": ["time"],
  "reports.tile.open": ["title"],
  "reports.hours": ["hours"],
  "reports.coverage.deadline_not_yet_due": ["count"],
  "reports.coverage.deadline_revised": ["count"],
  "reports.coverage.project_without_binding": ["count"],
  "reports.coverage.case_without_arrival": ["count"],
  "reports.coverage.task_without_assignment": ["count"],
  "reports.team.open": ["name"],
  "reports.items.title": ["title"],
  "reports.items.count": ["shown", "total"],
  "admin.assistants.peopleCount": ["count"],
  "admin.assistants.allowSwitch": ["assistant"],
  "admin.assistants.ack.title": ["assistant"],
  "admin.assistants.ack.text": ["assistant"],
  "admin.assistants.panel.intro": ["assistant"],
  "admin.assistants.panel.leaves": ["assistant"],
  "admin.assistants.panel.people": ["count"],
  "admin.assistants.panel.since": ["date"],
  "admin.assistants.panel.setupPlatform": ["assistant"],
  "admin.assistants.panel.open": ["assistant"],
  "auth.copy.label": ["label"],
  "auth.connected.where": ["date", "tenant"],
  "auth.connected.open": ["client"],
  "panel.health.summary.daily": ["day"],
  "panel.health.summary.weekly": ["day"],
  "admin.connectors.mcpTools": ["enabled", "total"],
  "admin.assistants.tools": ["enabled", "total"],
  "admin.mcpTools.count": ["enabled", "total"],
  "admin.mcpTools.who": ["action", "roles"],
  "admin.mcpTools.switch": ["tool"],
  "admin.platform.assistants.editOf": ["name"],
  "admin.platform.assistants.confirmOfficesOff": ["offices", "connections", "name"],
  "admin.platform.assistants.reach": ["offices", "connections"],
  "admin.platform.assistants.redirectsOf": ["name"],
  "admin.platform.assistants.confirmName": ["name"],
  "admin.platform.assistants.setupOf": ["name"],
  "admin.platform.assistants.disableOf": ["name"],
  "admin.platform.assistants.enableOf": ["name"],
  "admin.platform.assistants.disableInUse": ["offices", "connections"],
  "admin.platform.assistants.notice": ["name", "who", "when", "added", "removed"],
} as const
