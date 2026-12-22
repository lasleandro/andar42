import type { OfficeItem } from '../services/panel'

/** The Painel's quick filters, shared by the Quadro and the Lista (roadmap PU0). */
export type Quick = 'all' | 'mine' | 'department' | 'late' | 'today' | 'approval'
export const QUICK: Quick[] = ['all', 'mine', 'department', 'late', 'today', 'approval']

/** What the toolbar filters by: a quick filter and a text. */
export type WorkFilter = { quick: Quick; search: string }
export const NO_FILTER: WorkFilter = { quick: 'all', search: '' }

function isToday(iso: string): boolean {
  const due = new Date(iso)
  const now = new Date()
  return due.getFullYear() === now.getFullYear() && due.getMonth() === now.getMonth() && due.getDate() === now.getDate()
}

/** The quick filters; "Minhas" and "Do departamento" (roadmap EV2) read who has each task. */
export const quickTests = (userId: number | null): Record<Quick, (item: OfficeItem) => boolean> => ({
  all: () => true,
  mine: item => item.assignee_user_id !== null && item.assignee_user_id === userId,
  department: item => item.assignee_user_id === null,
  late: item => item.risk === 'late',
  today: item => isToday(item.due_at),
  approval: item => item.approval,
})

function matches(item: OfficeItem, search: string): boolean {
  if (!search) return true
  const text = [item.title, item.entry?.subject, item.case?.code, item.case?.reference, item.desk_title].filter(Boolean).join(' ')
  return text.toLocaleLowerCase().includes(search.toLocaleLowerCase())
}

/** The items the filter keeps, in their order. */
export function filterWork(items: OfficeItem[], filter: WorkFilter, userId: number | null): OfficeItem[] {
  const test = quickTests(userId)[filter.quick]
  return items.filter(item => test(item) && matches(item, filter.search))
}
