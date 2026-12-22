import { useCallback, useEffect, useState } from 'react'
import { AvatarHead, RobotFace } from '../avatars/AvatarHead'
import { useSession } from '../auth/SessionContext'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { eventText, formatDateTime, labelOr } from '../panel/labels'
import { listTrail, type TrailEvent, type TrailFilter } from '../services/admin'
import { NativeSelect } from '../components/ui/native-select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table'

// The families the filter offers; the gestor de configuração reads only the setup ones (`SETUP_FAMILIES` in the API).
const SETUP = ['auth', 'membership', 'invitation', 'access_grant', 'project', 'connection', 'model', 'oauth', 'secret', 'user']
const WORK = ['entry', 'case', 'task', 'deadline', 'draft', 'alert', 'flow', 'mcp', 'message']

function actionText(locale: Parameters<typeof labelOr>[0], event: TrailEvent): string {
  const { action } = event
  return eventText(locale, event, labelOr(locale, `admin.trail.action.${action}`, labelOr(locale, `panel.event.${action}`, action)))
}

/** The office's trail (FC6b step 5): who did what, when and from where, newest first, filtered and paged. */
export default function TrailPanel() {
  const { locale } = useLocale()
  const { session } = useSession()
  const families = session?.roles.includes('tenant_admin') ? [...SETUP, ...WORK] : SETUP
  const [filter, setFilter] = useState<TrailFilter>({})
  const [events, setEvents] = useState<TrailEvent[] | 'failed'>([])
  const [next, setNext] = useState<string | null>(null)

  const load = useCallback((before?: string) => {
    listTrail(filter, before).then(page => {
      setEvents(current => before && current !== 'failed' ? [...current, ...page.events] : page.events)
      setNext(page.next)
    }, () => setEvents('failed'))
  }, [filter])
  useEffect(() => { load() }, [load])

  return <div className="flex flex-col gap-4">
    <div>
      <h2 className="text-lg font-bold text-navy">{message(locale, 'admin.tabs.trail')}</h2>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.trail.lead')}</p>
    </div>
    <div className="flex flex-wrap items-end gap-3">
      <label className="flex flex-col gap-1 text-sm font-bold text-navy">{message(locale, 'admin.trail.family')}
        <NativeSelect value={filter.action ?? ''} onChange={event => setFilter({ ...filter, action: event.target.value || undefined })}
          className="font-normal">
          <option value="">{message(locale, 'admin.trail.all')}</option>
          {families.map(family => <option key={family} value={family}>{labelOr(locale, `admin.trail.familyName.${family}`, family)}</option>)}
        </NativeSelect>
      </label>
      <label className="flex flex-col gap-1 text-sm font-bold text-navy">{message(locale, 'admin.trail.since')}
        <Input type="date" value={filter.since?.slice(0, 10) ?? ''} className="w-44 font-normal"
          onChange={event => setFilter({ ...filter, since: event.target.value ? `${event.target.value}T00:00:00` : undefined })} />
      </label>
    </div>
    {events === 'failed' ? <p role="alert" className="text-ink-muted">{message(locale, 'admin.trail.failed')}</p>
      : <Table aria-label={message(locale, 'admin.tabs.trail')}>
        <TableHeader><TableRow>
          {(['when', 'who', 'what', 'about', 'from'] as const).map(column =>
            <TableHead key={column} scope="col">{message(locale, `admin.trail.column.${column}`)}</TableHead>)}
        </TableRow></TableHeader>
        <TableBody>
          {events.map(event => <TableRow key={event.id} className="align-top">
            <TableCell className="whitespace-nowrap text-ink-muted">{formatDateTime(locale, event.created_at)}</TableCell>
            <TableCell><span className="flex items-center gap-2">
              {event.actor_avatar ? <AvatarHead avatar={event.actor_avatar} size={24} /> : <RobotFace kind="rules" size={24} />}
              <span className="font-bold text-navy">{event.actor_email ?? 'Andar 42'}</span></span></TableCell>
            <TableCell>{actionText(locale, event)}</TableCell>
            <TableCell className="text-ink-muted">{event.case_id
              ? <a className="font-bold text-accent underline" href={`/cases/${event.case_id}`}>{message(locale, 'admin.trail.case', { id: event.case_id })}</a>
              : event.resource_type && `${labelOr(locale, `admin.trail.resource.${event.resource_type}`, event.resource_type)} #${event.resource_id}`}</TableCell>
            <TableCell className="whitespace-nowrap text-ink-muted">{event.client_address ?? '-'}</TableCell>
          </TableRow>)}
          {events.length === 0 && <TableRow><TableCell colSpan={5} className="px-3 py-6 text-center text-ink-muted">{message(locale, 'admin.trail.empty')}</TableCell></TableRow>}
        </TableBody>
      </Table>}
    {next && events !== 'failed' && <Button variant="outline" className="w-fit" onClick={() => load(next)}>{message(locale, 'admin.trail.more')}</Button>}
  </div>
}
