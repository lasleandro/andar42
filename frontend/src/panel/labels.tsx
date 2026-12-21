import { AlertTriangle, CheckCircle2, Clock, FileSpreadsheet, Mail } from 'lucide-react'
import { ptBR } from '../i18n/catalogRegistry'
import type { Locale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import type { Risk } from '../services/panel'
import { Badge } from '../components/ui/badge'

/** The catalog's text for `key`, or `fallback` for a value the catalog does not name (a template's own decision). */
export function labelOr(locale: Locale, key: string, fallback: string): string {
  return Object.hasOwn(ptBR, key) ? message(locale, key as MessageKey) : fallback
}

/** An event of the trail in words, with the action or the decision it names: "Ação executada: arquivar no Drive". */
export function eventText(locale: Locale, event: { action: string; details: Record<string, unknown> | null }, label?: string): string {
  const name = label ?? labelOr(locale, `panel.event.${event.action}`, event.action)
  const { capability, decision } = (event.details ?? {}) as { capability?: string; decision?: string }
  if (capability) return `${name}: ${labelOr(locale, `panel.capability.${capability}`, capability)}`
  if (decision) return `${name}: ${labelOr(locale, `panel.decision.${decision}`, decision)}`
  return name
}

export function formatDateTime(locale: Locale, iso: string): string {
  return new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' }).format(new Date(iso))
}

const RISK_STYLE: Record<Risk, { Icon: typeof Clock; variant: 'danger' | 'warning' | 'success' }> = {
  late: { Icon: AlertTriangle, variant: 'danger' },
  soon: { Icon: Clock, variant: 'warning' },
  on_time: { Icon: CheckCircle2, variant: 'success' },
}

export function RiskChip({ risk, locale }: { risk: Risk; locale: Locale }) {
  const { Icon, variant } = RISK_STYLE[risk]
  return <Badge variant={variant}><Icon size={14} aria-hidden="true" />{message(locale, `panel.risk.${risk}`)}</Badge>
}

export function SimulationChip({ locale }: { locale: Locale }) {
  return <Badge variant="simulation">{message(locale, 'panel.simulation')}</Badge>
}

export function SourceIcon({ source }: { source: 'gmail' | 'sheet' }) {
  const Icon = source === 'gmail' ? Mail : FileSpreadsheet
  return <Icon size={14} aria-hidden="true" />
}
