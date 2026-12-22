import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useSession } from '../auth/SessionContext'
import { seesWork } from '../auth/roles'
import { getInbox, markMessageRead, type InboxMessage } from '../services/inbox'
import MessageDialog, { type ComposeTarget } from './MessageDialog'

/** How often the inbox is read while the page is visible: as often as the Painel refreshes. */
export const INBOX_REFRESH_MS = 15_000

type Inbox = {
  messages: InboxMessage[]
  unread: number
  markRead: (messageId: number) => Promise<void>
  /** Opens the dialog to leave a message, from the room or as a reply. */
  compose: (target: ComposeTarget) => void
}

const InboxContext = createContext<Inbox>({ messages: [], unread: 0, markRead: async () => undefined, compose: () => undefined })

/** The person's messages for the whole page (roadmap EN1): the header counts them, the room marks the seats they wait
 * at, and one dialog leaves them. Read only for people who work in an office. */
export function InboxProvider({ children }: { children: ReactNode }) {
  const { session } = useSession()
  const active = Boolean(session && seesWork(session.roles))
  const [messages, setMessages] = useState<InboxMessage[]>([])
  const [unread, setUnread] = useState(0)
  const [target, setTarget] = useState<ComposeTarget | null>(null)

  const refresh = useCallback(() => {
    if (!active) return
    // A failed read keeps what was shown: the next refresh tries again.
    getInbox().then(page => { setMessages(page.data); setUnread(page.unread) }, () => undefined)
  }, [active])
  useEffect(() => {
    refresh()
    if (!active) return
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') refresh() }, INBOX_REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [active, refresh])

  const markRead = useCallback(async (messageId: number) => {
    if ((await markMessageRead(messageId)).ok) refresh()
  }, [refresh])
  const value = useMemo(() => ({ messages, unread, markRead, compose: setTarget }), [messages, unread, markRead])
  return <InboxContext.Provider value={value}>
    {children}
    {target && <MessageDialog target={target} onClose={() => setTarget(null)} onSent={refresh} />}
  </InboxContext.Provider>
}

export const useInbox = () => useContext(InboxContext)
