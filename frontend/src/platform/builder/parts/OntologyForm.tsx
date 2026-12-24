import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { Palette } from '../../../services/builder'
import { Add, Check, Choice, Group, KeyText, List, Remove, Text, freeName, renamed, useLabel } from './fields'

// The declared types and links of a template (`ontology.yaml`, roadmap WB3 step 1), as a table per type.

type Attribute = { range: string; required?: boolean; description?: string; pattern?: string; values?: string[] }
type ObjectType = {
  description?: string; container?: string; identifier?: string; attributes: Record<string, Attribute>
  states?: string[]; initial?: string; transitions?: Record<string, string[]>; restricted_to?: string[]
}
type Link = { from: string; to: string; cardinality: string; description?: string }
/** A closed list of classes, each with what it means (roadmap MS3): what a classify step puts a message in. */
type ChoiceList = { description?: string; values: Record<string, string> }
export type Ontology = { types?: Record<string, ObjectType>; links?: Record<string, Link>; choices?: Record<string, ChoiceList> }

/** One choice list: its key, what it is for, and each value with what it means (a list has at least two). */
function ChoiceListCard({ name, list, onChange, onRename, onRemove }: {
  name: string; list: ChoiceList; onChange: (list: ChoiceList) => void; onRename: (next: string) => void; onRemove: () => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const values = list.values ?? {}
  return <Group title={name} actions={<Remove label={message(locale, 'admin.builder.form.removeOf', { name })} onClick={onRemove} />}>
    <KeyText label={label('key')} value={name} onChange={onRename} />
    <Text label={label('description')} value={list.description} onChange={description => onChange({ ...list, description: description || undefined })} />
    {Object.entries(values).map(([value, meaning]) => <div key={value} className="grid items-end gap-2 md:grid-cols-[10rem_1fr_auto]">
      <KeyText label={label('option')} value={value} onChange={next => onChange({ ...list, values: renamed(values, value, next) })} />
      <Text label={label('meaning')} value={meaning} onChange={text => onChange({ ...list, values: { ...values, [value]: text } })} />
      <Remove label={message(locale, 'admin.builder.form.removeOf', { name: value })}
        onClick={() => { const rest = { ...values }; delete rest[value]; onChange({ ...list, values: rest }) }} />
    </div>)}
    <Add label={message(locale, 'admin.builder.form.addValue')} onClick={() => onChange({ ...list, values: { ...values, [freeName(values, 'value')]: '' } })} />
  </Group>
}

function TypeCard({ name, spec, ranges, palette, onChange, onRename, onRemove }: {
  name: string; spec: ObjectType; ranges: string[]; palette: Palette | null
  onChange: (spec: ObjectType) => void; onRename: (next: string) => void; onRemove: () => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const attributes = spec.attributes ?? {}
  const put = (attribute: string, change: Partial<Attribute>) => onChange({ ...spec, attributes: { ...attributes, [attribute]: { ...attributes[attribute], ...change } } })
  const identifiers = Object.entries(attributes).filter(([, a]) => a.required && ['text', 'number'].includes(a.range)).map(([key]) => key)
  const schema = palette?.types.find(type => type.key === name)?.schema
  return <Group title={name} actions={<Remove label={message(locale, 'admin.builder.form.removeOf', { name })} onClick={onRemove} />}>
    <div className="grid gap-3 md:grid-cols-3">
      <KeyText label={label('key')} value={name} onChange={onRename} />
      <Choice label={label('container')} value={spec.container ?? 'case'} options={palette?.grammar?.containers ?? ['case', 'project']}
        onChange={container => onChange({ ...spec, container })} />
      <Choice label={label('identifier')} value={spec.identifier} options={identifiers} empty="-" onChange={identifier => onChange({ ...spec, identifier: identifier || undefined })} />
    </div>
    <Text label={label('description')} value={spec.description} onChange={description => onChange({ ...spec, description })} />
    <fieldset className="flex flex-col gap-2"><legend className="text-xs font-bold text-navy">{label('attributes')}</legend>
      {Object.entries(attributes).map(([attribute, a]) => <div key={attribute} className="grid items-end gap-2 rounded-control border border-line p-2 md:grid-cols-[10rem_9rem_auto_1fr_auto]">
        <KeyText label={label('name')} value={attribute}
          onChange={next => onChange({ ...spec, attributes: renamed(attributes, attribute, next) })} />
        <Choice label={label('range')} value={a.range} options={ranges} onChange={range => put(attribute, { range, values: range === 'choice' ? a.values ?? [] : undefined })} />
        <Check label={label('required')} value={a.required} onChange={required => put(attribute, { required: required || undefined })} />
        <Text label={label('description')} value={a.description} onChange={description => put(attribute, { description })} />
        <Remove label={message(locale, 'admin.builder.form.removeOf', { name: attribute })} onClick={() => {
          const rest = { ...attributes }
          delete rest[attribute]
          onChange({ ...spec, attributes: rest })
        }} />
        {a.range === 'choice' && <List label={label('values')} value={a.values} onChange={values => put(attribute, { values })} />}
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addAttribute')} onClick={() => onChange({ ...spec, attributes: { ...attributes, [freeName(attributes, 'attribute')]: { range: 'text' } } })} />
    </fieldset>
    <div className="grid gap-3 md:grid-cols-2">
      <List label={label('states')} value={spec.states} onChange={states => onChange({ ...spec, states, initial: states.includes(spec.initial ?? '') ? spec.initial : states[0] })} />
      <Choice label={label('initial')} value={spec.initial} options={spec.states ?? []} empty="-" onChange={initial => onChange({ ...spec, initial: initial || undefined })} />
    </div>
    {(spec.states ?? []).length > 0 && <fieldset className="grid gap-2 md:grid-cols-2"><legend className="text-xs font-bold text-navy">{label('transitions')}</legend>
      {(spec.states ?? []).map(state => <List key={state} label={message(locale, 'admin.builder.form.transitionsFrom', { state })} value={spec.transitions?.[state]}
        onChange={targets => onChange({ ...spec, transitions: { ...spec.transitions, [state]: targets } })} />)}
    </fieldset>}
    {schema !== undefined && <details><summary className="cursor-pointer text-xs font-bold text-accent">{label('schema')}</summary>
      <pre className="mt-2 max-h-64 overflow-auto rounded-control bg-canvas p-3 text-[11px]">{JSON.stringify(schema, null, 2)}</pre></details>}
  </Group>
}

export default function OntologyForm({ value, palette, onChange }: { value: Ontology; palette: Palette | null; onChange: (value: Ontology) => void }) {
  const { locale } = useLocale()
  const label = useLabel()
  const types = value.types ?? {}
  const links = value.links ?? {}
  const choices = value.choices ?? {}
  const kernel = palette?.grammar?.kernel_types ?? []
  const ranges = [...(palette?.grammar?.scalar_ranges ?? ['text']), ...[...Object.keys(types), ...kernel].map(type => `ref<${type}>`)]
  const putLink = (key: string, change: Partial<Link>) => onChange({ ...value, links: { ...links, [key]: { ...links[key], ...change } } })
  return <div className="flex flex-col gap-4">
    {Object.entries(types).map(([name, spec]) => <TypeCard key={name} name={name} spec={spec} ranges={ranges} palette={palette}
      onChange={next => onChange({ ...value, types: { ...types, [name]: next } })}
      onRename={next => onChange({ ...value, types: renamed(types, name, next) })}
      onRemove={() => { const rest = { ...types }; delete rest[name]; onChange({ ...value, types: rest }) }} />)}
    <Add label={message(locale, 'admin.builder.form.addType')} onClick={() => onChange({ ...value, types: { ...types, [freeName(types, 'type')]: { attributes: { name: { range: 'text', required: true } } } } })} />
    <Group title={label('links')}>
      {Object.entries(links).map(([key, link]) => <div key={key} className="grid items-end gap-2 md:grid-cols-[10rem_9rem_9rem_10rem_1fr_auto]">
        <KeyText label={label('key')} value={key} onChange={next => onChange({ ...value, links: renamed(links, key, next) })} />
        <Choice label={label('from')} value={link.from} options={Object.keys(types)} onChange={from => putLink(key, { from })} />
        <Choice label={label('to')} value={link.to} options={[...Object.keys(types), ...kernel]} onChange={to => putLink(key, { to })} />
        <Choice label={label('cardinality')} value={link.cardinality} options={palette?.grammar?.cardinalities ?? []} onChange={cardinality => putLink(key, { cardinality })} />
        <Text label={label('description')} value={link.description} onChange={description => putLink(key, { description })} />
        <Remove label={message(locale, 'admin.builder.form.removeOf', { name: key })} onClick={() => { const rest = { ...links }; delete rest[key]; onChange({ ...value, links: rest }) }} />
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addLink')} onClick={() => {
        const first = Object.keys(types)[0] ?? ''
        onChange({ ...value, links: { ...links, [freeName(links, 'link')]: { from: first, to: 'case', cardinality: 'many_to_one' } } })
      }} />
    </Group>
    <Group title={label('choices')}>
      {Object.entries(choices).map(([name, list]) => <ChoiceListCard key={name} name={name} list={list}
        onChange={next => onChange({ ...value, choices: { ...choices, [name]: next } })}
        onRename={next => onChange({ ...value, choices: renamed(choices, name, next) })}
        onRemove={() => { const rest = { ...choices }; delete rest[name]; onChange({ ...value, choices: rest }) }} />)}
      <Add label={message(locale, 'admin.builder.form.addChoiceList')}
        onClick={() => onChange({ ...value, choices: { ...choices, [freeName(choices, 'list')]: { values: { first: '', second: '' } } } })} />
    </Group>
  </div>
}
