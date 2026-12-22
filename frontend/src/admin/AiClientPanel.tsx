import { useState, type ReactNode } from 'react'
import { ExternalLink, KeyRound, RefreshCw, Trash2, UserMinus, Wrench } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import {
  disconnectPerson, issueOfficeClient, revokeOfficeClient, rotateOfficeClient, setAssistantTool,
  type AiClientsScreen, type AiSetup, type Assistant, type OfficeClient,
} from '../services/aiClients'
import type { WriteResult } from '../services/api'
import CopyField from '../ui/CopyField'
import { useToast } from '../ui/ToastContext'
import EgressAck from './EgressAck'
import { errorText } from './grants'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="flex flex-col gap-3 border-t border-line pt-4">
    <h3 className="text-lg font-extrabold text-navy">{title}</h3>
    {children}
  </section>
}

/** One assistant, after Kirya's `AiClientPanel`: what it reads and what leaves, its tools (one switch each, from the
 * MCP registry), the people connected with it, and how to set it up; for Gemini Enterprise, the office's own client. */
export default function AiClientPanel({ assistant, setup, onScreen, onReload, onClose }: {
  assistant: Assistant; setup: AiSetup; onScreen: (screen: AiClientsScreen) => void; onReload: () => void; onClose: () => void
}) {
  const { locale } = useLocale()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const [asking, setAsking] = useState(false)
  const [secret, setSecret] = useState<{ client_id: string; client_secret: string } | null>(null)
  const office = assistant.kind === 'office'
  const client: OfficeClient | undefined = assistant.office_clients?.[0]

  async function run<T>(write: Promise<WriteResult<T>>, done: (data: T) => void) {
    setBusy(true)
    const outcome = await write
    setBusy(false)
    if (!outcome.ok) return toast.error(errorText(locale, outcome.code))
    toast.success({ key: 'admin.saved' })
    done(outcome.data)
  }

  const issue = () => {
    setAsking(false)
    void run(issueOfficeClient(assistant.key), data => { setSecret(data); onReload() })
  }

  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'admin.assistants.close')}>
      <DialogTitle>{assistant.name}</DialogTitle>
      <DialogDescription>{message(locale, office ? 'admin.assistants.panel.officeIntro' : 'admin.assistants.panel.intro', { assistant: assistant.name })}</DialogDescription>
      <ul className="flex list-disc flex-col gap-1 pl-5 text-ink">
        <li>{message(locale, 'admin.assistants.panel.reads')}</li>
        <li>{message(locale, 'admin.assistants.panel.leaves', { assistant: assistant.name })}</li>
      </ul>

      <Section title={message(locale, 'admin.assistants.panel.tools')}>
        <p className="text-sm text-ink-muted">{message(locale, 'admin.assistants.panel.toolsHelp')}</p>
        <ul className="flex flex-col gap-2">
          {assistant.tools.map(tool => <li key={tool.name} className="flex items-start justify-between gap-3 rounded-control border border-line p-3">
            <span className="flex min-w-0 flex-col">
              <span className="flex items-center gap-2 font-mono text-sm font-bold text-ink"><Wrench size={14} aria-hidden="true" className="text-accent" />{tool.name}</span>
              <span className="text-sm text-ink-muted">{tool.description}</span>
            </span>
            <Switch checked={tool.enabled} disabled={busy} aria-label={message(locale, 'admin.assistants.panel.toolSwitch', { tool: tool.name })}
              onCheckedChange={enabled => void run(setAssistantTool(assistant.key, tool.name, enabled), onScreen)} />
          </li>)}
        </ul>
      </Section>

      <Section title={message(locale, 'admin.assistants.panel.people', { count: assistant.people.length })}>
        {assistant.people.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'admin.assistants.panel.nobody')}</p>}
        <ul className="flex flex-col gap-2">
          {assistant.people.map(person => <li key={person.user_id} className="flex items-center justify-between gap-3">
            <span className="flex flex-col">
              <strong className="text-ink">{person.name}</strong>
              <span className="text-xs text-ink-muted">{message(locale, 'admin.assistants.panel.since', { date: new Date(person.connected_at).toLocaleDateString(locale) })}</span>
            </span>
            <Button type="button" variant="outline" disabled={busy} onClick={() => void run(disconnectPerson(assistant.key, person.user_id), onScreen)}>
              <UserMinus size={16} aria-hidden="true" />{message(locale, 'admin.assistants.panel.disconnect')}</Button>
          </li>)}
        </ul>
      </Section>

      <Section title={message(locale, 'admin.assistants.panel.setup')}>
        {!office && <>
          <p className="text-sm text-ink">{message(locale, 'admin.assistants.panel.setupPlatform', { assistant: assistant.name })}</p>
          <CopyField label={message(locale, 'admin.assistants.field.mcpUrl')} value={setup.mcp_url} />
          <CopyField label={message(locale, 'admin.assistants.field.clientId')} value={assistant.key} />
        </>}
        {office && !client && <>
          <p className="text-sm text-ink">{message(locale, 'admin.assistants.panel.issueHelp')}</p>
          <Button type="button" className="self-start" disabled={busy} onClick={() => setAsking(true)}>
            <KeyRound size={16} aria-hidden="true" />{message(locale, 'admin.assistants.panel.issue')}</Button>
        </>}
        {office && client && <>
          <p className="text-sm text-ink">{message(locale, 'admin.assistants.panel.setupGemini')}</p>
          <CopyField label={message(locale, 'admin.assistants.field.mcpUrl')} value={setup.mcp_url} />
          <CopyField label={message(locale, 'admin.assistants.field.authorizationUrl')} value={setup.authorization_url} />
          <CopyField label={message(locale, 'admin.assistants.field.tokenUrl')} value={setup.token_url} />
          <CopyField label={message(locale, 'admin.assistants.field.clientId')} value={client.client_id} />
          {secret?.client_id === client.client_id
            ? <><CopyField label={message(locale, 'admin.assistants.field.clientSecret')} value={secret.client_secret} />
              <p role="status" className="text-sm font-bold text-danger">{message(locale, 'admin.assistants.panel.secretOnce')}</p></>
            : <p className="text-sm text-ink-muted">{message(locale, 'admin.assistants.panel.secretHidden')}</p>}
          <CopyField label={message(locale, 'admin.assistants.field.scopes')} value={setup.scopes} />
          <ol className="flex list-decimal flex-col gap-1 pl-5 text-sm text-ink">
            <li>{message(locale, 'admin.assistants.gemini.step1')}</li>
            <li>{message(locale, 'admin.assistants.gemini.step2')}</li>
            <li>{message(locale, 'admin.assistants.gemini.step3')}</li>
            <li>{message(locale, 'admin.assistants.gemini.step4')}</li>
          </ol>
          <div className="flex flex-wrap gap-3">
            <Button type="button" variant="outline" disabled={busy}
              onClick={() => void run(rotateOfficeClient(client.client_id), data => setSecret(data))}>
              <RefreshCw size={16} aria-hidden="true" />{message(locale, 'admin.assistants.panel.rotate')}</Button>
            <Button type="button" variant="outline" disabled={busy}
              onClick={() => void run(revokeOfficeClient(client.client_id), () => { setSecret(null); onReload() })}>
              <Trash2 size={16} aria-hidden="true" />{message(locale, 'admin.assistants.panel.revoke')}</Button>
          </div>
        </>}
        <a className="inline-flex items-center gap-1 self-start text-sm font-bold text-accent underline" target="_blank" rel="noopener noreferrer"
          href={assistant.open_url ?? '#'}>
          <ExternalLink size={14} aria-hidden="true" />{message(locale, office ? 'admin.assistants.panel.googleGuide' : 'admin.assistants.panel.open', { assistant: assistant.name })}</a>
      </Section>
      {asking && <EgressAck assistant={assistant.name} onConfirm={issue} onCancel={() => setAsking(false)} />}
    </DialogContent>
  </Dialog>
}
