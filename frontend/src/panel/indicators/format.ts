import type { Locale } from '../../localeContext'
import { message } from '../../messages'
import type { Answer, Value } from '../../services/indicators'
import { labelOr } from '../labels'

// How the office's numbers read (roadmap MR2): one place, so a tile, a table and a chart say the same thing.

export function formatNumber(locale: Locale, value: number, digits = 0): string {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value)
}

export function formatRate(locale: Locale, rate: number | null | undefined): string {
  if (rate === null || rate === undefined) return message(locale, 'reports.none')
  return new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 0 }).format(rate)
}

export function formatHours(locale: Locale, hours: number | null | undefined): string {
  if (hours === null || hours === undefined) return message(locale, 'reports.none')
  return message(locale, 'reports.hours', { hours: formatNumber(locale, hours, 1) })
}

/** The number a tile shows for its unit. */
export function headline(locale: Locale, unit: Answer['indicator']['unit'], value: Value): string {
  if (unit === 'rate') return formatRate(locale, value.rate)
  if (unit === 'hours') return formatHours(locale, value.median)
  if (unit === 'per_case') return value.per_case == null ? message(locale, 'reports.none') : formatNumber(locale, value.per_case, 1)
  return formatNumber(locale, value.count)
}

export const functionLabel = (locale: Locale, role: string) =>
  labelOr(locale, `panel.function.${role}`, labelOr(locale, `admin.role.${role}`, role))

export function formatDay(locale: Locale, isoDay: string): string {
  return new Intl.DateTimeFormat(locale, { day: '2-digit', month: 'short', timeZone: 'UTC' }).format(new Date(`${isoDay}T00:00:00Z`))
}

export function formatTime(locale: Locale, iso: string): string {
  return new Intl.DateTimeFormat(locale, { hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
}
