import { Users } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '../components/ui/dialog'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { TeamDesk } from '../services/panel'
import { AvatarHead, RobotFace } from './AvatarHead'

/** People and agents side by side, desk by desk (FC6b step 8): who checks and decides next to what runs the rules or
 * reads with the model. No case data. */
export default function TeamDialog({ team }: { team: TeamDesk[] }) {
  const { locale } = useLocale()
  return <Dialog>
    <DialogTrigger asChild>
      <Button variant="outline"><Users size={16} aria-hidden="true" />{message(locale, 'panel.office.team.open')}</Button>
    </DialogTrigger>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')}>
      <DialogTitle>{message(locale, 'panel.office.team.title')}</DialogTitle>
      <DialogDescription>{message(locale, 'panel.office.team.lead')}</DialogDescription>
      <ul className="grid gap-4 md:grid-cols-2">
        {team.map(desk => <li key={desk.key} className="flex flex-col gap-3 rounded-panel border border-line bg-surface-raised p-4">
          <h3 className="font-bold text-navy">{desk.title}</h3>
          <ul aria-label={message(locale, 'panel.office.team.at', { desk: desk.title })} className="flex flex-col gap-2">
            {desk.people.map(person => <li key={person.user_id} className="flex items-center gap-3">
              <AvatarHead avatar={person.avatar} size={40} />
              <span className="flex flex-col">
                <span className="font-bold text-ink">{person.name}
                  {person.you && <span className="ml-2 text-xs font-bold text-accent">{message(locale, 'panel.office.team.you')}</span>}</span>
                <Badge variant="team">{message(locale, 'panel.office.team.person')}</Badge>
              </span>
            </li>)}
            {desk.people.length === 0 && <li className="text-sm text-ink-muted">{message(locale, 'panel.office.team.empty')}</li>}
            {desk.agent && <li className="flex items-center gap-3">
              <span className="flex size-10 flex-none items-center justify-center rounded-full bg-surface"><RobotFace kind={desk.agent.kind} size={28} /></span>
              <span className="flex flex-col gap-0.5">
                <span className="font-bold text-ink">{desk.agent.name}</span>
                <Badge variant={desk.agent.kind}>{message(locale, `panel.office.agent.${desk.agent.kind}`)}</Badge>
                <span className="text-sm text-ink-muted">{desk.agent.does}</span>
              </span>
            </li>}
          </ul>
        </li>)}
      </ul>
    </DialogContent>
  </Dialog>
}
