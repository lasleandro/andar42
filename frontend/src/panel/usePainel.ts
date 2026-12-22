import { useCallback, useEffect, useRef, useState } from 'react'
import { getAlerts, getOffice, getQueue, type AlertItem, type Office, type OfficeItem, type WorkScope } from '../services/panel'

/** How often the work is read again while the page is visible: the Painel's live updates. */
export const REFRESH_MS = 15_000
/** The projection's limit (`MAX_ITEMS`): a reading with this many items may have left some out. */
export const WORK_LIMIT = 500

/** One reading of the work for both layouts (roadmap PU0): with a project, its office (desks, items, stalled runs);
 *  with every project, the queue's items and no desks. */
export type Work = { items: OfficeItem[]; stalled: number; office: Office | null }
export type WorkProject = number | 'all'

/** The Painel's reading: the work, read once for the Quadro and the Lista, and the alerts. `project` null waits for
 *  the projects to be known. Switching layouts does not read again; a new project or scope does. */
export function usePainel(project: WorkProject | null, scope: WorkScope, signedIn: boolean) {
  const [work, setWork] = useState<Work | 'failed' | null>(null)
  const [alerts, setAlerts] = useState<AlertItem[]>([])
  // The project and scope the page shows now: a reading started for others is dropped when it arrives.
  const current = useRef('')
  current.current = `${project}:${scope}`

  const refresh = useCallback(() => {
    if (!signedIn || project === null) return
    const reading = project === 'all'
      ? getQueue(scope).then(queue => ({ ...queue, office: null }))
      : getOffice(project, scope).then(office => ({ items: office.items, stalled: office.stalled.length, office }))
    const asked = `${project}:${scope}`
    const answer = (next: Work | 'failed') => { if (current.current === asked) setWork(next) }
    reading.then(answer, () => answer('failed'))
    getAlerts().then(setAlerts, () => setAlerts([]))
  }, [signedIn, project, scope])

  useEffect(() => { setWork(null) }, [project, scope])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => {
    if (!signedIn || project === null) return
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') refresh() }, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [signedIn, project, refresh])

  return { work, alerts, refresh }
}
