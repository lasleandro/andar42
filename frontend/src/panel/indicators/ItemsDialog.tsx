import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../../components/ui/dialog'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../components/ui/table'
import { useLocale, type Locale } from '../../localeContext'
import { message } from '../../messages'
import { exportUrl, getItems, type Item, type Question } from '../../services/indicators'
import { formatDateTime } from '../labels'
import { formatHours } from './format'
import { functionWord } from '../../words/words'
import { useWords } from '../../words/WordsContext'

/** What one row is worth, by its value's shape: a duration, a met flag, a band or a part of the wait. */
function valueText(locale: Locale, value: unknown): string {
  if (typeof value === 'number') return formatHours(locale, value)
  if (typeof value === 'boolean') return message(locale, value ? 'reports.items.met' : 'reports.items.notMet')
  if (typeof value === 'string') return message(locale, `reports.band.${value}` as 'reports.band.under_1d')
  if (Array.isArray(value)) return `${message(locale, `reports.split.${value[0]}` as 'reports.split.queue')}: ${formatHours(locale, value[1] as number)}`
  return ''
}

/** The two files of a table: CSV and XLSX, downloaded from the server (which records each one). */
export function Downloads({ href }: { href: (format: 'csv' | 'xlsx') => string }) {
  const { locale } = useLocale()
  return <span className="ml-auto flex items-center gap-3 text-sm font-bold">
    {(['csv', 'xlsx'] as const).map(format => <a key={format} href={href(format)} download
      className="flex items-center gap-1 rounded-control text-accent hover:underline focus-visible:outline-2 focus-visible:outline-focus">
      <Download size={14} aria-hidden="true" />{message(locale, `reports.export.${format}`)}</a>)}
  </span>
}

export type ItemsRequest = { key: string; title: string; question: Question }

/** The list behind a number (roadmap MR1 step 4): its total is the number, under the same filters. */
export default function ItemsDialog({ request, onClose }: { request: ItemsRequest | null; onClose: () => void }) {
  const { locale } = useLocale()
  const words = useWords()
  const [items, setItems] = useState<Item[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [next, setNext] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!request) return
    setItems([])
    setTotal(null)
    setFailed(false)
    getItems(request.key, request.question).then(page => {
      setItems(page.data)
      setTotal(page.total)
      setNext(page.next_cursor)
    }, () => setFailed(true))
  }, [request])

  function more() {
    if (!request || next === null) return
    getItems(request.key, request.question, Number(next)).then(page => {
      setItems(current => [...current, ...page.data])
      setNext(page.next_cursor)
    }, () => setFailed(true))
  }

  return <Dialog open={request !== null} onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-5xl">
      <DialogTitle>{request && message(locale, 'reports.items.title', { title: request.title })}</DialogTitle>
      <DialogDescription>{message(locale, 'reports.items.lead')}</DialogDescription>
      {failed && <p role="alert" className="text-ink-muted">{message(locale, 'reports.loadFailed')}</p>}
      {total !== null && <>
        <p aria-live="polite" className="text-sm text-ink-muted">{message(locale, 'reports.items.count', { shown: items.length, total })}</p>
        <div className="max-h-[60vh] overflow-auto">
          <Table>
            <TableHeader><TableRow>
              {(['case', 'project', 'carteira', 'function', 'member', 'at', 'value'] as const).map(column =>
                <TableHead key={column} scope="col">{message(locale, `reports.items.col.${column}`)}</TableHead>)}
            </TableRow></TableHeader>
            <TableBody>
              {items.map(item => <TableRow key={item.id} className="bg-surface">
                <TableCell>{item.case_id && item.case_code
                  ? <a href={`/cases/${item.case_id}`} className="font-mono text-xs font-bold text-accent hover:underline">{item.case_code}</a>
                  : message(locale, 'reports.none')}</TableCell>
                <TableCell>{item.project ?? message(locale, 'reports.none')}</TableCell>
                <TableCell>{item.carteira ?? message(locale, 'reports.none')}</TableCell>
                <TableCell>{item.function ? functionWord(locale, words, item.function) : message(locale, 'reports.none')}</TableCell>
                <TableCell>{item.member_name ?? message(locale, 'reports.none')}</TableCell>
                <TableCell className="whitespace-nowrap">{item.at ? formatDateTime(locale, item.at) : message(locale, 'reports.none')}</TableCell>
                <TableCell>{valueText(locale, item.value)}</TableCell>
              </TableRow>)}
              {items.length === 0 && <TableRow><TableCell colSpan={7} className="py-6 text-center text-ink-muted">
                {message(locale, 'reports.items.empty')}</TableCell></TableRow>}
            </TableBody>
          </Table>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {next !== null && <Button variant="ghost" className="w-fit" onClick={more}>{message(locale, 'reports.items.more')}</Button>}
          {request && total > 0 && <Downloads href={format => exportUrl(request.key, request.question, format)} />}
        </div>
      </>}
    </DialogContent>
  </Dialog>
}
