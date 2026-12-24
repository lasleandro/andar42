import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, BellRing, Bot, Cloud, FolderKanban, HeartPulse, History, IdCard, LayoutGrid, MailPlus, ShieldCheck, Sparkles, Tags, Users, Wrench, type LucideIcon } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { configures } from '../auth/roles'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import { getModelCredential, listConnections, listProjects, type Project } from '../services/admin'
import { getAiClients } from '../services/aiClients'
import { SIGN_IN_URL } from '../services/session'
import AiClientsPanel from './AiClientsPanel'
import DesksPanel from './DesksPanel'
import LabelsPanel from './LabelsPanel'
import InvitationsPanel from './InvitationsPanel'
import McpToolsPanel from './McpToolsPanel'
import MembersPanel from './MembersPanel'
import ModelPanel from './ModelPanel'
import ProjectsPanel from './ProjectsPanel'
import RolesPanel from './RolesPanel'
import TeamProfilePanel from './TeamProfilePanel'
import TrailPanel from './TrailPanel'
import WorkspacePanel, { connectionState } from './WorkspacePanel'

type Section = 'members' | 'invitations' | 'roles' | 'team-profile' | 'projects' | 'labels' | 'desks' | 'workspace' | 'model' | 'assistants' | 'mcp-tools' | 'trail'
/** A card of the home; `opens` when it opens another card's section (the Chat alerts, on the Workspace page). */
type Entry = { id: Section | 'health' | 'chat'; label: MessageKey; description: MessageKey; Icon: LucideIcon; opens?: Section }
type State = { text: string; good: boolean }

// The settings home's groups, like Kirya's main screen without its data cards (FC6b step 5).
const GROUPS: { label: MessageKey; entries: Entry[] }[] = [
  { label: 'admin.home.group.people', entries: [
    { id: 'members', label: 'admin.tabs.members', description: 'admin.home.members', Icon: Users },
    { id: 'invitations', label: 'admin.tabs.invitations', description: 'admin.home.invitations', Icon: MailPlus },
    { id: 'roles', label: 'admin.tabs.roles', description: 'admin.home.roles', Icon: ShieldCheck },
    { id: 'team-profile', label: 'admin.tabs.teamProfile', description: 'admin.home.teamProfile', Icon: IdCard },
  ] },
  { label: 'admin.home.group.office', entries: [
    { id: 'projects', label: 'admin.tabs.projects', description: 'admin.home.projects', Icon: FolderKanban },
    { id: 'labels', label: 'admin.tabs.labels', description: 'admin.home.labels', Icon: Tags },
    { id: 'desks', label: 'admin.tabs.desks', description: 'admin.home.desks', Icon: LayoutGrid },
  ] },
  { label: 'admin.home.group.connections', entries: [
    { id: 'workspace', label: 'admin.tabs.workspace', description: 'admin.home.workspace', Icon: Cloud },
    { id: 'model', label: 'admin.tabs.model', description: 'admin.home.model', Icon: Bot },
    { id: 'assistants', label: 'admin.tabs.assistants', description: 'admin.home.assistants', Icon: Sparkles },
    { id: 'mcp-tools', label: 'admin.tabs.mcpTools', description: 'admin.home.mcpTools', Icon: Wrench },
    { id: 'chat', label: 'admin.tabs.chat', description: 'admin.home.chat', Icon: BellRing, opens: 'workspace' },
  ] },
  { label: 'admin.home.group.oversight', entries: [
    { id: 'health', label: 'panel.health.nav', description: 'admin.home.health', Icon: HeartPulse },
    { id: 'trail', label: 'admin.tabs.trail', description: 'admin.home.trail', Icon: History },
  ] },
]
const SECTIONS = GROUPS.flatMap(group => group.entries)
  .filter((entry): entry is Entry & { id: Section } => entry.id !== 'health' && !entry.opens)

const href = (entry: Entry) => entry.id === 'health' ? '/project-health' : `/settings/${entry.opens ?? entry.id}`

/** Each connector's state for its card (FC6b step 6): the Workspace connections, the Gemini key, the allowed
 * assistants, and the Chat alerts, which go through the Workspace connection. */
function useConnectorStates(projects: Project[]): Partial<Record<Entry['id'], State>> {
  const { locale } = useLocale()
  const [states, setStates] = useState<Partial<Record<Entry['id'], State>>>({})
  useEffect(() => {
    let live = true
    const set = (id: Entry['id'], state: State) => { if (live) setStates(current => ({ ...current, [id]: state })) }
    Promise.all(projects.map(project => listConnections(project.id))).then(lists => {
      const keys = lists.map(list => connectionState(list.find(c => c.kind === 'google_workspace')))
      const ok = keys.length > 0 && keys.every(key => key === 'admin.workspace.state.ok')
      set('workspace', { text: message(locale, keys.find(key => key !== 'admin.workspace.state.ok') ?? keys[0] ?? 'admin.workspace.state.none'), good: ok })
      set('chat', { text: message(locale, ok ? 'admin.connectors.chat.ready' : 'admin.connectors.chat.waiting'), good: ok })
    }, () => undefined)
    getModelCredential().then(model => set('model', model.configured
      ? { text: message(locale, `admin.model.state.${model.state ?? 'unchecked'}`), good: model.state === 'ok' }
      : { text: message(locale, 'admin.connectors.notConfigured'), good: false }), () => undefined)
    getAiClients().then(screen => {
      const allowed = screen.policy.mode === 'allowlist' ? screen.assistants.filter(a => a.allowed).length : 0
      set('assistants', { good: allowed > 0, text: message(locale, 'admin.connectors.assistants', { count: allowed }) })
      set('mcp-tools', { good: screen.tools.enabled > 0, text: message(locale, 'admin.connectors.mcpTools', screen.tools) })
    }, () => undefined)
    return () => { live = false }
  }, [projects, locale])
  return states
}

function Home({ onOpen, projects }: { onOpen: (section: Section) => void; projects: Project[] }) {
  const { locale } = useLocale()
  const states = useConnectorStates(projects)
  return <div className="flex flex-col gap-8">
    {GROUPS.map(group => <section key={group.label} aria-labelledby={`settings-${group.label}`} className="flex flex-col gap-3">
      <h2 id={`settings-${group.label}`} className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, group.label)}</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {group.entries.map(entry => { const { id, label, description, Icon } = entry; const state = states[id]; return <a key={id} href={href(entry)}
          onClick={event => { if (id !== 'health') { event.preventDefault(); onOpen(entry.opens ?? id as Section) } }}
          className="flex items-start gap-4 rounded-panel border border-line bg-surface p-5 shadow-sm transition hover:border-accent hover:shadow-md focus-visible:ring-2 focus-visible:ring-focus outline-none motion-reduce:transition-none">
          <span aria-hidden="true" className="flex size-11 flex-none items-center justify-center rounded-control bg-mint-soft text-accent"><Icon size={22} /></span>
          <span className="flex flex-col gap-1">
            <span className="font-bold text-navy">{message(locale, label)}</span>
            <span className="text-sm text-ink-muted">{message(locale, description)}</span>
            {state && <Badge variant={state.good ? 'rules' : 'outline'}>{state.text}</Badge>}
          </span>
        </a> })}
      </div>
    </section>)}
  </div>
}

/** The office's settings, for its administrator and its gestor de configuração: a home of cards, then each section
 * with a side menu. Nothing here shows a case. */
export default function SettingsPage({ section: initial }: { section: string | null }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const [section, setSection] = useState<Section | null>(SECTIONS.find(entry => entry.id === initial)?.id ?? null)
  const [projects, setProjects] = useState<Project[]>([])
  const allowed = Boolean(session && configures(session.roles))

  const loadProjects = useCallback(() => { listProjects().then(setProjects, () => setProjects([])) }, [])
  useEffect(() => { if (allowed) loadProjects() }, [allowed, loadProjects])

  function open(next: Section | null) {
    window.history.pushState(null, '', next ? `/settings/${next}` : '/settings')
    setSection(next)
  }

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>
  if (!allowed) return <p role="alert" className="text-ink-muted">{message(locale, 'admin.forbidden')}</p>

  const header = <div>
    <p className="text-sm font-bold text-accent">{session.tenant.display_name}</p>
    <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'admin.title')}</h1>
    {!section && <p className="mt-2 text-ink-muted">{message(locale, 'admin.home.lead')}</p>}
  </div>
  if (!section) return <section className="flex flex-col gap-8">{header}<Home onOpen={open} projects={projects} /></section>

  return <section className="flex flex-col gap-6">
    {header}
    <div className="grid gap-6 md:grid-cols-[14rem_minmax(0,1fr)]">
      <div className="flex flex-col gap-2">
        <Button variant="ghost" className="w-fit" onClick={() => open(null)}><ArrowLeft size={16} aria-hidden="true" />{message(locale, 'admin.title')}</Button>
        <div role="tablist" aria-orientation="vertical" aria-label={message(locale, 'admin.tabs.label')} className="flex flex-col gap-1">
          {SECTIONS.map(({ id, label, Icon }) => <button key={id} type="button" role="tab" id={`admin-tab-${id}`} aria-selected={section === id}
            aria-controls="admin-panel" onClick={() => open(id)}
            className="flex items-center gap-2 rounded-control px-3 py-2 text-left text-sm font-bold text-navy hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none aria-selected:bg-mint-soft aria-selected:text-accent">
            <Icon size={16} aria-hidden="true" />{message(locale, label)}
          </button>)}
        </div>
      </div>
      <div role="tabpanel" id="admin-panel" aria-labelledby={`admin-tab-${section}`}
        className="min-w-0 rounded-panel border border-line bg-surface p-6 shadow-sm">
        {section === 'members' && <MembersPanel projects={projects} />}
        {section === 'invitations' && <InvitationsPanel projects={projects} />}
        {section === 'roles' && <RolesPanel />}
        {section === 'team-profile' && <TeamProfilePanel />}
        {section === 'projects' && <ProjectsPanel projects={projects} onChanged={loadProjects} />}
        {section === 'labels' && <LabelsPanel projects={projects} />}
        {section === 'desks' && <DesksPanel projects={projects} />}
        {section === 'workspace' && <WorkspacePanel projects={projects} />}
        {section === 'model' && <ModelPanel />}
        {section === 'assistants' && <AiClientsPanel onOpenTools={() => open('mcp-tools')} />}
        {section === 'mcp-tools' && <McpToolsPanel />}
        {section === 'trail' && <TrailPanel />}
      </div>
    </div>
  </section>
}
