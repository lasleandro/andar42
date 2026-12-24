import { useCallback, useEffect, useState } from 'react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { Bot } from 'lucide-react'
import { listDesks, setAgentProfile, type Desk, type Profile, type Project, type TeamProfile } from '../services/admin'
import { Field } from '../ui/controls'
import ProfileFields, { useTeamProfile } from './ProfileFields'
import { useApply } from './useApply'
import { NativeSelect } from '../components/ui/native-select'

/** A desk, by the name the office gave it ("Nomes e rótulos"), and its agent's profile, as a person's. */
function DeskRow({ desk, lists, onProfile }: { desk: Desk; lists: TeamProfile | null; onProfile: (profile: Profile) => void }) {
  const { locale } = useLocale()
  return <li className="flex flex-wrap items-end gap-3 rounded-control border border-line p-4">
    <strong className="min-w-56 flex-1 text-navy">{desk.title}</strong>
    {desk.agent && lists && <div className="flex w-full flex-wrap items-center gap-3 border-t border-line pt-3">
      <span className="flex items-center gap-1.5 text-sm font-semibold text-navy"><Bot size={16} aria-hidden="true" className="text-ai" />
        {message(locale, 'admin.desks.agent', { name: desk.agent.name })}</span>
      <ProfileFields name={desk.agent.name} lists={lists} value={desk.agent} onChange={onProfile} />
    </div>}
  </li>
}

/** A project's desks and the profile of each desk's agent. Their names are renamed in "Nomes e rótulos"
 * (`LabelsPanel`, roadmap WB6). */
export default function DesksPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [projectId, setProjectId] = useState<number | null>(null)
  const [desks, setDesks] = useState<Desk[]>([])
  const current = projectId ?? projects[0]?.id ?? null
  const lists = useTeamProfile()

  const load = useCallback(() => {
    if (current !== null) listDesks(current).then(setDesks, () => setDesks([]))
  }, [current])
  useEffect(load, [load])
  const apply = useApply(load)

  if (current === null) return <p className="text-ink-muted">{message(locale, 'admin.desks.empty')}</p>
  return <div className="flex flex-col gap-4">
    {projects.length > 1 && <Field label={message(locale, 'admin.desks.project')}>
      <NativeSelect value={current} onChange={event => setProjectId(Number(event.target.value))}>
        {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
      </NativeSelect>
    </Field>}
    <ul className="flex flex-col gap-3">
      {desks.map(desk => <DeskRow key={desk.key} desk={desk} lists={lists}
        onProfile={profile => void apply(setAgentProfile(current, desk.key, profile))} />)}
    </ul>
  </div>
}
