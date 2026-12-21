// Interpolation parameters of every message that has them. Written by hand: keep it in step with the
// catalogs (messages.test.ts fails when a placeholder and this file disagree).
export type MessageValue = string | number
export type MessageParameters = {
  "home.status.reason.unknown": { "code": MessageValue }
}

export const messageParameterNames = {
  "home.status.reason.unknown": ["code"],
} as const
