import { useEffect, useRef, useState } from 'react'
import { Bot, Mail, Reply } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { AvatarHead } from '../avatars/AvatarHead'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { relativeTime } from '../panel/EventFeed'
import type { InboxMessage } from '../services/inbox'
import PlatformDialog from '../ui/PlatformDialog'
import { useInbox } from './InboxContext'

/** The envelope in the header (roadmap EN1): how many messages wait, and the list of them, newest first. */
export default function InboxButton() {
  const { locale } = useLocale()
  const { messages, unread } = useInbox()
  const [open, setOpen] = useState(false)
  const [announce, setAnnounce] = useState('')
  const seen = useRef(unread)
  useEffect(() => {
    if (unread > seen.current) setAnnounce(message(locale, 'panel.inbox.arrived', { count: unread }))
    seen.current = unread
  }, [unread, locale])
  const label = unread > 0 ? message(locale, 'panel.inbox.buttonUnread', { count: unread }) : message(locale, 'panel.inbox.button')
  const close = () => setOpen(false)

  return <>
    <Button variant="ghost" size="icon" className="relative" aria-label={label} title={label} onClick={() => setOpen(true)}>
      <Mail size={18} aria-hidden="true" />
      {unread > 0 && <span aria-hidden="true"
        className="absolute -top-0.5 -right-0.5 min-w-5 rounded-full bg-accent px-1 text-center text-[0.68rem] leading-5 font-extrabold text-surface">
        {unread > 99 ? '99+' : unread}</span>}
    </Button>
    <p aria-live="polite" className="sr-only">{announce}</p>
    <PlatformDialog open={open} title={message(locale, 'panel.inbox.title')} description={message(locale, 'panel.inbox.lead')}
      confirmLabel={message(locale, 'panel.inbox.close')} showCancel={false} onCancel={close} onConfirm={close}>
      {messages.length === 0
        ? <p className="text-ink-muted">{message(locale, 'panel.inbox.empty')}</p>
        : <ul className="flex flex-col gap-3">{messages.map(item => <MessageRow key={item.id} item={item} onReply={close} />)}</ul>}
    </PlatformDialog>
  </>
}

function MessageRow({ item, onReply }: { item: InboxMessage; onReply: () => void }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const { markRead, compose } = useInbox()
  const exact = new Intl.DateTimeFormat(locale, { dateStyle: 'short', timeStyle: 'short' }).format(new Date(item.created_at))
  const sender = item.sender.name ?? message(locale, 'panel.inbox.removed')
  const canReply = item.sender.user_id !== session?.user.id

  function reply() {
    onReply()
    compose({ projectId: item.project.id, to: { user_id: item.sender.user_id }, name: sender })
  }

  return <li className={cn('flex gap-3 rounded-panel border p-3', item.read_at ? 'border-line bg-surface' : 'border-accent/40 bg-mint-soft/40')}>
    {item.sender.avatar ? <AvatarHead avatar={item.sender.avatar} size={36} /> : <span className="size-9 flex-none rounded-full bg-surface-raised" />}
    <div className="flex min-w-0 flex-1 flex-col gap-1.5">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-bold text-ink">{sender}</span>
        {!item.read_at && <Badge variant="team">{message(locale, 'panel.inbox.new')}</Badge>}
        <time dateTime={item.created_at} title={exact} className="text-xs text-ink-muted">
          <span aria-hidden="true">{relativeTime(locale, item.created_at, new Date())}</span><span className="sr-only">{exact}</span></time>
        <span className="text-xs text-ink-muted">· {item.project.name}</span>
      </p>
      {item.to.kind === 'desk' && <p className="flex items-center gap-1 text-xs font-semibold text-ink-muted">
        <Bot size={12} aria-hidden="true" className="text-mint" />
        {message(locale, 'panel.inbox.atDesk', { agent: item.to.agent_name ?? item.to.desk })}</p>}
      <p className="text-sm break-words whitespace-pre-wrap text-ink">{item.body}</p>
      <div className="flex flex-wrap gap-2">
        {!item.read_at && <Button variant="outline" size="sm" onClick={() => void markRead(item.id)}>{message(locale, 'panel.inbox.markRead')}</Button>}
        {canReply && <Button variant="ghost" size="sm" onClick={reply}><Reply size={14} aria-hidden="true" />{message(locale, 'panel.inbox.reply')}</Button>}
      </div>
    </div>
  </li>
}
