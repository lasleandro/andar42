import { Button } from '../components/ui/button'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Send } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { createInvitation, listInvitations, newIdempotencyKey, revokeInvitation, type GrantInput, type Invitation,
  type Project } from '../services/admin'
import { Field } from '../ui/controls'
import { emptyGrant, GrantFields, grantComplete, grantLabel } from './grants'
import { useApply } from './useApply'
import { Input } from '../components/ui/input'

export default function InvitationsPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [invitations, setInvitations] = useState<Invitation[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [email, setEmail] = useState('')
  const [withGrant, setWithGrant] = useState(true)
  const [grant, setGrant] = useState<GrantInput>(emptyGrant)
  const [key, setKey] = useState(newIdempotencyKey)

  const load = useCallback(() => {
    listInvitations().then(rows => { setInvitations(rows); setFailed(false) }, () => setFailed(true))
  }, [])
  useEffect(load, [load])
  const apply = useApply(load)

  async function invite(event: FormEvent) {
    event.preventDefault()
    if (await apply(createInvitation(email.trim(), withGrant ? [grant] : [], key))) {
      setEmail('')
      setKey(newIdempotencyKey())
    }
  }

  return <div className="flex flex-col gap-6">
    <form className="flex flex-col gap-4 rounded-control bg-surface-raised p-4" onSubmit={event => void invite(event)}>
      <Field label={message(locale, 'admin.invitations.email')}>
        <Input type="email" required maxLength={255} value={email}
          onChange={event => { setEmail(event.target.value); setKey(newIdempotencyKey()) }} />
      </Field>
      <label className="flex items-center gap-2 text-sm text-ink">
        <input type="checkbox" checked={withGrant} onChange={event => setWithGrant(event.target.checked)} />
        {message(locale, 'admin.invitations.addGrant')}
      </label>
      {withGrant && <GrantFields value={grant} onChange={next => { setGrant(next); setKey(newIdempotencyKey()) }} projects={projects} />}
      <Button type="submit" className="self-start" disabled={withGrant && !grantComplete(grant)}>
        <Send size={16} aria-hidden="true" />{message(locale, 'admin.invitations.new')}
      </Button>
    </form>
    {failed && <p className="text-ink-muted">{message(locale, 'admin.loadFailed')}</p>}
    {invitations?.length === 0 && <p className="text-ink-muted">{message(locale, 'admin.invitations.empty')}</p>}
    <ul className="flex flex-col divide-y divide-line">
      {invitations?.map(invitation => <li key={invitation.id} className="flex flex-wrap items-center gap-3 py-4">
        <div className="min-w-48 flex-1">
          <p className="font-semibold text-ink">{invitation.email}</p>
          <p className="text-sm text-ink-muted">
            {[...invitation.grants.map(item => grantLabel(locale, item, projects)),
              message(locale, 'admin.invitations.validUntil', { date: new Date(invitation.expires_at).toLocaleDateString(locale) })].join(' · ')}
          </p>
        </div>
        <Button type="button" variant="outline" aria-label={message(locale, 'admin.invitations.revokeOf', { email: invitation.email })}
          onClick={() => void apply(revokeInvitation(invitation.id))}>{message(locale, 'admin.invitations.revoke')}</Button>
      </li>)}
    </ul>
  </div>
}
