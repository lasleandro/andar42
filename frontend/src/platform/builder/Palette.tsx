import { useState, type DragEvent } from 'react'
import { CircleStop, Cog, Hourglass, Plug, Search, Split, UserRound, Workflow, X, type LucideIcon } from 'lucide-react'
import { Input } from '../../components/ui/input'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import type { Palette as PaletteData } from '../../services/builder'
import { useWords } from '../../words/WordsContext'
import { findWord } from '../../words/words'
import { NODE_TYPES, type NodeType } from './flowModel'

/** Each node type's icon, on its panel card and on its node. */
export const TYPE_ICON: Record<string, LucideIcon> = {
  'human.task': UserRound, 'connector.call': Plug, decision: Split, 'wait.timer': Hourglass, subflow: Workflow,
  'native.step': Cog, conclusion: CircleStop,
}
/** What a panel card carries: the node type, and for an action, the capability it calls. */
export type Piece = { type: NodeType; capability?: string }
export const PIECE_TYPE = 'application/x-andar42-piece'

const card = 'flex w-full items-start gap-2.5 rounded-control border border-transparent px-2.5 py-2 text-left text-sm hover:border-line hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none cursor-grab'
const matches = (query: string, ...texts: (string | undefined)[]) => {
  const wanted = query.trim().toLowerCase()
  return !wanted || texts.some(text => text?.toLowerCase().includes(wanted))
}

/** The node panel (n8n's "nodes panel", roadmap WB2 step 2): a search over the node types and over each capability
 * the platform registers, grouped by the system it works in, with its words. A card is dragged onto the canvas, or
 * clicked (or Enter) to add it where the panel was opened from: an exit's "+", a connection, or the canvas. */
export default function Palette({ palette, onAdd, onClose, context }: {
  palette: PaletteData | null; onAdd: (piece: Piece) => void; onClose?: () => void
  /** Where the piece goes, when the panel was opened from an exit or a connection. */
  context?: string
}) {
  const { locale } = useLocale()
  const words = useWords()
  const [query, setQuery] = useState('')
  const drag = (piece: Piece) => (event: DragEvent) => {
    event.dataTransfer.setData(PIECE_TYPE, JSON.stringify(piece))
    event.dataTransfer.effectAllowed = 'copy'
  }
  const types = NODE_TYPES.filter(type => type !== 'connector.call')
    .filter(type => matches(query, message(locale, `admin.builder.type.${type}`), message(locale, `admin.builder.typeHint.${type}`)))
  const systems = new Map<string, NonNullable<PaletteData>['capabilities']>()
  for (const capability of palette?.capabilities ?? []) {
    const system = capability.system ?? 'andar42'
    const word = findWord(words, 'capabilities', capability.key)
    if (!matches(query, capability.key, word, labelOr(locale, `admin.builder.system.${system}`, system))) continue
    systems.set(system, [...(systems.get(system) ?? []), capability])
  }

  return <section aria-label={message(locale, 'admin.builder.palette')} className="studio-panel flex flex-col gap-3">
    <div className="flex items-center justify-between gap-2">
      <h3 className="font-extrabold text-navy">{message(locale, 'admin.builder.addStep')}</h3>
      {onClose && <button type="button" aria-label={message(locale, 'admin.builder.closePanel')} onClick={onClose}
        className="rounded-control p-1 text-ink-muted hover:bg-mint-soft hover:text-navy focus-visible:ring-2 focus-visible:ring-focus outline-none"><X size={18} aria-hidden="true" /></button>}
    </div>
    {context && <p className="rounded-control bg-mint-soft px-2.5 py-1.5 text-xs font-semibold text-navy">{context}</p>}
    <label className="relative block">
      <Search size={16} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-muted" />
      <Input autoFocus className="pl-9" value={query} aria-label={message(locale, 'admin.builder.searchPieces')}
        placeholder={message(locale, 'admin.builder.searchPieces')} onChange={event => setQuery(event.target.value)} />
    </label>
    <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto pr-1">
      {types.length > 0 && <div className="flex flex-col gap-0.5">
        <p className="px-1 text-[11px] font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'admin.builder.steps')}</p>
        {types.map(type => {
          const Icon = TYPE_ICON[type]
          return <button key={type} type="button" draggable className={card} onDragStart={drag({ type })} onClick={() => onAdd({ type })}>
            <span className={`studio-icon tone-${type.replace('.', '-')}`}><Icon size={16} aria-hidden="true" /></span>
            <span className="flex flex-col"><span className="font-bold text-navy">{message(locale, `admin.builder.type.${type}`)}</span>
              <span className="text-xs text-ink-muted">{message(locale, `admin.builder.typeHint.${type}`)}</span></span>
          </button>
        })}
      </div>}
      {systems.size > 0 && <p className="px-1 text-[11px] font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'admin.builder.actions')}</p>}
      {[...systems].map(([system, capabilities]) => <div key={system} className="flex flex-col gap-0.5">
        <p className="px-1 text-xs font-bold text-navy">{labelOr(locale, `admin.builder.system.${system}`, system)}</p>
        {capabilities.map(capability => {
          const word = findWord(words, 'capabilities', capability.key)
          return <button key={capability.key} type="button" draggable className={card} title={capability.key}
            onDragStart={drag({ type: 'connector.call', capability: capability.key })} onClick={() => onAdd({ type: 'connector.call', capability: capability.key })}>
            <span className="studio-icon tone-connector-call"><Plug size={16} aria-hidden="true" /></span>
            <span className="flex flex-col"><span className="font-bold text-navy">{word ?? capability.key}</span>
              <span className="text-xs text-ink-muted">{capability.key}{capability.protected && ` · ${message(locale, 'admin.builder.protected')}`}</span></span>
          </button>
        })}
      </div>)}
      {types.length === 0 && systems.size === 0 && <p className="px-1 text-sm text-ink-muted">{message(locale, 'admin.builder.noPieces')}</p>}
    </div>
  </section>
}
