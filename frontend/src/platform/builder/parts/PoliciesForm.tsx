import { useId } from 'react'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { Palette } from '../../../services/builder'
import { Add, Check, Choice, Group, KeyText, Remove, Text, freeName, renamed, useLabel } from './fields'

// A template's parameters and policies (`policies.yaml`, roadmap WB3 step 2): what each policy guards, when, and
// what it requires or forbids, picked from closed choices. A parameter's value is the office's to set.

type Parameter = { range: string; default: string | number; description?: string }
type Condition = { attribute?: string; eq?: unknown; gt?: unknown; lt?: unknown; state?: string; principal?: string }
type Policy = {
  id: string; requires?: { approvals: number; separate_from?: string[] }; forbids?: 'decide'
  on: { action?: string; task_approves?: string; type?: string; to_state?: string }; when?: Condition; unless?: Condition
}
export type Policies = { parameters?: Record<string, Parameter>; policies?: Policy[] }

const OPERATORS = ['eq', 'gt', 'lt'] as const

function ConditionFields({ title, value, typeKey, palette, parameters, onChange }: {
  title: string; value: Condition | undefined; typeKey: string | undefined; palette: Palette | null; parameters: string[]
  onChange: (value: Condition | undefined) => void
}) {
  const label = useLabel()
  const type = palette?.types.find(t => t.key === typeKey)
  const fact = value?.attribute !== undefined ? 'attribute' : value?.state !== undefined ? 'state' : value?.principal !== undefined ? 'principal' : ''
  const operator = OPERATORS.find(op => value?.[op] !== undefined) ?? 'eq'
  const principals = [...(palette?.grammar?.principals ?? []), ...(palette?.roles ?? []).map(role => `role_in(carteira, ${role})`)]
  const listId = useId()
  return <fieldset className="grid items-end gap-2 md:grid-cols-4"><legend className="text-xs font-bold text-navy">{title}</legend>
    <Choice label={label('fact')} value={fact} empty="-" options={['attribute', 'state', 'principal'].map(f => [f, label(f)])} onChange={next =>
      onChange(next === 'attribute' ? { attribute: type?.attributes?.[0]?.name ?? '', eq: '' } : next === 'state' ? { state: type?.states[0] ?? '' }
        : next === 'principal' ? { principal: principals[0] } : undefined)} />
    {fact === 'attribute' && <>
      <Choice label={label('attribute')} value={value?.attribute} options={(type?.attributes ?? []).map(a => a.name)} onChange={attribute => onChange({ ...value, attribute })} />
      <Choice label={label('operator')} value={operator} options={OPERATORS.map(op => [op, label(op)])}
        onChange={next => onChange({ attribute: value?.attribute, [next]: value?.[operator] ?? '' })} />
      <div>
        <datalist id={listId}>{parameters.map(p => <option key={p} value={`param.${p}`} />)}</datalist>
        <Text label={label('value')} list={listId} value={String(value?.[operator] ?? '')} onChange={text => onChange({ ...value, [operator]: text })} />
      </div>
    </>}
    {fact === 'state' && <Choice label={label('state')} value={value?.state} options={type?.states ?? []} onChange={state => onChange({ state })} />}
    {fact === 'principal' && <Choice label={label('principal')} value={value?.principal} options={principals} onChange={principal => onChange({ principal })} />}
  </fieldset>
}

function PolicyCard({ policy, palette, parameters, onChange, onRemove }: {
  policy: Policy; palette: Palette | null; parameters: string[]; onChange: (policy: Policy) => void; onRemove: () => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const effect = policy.forbids ? 'forbids' : 'requires'
  const capabilities = (palette?.capabilities ?? []).map(c => c.key)
  const capability = policy.on.action ?? policy.on.task_approves
  const type = palette?.types.find(t => t.key === policy.on.type)
  const parametrized = palette?.capabilities.find(c => c.key === capability)?.parameters.some(p => p.name === 'type')
  return <Group title={policy.id} actions={<Remove label={message(locale, 'admin.builder.form.removeOf', { name: policy.id })} onClick={onRemove} />}>
    <div className="grid gap-3 md:grid-cols-3">
      <KeyText label={label('id')} value={policy.id} onChange={id => onChange({ ...policy, id })} />
      <Choice label={label('effect')} value={effect} options={[['requires', label('requires')], ['forbids', label('forbids')]]} onChange={next =>
        onChange(next === 'forbids'
          ? { id: policy.id, forbids: 'decide', on: { task_approves: capability }, unless: policy.when }
          : { id: policy.id, requires: { approvals: 2 }, on: { action: capability }, when: policy.unless })} />
      <Choice label={label(effect === 'forbids' ? 'task_approves' : 'action')} value={capability} options={capabilities}
        onChange={key => onChange({ ...policy, on: effect === 'forbids' ? { task_approves: key } : { action: key } })} />
    </div>
    {effect === 'requires' && <div className="grid items-end gap-3 md:grid-cols-4">
      {parametrized && <Choice label={label('type')} value={policy.on.type} empty="-" options={(palette?.types ?? []).map(t => t.key)}
        onChange={key => onChange({ ...policy, on: { action: policy.on.action, type: key || undefined } })} />}
      {parametrized && policy.on.type && <Choice label={label('to_state')} value={policy.on.to_state} empty="-" options={type?.states ?? []}
        onChange={state => onChange({ ...policy, on: { ...policy.on, to_state: state || undefined } })} />}
      <Choice label={label('approvals')} value={String(policy.requires?.approvals ?? 2)} options={['1', '2', '3', '4', '5']}
        onChange={n => onChange({ ...policy, requires: { ...policy.requires, approvals: Number(n) } })} />
      <Check label={label('separate_from_creator')} value={policy.requires?.separate_from?.includes('creator')}
        onChange={on => onChange({ ...policy, requires: { approvals: policy.requires?.approvals ?? 2, separate_from: on ? ['creator'] : undefined } })} />
    </div>}
    <ConditionFields title={label(effect === 'forbids' ? 'unless' : 'when')} value={effect === 'forbids' ? policy.unless : policy.when}
      typeKey={policy.on.type} palette={palette} parameters={parameters}
      onChange={condition => onChange({ ...policy, [effect === 'forbids' ? 'unless' : 'when']: condition })} />
  </Group>
}

export default function PoliciesForm({ value, palette, onChange }: { value: Policies; palette: Palette | null; onChange: (value: Policies) => void }) {
  const { locale } = useLocale()
  const label = useLabel()
  const parameters = value.parameters ?? {}
  const policies = value.policies ?? []
  const putParameter = (key: string, change: Partial<Parameter>) => onChange({ ...value, parameters: { ...parameters, [key]: { ...parameters[key], ...change } } })
  return <div className="flex flex-col gap-4">
    <Group title={label('parameters')}>
      {Object.entries(parameters).map(([key, parameter]) => <div key={key} className="grid items-end gap-2 md:grid-cols-[10rem_8rem_8rem_1fr_auto]">
        <KeyText label={label('key')} value={key} onChange={next => onChange({ ...value, parameters: renamed(parameters, key, next) })} />
        <Choice label={label('range')} value={parameter.range} options={palette?.grammar?.parameter_ranges ?? []} onChange={range => putParameter(key, { range })} />
        <Text label={label('default')} value={String(parameter.default ?? '')} onChange={text => putParameter(key, { default: text })} />
        <Text label={label('description')} value={parameter.description} onChange={description => putParameter(key, { description })} />
        <Remove label={message(locale, 'admin.builder.form.removeOf', { name: key })} onClick={() => { const rest = { ...parameters }; delete rest[key]; onChange({ ...value, parameters: rest }) }} />
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addParameter')} onClick={() => onChange({ ...value, parameters: { ...parameters, [freeName(parameters, 'parameter')]: { range: 'money', default: '0.00' } } })} />
    </Group>
    {policies.map((policy, index) => <PolicyCard key={index} policy={policy} palette={palette} parameters={Object.keys(parameters)}
      onChange={next => onChange({ ...value, policies: policies.map((p, i) => i === index ? next : p) })}
      onRemove={() => onChange({ ...value, policies: policies.filter((_, i) => i !== index) })} />)}
    <Add label={message(locale, 'admin.builder.form.addPolicy')} onClick={() => onChange({ ...value, policies: [...policies,
      { id: freeName(policies.map(p => p.id), 'policy'), requires: { approvals: 2 }, on: { action: palette?.capabilities.find(c => c.protected)?.key ?? '' } }] })} />
  </div>
}
