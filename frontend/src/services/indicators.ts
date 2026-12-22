import { apiFetch, readData, writeJson } from './api'

// The office's numbers (roadmap MR1 and MR2): the catalogue, one indicator and the list behind it.

export type Unit = 'count' | 'rate' | 'hours' | 'bands' | 'split' | 'per_case'
export type Period = 'today' | '7d' | '30d' | 'this_month' | 'last_month'
export type Grouping = 'project' | 'carteira' | 'function' | 'desk' | 'member' | 'day' | 'week'
export const PERIODS: Period[] = ['today', '7d', '30d', 'this_month', 'last_month']
export const BANDS = ['under_1d', '1_3d', '3_7d', 'over_7d'] as const
export const SPLIT = ['queue', 'person', 'machine'] as const

export type IndicatorInfo = {
  key: string; title: string; definition: string; unit: Unit; groupings: Grouping[]; now: boolean
  members: 'people' | 'agents' | null; bound: boolean
}
export type Catalogue = { data: IndicatorInfo[]; team: boolean }

/** The number of a unit: `count` is always there and is the list's total. */
export type Value = {
  count: number; met?: number; rate?: number | null; median?: number | null; average?: number | null
  bands?: Record<(typeof BANDS)[number], number>; split?: Record<(typeof SPLIT)[number], number | null>
  cases?: number; per_case?: number | null; tokens_per_case?: number | null
}
export type SeriesRow = { key: string | number | null; label: string | null; kind: 'user' | 'agent' | null; value: Value; reasons?: Record<string, number> }
export type Answer = {
  indicator: IndicatorInfo; period: { name: Period; from: string; to: string; timezone: string; now: boolean }
  computed_at: string; revision: string; member: string | null; group_by: Grouping | null; value: Value
  series: SeriesRow[] | null; coverage: { code: string; count: number }[]
}
export type Item = {
  id: string; kind: string; case_id: number | null; case_code: string | null; project: string | null; carteira: string | null
  function: string | null; desk: string | null; member: string | null; member_name: string | null; at: string | null
  value: unknown; reason: string | null
}
export type Items = { data: Item[]; total: number; truncated: boolean; next_cursor: string | null; revision: string }

export type Question = { period: Period; project_id?: number | null; member?: string | null; group_by?: Grouping | null }

function query(question: Question, extra: Record<string, string> = {}): string {
  const params = new URLSearchParams({ period: question.period, ...extra })
  if (question.project_id) params.set('project_id', String(question.project_id))
  if (question.member) params.set('member', question.member)
  if (question.group_by) params.set('group_by', question.group_by)
  return params.toString()
}

export async function getCatalogue(locale: string): Promise<Catalogue> {
  const response = await apiFetch(`/api/v1/indicators?locale=${locale}`)
  if (!response.ok) throw new Error(`indicators answered ${response.status}`)
  return response.json() as Promise<Catalogue>
}

export function getIndicator(key: string, question: Question, locale: string): Promise<Answer> {
  return readData<Answer>(`/api/v1/indicators/${key}?${query(question, { locale })}`)
}

export async function getItems(key: string, question: Question, cursor = 0): Promise<Items> {
  const response = await apiFetch(`/api/v1/indicators/${key}/items?${query(question, { cursor: String(cursor), limit: '50' })}`)
  if (!response.ok) throw new Error(`indicator items answered ${response.status}`)
  return response.json() as Promise<Items>
}

export type ExportFormat = 'csv' | 'xlsx'

/** Where a file of a number's list (or, with `list` false, of the number) downloads from; the server records it. */
export function exportUrl(key: string, question: Question, format: ExportFormat, list = true): string {
  return `/api/v1/indicators/${key}/${list ? 'items/' : ''}export?${query(question, { format })}`
}

export const teamExportUrl = (question: Question, format: ExportFormat) =>
  `/api/v1/indicators/team/export?${query({ ...question, group_by: null, member: null }, { format })}`

/** The month (`YYYY-MM`) as one XLSX. */
export function monthlyReportUrl(month: string, projectId: number | null, locale: string): string {
  const params = new URLSearchParams({ month, locale })
  if (projectId) params.set('project_id', String(projectId))
  return `/api/v1/indicators/monthly-report?${params}`
}

/** The summary by e-mail (roadmap MR6): none, daily or weekly; the managers and the auditor choose it. */
export type SummaryFrequency = 'daily' | 'weekly' | null
export const getEmailSummary = () => readData<{ frequency: SummaryFrequency }>('/api/v1/indicators/email-summary')
export const setEmailSummary = (frequency: SummaryFrequency) =>
  writeJson<{ frequency: SummaryFrequency }>('/api/v1/indicators/email-summary', 'PUT', { frequency })
