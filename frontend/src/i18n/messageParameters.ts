// Interpolation parameters of every message that has them. Written by hand: keep it in step with the
// catalogs (messages.test.ts fails when a placeholder and this file disagree).
export type MessageValue = string | number
export type MessageParameters = {
  "home.status.reason.unknown": { "code": MessageValue }
  "admin.members.access": { "email": MessageValue }
  "admin.members.removeGrant": { "role": MessageValue }
  "admin.members.addGrantTo": { "email": MessageValue }
  "admin.invitations.revokeOf": { "email": MessageValue }
  "admin.invitations.validUntil": { "date": MessageValue }
  "admin.projects.newCarteiraIn": { "project": MessageValue }
}

export const messageParameterNames = {
  "home.status.reason.unknown": ["code"],
  "admin.members.access": ["email"],
  "admin.members.removeGrant": ["role"],
  "admin.members.addGrantTo": ["email"],
  "admin.invitations.revokeOf": ["email"],
  "admin.invitations.validUntil": ["date"],
  "admin.projects.newCarteiraIn": ["project"],
} as const
