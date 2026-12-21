import { useCallback, useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { listDesks, renameDesk, type Desk, type Project } from '../services/admin'
import { Field } from '../ui/controls'
import { useApply } from './useApply'
import { NativeSelect } from '../components/ui/native-select'

const MAX_NAME = 40

/** A desk's name, edited in place; the template's name is shown beside it. */
function DeskRow({ desk, onSave }: { desk: Desk; onSave: (name: string) => void }) {
  const { locale } = useLocale()
  const [name, setName] = useState(desk.title)
  useEffect(() => setName(desk.title), [desk.title])
  const trimmed = name.trim()
  return <li className="flex flex-wrap items-end gap-3 rounded-control border border-line p-4">
    <div className="min-w-56 flex-1">
      <Field label={message(locale, 'admin.desks.name', { desk: desk.template_title })}>
        <Input value={name} maxLength={MAX_NAME} onChange={event => setName(event.target.value)} />
      </Field>
      {desk.title !== desk.template_title &&
        <p className="mt-1 text-xs text-ink-muted">{message(locale, 'admin.desks.template', { name: desk.template_title })}</p>}
    </div>
    <Button variant="outline" disabled={!trimmed || trimmed === desk.title}
      aria-label={message(locale, 'admin.desks.save', { desk: desk.template_title })} onClick={() => onSave(trimmed)}>
      {message(locale, 'admin.save')}
    </Button>
  </li>
}

/** The names a project's desks show in the office, the lists and the network. Only the name changes; the desk's
 * key, which grants and the flow point at, stays. */
export default function DesksPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [projectId, setProjectId] = useState<number | null>(null)
  const [desks, setDesks] = useState<Desk[]>([])
  const current = projectId ?? projects[0]?.id ?? null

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
      {desks.map(desk => <DeskRow key={desk.key} desk={desk}
        onSave={name => void apply(renameDesk(current, desk.key, name))} />)}
    </ul>
  </div>
}
