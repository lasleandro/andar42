import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import type { Answer } from '../../services/indicators'
import Coverage from './Coverage'
import { headline } from './format'

/** One number (roadmap MR2 step 2): its title, value and definition; a click opens the list it counts. */
export default function Tile({ answer, onOpen }: { answer: Answer; onOpen: () => void }) {
  const { locale } = useLocale()
  const { indicator } = answer
  return <div className="flex flex-col gap-1 rounded-control border border-line bg-surface p-4">
    <button type="button" onClick={onOpen} disabled={!indicator.bound}
      aria-label={message(locale, 'reports.tile.open', { title: indicator.title })}
      className="flex flex-col items-start gap-1 rounded-control text-left outline-none focus-visible:ring-2 focus-visible:ring-focus enabled:hover:text-accent">
      <span className="text-sm font-bold text-ink-muted">{indicator.title}</span>
      <span className="text-3xl font-extrabold text-navy">
        {indicator.bound ? headline(locale, indicator.unit, answer.value) : message(locale, 'reports.none')}</span>
    </button>
    <p className="text-xs text-ink-muted">{indicator.bound ? indicator.definition : message(locale, 'reports.notBound')}</p>
    <Coverage notes={answer.coverage} />
  </div>
}
