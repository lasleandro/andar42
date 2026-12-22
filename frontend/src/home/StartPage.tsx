import { useEffect } from 'react'
import { useSession } from '../auth/SessionContext'
import { landing, startAreas } from '../auth/roles'
import { replacePage } from '../services/navigation'
import ChooserPage from './ChooserPage'
import HomePage from './HomePage'

/** `/`: the sign-in page; once signed in, where the person's roles start them (FC6b step 1). */
export default function StartPage() {
  const { session } = useSession()
  const operator = Boolean(session?.user.platform_operator)
  const start = session ? landing(session.roles, operator) : null
  useEffect(() => { if (start && start !== 'choose') replacePage(start) }, [start])

  if (session === undefined) return null
  if (session === null) return <HomePage />
  return start === 'choose' ? <ChooserPage office={session.tenant.display_name} areas={startAreas(session.roles, operator)} /> : null
}
