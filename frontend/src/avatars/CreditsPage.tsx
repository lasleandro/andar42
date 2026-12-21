import { useEffect, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { credits, type Credit } from './credits'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table'

/** Who made the pixel art and under which licences: every shipped sheet, from `CREDITS.csv` (FC6b step 8). */
export default function CreditsPage() {
  const { locale } = useLocale()
  const [rows, setRows] = useState<Credit[] | 'failed' | null>(null)

  useEffect(() => {
    fetch('/lpc/CREDITS.csv').then(r => r.ok ? r.text() : Promise.reject(new Error(String(r.status))))
      .then(text => setRows(credits(text)), () => setRows('failed'))
  }, [])

  const authors = rows && rows !== 'failed' ? [...new Set(rows.flatMap(r => r.authors))].sort((a, b) => a.localeCompare(b)) : []
  const licences = rows && rows !== 'failed' ? [...new Set(rows.flatMap(r => r.licences))] : []
  return <section className="flex flex-col gap-6">
    <Button asChild variant="ghost" className="w-fit"><a href="/avatar"><ArrowLeft size={16} aria-hidden="true" />{message(locale, 'avatar.credits.back')}</a></Button>
    <div>
      <h1 className="text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'avatar.credits.title')}</h1>
      <p className="mt-2 max-w-3xl text-ink-muted">{message(locale, 'avatar.credits.lead')}</p>
    </div>
    {rows === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'avatar.credits.failed')}</p>}
    {rows && rows !== 'failed' && <Card className="gap-4">
      <p><strong className="text-navy">{message(locale, 'avatar.credits.authors')}:</strong> {authors.join(', ')}.</p>
      <p><strong className="text-navy">{message(locale, 'avatar.credits.licences')}:</strong> {licences.join(', ')}.</p>
      <Table>
        <TableHeader>
          <TableRow>{(['file', 'authors', 'licences'] as const).map(c => <TableHead key={c} scope="col">
            {message(locale, `avatar.credits.${c}`)}</TableHead>)}</TableRow>
        </TableHeader>
        <TableBody>
          {rows.map(row => <TableRow key={row.file} className="align-top">
            <TableCell className="font-mono text-xs">{row.file}</TableCell>
            <TableCell>{row.authors.join(', ')}</TableCell>
            <TableCell className="whitespace-nowrap">{row.licences.join(', ')}</TableCell>
          </TableRow>)}
        </TableBody>
      </Table>
    </Card>}
  </section>
}
