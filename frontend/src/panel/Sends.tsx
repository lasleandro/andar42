import { Send } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { SendRecord } from '../services/panel'
import { formatDateTime, labelOr } from './labels'
import { Badge } from '../components/ui/badge'

/** Each send of a case reconstructed for an audit (H16): rule, author, version, approval and receipt. No message body. */
export default function Sends({ sends }: { sends: SendRecord[] }) {
  const { locale } = useLocale()
  if (sends.length === 0) return null
  const none = message(locale, 'panel.sends.none')
  return <section aria-labelledby="sends-title" className="rounded-panel border border-line bg-surface p-6">
    <h2 id="sends-title" className="flex items-center gap-2 font-bold text-ink"><Send size={18} aria-hidden="true" />
      {message(locale, 'panel.sends.title')}</h2>
    <ul className="mt-3 flex flex-col gap-4">{sends.map(send => send.manual_send
      ? <li key={`manual-${send.draft_id}`} className="text-sm">
        <strong>{message(locale, 'panel.sends.manual')}</strong> · {send.sent_at && formatDateTime(locale, send.sent_at)}</li>
      : <li key={send.effect_id}>
        <p className="flex flex-wrap items-center gap-2">
          <Badge variant="outline" className="text-ink">{labelOr(locale, `panel.sends.status.${send.receipt?.status}`, send.receipt?.status ?? '')}</Badge>
          {send.receipt?.refusal && <span className="text-sm text-warning">{labelOr(locale, `panel.sends.refusal.${send.receipt.refusal}`, send.receipt.refusal)}</span>}
          {send.simulated && <Badge variant="outline">{message(locale, 'panel.simulation')}</Badge>}
        </p>
        <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="font-semibold">{message(locale, 'panel.sends.rule')}</dt>
          <dd>{send.rule && `${send.rule.flow} v${send.rule.flow_version} · ${send.rule.node} · ${send.rule.message_class}`}</dd>
          <dt className="font-semibold">{message(locale, 'panel.sends.author')}</dt>
          <dd>{send.author?.email ?? none}{send.author?.manual_document && ` (${message(locale, 'panel.draft.manual')})`}</dd>
          <dt className="font-semibold">{message(locale, 'panel.sends.version')}</dt>
          <dd className="break-all">{send.version?.revision_id ?? none}</dd>
          <dt className="font-semibold">{message(locale, 'panel.sends.approval')}</dt>
          <dd>{send.approval ? `${send.approval.approved_by ?? none} · ${send.approval.decided_at ? formatDateTime(locale, send.approval.decided_at) : ''}`
            + ` · ${message(locale, send.approval.matches ? 'panel.sends.matches' : 'panel.sends.differs')}` : none}</dd>
          <dt className="font-semibold">{message(locale, 'panel.sends.receipt')}</dt>
          <dd className="break-all">{send.receipt?.reference ?? none}{send.receipt?.completed_at && ` · ${formatDateTime(locale, send.receipt.completed_at)}`}</dd>
          <dt className="font-semibold">{message(locale, 'panel.sends.followUps')}</dt>
          <dd>{send.follow_ups?.length ? send.follow_ups.map(item =>
            `${item.rule} (${formatDateTime(locale, item.due_at)})${item.manual ? ` · ${message(locale, 'panel.draft.manual')}` : ''}`).join('; ') : none}</dd>
        </dl>
      </li>)}</ul>
  </section>
}
