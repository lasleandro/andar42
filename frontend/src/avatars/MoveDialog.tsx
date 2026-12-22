import { useState } from 'react'
import { TriangleAlert } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { useLocale, type Locale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import { moveSeat, newIdempotencyKey } from '../services/admin'
import type { Station, StationPerson } from '../services/panel'

export type SeatMove = { person: StationPerson; from: Station; to: Station }

const holds = (station: Station, person: StationPerson) =>
  station.members.some(m => m.kind === 'person' && m.user_id === person.user_id)

/** What to weigh before a move (roadmap OR3), in words: stations the person would hold together that the template
 * keeps apart, and a station left with nobody. Warnings, not refusals: the office decides. */
export function moveWarnings(locale: Locale, move: SeatMove, stations: Station[]): string[] {
  const { person, from, to } = move
  const apart = stations.filter(s => to.separate_from.includes(s.key) && s.key !== from.key && holds(s, person))
  const warnings = apart.map(other => message(locale, 'panel.office.move.separation', { name: person.name, other: other.title, to: to.title }))
  if (!from.members.some(m => m.kind === 'person' && m.user_id !== person.user_id)) {
    warnings.push(message(locale, 'panel.office.move.lastPerson', { from: from.title }))
  }
  return warnings
}

/** The confirmation of a move, inside the platform: the change in words, what follows, the warnings, then one call
 * that changes the person's grant. Nothing changes until "Mover". */
export default function MoveDialog({ move, stations, project, onClose, onMoved }: {
  move: SeatMove; stations: Station[]; project: string
  onClose: () => void
  onMoved: (move: SeatMove) => void
}) {
  const { locale } = useLocale()
  const [key] = useState(newIdempotencyKey)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<MessageKey | null>(null)
  const { person, from, to } = move
  const already = holds(to, person)

  async function confirm() {
    setBusy(true)
    setFailure(null)
    const result = await moveSeat(person.grant_id, to.roles[0], key)
    setBusy(false)
    if (result.ok) onMoved(move)
    else setFailure(['CONFLICT', 'VALIDATION_FAILED', 'ACCESS_DENIED'].includes(result.code) ? 'panel.office.move.refused' : 'panel.office.move.failed')
  }

  const warnings = moveWarnings(locale, move, stations)
  return <Dialog open onOpenChange={open => { if (!open && !busy) onClose() }}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-lg">
      <DialogTitle>{message(locale, 'panel.office.move.title')}</DialogTitle>
      <DialogDescription>{already ? message(locale, 'panel.office.move.already', { name: person.name, to: to.title })
        : message(locale, 'panel.office.move.what', { name: person.name, from: from.title, to: to.title, project })}</DialogDescription>
      {!already && <>
        <p className="text-sm text-ink">{message(locale, 'panel.office.move.after', { name: person.name, from: from.title, to: to.title })}</p>
        {person.carteira_id !== null && <p className="text-sm text-ink">{message(locale, 'panel.office.move.carteira', { name: person.name })}</p>}
        {warnings.length > 0 && <ul aria-label={message(locale, 'panel.office.move.warnings')} className="flex flex-col gap-2">
          {warnings.map(w => <li key={w} className="flex gap-2 rounded-control border border-warning bg-peach px-3 py-2 text-sm text-ink">
            <TriangleAlert size={16} aria-hidden="true" className="mt-0.5 flex-none text-warning" />{w}</li>)}
        </ul>}
      </>}
      {failure && <p role="alert" className="text-sm font-bold text-danger">{message(locale, failure)}</p>}
      <div className="flex justify-end gap-2">
        <Button variant="outline" onClick={onClose} disabled={busy}>{message(locale, 'panel.office.move.cancel')}</Button>
        {!already && <Button onClick={confirm} disabled={busy}>{message(locale, 'panel.office.move.confirm')}</Button>}
      </div>
    </DialogContent>
  </Dialog>
}
