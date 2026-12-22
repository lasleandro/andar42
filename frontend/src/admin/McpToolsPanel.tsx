import { useEffect, useState } from 'react'
import { Wrench } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Role } from '../services/admin'
import { getMcpTools, setMcpTool, type McpTool } from '../services/aiClients'
import { labelOr } from '../panel/labels'
import { useToast } from '../ui/ToastContext'
import { errorText, roleLabel } from './grants'

/** The office's MCP tools, after Kirya's "Kirya MCP" tools tab: every tool the assistants can call, by family in the
 * registry's order, with what it does (its description, as the assistant reads it), who may use it, and one switch
 * for every assistant. A new tool appears here with no screen change. */
export default function McpToolsPanel() {
  const { locale } = useLocale()
  const toast = useToast()
  const [tools, setTools] = useState<McpTool[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  useEffect(() => { getMcpTools().then(setTools, () => setFailed(true)) }, [])

  async function toggle(tool: McpTool, enabled: boolean) {
    setBusy(true)
    const outcome = await setMcpTool(tool.name, enabled)
    setBusy(false)
    if (!outcome.ok) return toast.error(errorText(locale, outcome.code))
    toast.success({ key: 'admin.saved' })
    setTools(outcome.data)
  }

  if (failed) return <p role="alert" className="text-danger">{message(locale, 'admin.mcpTools.failed')}</p>
  if (tools === null) return null
  const families = [...new Set(tools.map(tool => tool.family))]
  const on = tools.filter(tool => tool.enabled).length

  return <div className="flex flex-col gap-5">
    <p className="text-ink-muted">{message(locale, 'admin.mcpTools.intro')}</p>
    <p className="text-sm font-bold text-ink">{message(locale, 'admin.mcpTools.count', { enabled: on, total: tools.length })}</p>
    {families.map(family => <section key={family} aria-labelledby={`mcp-family-${family}`} className="flex flex-col gap-3">
      <h2 id={`mcp-family-${family}`} className="text-lg font-extrabold text-navy">{labelOr(locale, `admin.mcpTools.family.${family}`, family)}</h2>
      <ul className="flex flex-col gap-2">
        {tools.filter(tool => tool.family === family).map(tool => <li key={tool.name}
          className="flex items-start justify-between gap-4 rounded-control border border-line bg-surface p-4">
          <span className="flex min-w-0 flex-col gap-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="flex items-center gap-2 font-mono text-sm font-bold text-ink"><Wrench size={14} aria-hidden="true" className="text-accent" />{tool.name}</span>
              {tool.read_only && <Badge variant="outline">{message(locale, 'admin.mcpTools.readOnly')}</Badge>}
            </span>
            <span className="text-sm text-ink-muted">{tool.description}</span>
            <span className="text-sm text-ink">
              {message(locale, 'admin.mcpTools.who', { action: labelOr(locale, `admin.roles.action.${tool.action}`, tool.action),
                roles: tool.roles.map(role => roleLabel(locale, role as Role)).join(', ') })}
            </span>
          </span>
          <Switch checked={tool.enabled} disabled={busy} aria-label={message(locale, 'admin.mcpTools.switch', { tool: tool.name })}
            onCheckedChange={enabled => void toggle(tool, enabled)} />
        </li>)}
      </ul>
    </section>)}
  </div>
}
