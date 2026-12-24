import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { NativeSelect } from '../../components/ui/native-select'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import type { CapabilityInfo, FlowNode, Palette, Problem } from '../../services/builder'
import { Field } from '../../ui/controls'
import { callingFlow, withDecisions } from './flowModel'
import { Where, systemsOf, type Place } from './parts/fields'

/** A text field that commits on Enter or when it loses focus: one save per edit, not per key. */
function CommitInput({ label, value, onCommit, list, pattern }:
  { label: string; value: string; onCommit: (text: string) => void; list?: string; pattern?: string }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const commit = () => { if (text !== value) onCommit(text) }
  const onKey = (event: KeyboardEvent<HTMLInputElement>) => { if (event.key === 'Enter') commit() }
  return <Field label={label}><Input value={text} list={list} pattern={pattern} onChange={event => setText(event.target.value)}
    onBlur={commit} onKeyDown={onKey} /></Field>
}

function Select({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (value: string) => void }) {
  const known = options.some(([key]) => key === value)
  return <Field label={label}><NativeSelect value={value} onChange={event => onChange(event.target.value)}>
    {!known && <option value={value}>{value}</option>}
    {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
  </NativeSelect></Field>
}

const asText = (value: unknown) => (value === undefined || value === null ? '' : String(value))
const choicesOf = (parameter: CapabilityInfo['parameters'][number], params: Record<string, string>): string[] =>
  Array.isArray(parameter.choices) ? parameter.choices : parameter.choices[params[parameter.depends_on ?? ''] ?? ''] ?? []

/** The inputs a capability, function or subflow takes, each read from a value the node may read (`reach`). */
function Inputs({ names, value, refs, onChange }: { names: string[]; value: Record<string, string>; refs: string; onChange: (inputs: Record<string, string>) => void }) {
  const { locale } = useLocale()
  if (names.length === 0) return null
  return <fieldset className="flex flex-col gap-2"><legend className="text-xs font-bold text-navy">{message(locale, 'admin.builder.field.inputs')}</legend>
    {names.map(name => <CommitInput key={name} label={name} value={value[name] ?? ''} list={refs}
      onCommit={text => onChange(Object.fromEntries(Object.entries({ ...value, [name]: text.trim() }).filter(([, v]) => v)))} />)}
  </fieldset>
}

/** A comma-separated list of keys or references, committed as an array; an empty one is left out. */
function ListInput({ label, value, list, onCommit }: { label: string; value: unknown; list?: string; onCommit: (items: string[] | undefined) => void }) {
  return <CommitInput label={label} value={((value ?? []) as string[]).join(', ')} list={list}
    onCommit={text => { const items = text.split(',').map(item => item.trim()).filter(Boolean); onCommit(items.length ? items : undefined) }} />
}

type Others = { tasks: string[]; end: string }

function TypeFields({ node, palette, refs, others, onChange }: { node: FlowNode; palette: Palette | null; refs: string; others: Others; onChange: (node: FlowNode) => void }) {
  const { locale } = useLocale()
  const set = (field: string, value: unknown) => onChange({ ...node, [field]: value })
  const label = (field: string) => labelOr(locale, `admin.builder.field.${field}`, field)
  const inputs = (node.inputs ?? {}) as Record<string, string>
  switch (node.type) {
    case 'human.task': return <>
      <Select label={label('role')} value={asText(node.role)} options={(palette?.roles ?? []).map(role => [role, role])} onChange={role => set('role', role)} />
      <CommitInput label={label('decisions')} value={((node.decisions ?? []) as string[]).join(', ')}
        onCommit={text => onChange(withDecisions(node, [...new Set(text.split(',').map(item => item.trim()).filter(Boolean))], others.end))} />
      <CommitInput label={label('due')} value={asText(node.due)} onCommit={text => set('due', text.trim())} />
      <ListInput label={label('bind')} value={node.bind} list={refs} onCommit={items => set('bind', items)} />
      <ListInput label={label('separate_from')} value={node.separate_from} onCommit={items => set('separate_from', items)} />
      {others.tasks.length > 0 && <p className="text-xs text-ink-muted">{message(locale, 'admin.builder.tasksHint', { tasks: others.tasks.join(', ') })}</p>}
    </>
    case 'connector.call': {
      const capability = palette?.capabilities.find(c => c.key === node.capability)
      const params = (node.params ?? {}) as Record<string, string>
      const variant = capability?.variants?.find(v => Object.entries(v.params).every(([k, val]) => params[k] === val))
      return <>
        <Select label={label('capability')} value={asText(node.capability)} options={(palette?.capabilities ?? []).map(c => [c.key, c.protected ? `${c.key} · ${message(locale, 'admin.builder.protected')}` : c.key])}
          onChange={key => onChange({ ...node, capability: key, params: {}, inputs: {} })} />
        {capability?.parameters.map(parameter => <Select key={parameter.name} label={parameter.name} value={params[parameter.name] ?? ''}
          options={choicesOf(parameter, params).map(choice => [choice, choice])} onChange={choice => set('params', { ...params, [parameter.name]: choice })} />)}
        <Inputs names={Object.keys(variant?.inputs ?? capability?.inputs ?? {})} value={inputs} refs={refs} onChange={value => set('inputs', value)} />
        {(capability?.protected || node.approval !== undefined) && <Select label={label('approval')} value={asText(node.approval)}
          options={[['', '-'], ...others.tasks.map(task => [task, task] as [string, string])]} onChange={task => set('approval', task || undefined)} />}
      </>
    }
    case 'decision': {
      const conditions = (node.when ?? []) as { ref: string; equals: unknown; then: string }[]
      const put = (index: number, change: Partial<{ ref: string; equals: unknown }>) =>
        set('when', conditions.map((c, i) => i === index ? { ...c, ...change } : c))
      return <fieldset className="flex flex-col gap-2"><legend className="text-xs font-bold text-navy">{label('when')}</legend>
        {conditions.map((condition, index) => <div key={index} className="flex items-end gap-2">
          <CommitInput label={message(locale, 'admin.builder.field.ref', { n: index + 1 })} value={condition.ref} list={refs} onCommit={text => put(index, { ref: text.trim() })} />
          <CommitInput label={label('equals')} value={asText(condition.equals)}
            onCommit={text => put(index, { equals: text === 'true' ? true : text === 'false' ? false : text })} />
          {conditions.length > 1 && <Button variant="outline" size="sm" aria-label={message(locale, 'admin.builder.removeCondition', { n: index + 1 })}
            onClick={() => set('when', conditions.filter((_, i) => i !== index))}><Trash2 size={14} aria-hidden="true" /></Button>}
        </div>)}
        <Button variant="outline" size="sm" className="self-start" onClick={() => set('when', [...conditions, { ...conditions[0], equals: '' }])}>
          <Plus size={14} aria-hidden="true" />{message(locale, 'admin.builder.addCondition')}</Button>
      </fieldset>
    }
    case 'wait.timer': return <>
      {/* a wait takes a duration or a date to wait until: setting one takes the other away */}
      <CommitInput label={label('duration')} value={asText(node.duration)}
        onCommit={text => onChange(text.trim() ? { ...node, duration: text.trim(), until: undefined, before: undefined } : { ...node, duration: undefined })} />
      <CommitInput label={label('until')} value={asText(node.until)} list={refs}
        onCommit={text => onChange(text.trim() ? { ...node, until: text.trim(), duration: undefined } : { ...node, until: undefined, before: undefined })} />
      {node.until !== undefined && <CommitInput label={label('before')} value={asText(node.before)} onCommit={text => set('before', text.trim() || undefined)} />}
      <Select label={label('owner')} value={asText(node.owner)} options={[['', '-'], ...(palette?.roles ?? []).map(role => [role, role] as [string, string])]}
        onChange={role => set('owner', role || undefined)} />
    </>
    case 'subflow': {
      const flow = palette?.flows.find(f => f.id === node.flow)
      return <>
        <Select label={label('flow')} value={asText(node.flow)} options={(palette?.flows ?? []).map(f => [f.id, f.title || f.id])}
          onChange={id => { const chosen = palette?.flows.find(f => f.id === id); if (chosen) onChange(callingFlow(node, chosen, others.end)) }} />
        <Inputs names={Object.keys(flow?.inputs ?? {})} value={inputs} refs={refs} onChange={value => set('inputs', value)} />
      </>
    }
    case 'native.step': {
      const fn = palette?.functions.find(f => f.key === node.function)
      return <>
        <Select label={label('function')} value={asText(node.function)} options={(palette?.functions ?? []).map(f => [f.key, f.key])}
          onChange={key => onChange({ ...node, function: key, inputs: {} })} />
        <Inputs names={Object.keys(fn?.inputs ?? {})} value={inputs} refs={refs} onChange={value => set('inputs', value)} />
      </>
    }
    case 'conclusion': return <CommitInput label={label('outcome')} value={asText(node.outcome)} onCommit={text => set('outcome', text.trim())} />
    default: return null
  }
}

/** The selected node's fields, from the palette the server gives (capabilities, roles, flows, functions), with the
 * values the node may read offered for each reference; and the problems the server found on it. */
/** A node's visit limit: setting it sends the run that reaches it to `on_limit` (the flow's end until it is drawn
 * elsewhere); clearing it takes both away, since they go together. */
function limited(node: FlowNode, text: string, end: string): FlowNode {
  const visits = Number.parseInt(text, 10)
  const { max_visits: _visits, on_limit: _limit, ...rest } = node
  return visits > 0 ? { ...rest, max_visits: visits, on_limit: (node.on_limit as string | undefined) ?? end } : rest as FlowNode
}

/** Where a node sits in the office and how its events read (roadmap WB2 step 4): kept in `office.yaml` and
 * `vocabulary.yaml`, saved there by the page. */
export type NodePlace = {
  desks: [string, string][]; desk?: string; terms: string[]
  words?: { term?: string; where?: Place; phrase?: { 'pt-BR'?: string; 'en-US'?: string } }
  onDesk: (desk: string) => void; onWords: (words: { term?: string; where?: Place; phrase?: { 'pt-BR'?: string; 'en-US'?: string } }) => void
}

function PlaceFields({ place, systems }: { place: NodePlace; systems: string[] }) {
  const { locale } = useLocale()
  const label = (field: string) => labelOr(locale, `admin.builder.form.${field}`, field)
  const words = place.words ?? {}
  const phrase = words.phrase ?? {}
  return <fieldset className="flex flex-col gap-2 border-t border-line pt-3"><legend className="text-xs font-bold text-navy">{message(locale, 'admin.builder.place')}</legend>
    <Select label={message(locale, 'admin.builder.desk')} value={place.desk ?? ''} options={[['', '-'], ...place.desks]} onChange={place.onDesk} />
    <Select label={label('term')} value={words.term ?? ''} options={[['', '-'], ...place.terms.map(term => [term, term] as [string, string])]}
      onChange={term => place.onWords({ ...words, term: term || undefined })} />
    <Where value={words.where} terms={place.terms} systems={systems} onChange={where => place.onWords({ ...words, where })} />
    {(['pt-BR', 'en-US'] as const).map(language => <CommitInput key={language} label={`${label('phrase')} (${language})`} value={phrase[language] ?? ''}
      onCommit={text => place.onWords({ ...words, phrase: { ...phrase, [language]: text.trim() || undefined } })} />)}
  </fieldset>
}

export default function NodeInspector({ nodeKey, node, palette, reach, problems, others, place, onChange, onRename, onRemove }: {
  nodeKey: string; node: FlowNode; palette: Palette | null; reach: Record<string, string>; problems: Problem[]; others: Others
  place?: NodePlace
  onChange: (node: FlowNode) => void; onRename: (key: string) => void; onRemove: () => void
}) {
  const { locale } = useLocale()
  const refs = useId()
  return <aside aria-label={message(locale, 'admin.builder.inspector', { node: nodeKey })} className="flex flex-col gap-3 rounded-panel border border-line bg-surface p-4">
    <datalist id={refs}>{Object.entries(reach).map(([ref, type]) => <option key={ref} value={ref}>{type}</option>)}</datalist>
    <p className="text-xs font-bold uppercase tracking-wide text-accent">{labelOr(locale, `admin.builder.type.${node.type}`, node.type)}</p>
    <CommitInput label={message(locale, 'admin.builder.field.key')} value={nodeKey} pattern="[a-z](_?[a-z0-9])*" onCommit={text => onRename(text.trim())} />
    {node.type !== 'conclusion' && <CommitInput label={message(locale, 'admin.builder.field.title')} value={asText(node.title)} onCommit={text => onChange({ ...node, title: text })} />}
    <TypeFields node={node} palette={palette} refs={refs} others={others} onChange={onChange} />
    {node.type !== 'conclusion' && <CommitInput label={message(locale, 'admin.builder.field.max_visits')} value={asText(node.max_visits)}
      pattern="[0-9]*" onCommit={text => onChange(limited(node, text, others.end))} />}
    <CommitInput label={message(locale, 'admin.builder.field.note')} value={asText(node.note)} onCommit={text => onChange({ ...node, note: text || undefined })} />
    {place && node.type !== 'conclusion' && <PlaceFields place={place} systems={systemsOf(palette, node.capability)} />}
    {problems.length > 0 && <ul role="alert" className="flex flex-col gap-1 text-sm text-danger">{problems.map((problem, index) =>
      <li key={index}>{problem.detail}</li>)}</ul>}
    <Button variant="outline" className="self-start" onClick={onRemove}><Trash2 size={16} aria-hidden="true" />{message(locale, 'admin.builder.remove')}</Button>
  </aside>
}
