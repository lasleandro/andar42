import { useState, type FormEvent } from 'react'
import { Info, PlugZap, Plus } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { useLocale, type Locale } from '../localeContext'
import { message } from '../messages'
import { formatDateTime, labelOr } from '../panel/labels'
import { createCarteira, newIdempotencyKey, type InstallationStep, type Project } from '../services/admin'
import { Field } from '../ui/controls'
import AutomationSection from './AutomationSection'
import ModelProfilesSection from './ModelProfilesSection'
import { useApply } from './useApply'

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

/** A step of the project's history in words: "Instalado na versão 1 · 22/12/2026 10:00". */
function stepText(locale: Locale, step: InstallationStep) {
  const version = step.to ?? step.from
  return [message(locale, `admin.projects.step.${step.action}`), version && message(locale, 'admin.projects.version', { version }),
    formatDateTime(locale, step.at)].filter(Boolean).join(' · ')
}

/** The tenant's projects (roadmap WB4 step 6): what the Andar 42 team installed, at which version, the connections a
 * project still waits for and its history, read-only; and the carteiras, which the office adds itself. */
export default function ProjectsPanel({ projects, onChanged }: { projects: Project[]; onChanged: () => void }) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-6">
    <p className="flex items-center gap-2 rounded-control bg-mint-soft p-4 text-sm text-ink">
      <Info size={16} aria-hidden="true" className="flex-none text-accent" />{message(locale, 'admin.projects.byTeam')}</p>
    {projects.length === 0 && <p className="text-ink-muted">{message(locale, 'admin.projects.empty')}</p>}
    <ul className="flex flex-col gap-4">
      {projects.map(project => <li key={project.id} className="flex flex-col gap-3 rounded-control border border-line p-4">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-semibold text-ink">{project.name} <span className="text-sm font-normal text-ink-muted">{project.project_key}</span></p>
          {project.template_version && <Badge variant="outline">
            {project.template_name ?? project.template_key} · {message(locale, 'admin.projects.version', { version: project.template_version })}</Badge>}
          {project.status && project.status !== 'active' && <Badge variant="warning">{labelOr(locale, `admin.projects.status.${project.status}`, project.status)}</Badge>}
        </div>
        {(project.missing ?? []).length > 0 && <p className="flex items-center gap-2 text-sm text-warning">
          <PlugZap size={16} aria-hidden="true" />{message(locale, 'admin.projects.missing', {
            kinds: (project.missing ?? []).map(kind => labelOr(locale, `admin.projects.connection.${kind}`, kind)).join(', ') })}</p>}
        {(project.history ?? []).length > 0 && <details>
          <summary className="cursor-pointer text-sm font-semibold text-accent">{message(locale, 'admin.projects.history')}</summary>
          <ol className="mt-2 flex flex-col gap-1 text-sm text-ink-muted">{[...(project.history ?? [])].reverse().map(step =>
            <li key={`${step.at}-${step.action}`}>{stepText(locale, step)}{step.notes && ` · ${step.notes}`}</li>)}</ol>
        </details>}
        <p className="text-sm text-ink-muted">
          {project.carteiras.length ? project.carteiras.map(item => item.name).join(', ') : message(locale, 'admin.projects.noCarteiras')}
        </p>
        <NewCarteira project={project} onCreated={onChanged} />
        <AutomationSection project={project} />
        <ModelProfilesSection project={project} />
      </li>)}
    </ul>
  </div>
}
