import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, HeartPulse, Pause, Play } from 'lucide-react'
import type { Locale } from '../localeContext'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getHealth, setConnectionPaused, setProjectStatus, type ProjectHealth } from '../services/health'
import { getOfficeProjects, type OfficeProject } from '../services/panel'
import { getSession } from '../services/session'
import { listProjects } from '../services/admin'
import { configures } from '../auth/roles'
import type { WriteResult } from '../services/api'
import { useToast } from '../ui/ToastContext'
import { formatDateTime, labelOr } from './labels'
import { numberParam, setParams } from './ViewToggle'
import { NativeSelect } from '../components/ui/native-select'
import { Badge } from '../components/ui/badge'
import { findWord, wordOr, type OfficeWords } from '../words/words'
import { useWords } from '../words/WordsContext'

const actsLabel = (locale: Locale, words: OfficeWords, acts: string) =>
  labelOr(locale, `admin.role.${acts}`, findWord(words, 'functions', acts) ?? labelOr(locale, `panel.health.acts.${acts}`, acts))

function Causes({ causes, acts }: { causes: string[]; acts: string }) {
  const { locale } = useLocale()
  const words = useWords()
  if (causes.length === 0) {
    return <Badge variant="success"><CheckCircle2 size={14} aria-hidden="true" />{message(locale, 'panel.health.ok')}</Badge>
  }
  return <span className="flex flex-col gap-1">
    {causes.map(cause => <span key={cause} className="flex items-center gap-1 text-danger">
      <AlertTriangle size={14} aria-hidden="true" />{labelOr(locale, `panel.health.cause.${cause}`, cause)}</span>)}
    <span className="text-sm text-ink-muted">{message(locale, 'panel.health.acts', { role: actsLabel(locale, words, acts) })}</span>
  </span>
}

const when = (locale: Locale, iso: string | null | undefined) => iso ? formatDateTime(locale, iso) : '-'

function summaryLabel(locale: Locale, period: string): string {
  const [kind, day] = period.split(':')
  const formatted = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeZone: 'UTC' }).format(new Date(`${day}T00:00:00Z`))
  return message(locale, kind === 'daily' ? 'panel.health.summary.daily' : 'panel.health.summary.weekly', { day: formatted })
}

/** A project's health: each connection, the model key and everything stopped, with its cause and who acts. */
export default function HealthPage() {
  const { locale } = useLocale()
  const words = useWords()
  const toast = useToast()
  const [projects, setProjects] = useState<Pick<OfficeProject, 'id' | 'name'>[] | 'failed'>([])
  const [projectId, setProjectId] = useState<number | null>(() => numberParam('project'))
  const [health, setHealth] = useState<ProjectHealth | 'failed' | null>(null)
  // The flow view reads runs, which only the tenant administrator may.
  const [seesFlows, setSeesFlows] = useState(false)

  useEffect(() => {
    void getSession().then(session => {
      const roles = session?.roles ?? []
      setSeesFlows(roles.includes('tenant_admin'))
      // The gestor de configuração sees no office, so its projects come from the settings' list.
      const read = configures(roles) ? listProjects() : getOfficeProjects()
      read.then(setProjects, () => setProjects('failed'))
    })
  }, [])
  const flowLink = (runId: number) => seesFlows &&
    <a className="text-sm font-semibold text-accent" href={`/flow?run=${runId}`}>{message(locale, 'panel.flow.open')}</a>
  const project = projects === 'failed' ? null : projects.find(p => p.id === projectId) ?? projects[0] ?? null
  const load = useCallback(() => {
    if (project) getHealth(project.id).then(setHealth, () => setHealth('failed'))
  }, [project])
  useEffect(() => { load() }, [load])

  async function apply(write: Promise<WriteResult<ProjectHealth>>) {
    const result = await write
    if (result.ok) setHealth(result.data)
    else toast.error({ key: 'panel.health.writeFailed' })
  }

  function chooseProject(id: number) {
    setProjectId(id)
    setHealth(null)
    setParams({ project: id })
  }

  const loaded = health && health !== 'failed' ? health : null
  const paused = loaded?.project.status === 'paused'
  return <section className="flex flex-col gap-6">
    <h1 className="flex items-center gap-3 text-3xl font-extrabold tracking-tight text-ink">
      <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-control bg-accent text-on-accent"><HeartPulse size={20} /></span>
      {message(locale, 'panel.health.title')}
    </h1>
    {projects !== 'failed' && projects.length > 1 && <label className="flex items-center gap-2 text-sm text-ink-muted">
      {message(locale, 'panel.office.project')}
      <NativeSelect value={project?.id ?? ''} onChange={event => chooseProject(Number(event.target.value))}>
        {projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
      </NativeSelect>
    </label>}
    {(projects === 'failed' || health === 'failed') && <p role="alert" className="text-ink-muted">{message(locale, 'panel.health.unavailable')}</p>}
    {loaded && <>
      <div className="flex flex-wrap items-center gap-4 rounded-panel border border-line bg-surface p-6">
        <p className="text-lg font-bold text-ink">{loaded.problems === 0
          ? message(locale, 'panel.health.allGood') : message(locale, 'panel.health.problems', { count: loaded.problems })}</p>
        {paused && <Badge variant="warning">{message(locale, 'panel.health.projectPaused')}</Badge>}
        <button type="button" className="session-button" onClick={() => void apply(setProjectStatus(loaded.project.id, paused ? 'active' : 'paused'))}>
          {paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
          {message(locale, paused ? 'panel.health.resumeProject' : 'panel.health.pauseProject')}</button>
      </div>

      <section aria-labelledby="health-connections" className="flex flex-col gap-3">
        <h2 id="health-connections" className="text-xl font-bold text-ink">{message(locale, 'panel.health.connections')}</h2>
        {loaded.connections.map(c => <article key={c.id} className="flex flex-col gap-3 rounded-panel border border-line bg-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <strong className="text-ink">{labelOr(locale, `panel.health.kind.${c.kind}`, c.kind)}</strong>
            <button type="button" className="session-button" onClick={() => void apply(setConnectionPaused(c.id, !c.paused))}>
              {c.paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
              {message(locale, c.paused ? 'panel.health.resume' : 'panel.health.pause')}</button>
          </div>
          <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
            <dt className="text-ink-muted">{message(locale, 'panel.health.state')}</dt><dd>{labelOr(locale, `panel.health.state.${c.state}`, c.state)}</dd>
            <dt className="text-ink-muted">{message(locale, 'panel.health.lastSuccess')}</dt><dd>{when(locale, c.last_success_at)}</dd>
            <dt className="text-ink-muted">{message(locale, 'panel.health.channelExpires')}</dt><dd>{when(locale, c.channel_expires_at)}</dd>
            <dt className="text-ink-muted">{message(locale, 'panel.health.lastNotification')}</dt><dd>{when(locale, c.last_notification_at)}</dd>
            <dt className="text-ink-muted">{message(locale, 'panel.health.oldestPending')}</dt><dd>{when(locale, c.oldest_pending_at)}</dd>
          </dl>
          <Causes causes={c.causes} acts={c.acts} />
        </article>)}
        <article className="flex flex-col gap-2 rounded-panel border border-line bg-surface p-5">
          <strong className="text-ink">{message(locale, 'panel.health.model')}</strong>
          <span className="text-sm text-ink-muted">{loaded.model.model ?? '-'} · {message(locale, 'panel.health.lastSuccess')}: {when(locale, loaded.model.last_success_at)}</span>
          <Causes causes={loaded.model.causes} acts={loaded.model.acts} />
        </article>
      </section>

      <section aria-labelledby="health-stopped" className="flex flex-col gap-3">
        <h2 id="health-stopped" className="text-xl font-bold text-ink">{message(locale, 'panel.health.stopped')}</h2>
        {loaded.runs.length + loaded.alerts.length + loaded.effects.length + loaded.summaries.length === 0 &&
          <p className="text-ink-muted">{message(locale, 'panel.health.nothingStopped')}</p>}
        <ul className="flex flex-col gap-3">
          {loaded.runs.map(run => <li key={`run-${run.run_id}`} className="flex flex-wrap justify-between gap-3 rounded-control border border-line bg-surface p-4">
            <span className="flex flex-col gap-1">{message(locale, 'panel.health.run', { run: run.run_id })}{flowLink(run.run_id)}</span><Causes causes={run.causes} acts={run.acts} /></li>)}
          {loaded.alerts.map(alert => <li key={`alert-${alert.id}`} className="flex flex-wrap justify-between gap-3 rounded-control border border-line bg-surface p-4">
            <span>{alert.case_code ? message(locale, 'panel.health.alert', { code: alert.case_code }) : message(locale, 'panel.health.alertNoCase')}</span><Causes causes={alert.causes} acts={alert.acts} /></li>)}
          {loaded.effects.map(effect => <li key={`effect-${effect.id}`} className="flex flex-wrap justify-between gap-3 rounded-control border border-line bg-surface p-4">
            <span className="flex flex-col gap-1">{message(locale, 'panel.health.effect', { run: effect.run_id, capability: wordOr(words, 'capabilities', effect.capability, project?.id) })}
              {flowLink(effect.run_id)}</span>
            <Causes causes={effect.causes} acts={effect.acts} /></li>)}
          {loaded.summaries.map(summary => <li key={`summary-${summary.id}`} className="flex flex-wrap justify-between gap-3 rounded-control border border-line bg-surface p-4">
            <span>{summaryLabel(locale, summary.period)}</span><Causes causes={summary.causes} acts={summary.acts} /></li>)}
        </ul>
      </section>
    </>}
  </section>
}
