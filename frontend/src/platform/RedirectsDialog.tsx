import { useState, type FormEvent } from 'react'
import { ShieldAlert } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { Input } from '../components/ui/input'
import { Textarea } from '../components/ui/textarea'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { setAiClientRedirects, type PlatformAiClient } from '../services/platform'
import { SIGN_IN_URL } from '../services/session'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { lines } from './AssistantDialog'

/** Where the step keeps the addresses typed while the operator signs in again. */
export const pendingKey = (clientId: string) => `andar42.redirects.${clientId}`

/** The console's address of this step, which sign-in returns to (`RETURN_TO` in `api/auth.py`). */
export const returnTo = (clientId: string) => `/platform?tab=assistants&redirects=${clientId}`

/** Changing an assistant's return addresses (roadmap CA3): they receive the sign-in code of everyone who connects it,
 * in every office that allows it, so the step shows what is added and removed and the reach, asks for the name typed,
 * and, when the server asks for a recent sign-in, offers to sign in again with Google and come back here with the
 * addresses kept.
 * Every operator then sees a notice of the change. */
export default function RedirectsDialog({ client, onClose, onSaved }: {
  client: PlatformAiClient; onClose: () => void; onSaved: () => void
}) {
  const { locale } = useLocale()
  const toast = useToast()
  const [text, setText] = useState(() => sessionStorage.getItem(pendingKey(client.client_id)) ?? client.redirect_uris.join('\n'))
  const [confirmName, setConfirmName] = useState('')
  const [refused, setRefused] = useState<string | undefined>()
  const [signInAgain, setSignInAgain] = useState(false)
  const typed = lines(text)
  const added = typed.filter(uri => !client.redirect_uris.includes(uri))
  const removed = client.redirect_uris.filter(uri => !typed.includes(uri))

  async function submit(event: FormEvent) {
    event.preventDefault()
    const result = await setAiClientRedirects(client.client_id, typed, confirmName)
    if (!result.ok && result.code === 'RECENT_SIGN_IN_REQUIRED') {
      sessionStorage.setItem(pendingKey(client.client_id), text)
      setSignInAgain(true)
      return
    }
    if (!result.ok) {
      setRefused(result.field?.startsWith('redirect_uris') ? 'redirect_uris' : result.field)
      return toast.error({ key: result.field ? 'admin.platform.assistants.checkField' : 'admin.error.generic' })
    }
    sessionStorage.removeItem(pendingKey(client.client_id))
    toast.success({ key: 'admin.saved' })
    onSaved()
  }

  const invalid = (field: string) => refused === field ? { 'aria-invalid': true } : {}
  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-2xl">
      <DialogTitle>{message(locale, 'admin.platform.assistants.redirectsOf', { name: client.name })}</DialogTitle>
      <DialogDescription>{message(locale, 'admin.platform.assistants.redirectsWhy')}</DialogDescription>
      <form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
        <Field label={message(locale, 'admin.platform.assistants.field.redirects')}>
          <Textarea required className="min-h-24 font-mono text-xs" value={text} onChange={event => setText(event.target.value)} {...invalid('redirect_uris')} />
        </Field>
        <p className="-mt-2 text-xs text-ink-muted">{message(locale, 'admin.platform.assistants.redirectsHint')}</p>
        {(added.length > 0 || removed.length > 0) && <div className="flex flex-col gap-1 rounded-control border border-warning bg-peach px-3 py-2 text-sm">
          <strong className="flex items-center gap-2 text-warning"><ShieldAlert size={16} aria-hidden="true" />
            {message(locale, 'admin.platform.assistants.reach', { offices: client.reach.offices, connections: client.reach.connections })}</strong>
          {added.map(uri => <span key={`+${uri}`} className="font-mono text-xs text-ink">+ {uri}</span>)}
          {removed.map(uri => <span key={`-${uri}`} className="font-mono text-xs text-ink-muted line-through">- {uri}</span>)}
        </div>}
        <Field label={message(locale, 'admin.platform.assistants.confirmName', { name: client.name })}>
          <Input required value={confirmName} onChange={event => setConfirmName(event.target.value)} {...invalid('confirm_name')} />
        </Field>
        {signInAgain
          ? <p role="alert" className="flex flex-wrap items-center gap-3 rounded-control border border-warning bg-peach px-3 py-2 text-sm text-ink">
            {message(locale, 'admin.platform.assistants.signInNeeded')}
            <a className="font-bold text-accent underline" href={`${SIGN_IN_URL}?return_to=${encodeURIComponent(returnTo(client.client_id))}`}>
              {message(locale, 'admin.platform.assistants.signInLink')}</a>
          </p>
          : <p className="text-xs text-ink-muted">{message(locale, 'admin.platform.assistants.signInAgain')}</p>}
        <Button type="submit" className="w-fit" disabled={added.length === 0 && removed.length === 0}>
          {message(locale, 'admin.platform.assistants.changeRedirects')}</Button>
      </form>
    </DialogContent>
  </Dialog>
}
