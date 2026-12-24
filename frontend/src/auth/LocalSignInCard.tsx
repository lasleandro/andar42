import { Button } from '../components/ui/button'
import { useEffect, useId, useState, type FormEvent } from 'react'
import { KeyRound, LogIn } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { replacePage } from '../services/navigation'
import { getSession, localSignIn, localSignInAvailable } from '../services/session'
import { Field } from '../ui/controls'
import { Input } from '../components/ui/input'

/** Sign-in of the development administrator. Shown only where the server enables it, and only to no one signed in. */
export default function LocalSignInCard() {
  const { locale } = useLocale()
  const titleId = useId()
  const [shown, setShown] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    void Promise.all([localSignInAvailable(), getSession()]).then(([available, session]) => {
      if (active) setShown(available && session === null)
    })
    return () => { active = false }
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    // The development administrator is a platform operator, who starts on the offices (roadmap TS1).
    if (await localSignIn(email, password)) replacePage('/offices')
    else setFailed(true)
  }

  if (!shown) return null
  return <section aria-labelledby={titleId} className="rounded-panel border border-line bg-surface p-6 shadow-sm sm:p-8">
    <h2 id={titleId} className="flex items-center gap-2 text-sm font-semibold text-ink-muted">
      <KeyRound size={16} aria-hidden="true" />{message(locale, 'auth.local.title')}
    </h2>
    <p className="mt-2 text-sm text-ink-muted">{message(locale, 'auth.local.description')}</p>
    <form className="mt-4 flex flex-col gap-3 sm:max-w-sm" onSubmit={event => void submit(event)}>
      <Field label={message(locale, 'auth.local.email')}>
        <Input type="email" autoComplete="username" required value={email}
          onChange={event => { setEmail(event.target.value); setFailed(false) }} />
      </Field>
      <Field label={message(locale, 'auth.local.password')}>
        <Input type="password" autoComplete="current-password" required value={password}
          onChange={event => { setPassword(event.target.value); setFailed(false) }} />
      </Field>
      {failed && <p role="alert" className="text-sm text-danger">{message(locale, 'auth.local.failed')}</p>}
      <Button type="submit" className="self-start"><LogIn size={16} aria-hidden="true" />{message(locale, 'auth.local.submit')}</Button>
    </form>
  </section>
}
