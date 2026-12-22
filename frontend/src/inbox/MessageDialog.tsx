import { useId, useState } from 'react'
import { Textarea } from '../components/ui/textarea'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { newIdempotencyKey } from '../services/api'
import { MAX_MESSAGE, sendMessage, type MessageTo } from '../services/inbox'
import { useToast } from '../ui/ToastContext'
import PlatformDialog from '../ui/PlatformDialog'

/** Whom a message is for: a person by name, or an agent's desk, read by the people of its station (D-EN2). */
export type ComposeTarget = { projectId: number; to: MessageTo; name: string; station?: string }

/** Leaving a message (roadmap EN1): a short text for a colleague, sent once however often "Enviar" is pressed. */
export default function MessageDialog({ target, onClose, onSent }: { target: ComposeTarget; onClose: () => void; onSent: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const fieldId = useId()
  const [body, setBody] = useState('')
  const [key] = useState(newIdempotencyKey)
  const [sending, setSending] = useState(false)
  const [failed, setFailed] = useState(false)
  const text = body.trim()
  const description = 'desk' in target.to
    ? message(locale, 'panel.inbox.compose.forDesk', { agent: target.name, station: target.station ?? '' })
    : message(locale, 'panel.inbox.compose.forPerson', { name: target.name })

  async function send() {
    setSending(true)
    setFailed(false)
    const result = await sendMessage(target.projectId, target.to, text, key)
    setSending(false)
    if (!result.ok) { setFailed(true); return }
    toast.success(message(locale, 'panel.inbox.compose.sent', { name: target.name }))
    onSent()
    onClose()
  }

  return <PlatformDialog open title={message(locale, 'panel.inbox.compose.title', { name: target.name })} description={description}
    confirmLabel={message(locale, 'panel.inbox.compose.send')} confirmDisabled={text === '' || sending} initialFocusId={fieldId}
    onCancel={onClose} onConfirm={() => void send()}>
    <label htmlFor={fieldId} className="sr-only">{message(locale, 'panel.inbox.compose.label')}</label>
    <Textarea id={fieldId} value={body} maxLength={MAX_MESSAGE} rows={5} onChange={event => setBody(event.target.value)}
      placeholder={message(locale, 'panel.inbox.compose.placeholder')} />
    <p className="mt-1 text-right text-xs text-ink-muted">
      {message(locale, 'panel.inbox.compose.count', { count: body.length, max: MAX_MESSAGE })}</p>
    {failed && <p role="alert" className="text-sm font-semibold text-danger">{message(locale, 'panel.inbox.compose.failed')}</p>}
  </PlatformDialog>
}
