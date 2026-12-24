import type { Avatar } from '../avatars/sprites'
import { apiFetch, readData, writeJson } from './api'

export type Risk = 'late' | 'soon' | 'on_time'
export type EntrySummary = {
  id: number; source: 'gmail' | 'sheet'; sender: string | null; subject: string | null; received_at: string; status: string
  case: { id: number; code: string } | null
}
export type DocumentLink = { id: number; filename: string; mime_type: string; size: number; url: string | null }
export type QueueTask = {
  id: number; run_id: number; node: string; title: string; role: string; decisions: string[]; bound_digest: string
  due_at: string; risk: Risk; status: string; decision: string | null; simulation: boolean; entry: EntrySummary | null
  assignee_user_id: number | null; assignment_reason: AssignmentReason | null; assignee?: Person | null
}
/** Why a task is with its person (roadmap EV2): the case's history, the station's distribution, taken, or a manager. */
export type AssignmentReason = 'continuity' | 'distribution' | 'taken' | 'manager'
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
  /** False when the task is with another person: it shows, without the decisions. */
  mine: boolean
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
/** A desk on a case's way through the office (FC6b step 3). */
export type PathDesk = { key: string; title: string; state: 'done' | 'current' | 'stopped' | 'ahead'; agent: Agent | null }
/** An open task of the case and the people who can decide it. */
export type NextStep = {
  task_id: number; title: string; role: string; due_at: string; risk: Risk; desk: string | null; desk_title: string | null
  people: TeamPerson[]; assignee: Person | null; assignment_reason: AssignmentReason | null
}
/** One hand-off of a case: from which desk to which, when, and the person who passed it on (else the desk's agent). */
export type CaseHandoff = {
  from: string; from_title: string; to: string; to_title: string; at: string; approval: boolean
  by: { user_id: number; name: string; avatar: Avatar } | null
}
/** A desk's agent in the actor network, with the tasks in its queue that no one holds yet. */
export type NetworkAgent = { key: string; title: string; agent: Agent | null; queue: number }
/** A person in the actor network: their face, their functions, where they sit and what they did in the period. */
export type NetworkPerson = {
  user_id: number; name: string | null; avatar: Avatar | null; you: boolean; removed: boolean
  functions: string[]; desks: string[]; decided: number; open: number
}
/** What one person did at one desk: its tasks, their decisions by outcome, and the tasks they hold open. */
export type NetworkTask = {
  user_id: number; desk: string; titles: string[]; decided: number; open: number
  outcomes: { node: string; outcome: string; phrase: string | null; label?: string | null; count: number }[]
}
export type SystemKey = 'andar42' | 'gmail' | 'drive' | 'sheets' | 'docs' | 'model'
export type SystemState = 'ok' | 'paused' | 'failing' | 'read_only' | 'unchecked' | 'missing'
/** Where a desk's agent acts: a system and the place in it, with what completed and what did not. */
export type Touchpoint = {
  desk: string; system: SystemKey; access: 'read' | 'write'; place: string | null; protected: boolean
  done: number; failed: number
  steps: { node: string; verb: string; phrase: string | null; title: string; done: number; failed: number }[]
}
export type Arrival = { desk: string; system: SystemKey; source: string | null; count: number }
export type Handoff = { from: string; to: string; count: number; approval: boolean }
/** The office's actor network over a period (roadmap RA1): people, agents and systems, what each did and where, and
 * the hand-offs between desks (FC6b step 7). Of one case when `case_id` is set (RA4). */
export type OfficeNetwork = {
  days: number; since: string; desks: TeamDesk[]; total: number; edges: Handoff[]
  agents: NetworkAgent[]; people: NetworkPerson[]; tasks: NetworkTask[]; touchpoints: Touchpoint[]
  arrivals: Arrival[]; systems: { key: SystemKey; state: SystemState }[]; actions: number; case_id: number | null
  case_code: string | null
}
export function getNetwork(projectId: number, days: number, locale: string, caseId?: number | null) {
  const query = new URLSearchParams({ days: String(days), locale })
  if (caseId) query.set('case_id', String(caseId))
  return readData<OfficeNetwork>(`/api/v1/office/${projectId}/network?${query}`)
}
export type CasePage = CaseSummary & {
  parties: Party[]; entries: (EntrySummary & { documents: DocumentLink[] })[]; deadlines: Deadline[]
  drafts: DraftDetail[]; sends: SendRecord[]; path: PathDesk[]; next: NextStep[]; handoffs: CaseHandoff[]; project_id: number
  /** Whether the reader may assign the case's tasks (the office's or the project's administrator). */
  can_assign: boolean
  /** The milestones of the template's case plan, computed when read (roadmap ON5); absent from older servers. */
  milestones?: Milestone[]
}

export type AlertItem = {
  id: number; case_id: number; case_code: string; kind: 'milestone' | 'urgent'; subject_key: string; title: string
  due_at: string | null; status: string; escalation: boolean; delivered_at: string | null; acknowledged_at: string | null
}

export const DRIVE_FOLDER_URL = 'https://drive.google.com/drive/folders/'

const scopeQuery = (scope: WorkScope) => scope === 'office' ? '?scope=office' : ''
/** The whole queue, in every project: the route answers a page at a time (50 by default), up to the projection's 500
 *  items, so its pages are followed to the end (roadmap PU0). */
export async function getQueue(scope: WorkScope = 'mine'): Promise<{ items: OfficeItem[]; stalled: number }> {
  const items: OfficeItem[] = []
  let stalled = 0
  let offset: number | null = 0
  while (offset !== null) {
    const query = [scope === 'office' ? 'scope=office' : '', offset ? `offset=${offset}` : ''].filter(Boolean).join('&')
    const path = `/api/v1/tasks/queue${query ? `?${query}` : ''}`
    const response = await apiFetch(path)
    if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`)
    const page = await response.json() as { data: OfficeItem[]; next?: number | null; stalled?: number }
    items.push(...page.data)
    stalled = page.stalled ?? 0
    offset = page.next ?? null
  }
  return { items, stalled }
}
export const getTask = (taskId: number) => readData<TaskDetail>(`/api/v1/tasks/${taskId}`)
/** A milestone of the case plan (roadmap ON5), computed when read. */
export type Milestone = { key: string; label: string | null; reached: boolean }
export const getTaskMilestones = (taskId: number, locale: string) =>
  readData<Milestone[]>(`/api/v1/tasks/${taskId}/milestones?locale=${encodeURIComponent(locale)}`)
export const getCase = (caseId: number, locale: string) =>
  readData<CasePage>(`/api/v1/cases/${caseId}?locale=${encodeURIComponent(locale)}`)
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
export const assignTask = (taskId: number, userId: number) =>
  writeJson<QueueTask>(`/api/v1/tasks/${taskId}/assignee`, 'PUT', { user_id: userId })
export const getEligible = (taskId: number) => readData<Person[]>(`/api/v1/tasks/${taskId}/eligible`)
export const setDraft = (taskId: number, body: { document_url?: string; recipients?: string[] }) =>
  writeJson<TaskDetail>(`/api/v1/tasks/${taskId}/draft`, 'PUT', body)

/** One attribute of a bound object under review: its value (absent when the proposal lacks it) and the evidence that
 *  backs it; `doubt` when nothing does (roadmap ON3 step 4). */
export type ReviewAttribute = {
  name: string; label: string; range: string; required: boolean; choices: string[]; value: string | number | boolean | null
  evidence: { excerpt: string | null; page: number | null; document_id: number | null } | null; doubt: boolean
}
export type ReviewObject = {
  id: number; type: string; label: string; identifier: string | null; state: string | null; state_label: string | null
  revision: number; basis: 'declared' | 'proposed' | 'confirmed'; attributes: ReviewAttribute[]
}
export const getTaskObjects = (taskId: number, locale: string) =>
  readData<ReviewObject[]>(`/api/v1/tasks/${taskId}/objects?locale=${encodeURIComponent(locale)}`)
export const reviewObject = (taskId: number, objectId: number, revision: number, attributes: Record<string, unknown>) =>
  writeJson<{ object_id: number; revision: number }>(`/api/v1/tasks/${taskId}/objects/${objectId}`, 'PUT', { revision, attributes })

export type DeskState = 'failure' | 'awaiting_approval' | 'awaiting_data' | 'free'
export type OfficeItem = QueueTask & {
  project_id: number; desk: string | null; desk_title: string | null; case: { id: number; code: string; reference: string | null } | null
  approval: boolean
  /** False on a task of the whole team's scope that the reader may assign but not decide (roadmap MR0). */
  decidable: boolean
}
/** Whose open tasks: the reader's own, or, for a manager, the whole team's (roadmap MR0). */
export type WorkScope = 'mine' | 'office'
export type StalledRun = { run_id: number; project_id: number; status: 'failed' | 'suspended'; node: string | null; desk: string | null; simulation: boolean }
/** A desk's agent, from the template: `ai` when it uses the office's model, `rules` when it follows rules. */
export type Agent = { name: string; kind: 'ai' | 'rules'; does: string }
export type Desk = { key: string; title: string; agent?: Agent | null; state: DeskState; tasks: number; late: number; stalled: number }
export type TeamPerson = { user_id: number; name: string; avatar: Avatar; you: boolean }
/** A person as a task or an event shows them: name and character. */
export type Person = Omit<TeamPerson, 'you'>
export type TeamDesk = { key: string; title: string; agent: Agent | null; people: TeamPerson[] }
/** One project's office: its desks, counted over the same items as the panel's queue (the same `revision`). */
export type Office = {
  revision: string; generated_at: string; scope: WorkScope; items: OfficeItem[]; stalled: StalledRun[]
  project: { id: number; name: string }; columns: number; desks: Desk[]; unplaced: number
}
export type OfficeProject = { id: number; name: string; template_key: string | null }

export const getOfficeProjects = () => readData<OfficeProject[]>('/api/v1/office')
/** A rack of the room's data center (roadmap DC0): an outside system the project's agents work in, with its connection's
 *  state, or an AI assistant the office allows, with when it was last called. */
export type Rack = { key: string; kind: 'system'; state: string } | { key: string; kind: 'ai_client'; label: string; state: string; last_call_at: string | null }
/** An agent's step outside the platform: its desk, the system it acted on and how it ended. */
export type Trip = { id: number; at: string; desk: string; system: string; outcome: string | null; simulation: boolean }
export type DataCenter = { racks: Rack[]; trips: Trip[]; cursor: number }
export const getDataCenter = (projectId: number, after: number | null) =>
  readData<DataCenter>(`/api/v1/office/${projectId}/data-center${after === null ? '' : `?after=${after}`}`)
export const getOffice = (projectId: number, scope: WorkScope = 'mine') => readData<Office>(`/api/v1/office/${projectId}${scopeQuery(scope)}`)
export const getTeam = (projectId: number) => readData<TeamDesk[]>(`/api/v1/office/${projectId}/team`)
/** A member of a station (roadmap OR1): a person, seated by one of their grants, or an agent, seated by its desk. */
/** Who a member is in the office (roadmap TP5): the names the office gave, or null. It describes; it never authorizes. */
export type MemberProfile = { profession?: string | null; seniority?: string | null }
export type StationPerson = MemberProfile & { kind: 'person'; user_id: number; name: string; avatar: Avatar; you: boolean; grant_id: number; carteira_id: number | null; role: string }
export type StationAgent = MemberProfile & { kind: 'agent'; key: string; name: string; agent: Agent; desk: string; desk_title: string }
export type StationMember = StationPerson | StationAgent
/** `separate_from`: the stations one person should not hold with this one (the room warns before such a move). */
export type Station = { key: string; title: string; roles: string[]; members: StationMember[]; separate_from: string[] }
export const getStations = (projectId: number) => readData<Station[]>(`/api/v1/office/${projectId}/stations`)
/** A member's key in the room: one seat per person and station, one per agent. */
export const memberKey = (member: StationMember) => member.kind === 'person' ? `person:${member.user_id}:${member.role}` : `agent:${member.key}`

/** Who did something in the office (roadmap EV3): a member as they are named now, a desk's agent, the sender of an
 * entry, or the platform. */
export type EventActor =
  | { kind: 'member'; user_id: number; name: string | null; avatar?: Avatar; removed?: boolean }
  | { kind: 'agent'; key: string; name: string; agent_kind: 'ai' | 'rules' }
  | { kind: 'external'; name: string | null }
  | { kind: 'system' }
/** One event of the office's work, in structured parts: the page writes the sentence in the reader's language. */
export type OfficeEvent = {
  id: number; at: string; verb: string; object_type: string; object_id: string | null; outcome: string | null
  simulation: boolean; actor: EventActor; term: string | null; phrase: string | null; task_title: string | null
  /** A decision's label, the office's word for it (roadmap WB5). */
  decision_label?: string | null
  to: { role: string | null; label: string | null; person: { user_id: number; name: string | null; removed?: boolean } | null } | null
  desk: { key: string; title: string } | null; case: { id: number; code: string } | null
}
export type EventPage = { data: OfficeEvent[]; next_cursor: number | null }
/** The Eventos view's filters, as the address keeps them. */
export type EventFilters = Partial<Record<'case_id' | 'desk' | 'role' | 'member' | 'agent' | 'verb' | 'since' | 'mine', string>>

/** A refused reading of events: `status` tells a filter the project does not have (400, 422) from a failure. */
export class EventsRefused extends Error {
  readonly status: number
  constructor(status: number) {
    super(`events answered ${status}`)
    this.status = status
  }
}

async function readEvents(path: string, filters: EventFilters & { before?: number; after?: number; locale: string }): Promise<EventPage> {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(filters)) if (value !== undefined && value !== '') params.set(name, String(value))
  const response = await apiFetch(`${path}?${params}`)
  if (!response.ok) throw new EventsRefused(response.status)
  return await response.json() as EventPage
}
export const getProjectEvents = (projectId: number, filters: Parameters<typeof readEvents>[1]) =>
  readEvents(`/api/v1/office/${projectId}/events`, filters)
export const getCaseEvents = (caseId: number, filters: Parameters<typeof readEvents>[1]) =>
  readEvents(`/api/v1/cases/${caseId}/events`, filters)

/** An area's open work (roadmap EN3): its functions' open tasks the reader sees, and the counts of all of them. */
export type StationWork = { data: OfficeItem[]; next: number | null; counts: { open: number; late: number; soon: number; unassigned: number } }
export async function getStationWork(projectId: number, stationKey: string): Promise<StationWork> {
  const response = await apiFetch(`/api/v1/office/${projectId}/stations/${encodeURIComponent(stationKey)}/tasks`)
  if (!response.ok) throw new EventsRefused(response.status)
  return await response.json() as StationWork
}
