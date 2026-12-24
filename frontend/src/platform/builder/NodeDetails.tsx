import { ArrowLeftToLine, ArrowRightFromLine, Flag } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../../components/ui/dialog'
import { NativeSelect } from '../../components/ui/native-select'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import type { FlowContent, FlowNode, Palette, Problem } from '../../services/builder'
import { Field } from '../../ui/controls'
import { tone } from './canvas'
import { edgesOf, exitsOf } from './flowModel'
import NodeInspector, { type NodePlace } from './NodeInspector'
import { TYPE_ICON } from './Palette'

/** The outputs a node gives the steps after it, by name and type: its capability's (or the chosen variant's), its
 * function's, or the decision of a person's task. */
function outputsOf(node: FlowNode, palette: Palette | null): [string, string][] {
  if (node.type === 'connector.call') {
    const capability = palette?.capabilities.find(c => c.key === node.capability)
    const params = (node.params ?? {}) as Record<string, string>
    const variant = capability?.variants?.find(v => Object.entries(v.params).every(([k, value]) => params[k] === value))
    return Object.entries(variant?.outputs ?? capability?.outputs ?? {})
  }
  if (node.type === 'native.step') return Object.entries(palette?.functions.find(f => f.key === node.function)?.outputs ?? {})
  if (node.type === 'human.task') return [['decision', 'string']]
  return []
}

/** Whether a node is a model step a task's rule may follow: a capability that works with the model and says how its
 * reading went (`outcome`). */
const readsWithModel = (node: FlowNode, palette: Palette | null) => node.type === 'connector.call'
  && Boolean(palette?.capabilities.find(c => c.key === node.capability)?.touches?.some(t => t.system === 'model'))
  && outputsOf(node, palette).some(([name]) => name === 'outcome')

const column = 'flex min-h-0 flex-col gap-3 overflow-y-auto rounded-panel border border-line bg-surface p-4'

/** A step opened in full (n8n's node details view): what reaches it on the left, its settings in the middle, and on
 * the right where each of its exits goes (a choice per exit: connecting without drawing) and what it gives the steps
 * after it. Every change is the editor's, saved at once. */
export default function NodeDetails({ flow, nodeKey, palette, reach, problems, place, onChange, onRename, onRemove, onExit, onStart, onOpen, onClose }: {
  flow: FlowContent; nodeKey: string; palette: Palette | null; reach: Record<string, string>; problems: Problem[]; place?: NodePlace
  onChange: (node: FlowNode) => void; onRename: (key: string) => void; onRemove: () => void
  onExit: (handle: string, target: string | null) => void; onStart: () => void; onOpen: (key: string) => void; onClose: () => void
}) {
  const { locale } = useLocale()
  const node = flow.nodes[nodeKey]
  if (!node) return null
  const Icon = TYPE_ICON[node.type]
  const from = [...new Set(edgesOf(flow, palette).filter(edge => edge.target === nodeKey).map(edge => edge.source))]
  const others = Object.keys(flow.nodes).filter(key => key !== nodeKey)
  const nameOf = (key: string) => flow.nodes[key]?.title || key
  const outputs = outputsOf(node, palette)

  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'admin.builder.closeStep')} className="h-[86vh] max-w-6xl">
      <div className="flex items-center gap-3">
        <span className={`studio-icon is-large ${tone(node.type)}`}>{Icon && <Icon size={22} aria-hidden="true" />}</span>
        <div className="min-w-0">
          <DialogTitle>{node.title || nodeKey}</DialogTitle>
          <DialogDescription>{labelOr(locale, `admin.builder.type.${node.type}`, node.type)} · <code>{nodeKey}</code></DialogDescription>
        </div>
        {flow.start === nodeKey
          ? <span className="studio-start is-static ml-auto">{message(locale, 'admin.builder.start')}</span>
          : <Button size="sm" variant="outline" className="mr-10 ml-auto" onClick={onStart}><Flag size={14} aria-hidden="true" />{message(locale, 'admin.builder.makeStart')}</Button>}
      </div>
      <div className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[16rem_1fr_18rem]">
        <section aria-label={message(locale, 'admin.builder.detailsIn')} className={column}>
          <h3 className="flex items-center gap-2 font-bold text-navy"><ArrowLeftToLine size={16} aria-hidden="true" className="text-accent" />{message(locale, 'admin.builder.detailsIn')}</h3>
          <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'admin.builder.comesFrom')}</p>
          {from.length === 0 ? <p className="text-sm text-ink-muted">{flow.start === nodeKey ? message(locale, 'admin.builder.startsHere') : message(locale, 'admin.builder.unreached')}</p>
            : <ul className="flex flex-col gap-1">{from.map(key => <li key={key}>
              <button type="button" className="text-sm font-semibold text-accent underline" onClick={() => onOpen(key)}>{nameOf(key)}</button></li>)}</ul>}
          <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'admin.builder.canRead')}</p>
          {Object.keys(reach).length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'admin.builder.readsNothing')}</p>
            : <ul className="flex flex-col gap-1">{Object.entries(reach).map(([ref, type]) => <li key={ref} className="flex flex-col rounded-control bg-mint-soft px-2 py-1">
              <code className="text-xs font-semibold text-navy">{ref}</code><span className="text-[11px] text-ink-muted">{type}</span></li>)}</ul>}
        </section>
        <div className="min-h-0 overflow-y-auto">
          <NodeInspector nodeKey={nodeKey} node={node} palette={palette} reach={reach} problems={problems} place={place}
            others={{ tasks: others.filter(key => flow.nodes[key].type === 'human.task'),
              end: others.find(key => flow.nodes[key].type === 'conclusion') ?? flow.start,
              modelSteps: others.filter(key => readsWithModel(flow.nodes[key], palette)) }}
            onChange={onChange} onRename={onRename} onRemove={onRemove} />
        </div>
        <section aria-label={message(locale, 'admin.builder.detailsOut')} className={column}>
          <h3 className="flex items-center gap-2 font-bold text-navy"><ArrowRightFromLine size={16} aria-hidden="true" className="text-accent" />{message(locale, 'admin.builder.detailsOut')}</h3>
          {exitsOf(node, palette).length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'admin.builder.endsFlow')}</p>}
          {exitsOf(node, palette).map(exit => <Field key={exit.handle} label={message(locale, 'admin.builder.exitGoesTo', { exit: exit.label })}>
            <NativeSelect value={exit.target ?? ''} onChange={event => onExit(exit.handle, event.target.value || null)}>
              {exit.handle === 'otherwise' && <option value="">-</option>}
              {exit.target && !(exit.target in flow.nodes) && <option value={exit.target}>{exit.target}</option>}
              {Object.keys(flow.nodes).map(key => <option key={key} value={key}>{nameOf(key)}</option>)}
            </NativeSelect>
          </Field>)}
          {outputs.length > 0 && <>
            <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'admin.builder.gives')}</p>
            <ul className="flex flex-col gap-1">{outputs.map(([name, type]) => <li key={name} className="flex flex-col rounded-control bg-mint-soft px-2 py-1">
              <code className="text-xs font-semibold text-navy">{nodeKey}.{name}</code><span className="text-[11px] text-ink-muted">{type}</span></li>)}</ul>
          </>}
        </section>
      </div>
    </DialogContent>
  </Dialog>
}
