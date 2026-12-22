import { readData, writeJson } from './api'

/** A problem's code and the role that can resolve it (a platform role, or a role of the project's flow). */
type Problem = { causes: string[]; acts: string }
export type ConnectionHealth = Problem & {
  id: number; kind: string; state: string; paused: boolean; checked_at: string | null; last_success_at: string | null
  channel_expires_at: string | null; last_notification_at: string | null; oldest_pending_at: string | null
}
export type ProjectHealth = {
  project: { id: number; name: string; status: 'active' | 'paused' }
  connections: ConnectionHealth[]
  model: Problem & { state: string; model?: string; last_error?: string | null; last_success_at?: string | null }
  runs: (Problem & { run_id: number; status: 'failed' | 'suspended'; simulation: boolean; error: string | null })[]
  alerts: (Problem & { id: number; case_code: string | null; kind: string; channel: string | null; attempts: number })[]
  effects: (Problem & { id: number; run_id: number; node: string; capability: string; created_at: string | null })[]
  /** The office's summaries by e-mail of the last week that no try delivered; `period` is `daily:` or `weekly:` and a day. */
  summaries: (Problem & { id: number; period: string; attempts: number })[]
  problems: number
}

export const getHealth = (projectId: number) => readData<ProjectHealth>(`/api/v1/projects/${projectId}/health`)
export const setProjectStatus = (projectId: number, status: 'active' | 'paused') =>
  writeJson<ProjectHealth>(`/api/v1/projects/${projectId}/status`, 'PUT', { status })
export const setConnectionPaused = (connectionId: number, paused: boolean) =>
  writeJson<ProjectHealth>(`/api/v1/connections/${connectionId}/paused`, 'PUT', { paused })
