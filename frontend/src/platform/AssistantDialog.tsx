import { useState, type FormEvent } from 'react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { Input } from '../components/ui/input'
import { Textarea } from '../components/ui/textarea'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { changePlatformAiClient, registerPlatformAiClient, type AiScope, type PlatformAiClient } from '../services/platform'
import { Field, Toggle } from '../ui/controls'
import { useToast } from '../ui/ToastContext'

export const SCOPES: AiScope[] = ['andar42:read', 'andar42:build']
/** A scope as the screen names it (Kirya Core's `SCOPE_LABEL`). */
export const scopeKey = (scope: AiScope): 'offices' | 'builder' => scope === 'andar42:read' ? 'offices' : 'builder'
export const reaches = (client: PlatformAiClient) => client.reach.offices > 0 || client.reach.connections > 0
export const lines = (text: string) => text.split('\n').map(line => line.trim()).filter(Boolean)

/** The field a refusal names, as the dialog marks it: `redirect_uris.<line>` marks the addresses. */
const fieldOf = (field: string | undefined) => field?.startsWith('redirect_uris') ? 'redirect_uris' : field

/** Register an assistant, or change the name and uses of one (roadmap CA3). A new one offers nothing until a use is
 * chosen. Taking the offices' use away from an assistant in use asks for its name. The return addresses of a
 * registered assistant change in their own, guarded step (`RedirectsDialog`). */
export default function AssistantDialog({ client, onClose, onSaved }: {
  client: PlatformAiClient | null; onClose: () => void; onSaved: () => void
}) {
  const { locale } = useLocale()
  const toast = useToast()
  const [clientId, setClientId] = useState(client?.client_id ?? '')
  const [name, setName] = useState(client?.name ?? '')
  const [redirects, setRedirects] = useState('')
  const [scopes, setScopes] = useState<AiScope[]>(client?.scopes ?? [])
  const [confirmName, setConfirmName] = useState('')
  const [refused, setRefused] = useState<string | undefined>()
  const takesOfficesAway = client !== null && reaches(client) && client.scopes.includes('andar42:read') && !scopes.includes('andar42:read')

  const toggle = (scope: AiScope) => setScopes(current => current.includes(scope) ? current.filter(s => s !== scope) : [...current, scope])

  async function submit(event: FormEvent) {
    event.preventDefault()
    const ordered = SCOPES.filter(scope => scopes.includes(scope))
    const result = client === null
      ? await registerPlatformAiClient({ client_id: clientId.trim(), name: name.trim(), redirect_uris: lines(redirects), scopes: ordered })
      : await changePlatformAiClient(client.client_id, { name: name.trim(), scopes: ordered, ...(takesOfficesAway ? { confirm_name: confirmName } : {}) })
    if (!result.ok) {
      setRefused(fieldOf(result.field))
      return toast.error({ key: result.code === 'CONFLICT' ? 'admin.platform.assistants.taken' : result.field ? 'admin.platform.assistants.checkField' : 'admin.error.generic' })
    }
    toast.success({ key: 'admin.saved' })
    onSaved()
  }

  const invalid = (field: string) => refused === field ? { 'aria-invalid': true } : {}
  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-2xl">
      <DialogTitle>{client === null ? message(locale, 'admin.platform.assistants.register') : message(locale, 'admin.platform.assistants.editOf', { name: client.name })}</DialogTitle>
      <DialogDescription>{message(locale, client === null ? 'admin.platform.assistants.registerHint' : 'admin.platform.assistants.editHint')}</DialogDescription>
      <form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={message(locale, 'admin.platform.assistants.field.name')}>
            <Input required maxLength={150} value={name} onChange={event => setName(event.target.value)} {...invalid('name')} />
          </Field>
          <Field label={message(locale, 'admin.platform.assistants.field.clientId')}>
            <Input required disabled={client !== null} maxLength={255} value={clientId} onChange={event => setClientId(event.target.value)} {...invalid('client_id')} />
          </Field>
        </div>
        {client === null && <div className="flex flex-col gap-1">
          <Field label={message(locale, 'admin.platform.assistants.field.redirects')}>
            <Textarea required className="min-h-20 font-mono text-xs" value={redirects} placeholder="https://claude.ai/api/mcp/auth_callback"
              onChange={event => setRedirects(event.target.value)} {...invalid('redirect_uris')} />
          </Field>
          <p className="text-xs text-ink-muted">{message(locale, 'admin.platform.assistants.redirectsHint')}</p>
        </div>}
        <fieldset className="flex flex-col gap-3">
          <legend className="mb-2 text-xs font-semibold text-ink-muted">{message(locale, 'admin.platform.assistants.field.uses')}</legend>
          {SCOPES.map(scope => <div key={scope} className="flex items-start justify-between gap-4 rounded-control border border-line px-3 py-2">
            <span className="flex flex-col">
              <strong className="text-sm text-navy">{message(locale, `admin.platform.assistants.use.${scopeKey(scope)}`)}</strong>
              <span className="text-xs text-ink-muted">{message(locale, `admin.platform.assistants.use.${scopeKey(scope)}.sentence`)}</span>
            </span>
            <Toggle checked={scopes.includes(scope)} label={message(locale, `admin.platform.assistants.use.${scopeKey(scope)}`)} onChange={() => toggle(scope)} />
          </div>)}
        </fieldset>
        {takesOfficesAway && client && <Field label={message(locale, 'admin.platform.assistants.confirmOfficesOff', { offices: client.reach.offices, connections: client.reach.connections, name: client.name })}>
          <Input required value={confirmName} onChange={event => setConfirmName(event.target.value)} {...invalid('confirm_name')} />
        </Field>}
        <Button type="submit" className="w-fit">{message(locale, client === null ? 'admin.platform.assistants.registerAction' : 'admin.platform.assistants.save')}</Button>
      </form>
    </DialogContent>
  </Dialog>
}
