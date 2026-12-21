import { Button } from '../components/ui/button'
import { useEffect, useState, type FormEvent } from 'react'
import { FolderPlus, Plus } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { createCarteira, createProject, listTemplates, newIdempotencyKey, type Project, type Template } from '../services/admin'
import { Field } from '../ui/controls'
import { useApply } from './useApply'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'

function NewCarteira({ project, onCreated }: { project: Project; onCreated: () => void }) {
  const { locale } = useLocale()
  const [name, setName] = useState('')
  const [key, setKey] = useState(newIdempotencyKey)
  const apply = useApply(onCreated)

  async function create(event: FormEvent) {
    event.preventDefault()
    if (await apply(createCarteira(project.id, name.trim(), key))) {
      setName('')
      setKey(newIdempotencyKey())
    }
  }

  return <form className="flex flex-wrap items-end gap-2" onSubmit={event => void create(event)}>
    <Field label={message(locale, 'admin.projects.carteiraName')}>
      <Input required maxLength={255} value={name}
        onChange={event => { setName(event.target.value); setKey(newIdempotencyKey()) }} />
    </Field>
    <Button type="submit" variant="outline" aria-label={message(locale, 'admin.projects.newCarteiraIn', { project: project.name })}>
      <Plus size={16} aria-hidden="true" />{message(locale, 'admin.projects.newCarteira')}
    </Button>
  </form>
}

export default function ProjectsPanel({ projects, onChanged }: { projects: Project[]; onChanged: () => void }) {
  const { locale } = useLocale()
  const [templates, setTemplates] = useState<Template[]>([])
  const [template, setTemplate] = useState('')
  const [name, setName] = useState('')
  const [projectKey, setProjectKey] = useState('')
  const [key, setKey] = useState(newIdempotencyKey)
  const apply = useApply(onChanged)

  useEffect(() => {
    listTemplates().then(rows => { setTemplates(rows); setTemplate(rows[0]?.key ?? '') }, () => setTemplates([]))
  }, [])

  async function create(event: FormEvent) {
    event.preventDefault()
    if (await apply(createProject(template, projectKey, name.trim(), key))) {
      setName('')
      setProjectKey('')
      setKey(newIdempotencyKey())
    }
  }

  const edited = <T,>(set: (value: T) => void) => (value: T) => { set(value); setKey(newIdempotencyKey()) }
  return <div className="flex flex-col gap-6">
    <form className="flex flex-col gap-4 rounded-control bg-surface-raised p-4" onSubmit={event => void create(event)}>
      <Field label={message(locale, 'admin.projects.template')}>
        <NativeSelect value={template} onChange={event => edited(setTemplate)(event.target.value)}>
          {templates.map(item => <option key={item.key} value={item.key}>{item.name}</option>)}
        </NativeSelect>
      </Field>
      <Field label={message(locale, 'admin.projects.name')}>
        <Input required maxLength={255} value={name} onChange={event => edited(setName)(event.target.value)} />
      </Field>
      <Field label={message(locale, 'admin.projects.key')}>
        <Input required pattern="[a-z][a-z0-9\-]{1,62}" value={projectKey}
          onChange={event => edited(setProjectKey)(event.target.value)} />
      </Field>
      <Button type="submit" className="self-start" disabled={!template}>
        <FolderPlus size={16} aria-hidden="true" />{message(locale, 'admin.projects.new')}
      </Button>
    </form>
    {projects.length === 0 && <p className="text-ink-muted">{message(locale, 'admin.projects.empty')}</p>}
    <ul className="flex flex-col gap-4">
      {projects.map(project => <li key={project.id} className="rounded-control border border-line p-4">
        <p className="font-semibold text-ink">{project.name} <span className="text-sm font-normal text-ink-muted">{project.project_key}</span></p>
        <p className="mt-2 text-sm text-ink-muted">
          {project.carteiras.length ? project.carteiras.map(item => item.name).join(', ') : message(locale, 'admin.projects.noCarteiras')}
        </p>
        <div className="mt-3"><NewCarteira project={project} onCreated={onChanged} /></div>
      </li>)}
    </ul>
  </div>
}
