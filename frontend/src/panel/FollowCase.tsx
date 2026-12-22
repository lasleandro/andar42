import { useEffect, useId, useState } from 'react'
import { Route, X } from 'lucide-react'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { searchCases, type CaseSummary } from '../services/panel'

const WAIT_MS = 250
const MIN_LENGTH = 2

/** "Seguir um caso" (roadmap RA4): pick one of the reader's cases by code, process or party, and the network shows
 * only what that case went through; or stop following it. */
export default function FollowCase({ followed, code, onFollow }: { followed: number | null; code: string | null; onFollow: (caseId: number | null) => void }) {
  const { locale } = useLocale()
  const results = useId()
  const [text, setText] = useState('')
  const [found, setFound] = useState<CaseSummary[] | null>(null)

  useEffect(() => {
    const search = text.trim()
    if (search.length < MIN_LENGTH) { setFound(null); return }
    let live = true
    const timer = window.setTimeout(() => {
      searchCases(search).then(cases => { if (live) setFound(cases) }, () => { if (live) setFound([]) })
    }, WAIT_MS)
    return () => { live = false; window.clearTimeout(timer) }
  }, [text])

  if (followed !== null) return <span className="inline-flex items-center gap-2 rounded-full border border-accent bg-mint-soft px-3 py-1 text-sm font-semibold text-accent">
    <Route size={14} aria-hidden="true" />{message(locale, 'panel.network.following', { code: code ?? `#${followed}` })}
    <button type="button" onClick={() => onFollow(null)} aria-label={message(locale, 'panel.network.stopFollowing')}
      className="rounded-full p-0.5 outline-none hover:bg-surface focus-visible:ring-2 focus-visible:ring-focus"><X size={14} aria-hidden="true" /></button>
  </span>

  return <div className="relative" onKeyDown={event => { if (event.key === 'Escape') setText('') }}>
    <label className="flex items-center gap-2 text-sm text-ink-muted">
      <Route size={14} aria-hidden="true" />{message(locale, 'panel.network.follow')}
      <Input type="search" value={text} onChange={event => setText(event.target.value)} aria-controls={results}
        placeholder={message(locale, 'panel.network.followSearch')} className="h-9 w-56" />
    </label>
    {found && <div id={results} className="absolute right-0 z-20 mt-1 w-72 rounded-panel border border-line bg-surface p-1 shadow-lg">
      {found.length === 0 ? <p role="status" className="px-3 py-2 text-sm text-ink-muted">{message(locale, 'panel.network.followNone')}</p>
        : <ul className="flex flex-col">{found.map(c => <li key={c.id}>
          <button type="button" onClick={() => { setText(''); onFollow(c.id) }}
            className="flex w-full flex-col rounded-lg px-3 py-2 text-left text-sm outline-none hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus">
            <span className="font-semibold text-ink">{c.code}</span><span className="truncate text-xs text-ink-muted">{c.title}</span>
          </button></li>)}</ul>}
    </div>}
  </div>
}
