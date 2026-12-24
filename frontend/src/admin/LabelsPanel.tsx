import { useCallback, useEffect, useMemo, useState } from 'react'
import { Eye, RotateCcw } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getLabels, setLabels, type LabelEntry, type Project } from '../services/admin'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { useReloadWords } from '../words/WordsContext'
import { errorText } from './grants'

/** The longest label the API keeps (`labels.MAX_LABEL`). */
const MAX_LABEL = 60
const KINDS: LabelEntry['kind'][] = ['project', 'term', 'function', 'desk', 'decision', 'state', 'milestone']

const shown = (entry: LabelEntry, drafts: Record<string, string>) => drafts[entry.key] ?? entry.value ?? entry.default

/** Two real sentences with the words as they are being typed, before anything is saved. */
function Preview({ entries, drafts }: { entries: LabelEntry[]; drafts: Record<string, string> }) {
  const { locale } = useLocale()
  const term = entries.find(entry => entry.kind === 'term' && entry.form === 'article')
  const fn = entries.find(entry => entry.kind === 'function')
  return <section aria-labelledby="labels-preview" className="flex flex-col gap-2 rounded-panel border border-line bg-mint-soft p-4">
    <h3 id="labels-preview" className="flex items-center gap-2 font-bold text-navy"><Eye size={16} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.labels.preview')}</h3>
    <ul aria-live="polite" className="flex flex-col gap-1 text-ink">
      {term && <li>{message(locale, 'admin.labels.preview.decided', { term: shown(term, drafts) })}</li>}
      {fn && <li>{message(locale, 'admin.labels.preview.tasks', { name: shown(fn, drafts) })}</li>}
    </ul>
  </section>
}

function LabelRow({ entry, value, onChange }: { entry: LabelEntry; value: string; onChange: (text: string) => void }) {
  const { locale } = useLocale()
  return <li className="flex flex-wrap items-end gap-3 rounded-control border border-line bg-surface p-3">
    <div className="min-w-56 flex-1">
      <Field label={message(locale, 'admin.labels.field', { word: entry.default })}>
        <Input value={value} maxLength={MAX_LABEL} onChange={event => onChange(event.target.value)} />
      </Field>
      {entry.form === 'article' && <p className="mt-1 text-xs text-ink-muted">{message(locale, 'admin.labels.article')}</p>}
    </div>
    {value !== entry.default && <Button variant="outline" onClick={() => onChange(entry.default)}
      aria-label={message(locale, 'admin.labels.reset', { word: entry.default })}>
      <RotateCcw size={16} aria-hidden="true" />{message(locale, 'admin.labels.resetShort')}</Button>}
  </li>
}

/** "Nomes e rótulos" (roadmap WB6): the words of a project the office may rename, in the language of the screen,
 * grouped by kind, each beside the template's, with a preview. Never keys, never structure, never the platform's
 * words. */
export default function LabelsPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const toast = useToast()
  const reloadWords = useReloadWords()
  const [projectId, setProjectId] = useState<number | null>(null)
  const [entries, setEntries] = useState<LabelEntry[]>([])
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const current = projectId ?? projects[0]?.id ?? null

  const load = useCallback(() => {
    if (current !== null) getLabels(current, locale).then(found => { setEntries(found); setDrafts({}) }, () => setEntries([]))
  }, [current, locale])
  useEffect(load, [load])

  const changes = useMemo(() => Object.fromEntries(entries
    .filter(entry => entry.key in drafts && drafts[entry.key].trim() !== (entry.value ?? entry.default))
    .map(entry => {
      const text = drafts[entry.key].trim()
      return [entry.key, text === '' || text === entry.default ? null : text]
    })), [entries, drafts])

  async function save() {
    if (current === null) return
    const outcome = await setLabels(current, locale, changes)
    if (!outcome.ok) {
      toast.error(outcome.code === 'VALIDATION_FAILED' ? message(locale, 'admin.labels.invalid') : errorText(locale, outcome.code))
      return
    }
    toast.success({ key: 'admin.saved' })
    load()
    reloadWords()
  }

  if (current === null) return <p className="text-ink-muted">{message(locale, 'admin.labels.empty')}</p>
  return <div className="flex flex-col gap-5">
    <p className="text-ink-muted">{message(locale, 'admin.labels.lead')}</p>
    {projects.length > 1 && <Field label={message(locale, 'admin.labels.project')}>
      <NativeSelect value={current} onChange={event => setProjectId(Number(event.target.value))}>
        {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
      </NativeSelect>
    </Field>}
    <Preview entries={entries} drafts={drafts} />
    {KINDS.map(kind => {
      const group = entries.filter(entry => entry.kind === kind)
      if (group.length === 0) return null
      return <section key={kind} aria-labelledby={`labels-${kind}`} className="flex flex-col gap-2">
        <h3 id={`labels-${kind}`} className="font-bold text-navy">{message(locale, `admin.labels.kind.${kind}`)}</h3>
        <ul className="flex flex-col gap-2">{group.map(entry => <LabelRow key={entry.key} entry={entry} value={shown(entry, drafts)}
          onChange={text => setDrafts(previous => ({ ...previous, [entry.key]: text }))} />)}</ul>
      </section>
    })}
    <Button className="self-start" disabled={Object.keys(changes).length === 0} onClick={() => void save()}>
      {message(locale, 'admin.save')}</Button>
  </div>
}
