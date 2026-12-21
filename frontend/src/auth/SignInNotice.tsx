import { useState } from 'react'
import { CircleAlert, X } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'

/** Reasons the sign-in callback sends back in `?signin=`; any other value gets the generic text. */
const REASON_MESSAGES = {
  not_invited: 'auth.notice.notInvited',
  no_tenant: 'auth.notice.noTenant',
  inactive: 'auth.notice.inactive',
  identity_conflict: 'auth.notice.identityConflict',
  unavailable: 'auth.notice.unavailable',
} as const

/** Takes the reason out of the address, so a reload or a shared link does not show the notice again. */
function takeReason(): string | null {
  const url = new URL(window.location.href)
  const reason = url.searchParams.get('signin')
  if (reason !== null) {
    url.searchParams.delete('signin')
    window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash)
  }
  return reason
}

export default function SignInNotice() {
  const { locale } = useLocale()
  const [reason, setReason] = useState(takeReason)
  if (reason === null) return null
  const key = Object.hasOwn(REASON_MESSAGES, reason) ? REASON_MESSAGES[reason as keyof typeof REASON_MESSAGES] : 'auth.notice.failed'

  return <section role="alert" className="flex items-start gap-4 rounded-panel border border-danger/30 bg-surface p-5 shadow-sm">
    <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-danger/12 text-danger">
      <CircleAlert size={22} aria-hidden="true" />
    </span>
    <div className="min-w-0 flex-1">
      <p className="font-bold text-ink">{message(locale, 'auth.notice.title')}</p>
      <p className="mt-1 text-sm text-ink-muted">{message(locale, key)}</p>
    </div>
    <button type="button" className="rounded-control p-1 text-ink-muted hover:bg-surface-raised" aria-label={message(locale, 'auth.notice.dismiss')}
      onClick={() => setReason(null)}>
      <X size={18} aria-hidden="true" />
    </button>
  </section>
}
