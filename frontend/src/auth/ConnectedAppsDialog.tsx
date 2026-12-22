import { useCallback, useEffect, useState } from 'react'
import { ExternalLink, Unplug } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getChatClients, listConnectedApps, revokeConnectedApp, type ChatClients, type ConnectedApp } from '../services/aiClients'
import CopyField from '../ui/CopyField'
import { useToast } from '../ui/ToastContext'

/** "Assistentes conectados" (roadmap MR5 step 1, after Kirya's `ConnectedAppsDialog`): the assistants connected
 * under the person's name in every office, each ended at once, and how to connect their own in this office. */
export default function ConnectedAppsDialog({ onClose }: { onClose: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [apps, setApps] = useState<ConnectedApp[] | null>(null)
  const [guide, setGuide] = useState<ChatClients | null>(null)
  const load = useCallback(() => { listConnectedApps().then(setApps, () => setApps([])) }, [])
  useEffect(load, [load])
  useEffect(() => { getChatClients().then(setGuide, () => setGuide(null)) }, [])

  async function revoke(app: ConnectedApp) {
    const outcome = await revokeConnectedApp(app.tenant_id, app.connection_id)
    if (!outcome.ok) return toast.error({ key: 'auth.connected.failed' })
    toast.success({ key: 'auth.connected.revoked' })
    load()
  }

  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'auth.connected.close')} className="max-w-2xl">
      <DialogTitle>{message(locale, 'auth.connected.title')}</DialogTitle>
      <DialogDescription>{message(locale, 'auth.connected.intro')}</DialogDescription>
      {apps !== null && apps.length === 0 && <p className="text-ink-muted">{message(locale, 'auth.connected.none')}</p>}
      <ul className="flex flex-col gap-2">
        {(apps ?? []).map(app => <li key={`${app.tenant_id}-${app.connection_id}`}
          className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-line p-3">
          <span className="flex flex-col">
            <strong className="text-ink">{app.client_name}</strong>
            <span className="text-sm text-ink-muted">{message(locale, 'auth.connected.where', {
              tenant: app.tenant, date: new Date(app.connected_at).toLocaleDateString(locale) })}</span>
          </span>
          <Button type="button" variant="outline" onClick={() => void revoke(app)}>
            <Unplug size={16} aria-hidden="true" />{message(locale, 'auth.connected.revoke')}</Button>
        </li>)}
      </ul>
      {guide && <section className="flex flex-col gap-3 border-t border-line pt-4">
        <h3 className="text-lg font-extrabold text-navy">{message(locale, 'auth.connected.howTitle')}</h3>
        {guide.clients.length === 0
          ? <p className="text-ink-muted">{message(locale, 'auth.connected.howNone')}</p>
          : <>
            <p className="text-ink">{message(locale, 'auth.connected.howIntro')}</p>
            <CopyField label={message(locale, 'auth.connected.mcpUrl')} value={guide.mcp_url} />
            {guide.clients.map(client => <div key={client.client_name} className="flex flex-col gap-2 rounded-control border border-line p-3">
              <strong className="text-ink">{client.client_name}</strong>
              {client.client_id
                ? <CopyField label={message(locale, 'auth.connected.clientId')} value={client.client_id} />
                : <p className="text-sm text-ink-muted">{message(locale, 'auth.connected.officeClient')}</p>}
              {client.open_url && client.kind === 'platform' && <a className="inline-flex items-center gap-1 self-start text-sm font-bold text-accent underline"
                href={client.open_url} target="_blank" rel="noopener noreferrer">
                <ExternalLink size={14} aria-hidden="true" />{message(locale, 'auth.connected.open', { client: client.client_name })}</a>}
            </div>)}
          </>}
      </section>}
    </DialogContent>
  </Dialog>
}
