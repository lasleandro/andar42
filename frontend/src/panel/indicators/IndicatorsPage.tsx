import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { FileSpreadsheet } from 'lucide-react'
import { useSession } from '../../auth/SessionContext'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { NativeSelect } from '../../components/ui/native-select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../components/ui/tabs'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { getCatalogue, getIndicator, monthlyReportUrl, PERIODS, teamExportUrl, type Answer, type Catalogue, type Grouping, type Period, type Question } from '../../services/indicators'
import { getOfficeProjects, type OfficeProject } from '../../services/panel'
import { SIGN_IN_URL } from '../../services/session'
import ViewToggle, { numberParam, setParams } from '../ViewToggle'
import type { ChartAnswers } from './Charts'
import { formatTime } from './format'
import EmailSummary from './EmailSummary'
import ItemsDialog, { Downloads, type ItemsRequest } from './ItemsDialog'
import TeamTable, { AGENT_KEYS, PERSON_KEYS, teamRows, type MemberRow, type TeamKey } from './TeamTable'
import Tile from './Tile'

// The Indicadores view of the Painel (roadmap MR2): the office's numbers for the managers, and each member's own.
const Charts = lazy(() => import('./Charts'))

type Tab = 'overview' | 'team' | 'mine'
const TABS: Tab[] = ['overview', 'team', 'mine']
/** What each tab asks: the indicator, and how it is grouped. */
const ASKS: Record<Tab, [string, Grouping | null][]> = {
  overview: [['cases_opened', 'week'], ['cases_completed', 'week'], ['deadline_met_rate', 'week'], ['deadlines_at_risk', null],
    ['deadlines_missed_open', null], ['open_load_by_age', null], ['wait_by_function', 'function']],
  team: [...PERSON_KEYS, ...AGENT_KEYS].map(key => [key, 'member']),
  mine: PERSON_KEYS.map(key => [key, null]),
}
const TILES = ['cases_opened', 'cases_completed', 'deadline_met_rate', 'deadlines_at_risk', 'deadlines_missed_open', 'open_load_by_age']

/** Last month as `YYYY-MM`: the month the monthly report covers. */
function lastMonth(): string {
  const now = new Date()
  const last = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  return `${last.getFullYear()}-${String(last.getMonth() + 1).padStart(2, '0')}`
}

function param<T extends string>(name: string, allowed: readonly T[], fallback: T): T {
  const value = new URLSearchParams(window.location.search).get(name)
  return allowed.includes(value as T) ? value as T : fallback
}

export default function IndicatorsPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [catalogue, setCatalogue] = useState<Catalogue | 'failed' | null>(null)
  const [projects, setProjects] = useState<OfficeProject[]>([])
  const [period, setPeriod] = useState<Period>(() => param('period', PERIODS, '30d'))
  const [projectId, setProjectId] = useState<number | null>(() => numberParam('project'))
  const [chosenTab, setChosenTab] = useState<Tab>(() => param('tab', TABS, 'overview'))
  const [answers, setAnswers] = useState<{ tab: Tab; data: Record<string, Answer> } | 'failed' | null>(null)
  const [items, setItems] = useState<ItemsRequest | null>(null)
  const signedIn = Boolean(session)

  useEffect(() => {
    if (!signedIn) return
    getCatalogue(locale).then(setCatalogue, () => setCatalogue('failed'))
    getOfficeProjects().then(setProjects, () => setProjects([]))
  }, [signedIn, locale])

  const team = catalogue !== null && catalogue !== 'failed' && catalogue.team
  const tab: Tab = team ? chosenTab : 'mine'
  const me = session ? `user:${session.user.id}` : null
  const question = useCallback((group_by: Grouping | null, member: string | null = null): Question =>
    ({ period, project_id: projectId, group_by, member }), [period, projectId])

  useEffect(() => {
    if (catalogue === null || catalogue === 'failed') return
    const known = new Set(catalogue.data.map(i => i.key))
    const asks = ASKS[tab].filter(([key]) => known.has(key))
    const member = tab === 'mine' && team ? me : null
    let current = true
    Promise.all(asks.map(([key, group]) => getIndicator(key, question(group, member), locale))).then(found => {
      if (current) setAnswers({ tab, data: Object.fromEntries(found.map(answer => [answer.indicator.key, answer])) })
    }, () => { if (current) setAnswers('failed') })
    return () => { current = false }
  }, [catalogue, tab, team, me, question, locale])

  const loaded = answers !== null && answers !== 'failed' && answers.tab === tab ? answers.data : null
  const updated = useMemo(() => loaded && Object.values(loaded).map(a => a.computed_at).sort().at(-1), [loaded])
  const rows = useMemo(() => tab === 'team' && loaded ? teamRows(loaded as Partial<Record<TeamKey, Answer>>) : [], [tab, loaded])
  const openMember = useCallback((row: MemberRow) => {
    const key = row.kind === 'agent' ? 'agent_steps' : 'tasks_decided'
    const title = loaded?.[key]?.indicator.title ?? key
    setItems({ key, title: `${row.name}: ${title}`, question: question(null, row.key) })
  }, [loaded, question])

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>

  function choose(values: { period?: Period; project?: number | null; tab?: Tab }) {
    if (values.period) setPeriod(values.period)
    if (values.project !== undefined) setProjectId(values.project)
    if (values.tab) setChosenTab(values.tab)
    setParams({ period: values.period ?? period, project: values.project === undefined ? projectId : values.project,
      tab: values.tab ?? chosenTab })
  }

  function open(answer: Answer, member: string | null = null) {
    setItems({ key: answer.indicator.key, title: answer.indicator.title, question: question(null, member) })
  }

  const tiles = (keys: string[], member: string | null = null) => loaded && <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
    {keys.filter(key => loaded[key]).map(key => <Tile key={key} answer={loaded[key]} onOpen={() => open(loaded[key], member)} />)}
  </div>
  const busy = <div aria-busy="true" className="min-h-48" />

  return <section className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">{session.tenant.display_name}</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'reports.title')}</h1>
        <p className="mt-2 text-ink-muted">{message(locale, team ? 'reports.lead' : 'reports.mine.lead')}</p>
      </div>
      {/* The Painel's project select and switch, in the same place and style, so neither moves between its views. */}
      <div className="flex flex-wrap items-center gap-3">
        {projects.length > 1 && <label className="flex items-center gap-2 text-sm font-bold text-navy">
          {message(locale, 'panel.office.project')}
          <NativeSelect value={projectId ?? ''} onChange={event => choose({ project: event.target.value ? Number(event.target.value) : null })} className="bg-surface font-normal">
            <option value="">{message(locale, 'reports.project.all')}</option>
            {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </NativeSelect>
        </label>}
        <ViewToggle current="indicators" taskId={null} projectId={projectId} />
      </div>
    </div>
    <div className="flex flex-wrap items-end gap-4">
      <label className="flex flex-col gap-1 text-sm font-bold text-ink-muted">
        {message(locale, 'reports.period.label')}
        <NativeSelect value={period} onChange={event => choose({ period: event.target.value as Period })}>
          {PERIODS.map(p => <option key={p} value={p}>{message(locale, `reports.period.${p}`)}</option>)}
        </NativeSelect>
      </label>
      {team && <a href={monthlyReportUrl(lastMonth(), projectId, locale)} download
        className="flex items-center gap-1 self-center rounded-control text-sm font-bold text-accent hover:underline focus-visible:outline-2 focus-visible:outline-focus">
        <FileSpreadsheet size={14} aria-hidden="true" />{message(locale, 'reports.export.monthly')}</a>}
      {team && <EmailSummary />}
      {/* Always in place, so the header does not move when the numbers arrive. */}
      <p className="ml-auto min-h-5 text-sm text-ink-muted" aria-live="polite">
        {updated ? message(locale, 'reports.updated', { time: formatTime(locale, updated) }) : ''}</p>
    </div>
    {(catalogue === 'failed' || answers === 'failed') && <p role="alert" className="text-ink-muted">{message(locale, 'reports.loadFailed')}</p>}
    {catalogue !== 'failed' && <Tabs value={tab} onValueChange={value => choose({ tab: value as Tab })}>
      {team && <TabsList aria-label={message(locale, 'reports.tab.label')}>
        {TABS.map(t => <TabsTrigger key={t} value={t}>{message(locale, `reports.tab.${t}`)}</TabsTrigger>)}
      </TabsList>}
      <TabsContent value="overview" className="flex flex-col gap-6">
        {loaded ? <>
          {tiles(TILES)}
          <Suspense fallback={busy}><Charts answers={{ opened: loaded.cases_opened, completed: loaded.cases_completed,
            deadlines: loaded.deadline_met_rate, wait: loaded.wait_by_function, load: loaded.open_load_by_age } satisfies ChartAnswers} /></Suspense>
        </> : busy}
      </TabsContent>
      <TabsContent value="team" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-sm text-ink-muted">{message(locale, 'reports.team.who')}</p>
          <Downloads href={format => teamExportUrl(question(null), format)} />
        </div>
        <Card className="min-w-0 p-5">{loaded ? <TeamTable rows={rows} onOpen={openMember} /> : busy}</Card>
      </TabsContent>
      <TabsContent value="mine" className="flex flex-col gap-4">
        <p className="text-sm text-ink-muted">{message(locale, 'reports.team.who')}</p>
        {loaded ? tiles([...PERSON_KEYS], team ? me : null) : busy}
      </TabsContent>
    </Tabs>}
    <ItemsDialog request={items} onClose={() => setItems(null)} />
  </section>
}
