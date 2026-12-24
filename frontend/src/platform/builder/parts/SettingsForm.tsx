import { useId, type ReactNode } from 'react'
import { Textarea } from '../../../components/ui/textarea'
import { Input } from '../../../components/ui/input'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import { labelOr } from '../../../panel/labels'
import type { FlowContent, Palette } from '../../../services/builder'
import { Field } from '../../../ui/controls'
import { Add, Check, Choice, Group, List, Remove, Text, Words, type Locales } from './fields'

// A template's settings (`template.yaml`): what its steps read when they run, section by section. Each section says
// which steps read it; one a step reads and the template lacks is marked, and the server refuses to publish without
// it (`template_sections` in the backend, which also checks each section's shape).

type Value = Record<string, unknown>
export type Settings = Value
type Ctx = { flows: string[]; roles: string[]; subfolders: string[]; verbs: string[] }

/** One field of a section: its key in the YAML and how it is typed. Labels are `admin.builder.settings.<key>`. */
type Spec =
  | { key: string; kind: 'text' | 'textarea' | 'number' | 'list' | 'numbers' | 'check' | 'words' }
  | { key: string; kind: 'choice'; options: (ctx: Ctx) => string[]; empty?: boolean; free?: boolean }
  | { key: string; kind: 'map'; options?: (ctx: Ctx) => string[]; inner?: string }
  | { key: string; kind: 'rows'; columns: Spec[] }
  | { key: string; kind: 'group'; fields: Spec[] }

const UNITS = ['business_days', 'calendar_days', 'hours']
/** A role: one of the draft's, suggested, or a platform role (`project_admin`) typed. */
const role = (key: string): Spec => ({ key, kind: 'choice', options: ctx => ctx.roles, free: true })
const verbs = (ctx: Ctx) => ctx.verbs

/** The sections besides the general ones, in the order of `template.yaml`, with what a new one starts with. */
const SECTIONS: { key: string; fields: Spec[]; start: unknown }[] = [
  { key: 'link', fields: [{ key: 'reference_pattern', kind: 'text' }], start: { reference_pattern: '' } },
  { key: 'folders', fields: [{ key: 'subfolders', kind: 'list' }, { key: 'originals', kind: 'choice', options: ctx => ctx.subfolders }],
    start: { subfolders: ['Originais'], originals: 'Originais' } },
  { key: 'extraction', fields: [{ key: 'instructions', kind: 'textarea' }, { key: 'fields', kind: 'rows', columns: [
    { key: 'name', kind: 'text' }, { key: 'description', kind: 'text' }, { key: 'required', kind: 'check' }] }],
  start: { instructions: '' } },
  { key: 'deadlines', fields: [{ key: 'policy_version', kind: 'text' }, { key: 'timezone', kind: 'text' }, { key: 'cutoff', kind: 'text' },
    { key: 'default_day_unit', kind: 'choice', options: () => UNITS }, { key: 'units', kind: 'map', options: () => [...UNITS, 'default'] },
    { key: 'term_field', kind: 'text' }, { key: 'urgent_within_hours', kind: 'number' },
    { key: 'kinds', kind: 'rows', columns: [{ key: 'name', kind: 'text' }, { key: 'title', kind: 'text' },
      { key: 'from', kind: 'choice', options: () => ['term'], empty: true }, { key: 'business_days_before', kind: 'number' }] }],
  start: { policy_version: 'default-1', timezone: 'America/Sao_Paulo', cutoff: '18:00', default_day_unit: 'business_days',
    units: { 'dias úteis': 'business_days', 'dias corridos': 'calendar_days', dias: 'default', horas: 'hours' }, term_field: '',
    urgent_within_hours: 48, kinds: [{ name: 'protocolo', title: 'Protocolo', from: 'term' }] } },
  { key: 'alerts', fields: [{ key: 'milestones_hours_before', kind: 'numbers' }, role('holder_role'),
    role('substitute_role'),
    { key: 'ack_within_minutes', kind: 'group', fields: [{ key: 'milestone', kind: 'number' }, { key: 'urgent', kind: 'number' }] },
    { key: 'date_format', kind: 'text' },
    { key: 'texts', kind: 'group', fields: ['milestone', 'urgent', 'due', 'open', 'acknowledge', 'acknowledged', 'email_footer'].map(key => ({ key, kind: 'text' as const })) }],
  start: { milestones_hours_before: [48, 4], ack_within_minutes: { milestone: 240, urgent: 30 }, date_format: '%d/%m/%Y %H:%M',
    texts: { milestone: 'Prazo {kind} do caso {code}', urgent: 'Caso {code} chegou no limite do prazo', due: 'Vence em {date}',
      open: 'Abrir no Andar 42', acknowledge: 'Ciente', acknowledged: 'Ciência registrada.',
      email_footer: 'Este aviso não traz dados do caso. Abra o Andar 42 para ver os detalhes e registrar a ciência.' } } },
  { key: 'drafting', fields: [{ key: 'template_setting', kind: 'text' }, { key: 'folder', kind: 'choice', options: ctx => ctx.subfolders },
    { key: 'message_class', kind: 'text' }, role('writer_role'), { key: 'name', kind: 'text' },
    { key: 'placeholders', kind: 'map' }, { key: 'unsourced_marker', kind: 'text' }, { key: 'date_format', kind: 'text' },
    { key: 'subject', kind: 'text' }, { key: 'cover', kind: 'textarea' }, { key: 'attachment_name', kind: 'text' }],
  start: { template_setting: 'draft_template_document_id', name: 'Rascunho {code}', placeholders: { codigo: 'case.code' },
    unsourced_marker: '[PREENCHER: {name}]', date_format: '%d/%m/%Y', subject: 'Re: {subject}', attachment_name: 'Resposta {code}.pdf' } },
  { key: 'follow_ups', fields: [{ key: 'follow_ups', kind: 'rows', columns: [{ key: 'rule', kind: 'text' }, { key: 'message_class', kind: 'text' },
    { key: 'title', kind: 'text' }, role('role'), { key: 'due_days', kind: 'number' }] }], start: [] },
  { key: 'indicators', fields: [{ key: 'deadlines', kind: 'map', options: verbs, inner: 'met_by' },
    { key: 'milestones', kind: 'rows', columns: [{ key: 'key', kind: 'text' }, { key: 'title', kind: 'words' },
      { key: 'from', kind: 'choice', options: verbs }, { key: 'to', kind: 'choice', options: verbs }] }],
  start: {} },
]
/** The section every template has: the server reads it for every entry. */
const ALWAYS = new Set(['link'])

/** Each section a step of the draft reads, with the steps that read it (from the palette's capabilities). */
export function readers(flows: Record<string, FlowContent>, palette: Palette | null): Record<string, string[]> {
  const found: Record<string, string[]> = {}
  for (const [id, flow] of Object.entries(flows)) {
    for (const [key, node] of Object.entries(flow.nodes)) {
      const settings = palette?.capabilities.find(c => c.key === node.capability)?.settings ?? []
      for (const section of new Set(settings.map(path => path.split('.')[0]))) (found[section] ??= []).push(`${id}.${key}`)
    }
  }
  return found
}

function Entry({ spec, value, ctx, onChange }: { spec: Spec; value: unknown; ctx: Ctx; onChange: (value: unknown) => void }) {
  const { locale } = useLocale()
  const label = labelOr(locale, `admin.builder.settings.${spec.key}`, spec.key)
  const text = value === undefined || value === null ? '' : String(value)
  const suggestions = useId()
  switch (spec.kind) {
    case 'text': return <Text label={label} value={text} onChange={onChange} />
    case 'textarea': return <Field label={label}><Textarea rows={3} value={text} onChange={event => onChange(event.target.value)} /></Field>
    case 'number': return <Field label={label}><Input type="number" value={text} onChange={event => onChange(event.target.value === '' ? undefined : Number(event.target.value))} /></Field>
    case 'list': return <List label={label} value={value as string[] | undefined} onChange={onChange} />
    case 'numbers': return <List label={label} value={((value ?? []) as number[]).map(String)} onChange={items => onChange(items.map(Number).filter(n => !Number.isNaN(n)))} />
    case 'check': return <Check label={label} value={Boolean(value)} onChange={onChange} />
    case 'words': return <Words label={label} value={value as Locales | undefined} onChange={onChange} />
    case 'choice': return spec.free
      ? <><Text label={label} value={text} list={suggestions} onChange={onChange} />
        <datalist id={suggestions}>{spec.options(ctx).map(option => <option key={option} value={option} />)}</datalist></>
      : <Choice label={label} value={text} options={spec.options(ctx)} empty={spec.empty ? '-' : undefined}
      onChange={next => onChange(next || undefined)} />
    case 'group': return <fieldset className="grid gap-2 md:grid-cols-2"><legend className="mb-1 text-xs font-bold text-navy">{label}</legend>
      <Fields specs={spec.fields} value={(value ?? {}) as Value} ctx={ctx} onChange={onChange} /></fieldset>
    case 'map': return <MapRows label={label} spec={spec} value={(value ?? {}) as Value} ctx={ctx} onChange={onChange} />
    case 'rows': return <Rows label={label} spec={spec} value={(value ?? []) as Value[]} ctx={ctx} onChange={onChange} />
  }
}

function Fields({ specs, value, ctx, onChange }: { specs: Spec[]; value: Value; ctx: Ctx; onChange: (value: Value) => void }) {
  return <>{specs.map(spec => <Entry key={spec.key} spec={spec} value={value[spec.key]} ctx={ctx}
    onChange={next => onChange({ ...value, [spec.key]: next })} />)}</>
}

/** A list of records, one row each (the extraction's fields, the deadline kinds, the follow-ups). */
function Rows({ label, spec, value, ctx, onChange }: { label: string; spec: Extract<Spec, { kind: 'rows' }>; value: Value[]; ctx: Ctx; onChange: (value: Value[]) => void }) {
  const { locale } = useLocale()
  return <fieldset className="flex flex-col gap-2 md:col-span-2"><legend className="mb-1 text-xs font-bold text-navy">{label}</legend>
    {value.map((row, index) => <div key={index} className="flex flex-wrap items-end gap-2 rounded-control border border-line p-2">
      <div className="grid flex-1 items-end gap-2 md:grid-cols-[repeat(auto-fit,minmax(9rem,1fr))]">
        <Fields specs={spec.columns} value={row} ctx={ctx} onChange={next => onChange(value.map((item, i) => i === index ? next : item))} />
      </div>
      <Remove label={message(locale, 'admin.builder.form.removeRow', { n: index + 1 })} onClick={() => onChange(value.filter((_, i) => i !== index))} />
    </div>)}
    <Add label={message(locale, 'admin.builder.form.addRow')} onClick={() => onChange([...value, {}])} />
  </fieldset>
}

/** A record of names to values (the units of a term, a draft's placeholders); with `inner`, each value is
 * `{inner: value}` (an indicator's deadline and the verb that meets it). */
function MapRows({ label, spec, value, ctx, onChange }: { label: string; spec: Extract<Spec, { kind: 'map' }>; value: Value; ctx: Ctx; onChange: (value: Value) => void }) {
  const { locale } = useLocale()
  const entries = Object.entries(value).map(([key, item]) => [key, String((spec.inner ? (item as Value | null)?.[spec.inner] : item) ?? '')] as const)
  const wrap = (item: string) => spec.inner ? { [spec.inner]: item } : item
  const put = (rows: (readonly [string, string])[]) => onChange(Object.fromEntries(rows.map(([key, item]) => [key, wrap(item)])))
  const name = message(locale, 'admin.builder.settings.entryName')
  const result = message(locale, 'admin.builder.settings.entryValue')
  return <fieldset className="flex flex-col gap-2 md:col-span-2"><legend className="mb-1 text-xs font-bold text-navy">{label}</legend>
    {entries.map(([key, item], index) => <div key={index} className="grid items-end gap-2 sm:grid-cols-[1fr_1fr_auto]">
      <Text label={name} value={key} onChange={next => put(entries.map((entry, i) => i === index ? [next, entry[1]] : entry))} />
      {spec.options ? <Choice label={result} value={item} options={spec.options(ctx)} onChange={next => put(entries.map((entry, i) => i === index ? [entry[0], next] : entry))} />
        : <Text label={result} value={item} onChange={next => put(entries.map((entry, i) => i === index ? [entry[0], next] : entry))} />}
      <Remove label={message(locale, 'admin.builder.form.removeOf', { name: key || String(index + 1) })} onClick={() => put(entries.filter((_, i) => i !== index))} />
    </div>)}
    <Add label={message(locale, 'admin.builder.form.addRow')} onClick={() => put([...entries, [`${spec.key}_${entries.length + 1}`, '']])} />
  </fieldset>
}

/** Which steps read a section; in red when the section is missing, since the version cannot be published so. */
function Readers({ steps, missing, always }: { steps: string[] | undefined; missing: boolean; always?: boolean }): ReactNode {
  const { locale } = useLocale()
  if (always && missing) return <p className="text-xs font-bold text-danger">{message(locale, 'admin.builder.settings.always')}</p>
  if (!steps?.length) return null
  return <p className={`text-xs ${missing ? 'font-bold text-danger' : 'text-ink-muted'}`}>
    {message(locale, missing ? 'admin.builder.settings.missingFor' : 'admin.builder.settings.readBy', { steps: steps.join(', ') })}</p>
}

export default function SettingsForm({ value, flows, palette, onChange }: {
  value: Settings; flows: Record<string, FlowContent>; palette: Palette | null; onChange: (value: Settings) => void
}) {
  const { locale } = useLocale()
  const read = readers(flows, palette)
  const ctx: Ctx = { flows: Object.keys(flows), roles: palette?.roles ?? [], verbs: palette?.grammar?.verbs ?? [],
    subfolders: ((value.folders as Value | undefined)?.subfolders as string[] | undefined) ?? [] }
  const title = (key: string) => labelOr(locale, `admin.builder.settings.section.${key}`, key)

  return <div className="flex flex-col gap-4">
    <Group title={title('general')}>
      <p className="text-xs text-ink-muted">{message(locale, 'admin.builder.settings.identity', { key: String(value.key ?? ''), version: String(value.version ?? '') })}</p>
      <div className="grid gap-2 md:grid-cols-2">
        <Fields specs={[{ key: 'name', kind: 'text' }, { key: 'case_prefix', kind: 'text' },
          { key: 'intake_flow', kind: 'choice', options: c => c.flows, empty: true }, { key: 'intake_fields', kind: 'list' },
          { key: 'register_fields', kind: 'list' }, { key: 'assistant_fields', kind: 'list' }]} value={value} ctx={ctx} onChange={onChange} />
      </div>
      <Readers steps={read.case_prefix} missing={!value.case_prefix} />
    </Group>
    {SECTIONS.map(section => {
      const present = value[section.key] !== undefined
      const remove = <Remove label={message(locale, 'admin.builder.form.removeOf', { name: title(section.key) })}
        onClick={() => { const { [section.key]: _gone, ...rest } = value; onChange(rest) }} />
      return <Group key={section.key} title={title(section.key)} actions={present && !ALWAYS.has(section.key) ? remove : undefined}>
        <Readers steps={read[section.key]} missing={!present} always={ALWAYS.has(section.key)} />
        {present
          ? <div className="grid gap-2 md:grid-cols-2">{section.key === 'follow_ups'
            ? <Entry spec={section.fields[0]} value={value.follow_ups} ctx={ctx} onChange={next => onChange({ ...value, follow_ups: next })} />
            : <Fields specs={section.fields} value={(value[section.key] ?? {}) as Value} ctx={ctx} onChange={next => onChange({ ...value, [section.key]: next })} />}</div>
          : <Add label={message(locale, 'admin.builder.settings.addSection', { section: title(section.key) })}
            onClick={() => onChange({ ...value, [section.key]: structuredClone(section.start) })} />}
      </Group>
    })}
  </div>
}
