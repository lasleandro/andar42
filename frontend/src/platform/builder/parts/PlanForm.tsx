import { ArrowRight } from 'lucide-react'
import { Button } from '../../../components/ui/button'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { Palette } from '../../../services/builder'
import { Add, Check, Choice, Group, KeyText, Remove, Text, freeName, renamed, useLabel } from './fields'

// A template's case plan (`plan.yaml`, roadmap WB3 step 3): what starts each flow on a case, the milestones a case
// reaches, and the one that closes it.

type TriggerOn = { verb?: string; object?: string; type?: string; state?: string }
type Trigger = { id: string; on: TriggerOn; start: string; repeat?: boolean }
type Milestone = { type?: string; state?: string; effect?: string }
export type Plan = { triggers?: Trigger[]; milestones?: Record<string, Milestone>; closes_when?: string }

function StateOf({ value, palette, onChange }: { value: { type?: string; state?: string }; palette: Palette | null; onChange: (value: { type: string; state: string }) => void }) {
  const { locale } = useLocale()
  const label = useLabel()
  const type = palette?.types.find(t => t.key === value.type)
  return <>
    <Choice label={label('type')} value={value.type} options={(palette?.types ?? []).map(t => t.key)} none={message(locale, 'admin.builder.form.noTypes')}
      onChange={key => onChange({ type: key, state: palette?.types.find(t => t.key === key)?.states[0] ?? '' })} />
    <Choice label={label('state')} value={value.state} options={type?.states ?? []} none={message(locale, 'admin.builder.form.chooseTypeFirst')}
      onChange={state => onChange({ type: value.type ?? '', state })} />
  </>
}

/** What the plan's choices come from and the draft does not have yet: its types and its flows, with a way to each. */
function Missing({ palette, onOpen, onStarter }: { palette: Palette | null; onOpen?: (path: string) => void; onStarter?: () => void }) {
  const { locale } = useLocale()
  if (!palette) return null
  const missing = [...(palette.types.length === 0 ? ['types'] as const : []), ...(palette.flows.length === 0 ? ['flows'] as const : [])]
  if (missing.length === 0) return null
  return <div role="note" className="flex flex-wrap items-center gap-2 rounded-panel border border-warning/40 bg-peach p-3 text-sm text-ink">
    <span className="flex-1">{message(locale, 'admin.builder.form.planNeeds')}</span>
    {onStarter && missing.length === 2 && palette.starter && <Button size="sm" onClick={onStarter}>{message(locale, 'admin.builder.form.useStarter')}</Button>}
    {onOpen && missing.map(name => <Button key={name} size="sm" variant="outline" onClick={() => onOpen(name === 'types' ? 'ontology.yaml' : 'flows/')}>
      {message(locale, `admin.builder.form.goTo.${name}`)}<ArrowRight size={14} aria-hidden="true" /></Button>)}
  </div>
}

export default function PlanForm({ value, palette, onChange, onOpen, onStarter }: {
  value: Plan; palette: Palette | null; onChange: (value: Plan) => void; onOpen?: (path: string) => void
  /** Add the starter parts the draft lacks (a draft without types nor flows, made before new templates had them). */
  onStarter?: () => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const triggers = value.triggers ?? []
  const milestones = value.milestones ?? {}
  const flows = (palette?.flows ?? []).map(flow => flow.id)
  const putTrigger = (index: number, change: Partial<Trigger>) => onChange({ ...value, triggers: triggers.map((t, i) => i === index ? { ...t, ...change } : t) })
  return <div className="flex flex-col gap-4">
    <Missing palette={palette} onOpen={onOpen} onStarter={onStarter} />
    <Group title={label('triggers')}>
      {triggers.map((trigger, index) => {
        const event = trigger.on.verb !== undefined
        return <div key={index} className="grid items-end gap-2 rounded-control border border-line p-2 md:grid-cols-[9rem_13rem_1fr_1fr_11rem_auto_auto]">
          <KeyText label={label('id')} value={trigger.id} onChange={id => putTrigger(index, { id })} />
          <Choice label={label('on')} value={event ? 'event' : 'state'} options={[['state', label('objectState')], ['event', label('event')]]}
            onChange={kind => putTrigger(index, { on: kind === 'event' ? { verb: 'received', object: 'entry' } : { type: palette?.types[0]?.key ?? '', state: palette?.types[0]?.states[0] ?? '' } })} />
          {event ? <>
            <Text label={label('verb')} value={trigger.on.verb} onChange={verb => putTrigger(index, { on: { ...trigger.on, verb } })} />
            <Text label={label('object')} value={trigger.on.object} onChange={object => putTrigger(index, { on: { ...trigger.on, object } })} />
          </> : <StateOf value={trigger.on} palette={palette} onChange={on => putTrigger(index, { on })} />}
          <Choice label={label('start')} value={trigger.start} options={flows} none={message(locale, 'admin.builder.form.noFlows')} onChange={start => putTrigger(index, { start })} />
          <Check label={label('repeat')} value={trigger.repeat} onChange={repeat => putTrigger(index, { repeat: repeat || undefined })} />
          <Remove label={message(locale, 'admin.builder.form.removeOf', { name: trigger.id })} onClick={() => onChange({ ...value, triggers: triggers.filter((_, i) => i !== index) })} />
        </div>
      })}
      <Add label={message(locale, 'admin.builder.form.addTrigger')} onClick={() => onChange({ ...value, triggers: [...triggers,
        { id: freeName(triggers.map(t => t.id), 'trigger'), on: { type: palette?.types[0]?.key ?? '', state: palette?.types[0]?.states[0] ?? '' }, start: flows[0] ?? '' }] })} />
    </Group>
    <Group title={label('milestones')}>
      {Object.entries(milestones).map(([key, milestone]) => <div key={key} className="grid items-end gap-2 md:grid-cols-[9rem_13rem_1fr_1fr_auto]">
        <KeyText label={label('key')} value={key} onChange={next => onChange({ ...value, milestones: renamed(milestones, key, next),
          closes_when: value.closes_when === key ? next : value.closes_when })} />
        <Choice label={label('reached')} value={milestone.effect !== undefined ? 'effect' : 'state'} options={[['state', label('objectState')], ['effect', label('effect')]]}
          onChange={kind => onChange({ ...value, milestones: { ...milestones, [key]: kind === 'effect' ? { effect: palette?.capabilities[0]?.key ?? '' } : { type: palette?.types[0]?.key ?? '', state: palette?.types[0]?.states[0] ?? '' } } })} />
        {milestone.effect !== undefined
          ? <Choice label={label('effect')} value={milestone.effect} options={(palette?.capabilities ?? []).map(c => c.key)} onChange={effect => onChange({ ...value, milestones: { ...milestones, [key]: { effect } } })} />
          : <StateOf value={milestone} palette={palette} onChange={state => onChange({ ...value, milestones: { ...milestones, [key]: state } })} />}
        {milestone.effect !== undefined && <span />}
        <Remove label={message(locale, 'admin.builder.form.removeOf', { name: key })} onClick={() => {
          const rest = { ...milestones }; delete rest[key]
          onChange({ ...value, milestones: rest, closes_when: value.closes_when === key ? undefined : value.closes_when })
        }} />
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addMilestone')} onClick={() => onChange({ ...value, milestones: { ...milestones,
        [freeName(milestones, 'milestone')]: { type: palette?.types[0]?.key ?? '', state: palette?.types[0]?.states[0] ?? '' } } })} />
      <Choice label={label('closes_when')} value={value.closes_when} empty="-" options={Object.keys(milestones)} onChange={key => onChange({ ...value, closes_when: key || undefined })} />
    </Group>
  </div>
}
