import { Search } from 'lucide-react'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import type { OfficeItem } from '../services/panel'
import { QUICK, quickTests, type WorkFilter } from './workFilter'

/** The Painel's quick filters, each with its count, and its search: the same in the Quadro and the Lista. */
export default function WorkFilters({ items, filter, userId, onChange }:
  { items: OfficeItem[]; filter: WorkFilter; userId: number | null; onChange: (filter: WorkFilter) => void }) {
  const { locale } = useLocale()
  const tests = quickTests(userId)
  return <div className="flex flex-wrap items-center gap-3">
    <div role="group" aria-label={message(locale, 'panel.list.quick')} className="flex flex-wrap gap-2">
      {QUICK.map(q => <button key={q} type="button" aria-pressed={filter.quick === q} onClick={() => onChange({ ...filter, quick: q })}
        className="flex items-center gap-1.5 rounded-full border border-line px-3 py-1 text-sm font-bold text-ink-muted outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-focus aria-pressed:border-accent aria-pressed:bg-mint-soft aria-pressed:text-accent">
        {message(locale, `panel.list.quick.${q}` as MessageKey)}<span className="text-xs">{items.filter(tests[q]).length}</span></button>)}
    </div>
    <label className="relative ml-auto flex items-center">
      <span className="sr-only">{message(locale, 'panel.list.search')}</span>
      <Search size={14} aria-hidden="true" className="absolute left-2.5 text-ink-muted" />
      <Input type="search" value={filter.search} onChange={event => onChange({ ...filter, search: event.target.value })}
        placeholder={message(locale, 'panel.list.search')} className="w-56 pl-8" />
    </label>
  </div>
}
