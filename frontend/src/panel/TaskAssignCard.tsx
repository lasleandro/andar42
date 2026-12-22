import { X } from 'lucide-react'
import { AvatarHead } from '../avatars/AvatarHead'
import { Button } from '../components/ui/button'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { OfficeItem } from '../services/panel'
import AssignControl from './AssignControl'
import { formatDateTime, RiskChip } from './labels'

/** A task of the whole team's queue that the manager may assign but not decide (roadmap MR0): who has it, when it is
 *  due, its case, and "Atribuir a". The decision stays with the function that holds it. */
export default function TaskAssignCard({ item, onAssigned, onClose }: { item: OfficeItem; onAssigned: () => void; onClose: () => void }) {
  const { locale } = useLocale()
  return <section aria-label={item.title} className="flex flex-col gap-4">
    <div className="flex items-start justify-between gap-3">
      <div className="flex flex-col gap-1">
        <RiskChip risk={item.risk} locale={locale} />
        <h2 className="text-xl font-extrabold text-navy">{item.title}</h2>
        {item.desk_title && <p className="text-sm text-ink-muted">{item.desk_title}</p>}
      </div>
      <Button variant="ghost" size="sm" onClick={onClose} aria-label={message(locale, 'panel.assignCard.close')}><X size={16} aria-hidden="true" /></Button>
    </div>
    <p className="text-sm text-ink">{message(locale, 'panel.assignCard.lead')}</p>
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
      <dt className="font-bold text-navy">{message(locale, 'panel.list.col.assignee')}</dt>
      <dd>{item.assignee
        ? <span className="flex items-center gap-1.5 font-semibold"><AvatarHead avatar={item.assignee.avatar} size={22} />{item.assignee.name}</span>
        : message(locale, 'panel.list.inQueue')}</dd>
      <dt className="font-bold text-navy">{message(locale, 'panel.list.col.due')}</dt>
      <dd>{formatDateTime(locale, item.due_at)}</dd>
    </dl>
    <AssignControl taskId={item.id} assigneeId={item.assignee_user_id} onAssigned={onAssigned} />
    {item.case && <Button asChild variant="link" className="w-fit px-0">
      <a href={`/cases/${item.case.id}`}>{message(locale, 'panel.assignCard.openCase')} {item.case.code}</a></Button>}
  </section>
}
