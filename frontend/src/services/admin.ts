import { apiFetch, writeJson } from './api'
import type { Avatar } from '../avatars/sprites'
import type { Agent } from './panel'

export { newIdempotencyKey, type WriteResult } from './api'

export type Role = 'tenant_admin' | 'settings_admin' | 'project_admin' | 'operator' | 'external_approver' | 'auditor'
export const ROLES: Role[] = ['tenant_admin', 'settings_admin', 'project_admin', 'operator', 'external_approver', 'auditor']
/** The roles over the whole office: no project, no carteira. */
export const TENANT_WIDE_ROLES: Role[] = ['tenant_admin', 'settings_admin']

export type GrantInput = { role: Role; project_id: number | null; carteira_id: number | null; function_key: string | null }
export type Grant = GrantInput & { id: number }
/** Who a person or an agent is in the office (roadmap TP4): keys of the office's lists. It describes; it never authorizes. */
export type Profile = { profession: string | null; seniority: string | null }
export type ProfileEntry = { key?: string; name: string }
/** The office's lists of professions and seniorities (roadmap TP3). */
export type TeamProfile = { professions: ProfileEntry[]; seniorities: ProfileEntry[] }
export type Member = Profile & { id: number; user_id: number; email: string; status: 'active' | 'inactive'; is_me: boolean; grants: Grant[] }
export type Invitation = { id: number; email: string; grants: GrantInput[]; status: string; expires_at: string }
export type Carteira = { id: number; project_id: number; name: string }
/** One step of a project's installation by the Andar 42 team (roadmap WB4): installed, upgraded, undone or withdrawn. */
export type InstallationStep = { action: 'installed' | 'upgraded' | 'undone' | 'withdrawn'; at: string; from?: string; to?: string; notes: string | null }
/** A project: the template the Andar 42 team installed, at which version, what it still needs, and its history. */
export type Project = {
  id: number; project_key: string; name: string; template_key: string; carteiras: Carteira[]
  template_version?: string; template_name?: string | null; status?: string; missing?: string[]; history?: InstallationStep[]
}

async function readList<T>(path: string): Promise<T[]> {
  const response = await apiFetch(path)
  if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`)
  const body = await response.json() as { data?: unknown }
  return Array.isArray(body.data) ? body.data as T[] : []
}

export const listMembers = () => readList<Member>('/api/v1/members')
export const listInvitations = () => readList<Invitation>('/api/v1/invitations')
export const listProjects = () => readList<Project>('/api/v1/projects')

export const setMemberStatus = (membershipId: number, status: Member['status']) =>
  writeJson(`/api/v1/members/${membershipId}`, 'PATCH', { status })
export const addGrant = (membershipId: number, grant: GrantInput, key: string) =>
  writeJson<Grant>(`/api/v1/members/${membershipId}/grants`, 'POST', grant, key)
export const removeGrant = (grantId: number) => writeJson(`/api/v1/access-grants/${grantId}`, 'DELETE')
/** Seat a person at another station of the office room (roadmap OR3): `to` is the station's function or role. */
export const moveSeat = (grantId: number, to: string, key: string) =>
  writeJson<Grant>(`/api/v1/access-grants/${grantId}/function`, 'PUT', { to }, key)

export const createInvitation = (email: string, grants: GrantInput[], key: string) =>
  writeJson<Invitation>('/api/v1/invitations', 'POST', { email, grants }, key)
export const revokeInvitation = (invitationId: number) => writeJson(`/api/v1/invitations/${invitationId}`, 'DELETE')

export const createCarteira = (projectId: number, name: string, key: string) =>
  writeJson<Carteira>(`/api/v1/projects/${projectId}/carteiras`, 'POST', { name }, key)

/** A model registered under the office's key (roadmap MS5); one of them is the default. */
export type RegisteredModel = {
  id: number; provider: string; model: string; is_default: boolean; state: 'unchecked' | 'ok' | 'failing'
  last_error: string | null; checked_at: string | null; last_success_at: string | null
}
export type ModelCredential = {
  configured: boolean; provider: string; model: string; state?: 'unchecked' | 'ok' | 'failing'
  last_error?: string | null; checked_at?: string | null; last_success_at?: string | null
  models?: RegisteredModel[]
}

export async function getModelCredential(): Promise<ModelCredential> {
  const response = await apiFetch('/api/v1/model-credential')
  if (!response.ok) throw new Error(`GET model credential answered ${response.status}`)
  return (await response.json() as { data: ModelCredential }).data
}
export const setModelKey = (apiKey: string, model: string) =>
  writeJson<ModelCredential>('/api/v1/model-credential', 'PUT', { api_key: apiKey, model })
/** Test the key with a model: the default one when none is named. */
export const checkModelKey = (model?: string) =>
  writeJson<ModelCredential & { outcome: string }>('/api/v1/model-credential/checks', 'POST', model ? { model } : undefined)
export const removeModelKey = () => writeJson('/api/v1/model-credential', 'DELETE')
export const addModel = (model: string) => writeJson<ModelCredential>('/api/v1/model-credential/models', 'POST', { model })
export const removeModel = (id: number) => writeJson(`/api/v1/model-credential/models/${id}`, 'DELETE')

/** A model profile of a project's template (roadmap MS5): what it is for, and the office's model it uses (null: the
 * default model). */
export type ModelProfile = { key: string; description: string; model: string | null }
/** What a step spent with the model in the last days. */
export type ModelUsage = { flow: string; node: string; profile: string | null; model: string; calls: number; input_tokens: number; output_tokens: number }
export type ModelProfiles = { profiles: ModelProfile[]; models: string[]; default: string | null; usage: ModelUsage[] }
export async function getModelProfiles(projectId: number): Promise<ModelProfiles> {
  const response = await apiFetch(`/api/v1/projects/${projectId}/model-profiles`)
  if (!response.ok) throw new Error(`GET model profiles answered ${response.status}`)
  return (await response.json() as { data: ModelProfiles }).data
}
export const setModelProfile = (projectId: number, profile: string, model: string | null) =>
  writeJson<ModelProfiles>(`/api/v1/projects/${projectId}/model-profiles`, 'PUT', { profile, model })

/** A desk of a project: its key (fixed), the name the office gave it, and the template's. */
export type Desk = { key: string; title: string; template_title: string; agent: (Profile & { name: string }) | null }

export const listDesks = (projectId: number) => readList<Desk>(`/api/v1/projects/${projectId}/desks`)

/** A word of a project the office may rename (roadmap WB6): the template's (`default`), the office's (`value`, null
 * when it kept the template's), and whether it starts with an article (`form`). A desk's and the project's names have
 * no language: one name for every language. */
export type LabelEntry = {
  key: string; kind: 'project' | 'term' | 'function' | 'desk' | 'decision' | 'state' | 'milestone'
  default: string; value: string | null; form: 'article' | 'plain'; localized: boolean
}
export const getLabels = (projectId: number, locale: string) => readList<LabelEntry>(`/api/v1/projects/${projectId}/labels?locale=${locale}`)
/** Rename some words in one language; `null` goes back to the template's. */
export const setLabels = (projectId: number, locale: string, labels: Record<string, string | null>) =>
  writeJson<LabelEntry[]>(`/api/v1/projects/${projectId}/labels`, 'PUT', { locale, labels })

/** A task a rule may decide (roadmap MS4): the level it runs at, the levels its template allows, and what happened at
 * it (decided by the rule, by a person, and what the rule accepted that a person later corrected). */
export type AutomationStep = {
  flow: string; node: string; title: string; role: string; level: string; default: string; levels: string[]
  decision: string; doubt_decision: string | null; by_rule: number; by_person: number; corrected: number
}
export const getAutomation = (projectId: number) => readList<AutomationStep>(`/api/v1/projects/${projectId}/automation`)
export const setAutomation = (projectId: number, flow: string, node: string, level: string) =>
  writeJson<AutomationStep[]>(`/api/v1/projects/${projectId}/automation`, 'PUT', { flow, node, level })

/** One event of the office's trail, as `GET /api/v1/audit/events` gives it (FC6b step 5). */
export type TrailEvent = {
  id: number; action: string; resource_type: string | null; resource_id: string | null; actor_user_id: number | null
  actor_email: string | null; actor_avatar: Avatar | null; details: Record<string, unknown> | null; case_id: number | null
  client_address: string | null; created_at: string
}
export type TrailFilter = { action?: string; since?: string }

/** A page of the trail, newest first; `next` is the cursor of the following page. */
export async function listTrail(filter: TrailFilter, before?: string): Promise<{ events: TrailEvent[]; next: string | null }> {
  const query = new URLSearchParams({ limit: '50' })
  if (filter.action) query.set('action', filter.action)
  if (filter.since) query.set('since', filter.since)
  if (before) query.set('before', before)
  const response = await apiFetch(`/api/v1/audit/events?${query}`)
  if (!response.ok) throw new Error(`GET trail answered ${response.status}`)
  const body = await response.json() as { data: TrailEvent[]; next_cursor: string | null }
  return { events: body.data, next: body.next_cursor }
}

/** A project's Workspace connection (FC4), as its settings page shows it; the key never comes back. */
export type WorkspaceConnection = {
  id: number; project_id: number; kind: string; operator_subject: string; mailboxes: string[]
  state: 'unchecked' | 'ok' | 'read_only' | 'failing'; paused: boolean; checks: Record<string, Record<string, string>>
  checked_at: string | null; last_success_at: string | null
}
export type ConnectionInput = { operator_subject: string; mailboxes: string[]; service_account_key: string }
export const listConnections = (projectId: number) => readList<WorkspaceConnection>(`/api/v1/projects/${projectId}/connections`)
export const createConnection = (projectId: number, body: ConnectionInput, key: string) =>
  writeJson<WorkspaceConnection>(`/api/v1/projects/${projectId}/connections`, 'POST', body, key)
export const checkConnection = (connectionId: number, key: string) =>
  writeJson<WorkspaceConnection>(`/api/v1/connections/${connectionId}/checks`, 'POST', undefined, key)
export const replaceConnectionKey = (connectionId: number, serviceAccountKey: string, key: string) =>
  writeJson<WorkspaceConnection>(`/api/v1/connections/${connectionId}/key`, 'PUT', { service_account_key: serviceAccountKey }, key)

/** Where a project reads and writes in the Workspace (FC6b step 6). */
export type SheetMapping = {
  spreadsheet_id: string; tab: string; key_column: string; columns: Record<string, string>
  release_column: string | null; release_value: string | null
}
export type Mappings = {
  drive_root_folder_id: string | null; answer_template_id: string | null
  intake_sheet: SheetMapping | null; register_sheet: SheetMapping | null
}
export async function getMappings(projectId: number): Promise<Mappings> {
  const response = await apiFetch(`/api/v1/projects/${projectId}/mappings`)
  if (!response.ok) throw new Error(`GET mappings answered ${response.status}`)
  return (await response.json() as { data: Mappings }).data
}
export const setMappings = (projectId: number, mappings: Partial<Mappings>) =>
  writeJson<Mappings>(`/api/v1/projects/${projectId}/mappings`, 'PUT', mappings)

/** The roles page (FC6b step 9): what each access role does, and each project's functions read from its flow. */
export type RoleHolder = { user_id: number; name: string; avatar: Avatar; email?: string; project?: string | null; function?: string | null; you?: boolean }
export type ActionKind = 'view' | 'change' | 'decide'
export type AccessRole = { key: Role; areas: { key: string; actions: { key: string; kind: ActionKind }[] }[]; people: RoleHolder[] }
export type Tool = 'drive' | 'sheets' | 'docs' | 'gmail' | 'model' | 'andar42'
export type RoleEffect = { node: string; title: string; capability: string; tool: Tool; protected: boolean }
export type RoleTask = {
  node: string; title: string; desk: { key: string; title: string; agent: Agent | null } | null
  decisions: { key: string; effects: RoleEffect[] }[]
}
/** `agents`: the agents of the function's station in the office room, who work beside its holders. */
export type ProjectFunction = { key: string; access_role: boolean; tasks: RoleTask[]; people: RoleHolder[]; agents: (Agent & { key: string })[] }
export type RoleCatalogue = { access_roles: AccessRole[]; projects: { id: number; name: string; functions: ProjectFunction[] }[] }

export async function getRoles(): Promise<RoleCatalogue> {
  const response = await apiFetch('/api/v1/roles')
  if (!response.ok) throw new Error(`GET roles answered ${response.status}`)
  return (await response.json() as { data: RoleCatalogue }).data
}

export async function getTeamProfile(): Promise<TeamProfile> {
  const response = await apiFetch('/api/v1/team-profile')
  if (!response.ok) throw new Error(`GET /api/v1/team-profile answered ${response.status}`)
  return (await response.json() as { data: TeamProfile }).data
}
export const saveTeamProfile = (lists: TeamProfile) => writeJson<TeamProfile>('/api/v1/team-profile', 'PUT', lists)
export const setMemberProfile = (membershipId: number, profile: Profile) =>
  writeJson<Profile>(`/api/v1/members/${membershipId}/profile`, 'PUT', profile)
export const setAgentProfile = (projectId: number, deskKey: string, profile: Profile) =>
  writeJson<Profile>(`/api/v1/projects/${projectId}/agents/${encodeURIComponent(deskKey)}/profile`, 'PUT', profile)
