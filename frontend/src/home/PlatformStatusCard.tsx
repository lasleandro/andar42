import { useEffect, useId, useState } from 'react'
import { Activity, CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react'
import { useLocale, type Locale } from '../localeContext'
import { message } from '../messages'
import { getPlatformStatus, type PlatformStatus } from '../services/platformStatus'

/** Reason codes of `GET /health/ready` that have their own text; any other code gets the generic one. */
const REASON_MESSAGES = {
  database_unavailable: 'home.status.reason.databaseUnavailable',
  schema_not_current: 'home.status.reason.schemaNotCurrent',
} as const

function reasonText(locale: Locale, reason: string | undefined): string {
  if (reason === undefined) return message(locale, 'home.status.reason.noResponse')
  if (Object.hasOwn(REASON_MESSAGES, reason)) return message(locale, REASON_MESSAGES[reason as keyof typeof REASON_MESSAGES])
  return message(locale, 'home.status.reason.unknown', { code: reason })
}

function presentation(locale: Locale, status: PlatformStatus | null) {
  if (!status) return { Icon: LoaderCircle, tone: 'bg-surface-raised text-ink-muted', spin: true, label: message(locale, 'home.status.checking'), description: null }
  if (status.status === 'ready') return { Icon: CircleCheck, tone: 'bg-success/12 text-success', spin: false, label: message(locale, 'home.status.ready'), description: message(locale, 'home.status.readyDescription') }
  return { Icon: CircleAlert, tone: 'bg-danger/12 text-danger', spin: false, label: message(locale, 'home.status.unavailable'), description: reasonText(locale, status.reason) }
}

export default function PlatformStatusCard() {
  const { locale } = useLocale()
  const titleId = useId()
  const [status, setStatus] = useState<PlatformStatus | null>(null)

  useEffect(() => {
    let active = true
    void getPlatformStatus().then(result => { if (active) setStatus(result) })
    return () => { active = false }
  }, [])

  const { Icon, tone, spin, label, description } = presentation(locale, status)

  return (
    <section aria-labelledby={titleId} className="rounded-panel border border-line bg-surface p-6 shadow-sm sm:p-8">
      <h2 id={titleId} className="flex items-center gap-2 text-sm font-semibold text-ink-muted">
        <Activity size={16} aria-hidden="true" />
        {message(locale, 'home.status.title')}
      </h2>
      <div role="status" className="mt-5 flex items-center gap-4">
        <span className={`flex size-14 shrink-0 items-center justify-center rounded-full ${tone}`}>
          <Icon size={28} aria-hidden="true" className={spin ? 'animate-spin' : undefined} />
        </span>
        <div className="min-w-0">
          <p className="text-2xl font-bold text-ink">{label}</p>
          {description && <p className="mt-1 text-sm text-ink-muted">{description}</p>}
        </div>
      </div>
    </section>
  )
}
