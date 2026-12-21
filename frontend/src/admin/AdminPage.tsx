import { useCallback, useEffect, useState } from 'react'
import { FolderKanban, MailPlus, Users } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import { listProjects, type Project } from '../services/admin'
import { getSession, SIGN_IN_URL } from '../services/session'
import InvitationsPanel from './InvitationsPanel'
import MembersPanel from './MembersPanel'
import ProjectsPanel from './ProjectsPanel'

type Tab = 'members' | 'invitations' | 'projects'
const TABS: { id: Tab; label: MessageKey; Icon: typeof Users }[] = [
  { id: 'members', label: 'admin.tabs.members', Icon: Users },
  { id: 'invitations', label: 'admin.tabs.invitations', Icon: MailPlus },
  { id: 'projects', label: 'admin.tabs.projects', Icon: FolderKanban },
]

/** The office's administration: members and their roles, invitations, projects and carteiras. */
export default function AdminPage() {
  const { locale } = useLocale()
  const [access, setAccess] = useState<'checking' | 'signedOut' | 'forbidden' | 'admin'>('checking')
  const [tab, setTab] = useState<Tab>('members')
  const [projects, setProjects] = useState<Project[]>([])

  const loadProjects = useCallback(() => { listProjects().then(setProjects, () => setProjects([])) }, [])
  useEffect(() => {
    let active = true
    void getSession().then(session => {
      if (!active) return
      const next = session === null ? 'signedOut' : session.roles.includes('tenant_admin') ? 'admin' : 'forbidden'
      setAccess(next)
      if (next === 'admin') loadProjects()
    })
    return () => { active = false }
  }, [loadProjects])

  if (access === 'checking') return null
  if (access === 'signedOut') return <a className="session-button is-primary" href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a>
  if (access === 'forbidden') return <p role="alert" className="text-ink-muted">{message(locale, 'admin.forbidden')}</p>
  return <section className="flex max-w-4xl flex-col gap-6">
    <h1 className="text-3xl font-extrabold tracking-tight text-ink">{message(locale, 'admin.title')}</h1>
    <div role="tablist" aria-label={message(locale, 'admin.tabs.label')} className="flex flex-wrap gap-2">
      {TABS.map(({ id, label, Icon }) => <button key={id} type="button" role="tab" id={`admin-tab-${id}`} aria-selected={tab === id}
        aria-controls="admin-panel" className={`btn ${tab === id ? 'is-primary' : ''}`} onClick={() => setTab(id)}>
        <Icon size={16} aria-hidden="true" />{message(locale, label)}
      </button>)}
    </div>
    <div role="tabpanel" id="admin-panel" aria-labelledby={`admin-tab-${tab}`}
      className="rounded-panel border border-line bg-surface p-6 shadow-sm">
      {tab === 'members' && <MembersPanel projects={projects} />}
      {tab === 'invitations' && <InvitationsPanel projects={projects} />}
      {tab === 'projects' && <ProjectsPanel projects={projects} onChanged={loadProjects} />}
    </div>
  </section>
}
