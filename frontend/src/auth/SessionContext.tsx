import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { getSession, type Session } from '../services/session'

/** `undefined` while it loads, `null` when signed out. */
type SessionState = { session: Session | null | undefined; setSession: (session: Session | null) => void }

const SessionContext = createContext<SessionState>({ session: undefined, setSession: () => undefined })

/** Reads the session once for the whole page: the header and the page see the same person and roles. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined)
  useEffect(() => {
    let active = true
    void getSession().then(result => { if (active) setSession(result) })
    return () => { active = false }
  }, [])
  return <SessionContext.Provider value={{ session, setSession }}>{children}</SessionContext.Provider>
}

export const useSession = () => useContext(SessionContext)
