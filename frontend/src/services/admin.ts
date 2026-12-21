import { apiFetch } from './api'

export type Role = 'tenant_admin' | 'project_admin' | 'operator' | 'external_approver' | 'auditor'
export const ROLES: Role[] = ['tenant_admin', 'project_admin', 'operator', 'external_approver', 'auditor']

export type GrantInput = { role: Role; project_id: number | null; carteira_id: number | null; function_key: string | null }
export type Grant = GrantInput & { id: number }
export type Member = { id: number; user_id: number; email: string; status: 'active' | 'inactive'; is_me: boolean; grants: Grant[] }
export type Invitation = { id: number; email: string; grants: GrantInput[]; status: string; expires_at: string }
export type Carteira = { id: number; project_id: number; name: string }
export type Project = { id: number; project_key: string; name: string; template_key: string; carteiras: Carteira[] }
export type Template = { key: string; version: string; name: string }

/** The outcome of a write: ok, or the API's error code (`NETWORK` when there was no answer). */
export type WriteResult<T = null> = { ok: true; data: T } | { ok: false; code: string }

/** A new idempotency key. A form keeps one until its creation succeeds, so a retry cannot create twice. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID()
}

async function readList<T>(path: string): Promise<T[]> {
  const response = await apiFetch(path)
  if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`)
  const body = await response.json() as { data?: unknown }
  return Array.isArray(body.data) ? body.data as T[] : []
}

async function write<T>(path: string, method: string, body?: unknown, idempotencyKey?: string): Promise<WriteResult<T>> {
  const headers: Record<string, string> = body === undefined ? {} : { 'Content-Type': 'application/json' }
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey
  try {
    const response = await apiFetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
    if (response.status === 204) return { ok: true, data: null as T }
    const payload = await response.json().catch(() => null) as { data?: T; detail?: { code?: string } } | null
    if (response.ok) return { ok: true, data: payload?.data as T }
    return { ok: false, code: payload?.detail?.code ?? 'INTERNAL_ERROR' }
  } catch {
    return { ok: false, code: 'NETWORK' }
  }
}

export const listMembers = () => readList<Member>('/api/v1/members')
export const listInvitations = () => readList<Invitation>('/api/v1/invitations')
export const listProjects = () => readList<Project>('/api/v1/projects')
export const listTemplates = () => readList<Template>('/api/v1/projects/templates')

export const setMemberStatus = (membershipId: number, status: Member['status']) =>
  write(`/api/v1/members/${membershipId}`, 'PATCH', { status })
export const addGrant = (membershipId: number, grant: GrantInput, key: string) =>
  write<Grant>(`/api/v1/members/${membershipId}/grants`, 'POST', grant, key)
export const removeGrant = (grantId: number) => write(`/api/v1/access-grants/${grantId}`, 'DELETE')

export const createInvitation = (email: string, grants: GrantInput[], key: string) =>
  write<Invitation>('/api/v1/invitations', 'POST', { email, grants }, key)
export const revokeInvitation = (invitationId: number) => write(`/api/v1/invitations/${invitationId}`, 'DELETE')

export const createProject = (templateKey: string, projectKey: string, name: string, key: string) =>
  write<Project>('/api/v1/projects', 'POST', { template_key: templateKey, project_key: projectKey, name }, key)
export const createCarteira = (projectId: number, name: string, key: string) =>
  write<Carteira>(`/api/v1/projects/${projectId}/carteiras`, 'POST', { name }, key)
