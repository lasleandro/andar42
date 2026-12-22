import { useCallback, useEffect, useState } from 'react'
import { Bot, ChevronRight, Users, Wrench } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getAiClients, setAiPolicy, setAssistantAllowed, type AiClientsScreen, type Assistant } from '../services/aiClients'
import type { WriteResult } from '../services/api'
import { useToast } from '../ui/ToastContext'
import AiClientPanel from './AiClientPanel'
import EgressAck from './EgressAck'
import { errorText } from './grants'

/** The office's AI assistants (roadmap MR5 step 2), after Kirya's AI clients screen: whether assistants may connect
 * at all, then one row per assistant (Claude, ChatGPT, Gemini Enterprise), each opening its panel. Allowing one asks,
 * every time, for the acknowledgment that its answers are stored by its provider. The tools are the office's, the same
 * for every assistant: a line says how many are on and opens their screen (`onOpenTools`). */
export default function AiClientsPanel({ onOpenTools }: { onOpenTools: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [screen, setScreen] = useState<AiClientsScreen | null>(null)
  const [failed, setFailed] = useState(false)
  const [open, setOpen] = useState<string | null>(null)
  const [asking, setAsking] = useState<Assistant | null>(null)
  const [busy, setBusy] = useState(false)
  const load = useCallback(() => { getAiClients().then(setScreen, () => setFailed(true)) }, [])
  useEffect(load, [load])

  async function apply(write: Promise<WriteResult<AiClientsScreen>>) {
    setBusy(true)
    const outcome = await write
    setBusy(false)
    if (!outcome.ok) return toast.error(errorText(locale, outcome.code))
    toast.success({ key: 'admin.saved' })
    setScreen(outcome.data)
  }

  if (failed) return <p role="alert" className="text-danger">{message(locale, 'admin.assistants.failed')}</p>
  if (screen === null) return null
  const on = screen.policy.mode === 'allowlist'
  const opened = screen.assistants.find(a => a.key === open)

  function toggle(assistant: Assistant, allowed: boolean) {
    if (allowed) return setAsking(assistant)
    void apply(setAssistantAllowed(assistant.key, false, false))
  }

  return <div className="flex flex-col gap-5">
    <p className="text-ink-muted">{message(locale, 'admin.assistants.intro')}</p>
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-panel border border-accent bg-mint-soft p-4">
      <span className="flex flex-col">
        <strong className="text-ink">{message(locale, on ? 'admin.assistants.access.on' : 'admin.assistants.access.off')}</strong>
        <span className="text-sm text-ink-muted">{message(locale, 'admin.assistants.access.help')}</span>
      </span>
      <Switch checked={on} disabled={busy} aria-label={message(locale, 'admin.assistants.access.label')}
        onCheckedChange={checked => void apply(setAiPolicy(checked ? 'allowlist' : 'off', false))} />
    </div>
    <p className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
      <Wrench size={14} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.assistants.tools', { enabled: screen.tools.enabled, total: screen.tools.total })}
      <a href="/settings/mcp-tools" onClick={event => { event.preventDefault(); onOpenTools() }}
        className="font-bold text-accent hover:underline focus-visible:outline-2 focus-visible:outline-focus">{message(locale, 'admin.assistants.toolsLink')}</a>
    </p>
    <ul className="flex flex-col gap-3">
      {screen.assistants.map(assistant => {
        return <li key={assistant.key} className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-line bg-surface p-4">
          <span className="flex min-w-0 items-center gap-3">
            <span aria-hidden="true" className="flex size-10 flex-none items-center justify-center rounded-control bg-accent text-on-accent"><Bot size={20} /></span>
            <span className="flex flex-col gap-1">
              <span className="flex flex-wrap items-center gap-2">
                <strong className="text-ink">{assistant.name}</strong>
                <Badge variant="outline">{message(locale, assistant.kind === 'office' ? 'admin.assistants.kind.office' : 'admin.assistants.kind.platform')}</Badge>
              </span>
              <span className="flex flex-wrap items-center gap-3 text-sm text-ink-muted">
                <span>{message(locale, assistant.allowed ? 'admin.assistants.allowed' : 'admin.assistants.notAllowed')}</span>
                <span className="inline-flex items-center gap-1"><Users size={14} aria-hidden="true" />{message(locale, 'admin.assistants.peopleCount', { count: assistant.people.length })}</span>
              </span>
            </span>
          </span>
          <span className="flex items-center gap-3">
            {assistant.kind === 'platform' && <Switch checked={assistant.allowed} disabled={busy}
              aria-label={message(locale, 'admin.assistants.allowSwitch', { assistant: assistant.name })}
              onCheckedChange={allowed => toggle(assistant, allowed)} />}
            <button type="button" onClick={() => setOpen(assistant.key)}
              className="inline-flex items-center gap-1 rounded-control border border-line px-3 py-1.5 text-sm font-bold text-ink hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none">
              {message(locale, 'admin.assistants.details')}<ChevronRight size={16} aria-hidden="true" /></button>
          </span>
        </li>
      })}
    </ul>
    {asking && <EgressAck assistant={asking.name} onCancel={() => setAsking(null)} onConfirm={() => {
      setAsking(null)
      void apply(setAssistantAllowed(asking.key, true, true))
    }} />}
    {opened && <AiClientPanel assistant={opened} setup={screen.setup} onScreen={setScreen} onReload={load} onClose={() => setOpen(null)} />}
  </div>
}
