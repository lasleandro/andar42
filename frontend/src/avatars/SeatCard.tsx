import { ArrowLeft, ArrowRightLeft, ListTodo } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '../components/ui/dropdown-menu'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Office, Station, StationMember } from '../services/panel'
import MemberLine from './MemberLine'
import type { AgentState } from './PixelRoom'
import SeatActivity from './SeatActivity'

/** The card of a seat in the room (roadmap OR1 and OR3): who sits there, at which station, and what can be done. A
 * person can be moved to another station by the office's administrator; an agent's place follows from the flow. It
 * ends with what the person or agent is doing (EN2). */
export default function SeatCard({ member, station, stations, office, state, canMove, onMove, onDesk, onClose }: {
  member: StationMember; station: Station; stations: Station[]; office: Office; state: AgentState | null
  canMove: boolean
  onMove: (to: Station) => void
  onDesk: (key: string) => void
  onClose: () => void
}) {
  const { locale } = useLocale()
  const sitsAt = (other: Station) => member.kind === 'person' && other.members.some(m => m.kind === 'person' && m.user_id === member.user_id)
  const targets = stations.filter(other => other.key !== station.key && !sitsAt(other))
  return <Card className="gap-4 p-5">
    <Button variant="ghost" size="sm" className="w-fit px-1" onClick={onClose}>
      <ArrowLeft size={16} aria-hidden="true" />{message(locale, 'panel.office.desk.back')}</Button>
    <h2 className="sr-only">{member.name}</h2>
    <MemberLine member={member} state={state} size={48} />
    <p className="text-sm text-ink-muted">{message(locale, 'panel.office.seat.station', { station: station.title })}</p>
    {member.kind === 'agent' && <>
      <p className="text-sm text-ink">{member.agent.does}</p>
      <Button variant="outline" className="w-fit" onClick={() => onDesk(member.desk)}>
        {message(locale, 'panel.office.seat.openDesk', { desk: member.desk_title })}</Button>
      <p className="text-sm text-ink-muted">{message(locale, 'panel.office.seat.agentFixed')}</p>
    </>}
    {member.kind === 'person' && member.you && <Button asChild variant="link" className="w-fit px-0">
      <a href="/panel"><ListTodo size={16} aria-hidden="true" />{message(locale, 'panel.office.seat.queue')}</a></Button>}
    {member.kind === 'person' && canMove && targets.length > 0 && <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" className="w-fit"><ArrowRightLeft size={16} aria-hidden="true" />{message(locale, 'panel.office.seat.moveTo')}</Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        {targets.map(other => <DropdownMenuItem key={other.key} onSelect={() => onMove(other)}>{other.title}</DropdownMenuItem>)}
      </DropdownMenuContent>
    </DropdownMenu>}
    <SeatActivity key={`${station.key}:${member.kind === 'person' ? member.user_id : member.desk}`} member={member} station={station} office={office} />
  </Card>
}
