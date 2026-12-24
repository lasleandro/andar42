import { useEffect, useState, type ReactNode } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from '../../../components/ui/button'
import { Input } from '../../../components/ui/input'
import { NativeSelect } from '../../../components/ui/native-select'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import { labelOr } from '../../../panel/labels'
import type { Palette } from '../../../services/builder'
import { Field } from '../../../ui/controls'

// The small controls of the template part forms (roadmap WB3). Each form edits the part's content in memory and
// saves it whole; the server checks it and writes it back as YAML.

export type Locales = { 'pt-BR'?: string; 'en-US'?: string }
export const LOCALES = ['pt-BR', 'en-US'] as const

/** A field's label: `admin.builder.form.<name>`, else the name itself (a YAML key reads as itself). */
export function useLabel() {
  const { locale } = useLocale()
  return (name: string) => labelOr(locale, `admin.builder.form.${name}`, name)
}

export function Text({ label, value, onChange, pattern, list }: { label: string; value: string | undefined; onChange: (value: string) => void; pattern?: string; list?: string }) {
  return <Field label={label}><Input value={value ?? ''} pattern={pattern} list={list} onChange={event => onChange(event.target.value)} /></Field>
}

/** A key (a type's, a desk's): renamed when the field is left or on Enter, so typing does not move the row. */
export function KeyText({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const commit = () => { const next = text.trim(); if (/^[a-z](?:_?[a-z0-9])*$/.test(next) && next !== value) onChange(next); else setText(value) }
  return <Field label={label}><Input value={text} pattern="[a-z](_?[a-z0-9])*" onChange={event => setText(event.target.value)}
    onBlur={commit} onKeyDown={event => { if (event.key === 'Enter') { event.preventDefault(); commit() } }} /></Field>
}

/** A list typed as words separated by commas; it is read when the field is left, so a comma can be typed. */
export function List({ label, value, onChange }: { label: string; value: string[] | undefined; onChange: (value: string[]) => void }) {
  const joined = (value ?? []).join(', ')
  const [text, setText] = useState(joined)
  useEffect(() => setText(joined), [joined])
  return <Field label={label}><Input value={text} onChange={event => setText(event.target.value)}
    onBlur={() => onChange(text.split(',').map(item => item.trim()).filter(Boolean))} /></Field>
}

/** A closed choice; a value the options do not have is kept and shown, so nothing is lost on screen. With nothing to
 * choose from yet (a draft without types or flows), the field says so instead of opening an empty list. */
export function Choice({ label, value, options, onChange, empty, none }: {
  label: string; value: string | undefined; options: (string | [string, string])[]; onChange: (value: string) => void
  empty?: string; none?: string
}) {
  const { locale } = useLocale()
  const pairs = options.map(option => typeof option === 'string' ? [option, option] as [string, string] : option)
  const known = value === undefined || value === '' || pairs.some(([key]) => key === value)
  const nothing = pairs.length === 0 && known && empty === undefined
  return <Field label={label}><NativeSelect value={nothing ? '' : value ?? ''} disabled={nothing} title={nothing ? none : undefined}
    onChange={event => onChange(event.target.value)}>
    {nothing && <option value="">{none ?? message(locale, 'admin.builder.form.nothingYet')}</option>}
    {empty !== undefined && <option value="">{empty}</option>}
    {!known && <option value={value}>{value}</option>}
    {pairs.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
  </NativeSelect></Field>
}

export function Check({ label, value, onChange }: { label: string; value: boolean | undefined; onChange: (value: boolean) => void }) {
  return <label className="flex items-center gap-2 text-xs font-semibold text-ink-muted">
    <input type="checkbox" checked={Boolean(value)} onChange={event => onChange(event.target.checked)} />{label}</label>
}

export type Place = string | Record<string, string>

/** Where a step acts (`where`): one term for every system its action touches, or one term per system. The systems
 * are its action's; a system the value names that the action no longer touches stays shown, so nothing is lost. */
export function Where({ value, terms, systems, onChange }: {
  value: Place | undefined; terms: string[]; systems: string[]; onChange: (value: Place | undefined) => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const each = typeof value === 'object'
  const [split, setSplit] = useState(each)
  const named = each ? Object.keys(value) : []
  const shown = [...systems, ...named.filter(system => !systems.includes(system))]
  const onSystem = (system: string, term: string) => {
    const next = Object.fromEntries(Object.entries({ ...(each ? value : {}), [system]: term }).filter(([, t]) => t))
    onChange(Object.keys(next).length ? next : undefined)
  }
  const toggle = (on: boolean) => {
    setSplit(on)
    if (on && typeof value === 'string') onChange(Object.fromEntries(systems.map(system => [system, value])))
    if (!on && each) onChange(Object.values(value)[0] || undefined)
  }
  return <div className="flex flex-col gap-2">
    {split || each
      ? shown.map(system => <Choice key={system} label={`${label('where')} · ${labelOr(locale, `admin.builder.system.${system}`, system)}`}
        value={each ? value[system] : undefined} empty="-" options={terms} onChange={term => onSystem(system, term)} />)
      : <Choice label={label('where')} value={value} empty="-" options={terms} onChange={term => onChange(term || undefined)} />}
    {(systems.length > 1 || each) && <Check label={label('wherePerSystem')} value={split || each} onChange={toggle} />}
  </div>
}

/** The systems a step's action touches (none for a step without an action). */
export function systemsOf(palette: Palette | null, capability: unknown): string[] {
  const touches = palette?.capabilities.find(c => c.key === capability)?.touches ?? []
  return [...new Set(touches.map(touch => touch.system))]
}

/** A word in each locale, side by side. */
export function Words({ label, value, onChange }: { label: string; value: Locales | undefined; onChange: (value: Locales) => void }) {
  return <fieldset className="grid gap-2 sm:grid-cols-2"><legend className="mb-1 text-xs font-bold text-navy">{label}</legend>
    {LOCALES.map(locale => <Text key={locale} label={locale} value={value?.[locale]} onChange={text => onChange({ ...value, [locale]: text })} />)}
  </fieldset>
}

export function Remove({ label, onClick }: { label: string; onClick: () => void }) {
  return <Button type="button" size="sm" variant="ghost" aria-label={label} onClick={onClick}><Trash2 size={14} aria-hidden="true" /></Button>
}

export function Add({ label, onClick }: { label: string; onClick: () => void }) {
  return <Button type="button" size="sm" variant="outline" className="self-start" onClick={onClick}><Plus size={14} aria-hidden="true" />{label}</Button>
}

/** A titled group of a form: a type, a policy, a desk. */
export function Group({ title, actions, children }: { title: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return <section className="flex flex-col gap-3 rounded-panel border border-line bg-surface p-4">
    <div className="flex items-center justify-between gap-2"><h4 className="font-bold text-navy">{title}</h4>{actions}</div>
    {children}
  </section>
}

/** The content with `key` renamed to `next`, keeping its place among the others. */
export function renamed<T>(record: Record<string, T>, key: string, next: string): Record<string, T> {
  if (!next || next === key || next in record) return record
  return Object.fromEntries(Object.entries(record).map(([k, v]) => [k === key ? next : k, v]))
}

/** A key not used yet in `record`: `base`, else `base_2`, `base_3`... */
export function freeName(record: Record<string, unknown> | string[], base: string): string {
  const taken = new Set(Array.isArray(record) ? record : Object.keys(record))
  if (!taken.has(base)) return base
  let n = 2
  while (taken.has(`${base}_${n}`)) n += 1
  return `${base}_${n}`
}

/** The content without the values a form emptied (a cleared field), so the YAML written back holds only what was
 * said, as a person writes it. */
export function pruned<T>(value: T): T {
  if (Array.isArray(value)) return value.map(pruned) as T
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, pruned(v)])
      .filter(([, v]) => v !== undefined && v !== '' && v !== null)) as T
  }
  return value
}
