import { useState, type ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card } from '../../components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../components/ui/table'
import { useLocale, type Locale } from '../../localeContext'
import { message, type MessageKey } from '../../messages'
import { BANDS, SPLIT, type Answer } from '../../services/indicators'
import Coverage from './Coverage'
import { formatDay, formatNumber } from './format'
import { functionWord } from '../../words/words'
import { useWords } from '../../words/WordsContext'

// The four charts of the Indicadores page (roadmap MR2 step 3). Recharts is loaded with this module only, when the
// page opens. Each chart has its table: shown on request, and always what a screen reader reads.

type Column = { key: string; label: string; color: string }
type Row = { label: string; values: Record<string, number | null> }

/** A colour of the palette (`index.css`), read at drawing time: SVG attributes do not resolve `var()`. */
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(`--color-${name}`).trim() || '#196758'
}

function reducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function ChartCard({ title, rows, columns, first, notes, digits = 0 }:
  { title: string; rows: Row[]; columns: Column[]; first: string; notes: Answer['coverage']; digits?: number }) {
  const { locale } = useLocale()
  const [asTable, setAsTable] = useState(false)
  const data = rows.map(row => ({ label: row.label, ...row.values }))
  const empty = rows.length === 0
  const table = <Table className={asTable ? undefined : 'sr-only'}>
    <caption className="sr-only">{title}</caption>
    <TableHeader><TableRow>
      <TableHead scope="col">{first}</TableHead>
      {columns.map(column => <TableHead key={column.key} scope="col">{column.label}</TableHead>)}
    </TableRow></TableHeader>
    <TableBody>
      {rows.map(row => <TableRow key={row.label} className="bg-surface">
        <TableHead scope="row" className="font-semibold">{row.label}</TableHead>
        {columns.map(column => <TableCell key={column.key}>
          {row.values[column.key] == null ? message(locale, 'reports.none') : formatNumber(locale, row.values[column.key] as number, digits)}
        </TableCell>)}
      </TableRow>)}
    </TableBody>
  </Table>
  return <Card className="min-w-0 gap-3 p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h2 className="text-lg font-extrabold text-navy">{title}</h2>
      {!empty && <button type="button" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}
        className="rounded-control text-sm font-bold text-accent underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-focus">
        {message(locale, asTable ? 'reports.chart.asChart' : 'reports.chart.asTable')}</button>}
    </div>
    {empty && <p className="text-sm text-ink-muted">{message(locale, 'reports.chart.empty')}</p>}
    {!empty && !asTable && <div aria-hidden="true" className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={token('line')} vertical={false} />
          <XAxis dataKey="label" tick={{ fill: token('ink-muted'), fontSize: 12 }} />
          <YAxis tick={{ fill: token('ink-muted'), fontSize: 12 }} allowDecimals={digits > 0} />
          <Tooltip />
          <Legend />
          {columns.map(column => <Bar key={column.key} dataKey={column.key} name={column.label} fill={column.color}
            radius={[4, 4, 0, 0]} isAnimationActive={!reducedMotion()} />)}
        </BarChart>
      </ResponsiveContainer>
    </div>}
    {!empty && table}
    <Coverage notes={notes} />
  </Card>
}

function weekly(answers: (Answer | undefined)[]): Map<string, Record<number, Answer['value']>> {
  const weeks = new Map<string, Record<number, Answer['value']>>()
  answers.forEach((answer, index) => answer?.series?.forEach(row => {
    const week = String(row.key)
    weeks.set(week, { ...weeks.get(week), [index]: row.value })
  }))
  return new Map([...weeks.entries()].sort(([a], [b]) => a.localeCompare(b)))
}

const series = (locale: Locale, key: string, color: string): Column => ({ key, label: message(locale, `reports.series.${key}` as MessageKey), color })

export type ChartAnswers = Partial<Record<'opened' | 'completed' | 'deadlines' | 'wait' | 'load', Answer>>

export default function Charts({ answers }: { answers: ChartAnswers }) {
  const { locale } = useLocale()
  const words = useWords()
  const flow = weekly([answers.opened, answers.completed])
  const met = weekly([answers.deadlines])
  const week = message(locale, 'reports.col.week')
  const charts: ReactNode[] = []
  if (answers.opened && answers.completed) {
    charts.push(<ChartCard key="flow" title={message(locale, 'reports.chart.flow')} first={week}
      notes={[...answers.opened.coverage, ...answers.completed.coverage]}
      columns={[series(locale, 'opened', token('accent')), series(locale, 'completed', token('accent-secondary'))]}
      rows={[...flow].map(([day, values]) => ({ label: formatDay(locale, day),
        values: { opened: values[0]?.count ?? 0, completed: values[1]?.count ?? 0 } }))} />)
  }
  if (answers.deadlines?.indicator.bound) {
    charts.push(<ChartCard key="deadlines" title={message(locale, 'reports.chart.deadlines')} first={week}
      notes={answers.deadlines.coverage}
      columns={[series(locale, 'met', token('success')), series(locale, 'missed', token('warning'))]}
      rows={[...met].map(([day, values]) => ({ label: formatDay(locale, day),
        values: { met: values[0]?.met ?? 0, missed: (values[0]?.count ?? 0) - (values[0]?.met ?? 0) } }))} />)
  }
  if (answers.wait) {
    const colors = { queue: token('warning'), person: token('accent'), machine: token('ai') }
    charts.push(<ChartCard key="wait" title={message(locale, 'reports.chart.wait')} first={message(locale, 'reports.col.function')}
      notes={answers.wait.coverage} digits={1}
      columns={SPLIT.map(part => ({ key: part, label: message(locale, `reports.split.${part}`), color: colors[part] }))}
      rows={(answers.wait.series ?? []).map(row => ({
        label: row.key ? functionWord(locale, words, String(row.key)) : message(locale, 'reports.split.automated'),
        values: row.value.split ?? {} }))} />)
  }
  if (answers.load) {
    const bands = answers.load.value.bands
    charts.push(<ChartCard key="load" title={message(locale, 'reports.chart.load')} first={message(locale, 'reports.col.band')}
      notes={answers.load.coverage}
      columns={[{ key: 'count', label: message(locale, 'reports.col.count'), color: token('accent-secondary') }]}
      rows={answers.load.value.count === 0 || !bands ? [] : BANDS.map(band => ({
        label: message(locale, `reports.band.${band}`), values: { count: bands[band] } }))} />)
  }
  return <div className="grid gap-6 xl:grid-cols-2">{charts}</div>
}
