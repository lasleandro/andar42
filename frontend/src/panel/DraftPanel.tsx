import { Button } from '../components/ui/button'
import { useState, type FormEvent } from 'react'
import { ExternalLink, FileText, Link2, Save } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { setDraft, type DraftDetail, type TaskDetail } from '../services/panel'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { Input } from '../components/ui/input'
import { Badge } from '../components/ui/badge'
import { draftNoun, titled } from '../words/words'
import { useWords } from '../words/WordsContext'

const DRAFT_ERRORS = ['TASK_NOT_OPEN', 'VALIDATION_FAILED', 'CONFLICT'] as const

/** The run's draft: its document, the fields filled and those without a source, recipients and subject. */
export function DraftSummary({ draft }: { draft: DraftDetail }) {
  const { locale } = useLocale()
  const unsourced = draft.fields.filter(field => field.value === null)
  return <div className="flex flex-col gap-3">
    <div className="flex flex-wrap items-center gap-2">
      {draft.document_url
        ? <Button asChild variant="outline"><a href={draft.document_url} target="_blank" rel="noopener noreferrer">
          <ExternalLink size={16} aria-hidden="true" />{message(locale, 'panel.draft.open')}</a></Button>
        : <p className="text-sm text-ink-muted">{message(locale, draft.simulated ? 'panel.draft.simulated' : 'panel.draft.noDocument')}</p>}
      {draft.manual && <Badge variant="outline">{message(locale, 'panel.draft.manual')}</Badge>}
    </div>
    {unsourced.length > 0 && <p role="note" className="text-sm text-warning">
      {message(locale, 'panel.draft.unsourced', { fields: unsourced.map(field => field.name).join(', ') })}</p>}
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
      <dt className="font-semibold text-ink">{message(locale, 'panel.draft.recipients')}</dt>
      <dd>{draft.recipients.join(', ') || message(locale, 'panel.draft.noRecipients')}</dd>
      <dt className="font-semibold text-ink">{message(locale, 'panel.draft.subject')}</dt><dd>{draft.subject}</dd>
    </dl>
  </div>
}

/** What an approval binds: the version's text, and what changed from the version before. */
function Review({ draft }: { draft: DraftDetail }) {
  const { locale } = useLocale()
  if (!draft.review) return null
  return <section aria-labelledby="review-title" className="flex flex-col gap-2">
    <h4 id="review-title" className="font-bold text-ink">{message(locale, 'panel.draft.review')}</h4>
    <p className="text-xs text-ink-muted">{message(locale, 'panel.draft.revision', { revision: draft.review.revision_id ?? '-' })}</p>
    <ol aria-label={message(locale, 'panel.draft.differences')} className="diff">
      {draft.review.differences.map((line, index) => <li key={index} className={`diff-${line.change}`}>
        <span className="sr-only">{message(locale, `panel.draft.change.${line.change}`)} </span>{line.text || ' '}
      </li>)}
    </ol>
  </section>
}

/** For the person writing it: link a document written by hand, or change the recipients. */
function DraftEditor({ task, draft, onSaved }: { task: TaskDetail; draft: DraftDetail; onSaved: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const words = useWords()
  const [link, setLink] = useState('')
  const [recipients, setRecipients] = useState(draft.recipients.join(', '))

  async function save(event: FormEvent) {
    event.preventDefault()
    const list = recipients.split(',').map(item => item.trim()).filter(Boolean)
    const changed = list.join(',') !== draft.recipients.join(',')
    const outcome = await setDraft(task.id, { ...(link.trim() ? { document_url: link.trim() } : {}), ...(changed ? { recipients: list } : {}) })
    if (!outcome.ok) {
      const known = (DRAFT_ERRORS as readonly string[]).includes(outcome.code)
      return toast.error(message(locale, known ? `panel.draft.error.${outcome.code as typeof DRAFT_ERRORS[number]}` : 'panel.error.generic'))
    }
    toast.success({ key: 'panel.draft.saved' })
    setLink('')
    onSaved()
  }

  return <form className="flex flex-col gap-3" onSubmit={event => void save(event)}>
    <Field label={message(locale, 'panel.draft.link')}>
      <Input type="url" value={link} maxLength={512} placeholder="https://docs.google.com/document/d/..."
        onChange={event => setLink(event.target.value)} />
    </Field>
    <Field label={message(locale, 'panel.draft.recipientsEdit')}>
      <Input value={recipients} required onChange={event => setRecipients(event.target.value)} />
    </Field>
    <Button type="submit" variant="outline" className="self-start"><Save size={16} aria-hidden="true" />{message(locale, 'panel.draft.save', { noun: draftNoun(locale, words) })}</Button>
  </form>
}

export default function DraftPanel({ task, onSaved }: { task: TaskDetail; onSaved: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  const draft = task.draft
  if (!draft) return null
  const editable = task.status === 'open' && !draft.review && draft.status !== 'sent'
  return <section aria-labelledby="draft-title" className="flex flex-col gap-3 rounded-control border border-line p-4">
    <h3 id="draft-title" className="flex items-center gap-2 font-bold text-ink">
      <FileText size={18} aria-hidden="true" />{titled(draftNoun(locale, words))}
    </h3>
    <DraftSummary draft={draft} />
    <Review draft={draft} />
    {editable && <details>
      <summary className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-accent">
        <Link2 size={14} aria-hidden="true" />{message(locale, 'panel.draft.edit')}</summary>
      <DraftEditor task={task} draft={draft} onSaved={onSaved} />
    </details>}
  </section>
}
