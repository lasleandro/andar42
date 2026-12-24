import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ArrowLeft, ShieldCheck, Workflow } from 'lucide-react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { useLocale, type Locale } from '../localeContext'
import { message } from '../messages'
import { labelOr } from '../panel/labels'
import { getRoles, type AccessRole, type ProjectFunction, type Role, type RoleCatalogue, type RoleHolder } from '../services/admin'
import { roleLabel } from './grants'
import { AREA_ICON, KIND_TONE, RoleDiagram, TOOL_ICON, accessRoleGraph, functionGraph } from './RoleDiagram'
import { cn } from '../lib/utils'
import { wordOr, type OfficeWords } from '../words/words'
import { useWords } from '../words/WordsContext'

const AVATARS_SHOWN = 5

/** What the page shows: every role, one access role, or one function of a project. Kept in the address. */
type Selection = { role: string } | { project: number; fn: string } | null

function readSelection(): Selection {
  const query = new URLSearchParams(window.location.search)
  const role = query.get('role')
  const project = Number(query.get('project'))
  const fn = query.get('function')
  if (role) return { role }
  return project && fn ? { project, fn } : null
}

function addressOf(selection: Selection): string {
  if (!selection) return '/settings/roles'
  return 'role' in selection ? `/settings/roles?role=${selection.role}`
    : `/settings/roles?project=${selection.project}&function=${encodeURIComponent(selection.fn)}`
}

/** A function's name: the access role's when the flow names one (the external approver), else its label. */
export function functionLabel(locale: Locale, words: OfficeWords, fn: { key: string; access_role: boolean }, projectId?: number): string {
  return fn.access_role ? roleLabel(locale, fn.key as Role) : wordOr(words, 'functions', fn.key, projectId)
}

function Avatars({ people }: { people: RoleHolder[] }) {
  const shown = people.filter((person, index) => people.findIndex(other => other.user_id === person.user_id) === index)
  return <span className="flex items-center gap-1">
    {shown.slice(0, AVATARS_SHOWN).map(person => <AvatarHead key={person.user_id} avatar={person.avatar} size={26} label={person.name} />)}
    {shown.length > AVATARS_SHOWN && <span className="text-xs font-bold text-ink-muted">+{shown.length - AVATARS_SHOWN}</span>}
  </span>
}

function RoleCard({ href, title, text, people, count, onOpen }:
  { href: string; title: string; text: string; people: RoleHolder[]; count: string; onOpen: () => void }) {
  return <a href={href} onClick={event => { event.preventDefault(); onOpen() }}
    className="flex flex-col gap-2 rounded-panel border border-line bg-surface p-4 shadow-sm transition hover:border-accent hover:shadow-md focus-visible:ring-2 focus-visible:ring-focus outline-none motion-reduce:transition-none">
    <span className="font-bold text-navy">{title}</span>
    <span className="text-sm text-ink-muted">{text}</span>
    <span className="mt-auto flex items-center justify-between gap-2 text-xs font-bold text-ink-muted"><Avatars people={people} />{count}</span>
  </a>
}

const CHIP = 'flex items-center gap-2 rounded-full border border-line bg-surface py-1 pr-3 pl-1 text-sm'

/** Who holds the role; for a function, the agents of its station beside them, marked as agents (office room OR4). */
function Holders({ people, agents = [], locale, describe }:
  { people: RoleHolder[]; agents?: ProjectFunction['agents']; locale: Locale; describe: (person: RoleHolder) => string }) {
  return <section aria-labelledby="role-holders" className="flex flex-col gap-2">
    <h3 id="role-holders" className="font-bold text-navy">{message(locale, 'admin.roles.holders', { count: people.length })}</h3>
    {people.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'admin.roles.nobody')}</p>}
    {people.length + agents.length > 0 && <ul className="flex flex-wrap gap-3">
      {people.map((person, index) => <li key={`${person.user_id}-${index}`} className={CHIP}>
        <AvatarHead avatar={person.avatar} size={28} /><span className="font-semibold text-navy">{person.name}</span>
        <span className="text-xs text-ink-muted">{describe(person)}</span></li>)}
      {agents.map(agent => <li key={agent.key} className={CHIP} title={agent.does}>
        <span className="flex size-7 items-center justify-center rounded-full bg-surface-raised"><RobotFace kind={agent.kind} size={20} /></span>
        <span className="font-semibold text-navy">{agent.name}</span>
        <span className="text-xs text-ink-muted">{message(locale, `panel.office.agent.${agent.kind}`)}</span></li>)}
    </ul>}
  </section>
}

function Detail({ title, lead, onBack, children }: { title: string; lead?: string; onBack: () => void; children: ReactNode }) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-5">
    <Button variant="ghost" className="w-fit" onClick={onBack}><ArrowLeft size={16} aria-hidden="true" />{message(locale, 'admin.roles.all')}</Button>
    <div>
      <h2 className="text-2xl font-extrabold tracking-tight text-navy">{title}</h2>
      {lead && <p className="mt-1 text-ink-muted">{lead}</p>}
    </div>
    {children}
  </div>
}

function AccessRoleDetail({ role, onBack }: { role: AccessRole; onBack: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  const name = roleLabel(locale, role.key)
  const graph = useMemo(() => accessRoleGraph(role, name, locale), [role, name, locale])
  const functionOf = (person: RoleHolder) => person.function ? wordOr(words, 'functions', person.function) : null
  return <Detail title={name} lead={message(locale, `admin.roles.about.${role.key}`)} onBack={onBack}>
    <RoleDiagram graph={graph} legend="kinds" label={message(locale, 'admin.roles.diagram', { role: name })} />
    <section aria-labelledby="role-does" className="flex flex-col gap-3">
      <h3 id="role-does" className="font-bold text-navy">{message(locale, 'admin.roles.doesTitle')}</h3>
      <div className="grid gap-4 md:grid-cols-2">{role.areas.map(area => { const Icon = AREA_ICON[area.key]; return <div key={area.key}
        className="flex flex-col gap-2 rounded-panel border border-line bg-surface-raised p-4">
        <h4 className="flex items-center gap-2 font-bold text-accent">{Icon && <Icon size={16} aria-hidden="true" />}{labelOr(locale, `admin.roles.area.${area.key}`, area.key)}</h4>
        <ul className="flex flex-col gap-1.5 text-sm">{area.actions.map(action => <li key={action.key} className="flex items-start gap-2">
          <span className={cn('mt-0.5 inline-flex w-16 flex-none justify-center rounded-full border px-1.5 text-[11px] font-bold', KIND_TONE[action.kind])}>
            {message(locale, `admin.roles.kind.${action.kind}`)}</span>
          {labelOr(locale, `admin.roles.action.${action.key}`, action.key)}</li>)}</ul>
      </div> })}</div>
    </section>
    <Holders people={role.people} locale={locale}
      describe={person => person.project ? [person.project, functionOf(person)].filter(Boolean).join(' · ') : message(locale, 'admin.roles.wholeOffice')} />
  </Detail>
}

function FunctionDetail({ fn, project, projectId, onBack }: { fn: ProjectFunction; project: string; projectId: number; onBack: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  const name = functionLabel(locale, words, fn, projectId)
  const graph = useMemo(() => functionGraph(fn, name, locale), [fn, name, locale])
  return <Detail title={`${name} · ${project}`} onBack={onBack}
    lead={fn.access_role ? message(locale, `admin.roles.about.${fn.key as Role}`) : message(locale, 'admin.roles.functionsLead')}>
    <RoleDiagram graph={graph} legend="approval" label={message(locale, 'admin.roles.diagram', { role: name })} />
    <section aria-labelledby="role-tasks" className="flex flex-col gap-3">
      <h3 id="role-tasks" className="font-bold text-navy">{message(locale, 'admin.roles.tasksTitle')}</h3>
      {fn.tasks.map(task => <div key={task.node} className="flex flex-col gap-2 rounded-panel border border-line bg-surface-raised p-4">
        <h4 className="font-bold text-navy">{task.title}</h4>
        {task.desk && <p className="flex items-center gap-2 text-sm text-ink-muted">
          {task.desk.agent && <RobotFace kind={task.desk.agent.kind} size={22} label={task.desk.agent.name} />}
          {message(locale, 'admin.roles.atDesk', { desk: task.desk.title })}</p>}
        <ul className="flex flex-col gap-2 text-sm">{task.decisions.map(decision => <li key={decision.key} className="flex flex-col gap-1">
          <span className="font-semibold text-ink">{message(locale, 'admin.roles.after', { decision: wordOr(words, 'decisions', decision.key, projectId) })}</span>
          {decision.effects.length === 0 ? <span className="text-ink-muted">{message(locale, 'admin.roles.nothingAfter')}</span>
            : <span className="flex flex-wrap gap-1.5">{decision.effects.map(effect => { const Icon = TOOL_ICON[effect.tool]; return <Badge key={effect.node}
              variant={effect.protected ? 'warning' : 'outline'} title={message(locale, `admin.roles.tool.${effect.tool}`)}>
              <Icon aria-hidden="true" />{effect.title}{effect.protected && ` · ${message(locale, 'admin.roles.needsApproval')}`}</Badge> })}</span>}
        </li>)}</ul>
      </div>)}
    </section>
    <Holders people={fn.people} agents={fn.agents} locale={locale} describe={() => project} />
  </Detail>
}

/** The roles page (FC6b step 9): every role with what it does, and one role with its diagram. Read only. */
export default function RolesPanel() {
  const { locale } = useLocale()
  const words = useWords()
  const [data, setData] = useState<RoleCatalogue | null | 'failed'>(null)
  const [selection, setSelection] = useState<Selection>(readSelection)

  useEffect(() => { getRoles().then(setData, () => setData('failed')) }, [])
  useEffect(() => {
    const follow = () => setSelection(readSelection())
    window.addEventListener('popstate', follow)
    return () => window.removeEventListener('popstate', follow)
  }, [])

  function choose(next: Selection) {
    window.history.pushState(null, '', addressOf(next))
    setSelection(next)
  }

  if (data === 'failed') return <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
  if (!data) return null

  if (selection && 'role' in selection) {
    const role = data.access_roles.find(r => r.key === selection.role)
    return role ? <AccessRoleDetail role={role} onBack={() => choose(null)} />
      : <p role="alert" className="text-ink-muted">{message(locale, 'admin.roles.notFound')}</p>
  }
  if (selection) {
    const project = data.projects.find(p => p.id === selection.project)
    const fn = project?.functions.find(f => f.key === selection.fn)
    return project && fn ? <FunctionDetail fn={fn} project={project.name} projectId={project.id} onBack={() => choose(null)} />
      : <p role="alert" className="text-ink-muted">{message(locale, 'admin.roles.notFound')}</p>
  }

  return <div className="flex flex-col gap-6">
    <div>
      <h2 className="text-xl font-bold text-navy">{message(locale, 'admin.tabs.roles')}</h2>
      <p className="mt-1 text-sm text-ink-muted">{message(locale, 'admin.roles.lead')}</p>
    </div>
    <section aria-labelledby="roles-access" className="flex flex-col gap-3">
      <h3 id="roles-access" className="flex items-center gap-2 font-bold text-navy"><ShieldCheck size={18} aria-hidden="true" className="text-accent" />
        {message(locale, 'admin.roles.access')}</h3>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.roles.accessLead')}</p>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{data.access_roles.map(role => <RoleCard key={role.key}
        href={addressOf({ role: role.key })} onOpen={() => choose({ role: role.key })} title={roleLabel(locale, role.key)}
        text={message(locale, `admin.roles.about.${role.key}`)} people={role.people}
        count={message(locale, 'admin.roles.people', { count: new Set(role.people.map(p => p.user_id)).size })} />)}</div>
    </section>
    {data.projects.filter(project => project.functions.length > 0).map(project => <section key={project.id}
      aria-labelledby={`roles-project-${project.id}`} className="flex flex-col gap-3">
      <h3 id={`roles-project-${project.id}`} className="flex items-center gap-2 font-bold text-navy"><Workflow size={18} aria-hidden="true" className="text-accent" />
        {message(locale, 'admin.roles.functions', { project: project.name })}</h3>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.roles.functionsLead')}</p>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{project.functions.map(fn => <RoleCard key={fn.key}
        href={addressOf({ project: project.id, fn: fn.key })} onOpen={() => choose({ project: project.id, fn: fn.key })}
        title={functionLabel(locale, words, fn, project.id)} people={fn.people}
        text={[...new Set(fn.tasks.map(task => task.desk?.title).filter(Boolean))].join(' · ')}
        count={message(locale, 'admin.roles.tasks', { count: fn.tasks.length })} />)}</div>
    </section>)}
  </div>
}
