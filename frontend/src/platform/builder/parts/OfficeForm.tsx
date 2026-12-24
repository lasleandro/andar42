import type { DragEvent } from 'react'
import { X } from 'lucide-react'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { Palette } from '../../../services/builder'
import { Add, Check, Choice, Group, KeyText, List, Remove, Text, freeName, useLabel } from './fields'

// A template's virtual office (`office.yaml`, roadmap WB3 step 4): the desks on their grid, each desk's agent and the
// flow steps it holds, moved by dragging a step onto a desk (or picked from the desk's list, by keyboard), and the
// stations where people and agents sit. The steps no desk holds are listed first.

type Agent = { name: string; kind: string; does?: string }
type Desk = { key: string; title?: string; nodes?: string[]; agent?: Agent }
type Station = { key: string; title?: string; roles?: string[]; agents?: string[]; separate_from?: string[]; assignment?: string }
export type Office = { columns?: number; desks?: Desk[]; stations?: Station[] }

const STEP = 'application/x-andar42-step'
const ASSIGNMENT = ['continuity_then_queue', 'continuity_then_distribution']

function Chip({ step, onRemove }: { step: string; onRemove?: () => void }) {
  const { locale } = useLocale()
  return <span draggable onDragStart={(event: DragEvent) => { event.dataTransfer.setData(STEP, step); event.dataTransfer.effectAllowed = 'move' }}
    className="inline-flex cursor-grab items-center gap-1 rounded-full border border-line bg-mint-soft px-2 py-0.5 font-mono text-[11px] text-navy">
    {step}
    {onRemove && <button type="button" aria-label={message(locale, 'admin.builder.form.removeOf', { name: step })} onClick={onRemove}
      className="rounded-full text-ink-muted hover:text-danger focus-visible:ring-2 focus-visible:ring-focus outline-none"><X size={11} aria-hidden="true" /></button>}
  </span>
}

export default function OfficeForm({ value, steps, palette, onChange }: { value: Office; steps: string[]; palette: Palette | null; onChange: (value: Office) => void }) {
  const { locale } = useLocale()
  const label = useLabel()
  const desks = value.desks ?? []
  const stations = value.stations ?? []
  const held = new Set(desks.flatMap(desk => desk.nodes ?? []))
  const free = steps.filter(step => !held.has(step))
  const putDesk = (index: number, change: Partial<Desk>) => onChange({ ...value, desks: desks.map((d, i) => i === index ? { ...d, ...change } : d) })
  const putStation = (index: number, change: Partial<Station>) => onChange({ ...value, stations: stations.map((s, i) => i === index ? { ...s, ...change } : s) })

  /** A step moved onto a desk leaves the desk that held it: a step has one desk. */
  function hold(index: number, step: string) {
    onChange({ ...value, desks: desks.map((desk, i) => ({ ...desk,
      nodes: i === index ? [...(desk.nodes ?? []).filter(n => n !== step), step] : (desk.nodes ?? []).filter(n => n !== step) })) })
  }
  function drop(index: number, event: DragEvent) {
    const step = event.dataTransfer.getData(STEP)
    if (!step) return
    event.preventDefault()
    hold(index, step)
  }

  return <div className="flex flex-col gap-4">
    <Group title={label('freeSteps')}>
      {free.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'admin.builder.form.allHeld')}</p>
        : <div role="list" aria-label={label('freeSteps')} className="flex flex-wrap gap-1.5">{free.map(step => <span role="listitem" key={step}><Chip step={step} /></span>)}</div>}
    </Group>
    <Choice label={label('columns')} value={String(value.columns ?? 1)} options={['1', '2', '3', '4']} onChange={n => onChange({ ...value, columns: Number(n) })} />
    <div className="grid gap-3" style={{ gridTemplateColumns: `repeat(${value.columns ?? 1}, minmax(0, 1fr))` }}>
      {desks.map((desk, index) => <section key={index} aria-label={desk.title || desk.key}
        onDragOver={event => { if (event.dataTransfer.types.includes(STEP)) { event.preventDefault(); event.dataTransfer.dropEffect = 'move' } }}
        onDrop={event => drop(index, event)}
        className="flex flex-col gap-2 rounded-panel border-2 border-dashed border-line bg-surface p-3">
        <div className="flex items-end gap-2">
          <KeyText label={label('key')} value={desk.key} onChange={key => putDesk(index, { key })} />
          <Text label={label('title')} value={desk.title} onChange={title => putDesk(index, { title })} />
          <Remove label={message(locale, 'admin.builder.form.removeOf', { name: desk.key })} onClick={() => onChange({ ...value, desks: desks.filter((_, i) => i !== index) })} />
        </div>
        <div role="list" aria-label={label('steps')} className="flex min-h-8 flex-wrap gap-1.5">
          {(desk.nodes ?? []).map(step => <span role="listitem" key={step}><Chip step={step} onRemove={() => putDesk(index, { nodes: (desk.nodes ?? []).filter(n => n !== step) })} /></span>)}
        </div>
        {free.length > 0 && <Choice label={label('holdStep')} value="" empty="-" options={free} onChange={step => { if (step) hold(index, step) }} />}
        <Check label={label('hasAgent')} value={desk.agent !== undefined} onChange={on => putDesk(index, { agent: on ? { name: desk.title ?? desk.key, kind: 'rules' } : undefined })} />
        {desk.agent && <div className="grid gap-2">
          <Text label={label('agentName')} value={desk.agent.name} onChange={name => putDesk(index, { agent: { ...desk.agent!, name } })} />
          <Choice label={label('agentKind')} value={desk.agent.kind} options={[['rules', label('rules')], ['ai', label('ai')]]} onChange={kind => putDesk(index, { agent: { ...desk.agent!, kind } })} />
          <Text label={label('does')} value={desk.agent.does} onChange={does => putDesk(index, { agent: { ...desk.agent!, does } })} />
        </div>}
      </section>)}
    </div>
    <Add label={message(locale, 'admin.builder.form.addDesk')} onClick={() => onChange({ ...value, desks: [...desks, { key: freeName(desks.map(d => d.key), 'desk'), title: '', nodes: [] }] })} />
    <Group title={label('stations')}>
      {stations.map((station, index) => <div key={index} className="flex flex-col gap-2 rounded-control border border-line p-3">
        <div className="grid items-end gap-2 md:grid-cols-[10rem_1fr_1fr_auto]">
          <KeyText label={label('key')} value={station.key} onChange={key => putStation(index, { key })} />
          <Text label={label('title')} value={station.title} onChange={title => putStation(index, { title })} />
          <List label={label('roles')} value={station.roles} onChange={roles => putStation(index, { roles })} />
          <Remove label={message(locale, 'admin.builder.form.removeOf', { name: station.key })} onClick={() => onChange({ ...value, stations: stations.filter((_, i) => i !== index) })} />
        </div>
        {(palette?.roles ?? []).length > 0 && <p className="text-xs text-ink-muted">{message(locale, 'admin.builder.form.knownRoles', { roles: palette!.roles.join(', ') })}</p>}
        <fieldset className="flex flex-wrap gap-3"><legend className="text-xs font-bold text-navy">{label('agents')}</legend>
          {desks.filter(desk => desk.agent).map(desk => <Check key={desk.key} label={desk.title || desk.key} value={station.agents?.includes(desk.key)}
            onChange={on => putStation(index, { agents: on ? [...(station.agents ?? []), desk.key] : (station.agents ?? []).filter(a => a !== desk.key) })} />)}
        </fieldset>
        <fieldset className="flex flex-wrap gap-3"><legend className="text-xs font-bold text-navy">{label('separate_from')}</legend>
          {stations.filter((_, i) => i !== index).map(other => <Check key={other.key} label={other.title || other.key} value={station.separate_from?.includes(other.key)}
            onChange={on => putStation(index, { separate_from: on ? [...(station.separate_from ?? []), other.key] : (station.separate_from ?? []).filter(s => s !== other.key) })} />)}
        </fieldset>
        <Choice label={label('assignment')} value={station.assignment} empty="-" options={ASSIGNMENT.map(a => [a, label(a)])} onChange={assignment => putStation(index, { assignment: assignment || undefined })} />
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addStation')} onClick={() => onChange({ ...value, stations: [...stations, { key: freeName(stations.map(s => s.key), 'station'), title: '', roles: [], agents: [] }] })} />
    </Group>
  </div>
}
