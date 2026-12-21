import type { Avatar } from '../avatars/sprites'
import { readData, writeJson } from './api'

export type Risk = 'late' | 'soon' | 'on_time'
export type EntrySummary = {
  id: number; source: 'gmail' | 'sheet'; sender: string | null; subject: string | null; received_at: string; status: string
  case: { id: number; code: string } | null
}
export type DocumentLink = { id: number; filename: string; mime_type: string; size: number; url: string | null }
export type QueueTask = {
  id: number; run_id: number; node: string; title: string; role: string; decisions: string[]; bound_digest: string
  due_at: string; risk: Risk; status: string; decision: string | null; simulation: boolean; entry: EntrySummary | null
}
export type CaseSummary = {
  id: number; code: string; reference: string | null; title: string; status: string; simulated: boolean
  folder_id: string | null; opened_at: string | null
}
export type Party = { name: string; document: string | null }
export type TaskDetail = QueueTask & {
  entry: (EntrySummary & { text: string; fields: Record<string, string>; documents: DocumentLink[]; proposed_link: string | null }) | null
  candidates?: (CaseSummary & { parties: Party[] })[]
  deadlines?: Deadline[]
  draft?: DraftDetail
}
export type DraftVersion = { id: number; revision_id: string | null; digest: string; created_at: string }
export type DraftDetail = {
  id: number; status: 'prepared' | 'ready' | 'sent'; manual: boolean; simulated: boolean; document_url: string | null
  fields: { name: string; value: string | null }[]; recipients: string[]; subject: string
  sent_by: 'gmail' | 'manual' | null; sent_at: string | null; versions: DraftVersion[]
  review?: DraftVersion & { text: string; differences: { change: 'same' | 'added' | 'removed'; text: string }[] }
}
export type SendRecord = {
  draft_id: number; effect_id?: number; simulated?: boolean; manual_send?: boolean; sent_at?: string
  rule?: { flow: string; flow_version: number; node: string; visit: number; capability: string; message_class: string; follow_up_rules: string[] }
  author?: { email: string | null; manual_document: boolean }
  version?: { id: number | null; revision_id: string | null; digest: string | null }
  approval?: { task_id: number; approved_by: string | null; decided_at: string | null; digest: string | null; matches: boolean | null } | null
  receipt?: { status: string; refusal: string | null; reference: string | null; settled_by_lookup: boolean; completed_at: string | null }
  follow_ups?: { rule: string; due_at: string; status: string; manual: boolean }[]
}
export type Deadline = {
  id: number; kind: string; due_at: string | null; status: 'proposed' | 'active' | 'not_applicable' | 'superseded'
  revision: number; previous_id: number | null; reason: string | null
  basis: { term?: string | null; assumed_unit?: boolean | null; set_by_person?: boolean }
}
export type DeadlineInput = { kind: string; due_at?: string; not_applicable_reason?: string }
export type TimelineEvent = { id: number; at: string; action: string; actor: string | null; details: Record<string, unknown> }
/** A desk on a case's way through the office (FC6b step 3). */
export type PathDesk = { key: string; title: string; state: 'done' | 'current' | 'stopped' | 'ahead'; agent: Agent | null }
/** An open task of the case and the people who can decide it. */
export type NextStep = {
  task_id: number; title: string; role: string; due_at: string; risk: Risk; desk: string | null; desk_title: string | null
  people: TeamPerson[]
}
/** One hand-off of a case: from which desk to which, when, and the person who passed it on (else the desk's agent). */
export type CaseHandoff = {
  from: string; from_title: string; to: string; to_title: string; at: string; approval: boolean
  by: { user_id: number; name: string; avatar: Avatar } | null
}
/** The office's network over a period (FC6b step 7): the desks and the hand-offs between them. */
export type OfficeNetwork = {
  days: number; since: string; desks: TeamDesk[]; total: number
  edges: { from: string; to: string; count: number; approval: boolean }[]
}
export const getNetwork = (projectId: number, days: number) => readData<OfficeNetwork>(`/api/v1/office/${projectId}/network?days=${days}`)
export type CasePage = CaseSummary & {
  parties: Party[]; entries: (EntrySummary & { documents: DocumentLink[] })[]; deadlines: Deadline[]; timeline: TimelineEvent[]
  drafts: DraftDetail[]; sends: SendRecord[]; path: PathDesk[]; next: NextStep[]; handoffs: CaseHandoff[]
}

export type AlertItem = {
  id: number; case_id: number; case_code: string; kind: 'milestone' | 'urgent'; subject_key: string; title: string
  due_at: string | null; status: string; escalation: boolean; delivered_at: string | null; acknowledged_at: string | null
}

export const DRIVE_FOLDER_URL = 'https://drive.google.com/drive/folders/'

export const getQueue = () => readData<OfficeItem[]>('/api/v1/tasks/queue')
export const getTask = (taskId: number) => readData<TaskDetail>(`/api/v1/tasks/${taskId}`)
export const getCase = (caseId: number) => readData<CasePage>(`/api/v1/cases/${caseId}`)
export const searchCases = (search: string) => readData<CaseSummary[]>(`/api/v1/cases?search=${encodeURIComponent(search)}`)

export const chooseCase = (taskId: number, caseId: number, key: string) =>
  writeJson<{ entry_id: number; case_id: number }>(`/api/v1/tasks/${taskId}/case`, 'POST', { case_id: caseId }, key)
export const decideTask = (taskId: number, decision: string, boundDigest: string, key: string) =>
  writeJson<QueueTask>(`/api/v1/tasks/${taskId}/decisions`, 'POST', { decision, bound_digest: boundDigest }, key)
export const setDeadlines = (taskId: number, deadlines: DeadlineInput[]) =>
  writeJson<TaskDetail>(`/api/v1/tasks/${taskId}/deadlines`, 'PUT', { deadlines })
export const getAlerts = () => readData<AlertItem[]>('/api/v1/alerts')
export const acknowledgeAlert = (alertId: number) =>
  writeJson<AlertItem>(`/api/v1/alerts/${alertId}/acknowledgements`, 'POST')
export const setDraft = (taskId: number, body: { document_url?: string; recipients?: string[] }) =>
  writeJson<TaskDetail>(`/api/v1/tasks/${taskId}/draft`, 'PUT', body)

export type DeskState = 'failure' | 'awaiting_approval' | 'awaiting_data' | 'free'
export type OfficeItem = QueueTask & {
  project_id: number; desk: string | null; desk_title: string | null; case: { id: number; code: string; reference: string | null } | null
  approval: boolean
}
export type StalledRun = { run_id: number; project_id: number; status: 'failed' | 'suspended'; node: string | null; desk: string | null; simulation: boolean }
/** A desk's agent, from the template: `ai` when it uses the office's model, `rules` when it follows rules. */
export type Agent = { name: string; kind: 'ai' | 'rules'; does: string }
export type Desk = { key: string; title: string; agent?: Agent | null; state: DeskState; tasks: number; late: number; stalled: number }
export type TeamPerson = { user_id: number; name: string; avatar: Avatar; you: boolean }
export type TeamDesk = { key: string; title: string; agent: Agent | null; people: TeamPerson[] }
/** One project's office: its desks, counted over the same items as the panel's queue (the same `revision`). */
export type Office = {
  revision: string; generated_at: string; items: OfficeItem[]; stalled: StalledRun[]
  project: { id: number; name: string }; columns: number; desks: Desk[]; unplaced: number
}
export type OfficeProject = { id: number; name: string; template_key: string | null }

export const getOfficeProjects = () => readData<OfficeProject[]>('/api/v1/office')
export const getOffice = (projectId: number) => readData<Office>(`/api/v1/office/${projectId}`)
export const getTeam = (projectId: number) => readData<TeamDesk[]>(`/api/v1/office/${projectId}/team`)
