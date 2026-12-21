import { Button } from '../components/ui/button'
import { BellRing, Check } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { acknowledgeAlert, type AlertItem } from '../services/panel'
import { useToast } from '../ui/ToastContext'
import { formatDateTime } from './labels'

/** The person's alerts waiting for notice, above the queue. Delivery by Chat or e-mail is not notice: "Ciente" is. */
export default function Alerts({ alerts, onAcknowledged }: { alerts: AlertItem[]; onAcknowledged: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  if (alerts.length === 0) return null

  async function acknowledge(alert: AlertItem) {
    const outcome = await acknowledgeAlert(alert.id)
    if (!outcome.ok) return toast.error(message(locale, 'panel.error.generic'))
    toast.success({ key: 'panel.alerts.acknowledged' })
    onAcknowledged()
  }

  return <section aria-labelledby="alerts-title" className="alert-strip">
    <h2 id="alerts-title" className="flex items-center gap-2 font-bold text-ink">
      <BellRing size={18} aria-hidden="true" />{message(locale, 'panel.alerts.title')}
    </h2>
    <ul className="flex flex-col gap-2">
      {alerts.map(alert => <li key={alert.id} className="alert-item">
        <span className="flex flex-col">
          <a className="font-semibold text-ink underline" href={`/cases/${alert.case_id}`}>{alert.title}</a>
          <span className="text-sm text-ink-muted">
            {alert.due_at && message(locale, 'panel.queue.due', { date: formatDateTime(locale, alert.due_at) })}
            {alert.escalation && ` · ${message(locale, 'panel.alerts.escalation')}`}
          </span>
        </span>
        <Button type="button" variant="outline" onClick={() => void acknowledge(alert)}>
          <Check size={16} aria-hidden="true" />{message(locale, 'panel.alerts.acknowledge')}
        </Button>
      </li>)}
    </ul>
  </section>
}
