import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Bot, Link2, Pencil, Plus, Power, Settings2 } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { listPlatformAiClients, setAiClientStatus, type PlatformAiClient, type PlatformAiClients } from '../services/platform'
import CopyField from '../ui/CopyField'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import AssistantDialog, { reaches, scopeKey } from './AssistantDialog'
import RedirectsDialog from './RedirectsDialog'

type Open = { kind: 'register' } | { kind: 'edit' | 'redirects' | 'disable' | 'setup'; client: PlatformAiClient } | null

/** The step sign-in came back to (`?redirects=<client id>`), taken out of the address once read. */
function returningStep(): string | null {
  const params = new URLSearchParams(window.location.search)
  const clientId = params.get('redirects')
  if (clientId) window.history.replaceState(null, '', '/platform?tab=assistants')
  return clientId
}

/** The AI assistants the platform knows (roadmap CA3): each with its uses, status and reach (counted, never listed),
 * registering one, changing its name and uses, its return addresses in their own guarded step, disabling it with its
 * name typed when it is in use, and the values to paste in the assistant. Each change reloads the trail. */
export default function AssistantsCard({ onChanged }: { onChanged: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [screen, setScreen] = useState<PlatformAiClients | null>(null)
  const [open, setOpen] = useState<Open>(null)
  const [returning] = useState(returningStep)

  const load = useCallback(() => listPlatformAiClients().then(found => {
    setScreen(found)
    return found
  }, () => null), [])
  useEffect(() => {
    void load().then(found => {
      const client = found?.assistants.find(c => c.client_id === returning)
      if (client) setOpen({ kind: 'redirects', client })
    })
  }, [load, returning])

  const saved = () => {
    setOpen(null)
    void load()
    onChanged()
  }

  async function enable(client: PlatformAiClient) {
    const result = await setAiClientStatus(client.client_id, 'active')
    if (!result.ok) return toast.error({ key: 'admin.error.generic' })
    toast.success({ key: 'admin.saved' })
    saved()
  }

  function toggleStatus(client: PlatformAiClient) {
    if (client.status === 'disabled') return void enable(client)
    setOpen({ kind: 'disable', client })
  }

  const action = (label: string, icon: ReactNode, onClick: () => void) =>
    <Button size="sm" variant="ghost" onClick={onClick} aria-label={label} title={label}>{icon}</Button>

  return <Card className="gap-4">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 className="text-lg font-bold text-navy">{message(locale, 'admin.platform.assistants.title')}</h2>
        <p className="mt-1 max-w-3xl text-sm text-ink-muted">{message(locale, 'admin.platform.assistants.lead')}</p>
      </div>
      <Button onClick={() => setOpen({ kind: 'register' })}><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.assistants.register')}</Button>
    </div>
    {screen?.assistants.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'admin.platform.assistants.none')}</p>}
    <ul aria-label={message(locale, 'admin.platform.assistants.title')} className="flex flex-col gap-2">
      {screen?.assistants.map(client => <li key={client.client_id} className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-line px-3 py-2">
        <span className="flex min-w-0 flex-wrap items-center gap-2">
          <Bot size={16} aria-hidden="true" className="flex-none text-accent-secondary" />
          <strong className="text-navy">{client.name}</strong>
          <code className="text-xs text-ink-muted">{client.client_id}</code>
          <Badge variant={client.status === 'active' ? 'success' : 'outline'}>{message(locale, `admin.platform.assistants.status.${client.status}`)}</Badge>
          {client.scopes.map(scope => <Badge key={scope} variant={scope === 'andar42:build' ? 'ai' : 'rules'}>{message(locale, `admin.platform.assistants.use.${scopeKey(scope)}`)}</Badge>)}
          {client.scopes.length === 0 && <Badge variant="outline">{message(locale, 'admin.platform.assistants.noUse')}</Badge>}
          <span className="text-xs text-ink-muted">{message(locale, 'admin.platform.assistants.reach', { offices: client.reach.offices, connections: client.reach.connections })}</span>
        </span>
        <span className="flex items-center gap-1">
          {action(message(locale, 'admin.platform.assistants.editOf', { name: client.name }), <Pencil size={14} aria-hidden="true" />, () => setOpen({ kind: 'edit', client }))}
          {action(message(locale, 'admin.platform.assistants.redirectsOf', { name: client.name }), <Link2 size={14} aria-hidden="true" />, () => setOpen({ kind: 'redirects', client }))}
          {action(message(locale, 'admin.platform.assistants.setupOf', { name: client.name }), <Settings2 size={14} aria-hidden="true" />, () => setOpen({ kind: 'setup', client }))}
          {action(message(locale, client.status === 'active' ? 'admin.platform.assistants.disableOf' : 'admin.platform.assistants.enableOf', { name: client.name }),
            <Power size={14} aria-hidden="true" />, () => toggleStatus(client))}
        </span>
      </li>)}
    </ul>
    {open?.kind === 'register' && <AssistantDialog client={null} onClose={() => setOpen(null)} onSaved={saved} />}
    {open?.kind === 'edit' && <AssistantDialog client={open.client} onClose={() => setOpen(null)} onSaved={saved} />}
    {open?.kind === 'redirects' && <RedirectsDialog client={open.client} onClose={() => setOpen(null)} onSaved={saved} />}
    {open?.kind === 'disable' && <DisableDialog client={open.client} onClose={() => setOpen(null)} onSaved={saved} />}
    {open?.kind === 'setup' && screen && <SetupDialog client={open.client} setup={screen.setup} onClose={() => setOpen(null)} />}
  </Card>
}

/** Disabling: every connection stops at its next call. Asks for the name when the assistant is in use. */
function DisableDialog({ client, onClose, onSaved }: { client: PlatformAiClient; onClose: () => void; onSaved: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [confirmName, setConfirmName] = useState('')
  const inUse = reaches(client)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const result = await setAiClientStatus(client.client_id, 'disabled', inUse ? confirmName : undefined)
    if (!result.ok) return toast.error({ key: result.field === 'confirm_name' ? 'admin.platform.assistants.checkField' : 'admin.error.generic' })
    toast.success({ key: 'admin.saved' })
    onSaved()
  }

  return <Dialog open onOpenChange={value => { if (!value) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')}>
      <DialogTitle>{message(locale, 'admin.platform.assistants.disableOf', { name: client.name })}</DialogTitle>
      <DialogDescription>{inUse
        ? message(locale, 'admin.platform.assistants.disableInUse', { offices: client.reach.offices, connections: client.reach.connections })
        : message(locale, 'admin.platform.assistants.disableUnused')}</DialogDescription>
      <form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
        {inUse && <Field label={message(locale, 'admin.platform.assistants.confirmName', { name: client.name })}>
          <Input required value={confirmName} onChange={event => setConfirmName(event.target.value)} />
        </Field>}
        <Button type="submit" variant="destructive" className="w-fit">{message(locale, 'admin.platform.assistants.disable')}</Button>
      </form>
    </DialogContent>
  </Dialog>
}

/** What to paste in the assistant's own settings, for each use it has (after Kirya Core's `McpConnectionInstructions`). */
function SetupDialog({ client, setup, onClose }: { client: PlatformAiClient; setup: PlatformAiClients['setup']; onClose: () => void }) {
  const { locale } = useLocale()
  const builder = client.scopes.includes('andar42:build') && setup.builder_url
  return <Dialog open onOpenChange={value => { if (!value) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-2xl">
      <DialogTitle>{message(locale, 'admin.platform.assistants.setupOf', { name: client.name })}</DialogTitle>
      <DialogDescription>{message(locale, 'admin.platform.assistants.setupHint')}</DialogDescription>
      <div className="flex flex-col gap-3">
        <CopyField label={message(locale, 'admin.assistants.field.clientId')} value={client.client_id} />
        {client.scopes.includes('andar42:read') && <CopyField label={message(locale, 'admin.platform.assistants.officesUrl')} value={setup.mcp_url} />}
        {builder && <CopyField label={message(locale, 'admin.platform.assistants.builderUrl')} value={builder} />}
        {client.scopes.includes('andar42:build') && !setup.builder_url && <p className="text-sm text-warning">{message(locale, 'admin.platform.assistants.builderOff')}</p>}
        <CopyField label={message(locale, 'admin.assistants.field.authorizationUrl')} value={setup.authorization_url} />
        <CopyField label={message(locale, 'admin.assistants.field.tokenUrl')} value={setup.token_url} />
        {client.scopes.length > 0 && <CopyField label={message(locale, 'admin.assistants.field.scopes')} value={client.scopes.join(' ')} />}
      </div>
    </DialogContent>
  </Dialog>
}
