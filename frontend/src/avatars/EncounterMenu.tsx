import { useCallback, type CSSProperties, type Ref } from 'react'
import { Activity, MessageSquarePlus, MessagesSquare, Signpost, X } from 'lucide-react'
import { DropdownMenu as DropdownMenuPrimitive } from 'radix-ui'
import { Badge } from '../components/ui/badge'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '../components/ui/dropdown-menu'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { StationMember } from '../services/panel'
import MemberLine from './MemberLine'
import type { AgentState } from './PixelRoom'

export type EncounterChoice = 'message' | 'activity' | 'desk'

/** The action balloon over a colleague's seat (roadmap EN0): walk on, leave a message, or see what they are doing; at
 * an agent's seat, also open the step whose sign hangs on its desk (DC1).
 * Chatting through Google Chat (EN4) is shown to people, not offered yet. "Nada" is chosen when it opens, so one press
 * walks on (D-EN1). */
export default function EncounterMenu({ member, state, anchor, menuRef, returnFocus, onChoose, onClose }: {
  member: StationMember; state: AgentState | null
  /** Where the balloon points: the top of the colleague's seat, in the room's overlay. */
  anchor: CSSProperties
  menuRef: Ref<HTMLDivElement>
  /** What takes the focus back when the balloon closes: the room after a walk, the seat after a click. */
  returnFocus: HTMLElement | null
  onChoose: (choice: EncounterChoice) => void
  onClose: () => void
}) {
  const { locale } = useLocale()
  // "Nada" takes the focus as it mounts (Radix then leaves it there); stable, so a re-render does not move it back.
  const nothing = useCallback((item: HTMLDivElement | null) => item?.focus(), [])
  return <DropdownMenu open onOpenChange={open => { if (!open) onClose() }}>
    <DropdownMenuTrigger asChild>
      <span aria-hidden="true" tabIndex={-1} style={anchor} className="pointer-events-none absolute size-px" />
    </DropdownMenuTrigger>
    <DropdownMenuContent ref={menuRef} side="top" align="center" sideOffset={4}
      aria-labelledby={undefined} aria-label={message(locale, 'panel.office.encounter.label', { name: member.name })}
      onCloseAutoFocus={event => { event.preventDefault(); returnFocus?.focus() }}
      className="encounter-balloon min-w-64 overflow-visible rounded-[1.25rem] border-2 border-accent/30 shadow-xl">
      <DropdownMenuLabel className="normal-case tracking-normal"><MemberLine member={member} state={state} size={32} /></DropdownMenuLabel>
      <DropdownMenuSeparator />
      <DropdownMenuItem ref={nothing}><X size={16} aria-hidden="true" className="text-ink-muted" />
        {message(locale, 'panel.office.encounter.nothing')}</DropdownMenuItem>
      <DropdownMenuItem onSelect={() => onChoose('message')}><MessageSquarePlus size={16} aria-hidden="true" className="text-accent" />
        {message(locale, 'panel.office.encounter.message')}</DropdownMenuItem>
      <DropdownMenuItem onSelect={() => onChoose('activity')}><Activity size={16} aria-hidden="true" className="text-accent" />
        {message(locale, 'panel.office.encounter.activity')}</DropdownMenuItem>
      {member.kind === 'agent' && <DropdownMenuItem onSelect={() => onChoose('desk')}><Signpost size={16} aria-hidden="true" className="text-accent" />
        {message(locale, 'panel.office.encounter.desk')}</DropdownMenuItem>}
      {member.kind === 'person' && <DropdownMenuItem disabled title={message(locale, 'panel.office.encounter.chatSoon')}>
        <MessagesSquare size={16} aria-hidden="true" />{message(locale, 'panel.office.encounter.chat')}
        <Badge variant="outline" className="ml-auto">{message(locale, 'panel.office.encounter.soon')}</Badge></DropdownMenuItem>}
      <DropdownMenuPrimitive.Arrow width={14} height={8} className="fill-surface" />
    </DropdownMenuContent>
  </DropdownMenu>
}
