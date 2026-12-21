import { useEffect, useState } from 'react'
import { LogIn, LogOut, Settings } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getSession, signOut, SIGN_IN_URL, type Session } from '../services/session'
import { useToast } from '../ui/ToastContext'
import TenantSwitcher from './TenantSwitcher'

/** The header's session area: who is signed in and where, with sign-out; or the way in. Nothing while it loads. */
export default function SessionMenu() {
  const { locale } = useLocale()
  const toast = useToast()
  const [session, setSession] = useState<Session | null | undefined>(undefined)

  useEffect(() => {
    let active = true
    void getSession().then(result => { if (active) setSession(result) })
    return () => { active = false }
  }, [])

  async function handleSignOut() {
    if (await signOut()) setSession(null)
    else toast.error({ key: 'auth.signOutFailed' })
  }

  if (session === undefined) return null
  if (session === null) {
    return <a className="session-button is-primary" href={SIGN_IN_URL}>
      <LogIn size={16} aria-hidden="true" />{message(locale, 'auth.signIn')}
    </a>
  }
  return <div className="session-menu">
    {session.roles.includes('tenant_admin') &&
      <a className="session-button" href="/admin"><Settings size={16} aria-hidden="true" />{message(locale, 'admin.nav')}</a>}
    <span className="session-identity">
      <TenantSwitcher currentName={session.tenant.display_name} />
      <span>{session.user.email}</span>
    </span>
    <button type="button" className="session-button" onClick={() => void handleSignOut()}>
      <LogOut size={16} aria-hidden="true" />{message(locale, 'auth.signOut')}
    </button>
  </div>
}
