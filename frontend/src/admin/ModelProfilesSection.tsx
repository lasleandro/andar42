import { useCallback, useEffect, useState } from 'react'
import { Cpu } from 'lucide-react'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getModelProfiles, setModelProfile, type ModelProfiles, type Project } from '../services/admin'
import { Field } from '../ui/controls'
import { useApply } from './useApply'

const DEFAULT = ''

/** The model profiles of the project's template (roadmap MS5): for each, which of the office's models it uses, and
 * what each step spent with the model in the last days. Nothing shows when the template declares no profile. */
export default function ModelProfilesSection({ project }: { project: Project }) {
  const { locale } = useLocale()
  const [data, setData] = useState<ModelProfiles | null>(null)
  const load = useCallback(() => { getModelProfiles(project.id).then(setData).catch(() => setData(null)) }, [project.id])
  useEffect(load, [load])
  const apply = useApply(load)
  if (!data?.profiles?.length) return null
  const defaultName = message(locale, 'admin.projects.models.default', { model: data.default ?? '-' })
  return <section aria-label={message(locale, 'admin.projects.models.title', { project: project.name })} className="flex flex-col gap-2">
    <p className="flex items-center gap-2 text-sm font-semibold text-navy"><Cpu size={16} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.projects.models.heading')}</p>
    <p className="text-sm text-ink-muted">{message(locale, 'admin.projects.models.lead')}</p>
    <ul className="flex flex-col gap-2">{data.profiles.map(profile => <li key={profile.key}
      className="flex flex-wrap items-end justify-between gap-3 rounded-control bg-mint-soft p-3">
      <div className="flex flex-col gap-1">
        <p className="font-semibold text-ink">{profile.key}</p>
        <p className="text-xs text-ink-muted">{profile.description}</p>
      </div>
      <Field label={message(locale, 'admin.projects.models.model')}>
        <NativeSelect value={profile.model ?? DEFAULT}
          onChange={event => void apply(setModelProfile(project.id, profile.key, event.target.value || null))}>
          <option value={DEFAULT}>{defaultName}</option>
          {data.models.map(model => <option key={model} value={model}>{model}</option>)}
        </NativeSelect>
      </Field>
    </li>)}</ul>
    {data.usage.length > 0 && <ul aria-label={message(locale, 'admin.projects.models.usage')} className="flex flex-col gap-1 text-xs text-ink-muted">
      {data.usage.map(step => <li key={`${step.flow}.${step.node}.${step.model}`}>
        {message(locale, 'admin.projects.models.spent', { step: `${step.flow}.${step.node}`, model: step.model,
          calls: step.calls, input: step.input_tokens, output: step.output_tokens })}</li>)}
    </ul>}
  </section>
}
