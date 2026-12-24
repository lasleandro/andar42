import { Button } from '../components/ui/button'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { KeyRound, Plus, PlugZap, Trash2 } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { addModel, checkModelKey, getModelCredential, removeModel, removeModelKey, setModelKey, type ModelCredential,
  type RegisteredModel } from '../services/admin'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { useApply } from './useApply'
import { Input } from '../components/ui/input'
import { Badge } from '../components/ui/badge'

const OUTCOMES = {
  ok: 'admin.model.outcome.ok',
  not_configured: 'admin.model.outcome.not_configured',
  authentication_failed: 'admin.model.outcome.authentication_failed',
  quota_exhausted: 'admin.model.outcome.quota_exhausted',
  provider_unavailable: 'admin.model.outcome.provider_unavailable',
} as const
type OutcomeKey = typeof OUTCOMES[keyof typeof OUTCOMES] | 'admin.model.outcome.other'

function outcomeKey(outcome: string): OutcomeKey {
  return Object.hasOwn(OUTCOMES, outcome) ? OUTCOMES[outcome as keyof typeof OUTCOMES] : 'admin.model.outcome.other'
}

const stateVariant = (state: string | undefined) => state === 'ok' ? 'success' : state === 'failing' ? 'danger' : 'outline'

/** The models the office registered beside the default (roadmap MS5), for the model profiles of its projects: each
 * tested on its own, removed when no profile uses it; and another one added. */
function OtherModels({ models, onCheck, onChanged }: {
  models: RegisteredModel[]; onCheck: (model: string) => void; onChanged: () => void
}) {
  const { locale } = useLocale()
  const apply = useApply(onChanged)
  const [model, setModel] = useState('')
  async function add(event: FormEvent) {
    event.preventDefault()
    if (await apply(addModel(model.trim()))) setModel('')
  }
  return <section aria-label={message(locale, 'admin.model.others')} className="flex flex-col gap-3">
    <h3 className="font-semibold text-navy">{message(locale, 'admin.model.others')}</h3>
    <p className="text-sm text-ink-muted">{message(locale, 'admin.model.othersLead')}</p>
    <ul className="flex flex-col gap-2">{models.map(found => <li key={found.id}
      className="flex flex-wrap items-center gap-3 rounded-control bg-surface-raised p-3">
      <Badge variant={stateVariant(found.state)}>{message(locale, `admin.model.state.${found.state}`)}</Badge>
      <span className="font-semibold text-ink">{found.model}</span>
      <Button type="button" variant="outline" size="sm" aria-label={message(locale, 'admin.model.checkOf', { model: found.model })}
        onClick={() => onCheck(found.model)}><PlugZap size={14} aria-hidden="true" /></Button>
      <Button type="button" variant="outline" size="sm" aria-label={message(locale, 'admin.model.removeOf', { model: found.model })}
        onClick={() => void apply(removeModel(found.id))}><Trash2 size={14} aria-hidden="true" /></Button>
    </li>)}</ul>
    <form className="flex flex-wrap items-end gap-2" onSubmit={event => void add(event)}>
      <Field label={message(locale, 'admin.model.newModel')}>
        <Input required maxLength={100} value={model} onChange={event => setModel(event.target.value)} />
      </Field>
      <Button type="submit" variant="outline"><Plus size={16} aria-hidden="true" />{message(locale, 'admin.model.add')}</Button>
    </form>
  </section>
}

/** The office's Gemini key: set or replace it (never shown back), with its default model; test it, remove it; and
 * the other models registered under it. */
export default function ModelPanel() {
  const { locale } = useLocale()
  const toast = useToast()
  const [data, setData] = useState<ModelCredential | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [model, setModel] = useState('')

  const load = useCallback(() => {
    getModelCredential().then(found => { setData(found); setModel(found.model) }, () => setData(null))
  }, [])
  useEffect(load, [load])
  const apply = useApply(load)

  async function save(event: FormEvent) {
    event.preventDefault()
    if (await apply(setModelKey(apiKey.trim(), model.trim()))) setApiKey('')
  }

  async function check(other?: string) {
    const result = await checkModelKey(other)
    if (!result.ok) return toast.error({ key: 'admin.error.generic' })
    const key = outcomeKey(result.data.outcome)
    if (result.data.outcome === 'ok') toast.success({ key })
    else toast.error({ key })
    load()
  }

  if (data === null) return null
  return <div className="flex flex-col gap-5">
    <p className="text-ink-muted">{message(locale, 'admin.model.intro')}</p>
    {data.configured ? <div className="flex flex-wrap items-center gap-3 rounded-control bg-surface-raised p-4">
      <Badge variant={stateVariant(data.state)}>
        {message(locale, `admin.model.state.${data.state ?? 'unchecked'}`)}
      </Badge>
      <span className="font-semibold text-ink">{data.model}</span>
      {data.state === 'failing' && data.last_error && <span role="status" className="text-sm text-danger">{message(locale, outcomeKey(data.last_error))}</span>}
      {data.last_success_at && <span className="text-sm text-ink-muted">{message(locale, 'admin.model.lastSuccess')}: {new Date(data.last_success_at).toLocaleString(locale)}</span>}
    </div> : <p className="font-semibold text-ink">{message(locale, 'admin.model.notConfigured')}</p>}
    <form className="flex flex-col gap-4" onSubmit={event => void save(event)}>
      <Field label={message(locale, 'admin.model.key')}>
        <Input type="password" autoComplete="new-password" required minLength={20} maxLength={200}
          value={apiKey} onChange={event => setApiKey(event.target.value)}
          placeholder={message(locale, data.configured ? 'admin.model.keyPlaceholderSet' : 'admin.model.keyPlaceholderNew')} />
      </Field>
      <Field label={message(locale, 'admin.model.model')}>
        <Input required maxLength={100} value={model} onChange={event => setModel(event.target.value)} />
      </Field>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" ><KeyRound size={16} aria-hidden="true" />{message(locale, 'admin.model.save')}</Button>
        {data.configured && <Button type="button" variant="outline" onClick={() => void check()}>
          <PlugZap size={16} aria-hidden="true" />{message(locale, 'admin.model.check')}</Button>}
        {data.configured && <Button type="button" variant="outline" onClick={() => void apply(removeModelKey())}>
          <Trash2 size={16} aria-hidden="true" />{message(locale, 'admin.model.remove')}</Button>}
      </div>
    </form>
    {data.configured && <OtherModels models={(data.models ?? []).filter(found => !found.is_default)}
      onCheck={other => void check(other)} onChanged={load} />}
  </div>
}
