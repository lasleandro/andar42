import { useEffect, useId, useState } from 'react'
import { Search } from 'lucide-react'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { searchCases, type CaseSummary } from '../services/panel'

const WAIT_MS = 250
const MIN_LENGTH = 2

/** The header's search (FC6b step 1): the person's cases by code, process number or party, in this office only (the
 * server scopes it). Each result opens the case page. */
export default function CaseSearch() {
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

  return <form role="search" className="relative w-full max-w-xs" onSubmit={event => {
    event.preventDefault()
    if (found?.[0]) window.location.assign(`/cases/${found[0].id}`)
  }} onKeyDown={event => { if (event.key === 'Escape') setText('') }}>
    <label className="relative flex items-center">
      <span className="sr-only">{message(locale, 'panel.search.label')}</span>
      <Search size={14} aria-hidden="true" className="absolute left-2.5 text-ink-muted" />
      <Input type="search" value={text} onChange={event => setText(event.target.value)} aria-controls={results}
        placeholder={message(locale, 'panel.search.placeholder')} className="h-9 pl-8" />
    </label>
    {found && <div id={results} className="absolute right-0 left-0 z-50 mt-1 rounded-panel border border-line bg-surface p-1 shadow-lg">
      {found.length === 0 ? <p role="status" className="px-3 py-2 text-sm text-ink-muted">{message(locale, 'panel.search.none')}</p>
        : <ul aria-label={message(locale, 'panel.search.results')} className="flex flex-col">
          {found.slice(0, 8).map(c => <li key={c.id}>
            <a href={`/cases/${c.id}`} className="flex flex-col rounded-control px-3 py-2 outline-none hover:bg-mint-soft focus-visible:bg-mint-soft">
              <span className="text-sm font-bold text-navy">{c.code}{c.reference && <span className="font-normal text-ink-muted"> · {c.reference}</span>}</span>
              <span className="truncate text-xs text-ink-muted">{c.title}</span>
            </a></li>)}
        </ul>}
    </div>}
  </form>
}
