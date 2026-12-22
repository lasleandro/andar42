import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { CircleHelp, FileText, Save } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getTaskObjects, reviewObject, type ReviewAttribute, type ReviewObject, type TaskDetail } from '../services/panel'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'

/** The input type of each attribute range; a reference or an outside identifier is typed as text. */
const INPUT_TYPE: Record<string, string> = { number: 'number', date: 'date' }

type Values = Record<string, string | boolean>

function initial(attributes: ReviewAttribute[]): Values {
  return Object.fromEntries(attributes.map(a => [a.name, a.range === 'flag' ? a.value === true : a.value == null ? '' : String(a.value)]))
}

/** The values as the server takes them: a number as a number, an empty field left out (removed). */
function submitted(attributes: ReviewAttribute[], values: Values): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const a of attributes) {
    const value = values[a.name]
    if (a.range === 'flag') out[a.name] = value === true
    else if (value !== '') out[a.name] = a.range === 'number' ? Number(value) : value
  }
  return out
}

function Evidence({ id, attribute }: { id: string; attribute: ReviewAttribute }) {
  const { locale } = useLocale()
  if (attribute.doubt) return <p id={id} className="flex items-center gap-1.5 text-xs text-warning">
    <CircleHelp size={14} aria-hidden="true" />{message(locale, 'panel.objects.doubt')}</p>
  const evidence = attribute.evidence
  return <p id={id} className="flex items-start gap-1.5 text-xs text-ink-muted">
    <FileText size={14} aria-hidden="true" className="mt-0.5 shrink-0" />
    <span>{evidence?.page ? message(locale, 'panel.objects.page', { page: evidence.page }) : message(locale, 'panel.objects.source')}
      {' '}<q>{evidence?.excerpt ?? ''}</q></span>
  </p>
}

function Control({ attribute, value, describedBy, onChange }: {
  attribute: ReviewAttribute; value: string | boolean; describedBy: string; onChange: (value: string | boolean) => void
}) {
  const { locale } = useLocale()
  if (attribute.range === 'flag') return <label className="flex items-center gap-2 text-sm text-ink">
    <input type="checkbox" checked={value === true} aria-describedby={describedBy} onChange={event => onChange(event.target.checked)} />
    {attribute.label}
  </label>
  const control = attribute.range === 'choice'
    ? <NativeSelect value={String(value)} required={attribute.required} aria-describedby={describedBy}
      onChange={event => onChange(event.target.value)}>
      <option value="">{message(locale, 'panel.objects.none')}</option>
      {attribute.choices.map(choice => <option key={choice} value={choice}>{choice}</option>)}
    </NativeSelect>
    : <Input type={INPUT_TYPE[attribute.range] ?? 'text'} value={String(value)} required={attribute.required}
      inputMode={attribute.range === 'money' ? 'decimal' : undefined} aria-describedby={describedBy}
      onChange={event => onChange(event.target.value)} />
  return <Field label={attribute.label}>{control}</Field>
}

function ObjectForm({ taskId, item, editable, onSaved }: { taskId: number; item: ReviewObject; editable: boolean; onSaved: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [values, setValues] = useState<Values>(() => initial(item.attributes))
  const [busy, setBusy] = useState(false)
  const titleId = `object-${item.id}-title`

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    const outcome = await reviewObject(taskId, item.id, item.revision, submitted(item.attributes, values))
    setBusy(false)
    if (outcome.ok) {
      toast.success({ key: 'panel.objects.saved' })
      return onSaved()
    }
    if (outcome.code === 'OBJECT_CONFLICT') {
      toast.error({ key: 'panel.objects.changed' })
      return onSaved()
    }
    toast.error({ key: outcome.code === 'OBJECT_INVALID' ? 'panel.objects.invalid' : 'panel.error.generic' })
  }

  return <form aria-labelledby={titleId} className="flex flex-col gap-3 rounded-control border border-line p-4" onSubmit={event => void save(event)}>
    <h3 id={titleId} className="flex flex-wrap items-center gap-2 font-bold text-ink">
      {item.label}{item.identifier && <span className="font-normal text-ink-muted">{item.identifier}</span>}
      <Badge variant="outline">{message(locale, `panel.objects.basis.${item.basis}`)}</Badge>
    </h3>
    <fieldset disabled={!editable || busy} className="flex flex-col gap-3">
      <legend className="sr-only">{item.label}</legend>
      {item.attributes.map(attribute => {
        const describedBy = `object-${item.id}-${attribute.name}-evidence`
        return <div key={attribute.name} className="flex flex-col gap-1">
          <Control attribute={attribute} value={values[attribute.name]} describedBy={describedBy}
            onChange={value => setValues(current => ({ ...current, [attribute.name]: value }))} />
          <Evidence id={describedBy} attribute={attribute} />
        </div>
      })}
    </fieldset>
    {editable && <Button type="submit" variant="outline" className="self-start" disabled={busy}>
      <Save size={16} aria-hidden="true" />{message(locale, 'panel.objects.confirm')}</Button>}
  </form>
}

/** The declared objects the task binds (roadmap ON3 step 4): each value beside its evidence, to confirm or correct
 *  before deciding. The server validates again. Nothing shows when the task binds none. */
export default function ObjectReview({ task }: { task: TaskDetail }) {
  const { locale } = useLocale()
  const [items, setItems] = useState<ReviewObject[]>([])
  const load = useCallback(() => { getTaskObjects(task.id, locale).then(setItems, () => setItems([])) }, [task.id, locale])
  useEffect(load, [load])
  if (items.length === 0) return null
  const editable = task.status === 'open' && task.mine
  return <section aria-labelledby="objects-title" className="flex flex-col gap-3">
    <h3 id="objects-title" className="font-bold text-ink">{message(locale, 'panel.objects.title')}</h3>
    {items.map(item => <ObjectForm key={`${item.id}-${item.revision}`} taskId={task.id} item={item} editable={editable} onSaved={load} />)}
  </section>
}
