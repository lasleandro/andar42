import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Office, WorkScope } from '../services/panel'

/** The office's day in numbers, from one reading: its open tasks, the late ones and the stalled runs. */
export function officeNumbers(office: Office): { open: number; late: number; stalled: number } {
  return { open: office.items.length, late: office.desks.reduce((sum, desk) => sum + desk.late, 0), stalled: office.stalled.length }
}

function Stat({ label, value, alarm }: { label: string; value: number; alarm?: boolean }) {
  return <div className="flex flex-col rounded-control bg-surface-raised px-3 py-2">
    <span className={cn('text-2xl font-extrabold', alarm && value > 0 ? 'text-danger' : 'text-navy')}>{value}</span>
    <span className="text-xs text-ink-muted">{label}</span>
  </div>
}

/** The day in numbers (Abertas, Atrasadas, Paradas) and whose tasks they count, the same in the office's side column
 *  and in the Painel. */
export default function DayNumbers({ open, late, stalled, scope }: { open: number; late: number; stalled: number; scope: WorkScope }) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-2">
    <div className="grid grid-cols-3 gap-2">
      <Stat label={message(locale, 'panel.office.stat.open')} value={open} />
      <Stat label={message(locale, 'panel.office.stat.late')} value={late} alarm />
      <Stat label={message(locale, 'panel.office.stat.stalled')} value={stalled} alarm />
    </div>
    <p className="text-xs text-ink-muted">{message(locale, scope === 'office' ? 'panel.scope.countingOffice' : 'panel.scope.countingMine')}</p>
  </div>
}
