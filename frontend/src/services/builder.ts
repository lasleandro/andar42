import { apiFetch, readData, writeJson, type WriteResult } from './api'
import type { Project } from './admin'

// The Andar 42 team's template builder and installations (roadmap WB0 to WB4): `/api/v1/platform/templates`,
// `/api/v1/platform/sandbox` and `/api/v1/platform/tenants/{id}/projects`. Platform operators only.

export type VersionStatus = 'draft' | 'published' | 'snapshot'
export type TemplateVersionInfo = {
  version: string; status: VersionStatus; revision: number; digest: string | null; based_on: string | null
  notes: string | null; created_at: string; published_at: string | null
}
export type StoredTemplate = {
  key: string; name: string; visibility: 'public' | 'private'; for_tenant_id: number | null; created_at: string
  versions: TemplateVersionInfo[]
}
/** A problem that keeps a draft from being published: the rule it breaks, the node and file it is in. */
export type Problem = { rule: string; node: string | null; detail: string; file: string | null }
/** A flow definition as the draft holds it (the flow file's content). */
export type FlowContent = {
  id: string; version: number; title?: string; inputs?: Record<string, string>; start: string
  nodes: Record<string, FlowNode>
} & Record<string, unknown>
export type FlowNode = { type: string; title?: string; note?: string } & Record<string, unknown>
export type DraftFile = { text: string; content: unknown }
export type Draft = {
  template_key: string; version: string; status: VersionStatus; revision: number; based_on: string | null
  layout: Record<string, Record<string, { x: number; y: number }>>; files: Record<string, DraftFile>
}
/** The draft's problems and, per flow and node, the values the node may read (`ref` to type). */
export type DraftCheck = { revision: number; problems: Problem[]; reach: Record<string, Record<string, Record<string, string>>> }
export type NodeTypeInfo = { type: string; leaves_by: 'decisions' | 'conditions' | 'next' | 'ok_unknown_denied' | 'outcomes' | 'none'; schema: unknown }
/** A capability of the palette; a parametrized one (`parameters`) names its signature per choice (`variants`). */
export type CapabilityInfo = {
  key: string; system: string | null; protected: boolean
  /** The sections of `template.yaml` the capability reads when it runs (`case.reserve`: `case_prefix`). */
  settings?: string[]
  /** The systems it works in, and whether it reads or writes each. */
  touches?: { system: string; access: string }[]
  parameters: { name: string; choices: string[] | Record<string, string[]>; depends_on?: string }[]
  inputs?: Record<string, string>; outputs?: Record<string, string>; optional?: string[]
  variants?: { params: Record<string, string>; inputs: Record<string, string>; outputs: Record<string, string> }[]
}
export type Palette = {
  node_types: NodeTypeInfo[]; capabilities: CapabilityInfo[]
  functions: { key: string; inputs: Record<string, string>; outputs: Record<string, string> }[]
  flows: { id: string; version: number; title: string; inputs: Record<string, string>; outcomes: string[] }[]
  types: { key: string; states: string[]; identifier?: string | null; attributes?: { name: string; range: string; required: boolean }[]; schema?: unknown }[]
  links?: { key: string; from: string; to: string; cardinality: string }[]
  roles: string[]; desks: { key: string; title: string }[]
  /** The model profiles `template.yaml` declares (roadmap MS5): a model step may name one. */
  model_profiles?: { key: string; description: string }[]
  /** The published libraries' flows a subflow may call (roadmap MS6): copied into the template when the flow is saved. */
  libraries?: { library: string; version: number; id: string; title: string; inputs: Record<string, string>; outcomes: string[] }[]
  /** The closed choices of the part forms, from the declarations' own loaders. */
  grammar?: { kernel_types: string[]; scalar_ranges: string[]; containers: string[]; cardinalities: string[]; parameter_ranges: string[]; principals: string[]; value_types?: string[]; verbs?: string[] }
  /** The parts a new template starts from (by path, as content), offered to a draft made before them. */
  starter?: Record<string, Record<string, unknown>>
}
/** A route of a node (`label`: a decision, an outcome, `when[0]`, `next`...) whose target changed; null where none. */
export type RouteChange = { node: string; label: string; from: string | null; to: string | null }
export type FlowChange = {
  flow: string; status: 'added' | 'removed' | 'changed'; nodes_added: string[]; nodes_removed: string[]; nodes_changed: string[]
  routes: RouteChange[]; words: { key: string; from: unknown; to: unknown }[]
}
export type Comparison = { flows: FlowChange[]; files_changed: string[] }
export type SandboxTask = { id: number; node: string; role: string; status: string; decisions: string[]; decision: string | null; digest: string }
export type SandboxRun = {
  id: number; flow_key: string; status: string; outcome: string | null; path: { node: string; visit: number }[]
  tasks: SandboxTask[]; effects: { node: string; capability: string; status: string }[]
}

const T = '/api/v1/platform/templates'

export async function listStoredTemplates(): Promise<StoredTemplate[]> {
  return readData<StoredTemplate[]>(`${T}?limit=100`)
}
export const getStoredTemplate = (key: string) => readData<StoredTemplate>(`${T}/${key}`)
export const createTemplate = (key: string, name: string, forTenantId: number | null) =>
  writeJson<StoredTemplate>(T, 'POST', { key, name, visibility: forTenantId ? 'private' : 'public', for_tenant_id: forTenantId })
export const startDraft = (key: string, fromVersion: string) => writeJson<TemplateVersionInfo>(`${T}/${key}/drafts`, 'POST', { from_version: fromVersion })
export const publishVersion = (key: string, version: string, notes: string) =>
  writeProblems<TemplateVersionInfo>(`${T}/${key}/versions/${version}/publish`, 'POST', { notes })
export const setAudience = (key: string, visibility: 'public' | 'private', forTenantId: number | null) =>
  writeJson<StoredTemplate>(`${T}/${key}/audience`, 'PUT', { visibility, for_tenant_id: forTenantId })

export const getDraft = (key: string, version: string) => readData<Draft>(`${T}/${key}/drafts/${version}`)
export const checkDraft = (key: string, version: string) => readData<DraftCheck>(`${T}/${key}/drafts/${version}/problems`)
export const getPalette = (key: string, version: string) => readData<Palette>(`${T}/${key}/drafts/${version}/catalog`)
export const compareVersions = (key: string, from: string, to: string) =>
  readData<Comparison>(`${T}/${key}/compare?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`)

/** A write that may be refused with problems (422) or a stale revision (409): both are given back. */
export type ProblemResult<T> = WriteResult<T> | { ok: false; code: string; problems: Problem[] }

async function writeProblems<T>(path: string, method: string, body?: unknown, revision?: number): Promise<ProblemResult<T>> {
  const headers: Record<string, string> = body === undefined ? {} : { 'Content-Type': 'application/json' }
  if (revision !== undefined) headers['If-Match'] = String(revision)
  try {
    const response = await apiFetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
    const payload = await response.json().catch(() => null) as { data?: T; detail?: { code?: string; problems?: Problem[] } } | null
    if (response.ok) return { ok: true, data: payload?.data as T }
    return { ok: false, code: payload?.detail?.code ?? 'INTERNAL_ERROR', problems: payload?.detail?.problems ?? [] }
  } catch {
    return { ok: false, code: 'NETWORK', problems: [] }
  }
}

export type SavedFile = { revision: number; path: string; text: string; content: unknown }
/** Save one file of a draft from `revision`, as text (YAML) or as content (a flow from the canvas). */
export const saveDraftFile = (key: string, version: string, path: string, revision: number, file: { text: string } | { content: unknown }) =>
  writeProblems<SavedFile>(`${T}/${key}/drafts/${version}/files/${path}`, 'PUT', file, revision)
export const removeDraftFile = (key: string, version: string, path: string, revision: number) =>
  writeProblems<{ revision: number }>(`${T}/${key}/drafts/${version}/files/${path}`, 'DELETE', undefined, revision)
export const saveLayout = (key: string, version: string, flow: string, positions: Record<string, { x: number; y: number }>) =>
  writeJson<{ flow: string; positions: Record<string, { x: number; y: number }>; revision: number }>(
    `${T}/${key}/drafts/${version}/layout/${flow}`, 'PUT', { positions })

export const simulateFlow = (key: string, version: string, flow: string, entry: Record<string, string>) =>
  writeProblems<SandboxRun>(`${T}/${key}/drafts/${version}/simulate`, 'POST', { flow, inputs: {}, entry })
export const getSandboxRun = (runId: number) => readData<SandboxRun>(`/api/v1/platform/sandbox/runs/${runId}`)
export const decideSandboxTask = (taskId: number, decision: string, digest: string) =>
  writeJson<{ task_id: number; decision: string }>(`/api/v1/platform/sandbox/tasks/${taskId}/decision`, 'POST', { decision, digest })

// ── Installations (roadmap WB4 steps 3 to 6) ───────────────────────────────

const P = (tenantId: number) => `/api/v1/platform/tenants/${tenantId}/projects`
/** Every write names the tenant as the operator typed it: the server refuses a name that is not the tenant's. */
export type Confirmation = { tenant_name: string; notes?: string | null }

export const listInstallations = (tenantId: number) => readData<Project[]>(P(tenantId))
export const installTemplate = (tenantId: number, body: Confirmation & { template_key: string; version: string; project_key: string; name: string }) =>
  writeJson<Project>(P(tenantId), 'POST', body)
export const upgradeProject = (tenantId: number, projectId: number, body: Confirmation & { version: string }) =>
  writeJson<Project>(`${P(tenantId)}/${projectId}/upgrade`, 'POST', body)
export const undoUpgrade = (tenantId: number, projectId: number, body: Confirmation) =>
  writeJson<Project>(`${P(tenantId)}/${projectId}/undo`, 'POST', body)
export const withdrawProject = (tenantId: number, projectId: number, body: Confirmation) =>
  writeJson<Project>(`${P(tenantId)}/${projectId}/withdraw`, 'POST', body)
