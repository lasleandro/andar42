import { useCallback, useEffect, useMemo, useState } from 'react'
import { X } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { manages, seesHealth } from '../auth/roles'
import { OtherOffices } from '../auth/TenantSwitcher'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getOfficeProjects, type OfficeProject } from '../services/panel'
import { SIGN_IN_URL } from '../services/session'
import Alerts from './Alerts'
import Board from './Board'
import DayNumbers from './DayNumbers'
import ScopeSwitch, { useWorkScope } from './ScopeSwitch'
import TaskAssignCard from './TaskAssignCard'
import TaskList from './TaskList'
import TaskReview from './TaskReview'
import { usePainel, WORK_LIMIT, type WorkProject } from './usePainel'
import { useWide } from './useWide'
import ViewToggle, { numberParam, setParams } from './ViewToggle'
import { filterWork, NO_FILTER, type WorkFilter } from './workFilter'
import WorkFilters from './WorkFilters'

export { REFRESH_MS } from './usePainel'

export type Layout = 'board' | 'list'
const LAYOUT_KEY = 'andar42.painel.layout'
const PROJECT_KEY = 'andar42.painel.project'
export const LAYOUT_PATH: Record<Layout, string> = { board: '/panel/board', list: '/panel/list' }

/** The layout `/panel` opens (D-PU4): the one last used; the first time, the Quadro for a manager and the Lista for
 *  everyone else; always the Lista on a narrow screen. */
function firstLayout(roles: string[], wide: boolean): Layout {
  if (!wide) return 'list'
  const kept = window.localStorage.getItem(LAYOUT_KEY)
  if (kept === 'board' || kept === 'list') return kept
  return manages(roles) ? 'board' : 'list'
}

function pathLayout(path: string): Layout | null {
  if (path === LAYOUT_PATH.board) return 'board'
  if (path === LAYOUT_PATH.list) return 'list'
  return null
}

/** The project the Quadro opens on when the address names none: the last one chosen, or the first. */
function keptProject(projects: OfficeProject[]): number | null {
  const kept = Number(window.localStorage.getItem(PROJECT_KEY))
  return projects.find(p => p.id === kept)?.id ?? projects[0]?.id ?? null
}

/** The Painel (roadmap PU): the open work, read once and drawn as a board by desk (Quadro) or as a table (Lista), with
 *  one toolbar for the project, the scope and the filters, and the chosen task beside it. */
export default function PanelPage({ path }: { path: string }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const wide = useWide()
  const roles = session?.roles ?? []
  const [layout, setLayout] = useState<Layout>(() => pathLayout(path) ?? firstLayout(roles, wide))
  const [projects, setProjects] = useState<OfficeProject[] | null>(null)
  const [chosenProject, setChosenProject] = useState<number | null>(() => numberParam('project'))
  const [selected, setSelected] = useState<number | null>(() => numberParam('task'))
  const [filter, setFilter] = useState<WorkFilter>(NO_FILTER)
  const [scope, setScope] = useWorkScope(roles)
  const signedIn = Boolean(session)

  // The address names the layout, kept as the one last used; `/panel` settles, once the roles are known, on the one
  // D-PU4 gives, without keeping it (a narrow screen's Lista is not a choice).
  useEffect(() => {
    if (!session) return
    const named = pathLayout(path)
    const next = named ?? firstLayout(session.roles, wide)
    setLayout(next)
    if (named) window.localStorage.setItem(LAYOUT_KEY, named)
    if (window.location.pathname !== LAYOUT_PATH[next]) {
      window.history.replaceState(null, '', `${LAYOUT_PATH[next]}${window.location.search}`)
    }
  }, [path, session, wide])
  useEffect(() => {
    if (signedIn) getOfficeProjects().then(setProjects, () => setProjects([]))
  }, [signedIn])

  // The Lista reads every project unless one is chosen; the Quadro needs one project's desks.
  const boardProject = projects === null ? null : chosenProject ?? keptProject(projects)
  const project: WorkProject | null = layout === 'list' ? chosenProject ?? 'all' : boardProject
  const { work, alerts, refresh } = usePainel(project, scope, signedIn)
  useEffect(() => { if (layout === 'board' && boardProject !== null) setParams({ project: boardProject }) }, [layout, boardProject])

  const select = useCallback((taskId: number | null) => {
    setSelected(taskId)
    setParams({ task: taskId })
  }, [])
  const items = useMemo(() => work && work !== 'failed' ? work.items : [], [work])
  const shown = useMemo(() => filterWork(items, filter, session?.user.id ?? null), [items, filter, session])

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>

  function chooseProject(value: string) {
    const id = value === 'all' ? null : Number(value)
    setChosenProject(id)
    if (id !== null) window.localStorage.setItem(PROJECT_KEY, String(id))
    setParams({ project: id })
    select(null)
  }

  function changeScope(next: typeof scope) {
    setScope(next)
    select(null)
  }

  function closed() {
    select(null)
    refresh()
  }

  const loaded = work && work !== 'failed' ? work : null
  const selectedItem = items.find(item => item.id === selected)
  const noProject = layout === 'board' && projects !== null && projects.length === 0
  const projectValue = layout === 'list' ? String(chosenProject ?? 'all') : String(boardProject ?? '')

  return <section className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">{session.tenant.display_name}</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'panel.title')}</h1>
        <p className="mt-2 text-ink-muted">{message(locale, 'panel.lead')}</p>
      </div>
      {/* The scope comes first, so the project and the switch stay where Indicadores has them. */}
      <div className="flex flex-wrap items-center gap-3">
        <ScopeSwitch roles={session.roles} scope={scope} onChange={changeScope} />
        {projects !== null && projects.length > 1 && <label className="flex items-center gap-2 text-sm font-bold text-navy">
          {message(locale, 'panel.office.project')}
          <NativeSelect value={projectValue} onChange={event => chooseProject(event.target.value)} className="bg-surface font-normal">
            {layout === 'list' && <option value="all">{message(locale, 'panel.project.all')}</option>}
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </NativeSelect>
        </label>}
        <ViewToggle current={layout} taskId={selected} projectId={layout === 'board' ? boardProject : chosenProject} />
      </div>
    </div>
    <Alerts alerts={alerts} onAcknowledged={refresh} />
    {noProject && <Card className="text-ink-muted"><p>{message(locale, 'panel.office.noProject')}</p><OtherOffices /></Card>}
    {!noProject && <div className={selected === null ? 'flex flex-col gap-6' : 'grid gap-6 2xl:grid-cols-[minmax(0,1fr)_32rem]'}>
      <Card className="min-w-0 gap-4 p-5">
        <div className="max-w-xl">
          <DayNumbers open={items.length} late={items.filter(item => item.risk === 'late').length} stalled={loaded?.stalled ?? 0} scope={scope} />
        </div>
        <WorkFilters items={items} filter={filter} userId={session.user.id} onChange={setFilter} />
        {work === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
        {/* Until the first reading, the card keeps its place without saying the work is empty. */}
        {work === null && <div aria-busy="true" className="min-h-48" />}
        {loaded && loaded.items.length >= WORK_LIMIT && <p role="status" className="text-sm text-warning">
          {message(locale, 'panel.list.capped', { count: WORK_LIMIT })}</p>}
        {loaded?.office && layout === 'board' && <Board office={loaded.office} items={shown} selected={selected} onSelect={select}
          showHealth={seesHealth(session.roles)} />}
        {loaded && layout === 'list' && <TaskList items={shown} total={items.length} filter={filter} onFilter={setFilter}
          selected={selected} onSelect={select} />}
        {selected === null && <p className="text-sm text-ink-muted">{message(locale, 'panel.select')}</p>}
      </Card>
      {selected !== null && <Card className="fixed top-0 right-0 bottom-0 z-40 w-full max-w-[32rem] min-w-0 overflow-y-auto rounded-none p-6 shadow-2xl 2xl:sticky 2xl:top-4 2xl:right-auto 2xl:bottom-auto 2xl:z-auto 2xl:max-h-[calc(100vh-2rem)] 2xl:max-w-none 2xl:self-start 2xl:rounded-panel 2xl:shadow-none">
        {selectedItem && !selectedItem.decidable
          ? <TaskAssignCard item={selectedItem} onAssigned={refresh} onClose={() => select(null)} />
          : <>
            <Button variant="ghost" size="sm" className="w-fit self-end" onClick={() => select(null)}>
              <X size={16} aria-hidden="true" />{message(locale, 'panel.assignCard.close')}</Button>
            <TaskReview taskId={selected} onDecided={closed} />
          </>}
      </Card>}
    </div>}
  </section>
}
