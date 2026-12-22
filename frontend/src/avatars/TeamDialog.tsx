import { useState } from 'react'
import { Users } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from '../components/ui/dialog'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { memberKey, type Station, type StationMember } from '../services/panel'
import { Field } from '../ui/controls'
import MemberLine from './MemberLine'

type Facet = 'profession' | 'seniority'
const FACETS: Facet[] = ['profession', 'seniority']

/** The team, station by station (roadmap OR4): people and agents together, as the room seats them, filtered by
 * profession and seniority (roadmap TP5) when the office has given any. No case data. */
export default function TeamDialog({ stations }: { stations: Station[] }) {
  const { locale } = useLocale()
  const [chosen, setChosen] = useState<Record<Facet, string>>({ profession: '', seniority: '' })
  const members = stations.flatMap(station => station.members)
  const values = (facet: Facet) => [...new Set(members.map(member => member[facet]).filter((v): v is string => Boolean(v)))].sort()
  const facets = FACETS.filter(facet => values(facet).length > 0)
  const shown = (member: StationMember) => FACETS.every(facet => !chosen[facet] || member[facet] === chosen[facet])

  return <Dialog>
    <DialogTrigger asChild>
      <Button variant="outline"><Users size={16} aria-hidden="true" />{message(locale, 'panel.office.team.open')}</Button>
    </DialogTrigger>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')}>
      <DialogTitle>{message(locale, 'panel.office.team.title')}</DialogTitle>
      <DialogDescription>{message(locale, 'panel.office.team.lead')}</DialogDescription>
      {facets.length > 0 && <div className="flex flex-wrap gap-3">
        {facets.map(facet => <div key={facet} className="w-48"><Field label={message(locale, `panel.office.team.${facet}`)}>
          <NativeSelect value={chosen[facet]} onChange={event => setChosen({ ...chosen, [facet]: event.target.value })}>
            <option value="">{message(locale, 'panel.office.team.any')}</option>
            {values(facet).map(value => <option key={value} value={value}>{value}</option>)}
          </NativeSelect>
        </Field></div>)}
      </div>}
      <ul className="grid gap-4 md:grid-cols-2">
        {stations.map(station => { const seated = station.members.filter(shown); return <li key={station.key}
          className="flex flex-col gap-3 rounded-panel border border-line bg-surface-raised p-4">
          <h3 className="font-bold text-navy">{station.title}</h3>
          {seated.length === 0 && station.members.length > 0 && <p className="text-sm text-ink-muted">{message(locale, 'panel.office.team.noMatch')}</p>}
          <ul aria-label={message(locale, 'panel.office.team.at', { desk: station.title })} className="flex flex-col gap-2">
            {seated.map(member => <li key={memberKey(member)} className="flex flex-col gap-1">
              <MemberLine member={member} />
              {member.kind === 'agent' && <span className="pl-[3.25rem] text-sm text-ink-muted">{member.agent.does}</span>}
            </li>)}
          </ul>
        </li> })}
      </ul>
    </DialogContent>
  </Dialog>
}
