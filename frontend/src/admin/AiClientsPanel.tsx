import { Button } from '../components/ui/button'
import { useCallback, useEffect, useState } from 'react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { listAiClients, setAiClientAllowed, type AiClient } from '../services/admin'
import { useApply } from './useApply'

/** The AI assistants the office allows to read its work through MCP. Stopping one ends its access at once. */
export default function AiClientsPanel() {
  const { locale } = useLocale()
  const [clients, setClients] = useState<AiClient[] | null>(null)
  const load = useCallback(() => { listAiClients().then(setClients, () => setClients([])) }, [])
  useEffect(load, [load])
  const apply = useApply(load)

  if (clients === null) return null
  return <div className="flex flex-col gap-4">
    <p className="text-ink-muted">{message(locale, 'admin.assistants.intro')}</p>
    {clients.length === 0 && <p className="text-ink-muted">{message(locale, 'admin.assistants.none')}</p>}
    <ul className="flex flex-col gap-3">
      {clients.map(client => <li key={client.client_id} className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-line p-4">
        <span className="flex flex-col">
          <strong className="text-ink">{client.client_name}</strong>
          <span className="text-sm text-ink-muted">{message(locale, client.allowed ? 'admin.assistants.allowed' : 'admin.assistants.notAllowed')}</span>
        </span>
        <Button type="button" variant={client.allowed ? 'outline' : 'default'}
          onClick={() => void apply(setAiClientAllowed(client.client_id, !client.allowed))}>
          {message(locale, client.allowed ? 'admin.assistants.disallow' : 'admin.assistants.allow')}</Button>
      </li>)}
    </ul>
  </div>
}
