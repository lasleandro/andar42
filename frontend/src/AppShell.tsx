import type { ReactNode } from 'react'
import AppHeader from './AppHeader'

/** Whose page it is: one tenant's (the default), or the platform's, outside any tenant (roadmap PH0). */
export type Scope = 'tenant' | 'platform'

/** Frame of every page: the header and the page area. It renders without a signed-in user. */
export default function AppShell({ title, scope = 'tenant', children }: { title: string; scope?: Scope; children: ReactNode }) {
  return <div className="app-shell">
    <AppHeader title={title} scope={scope} />
    <main className="shell-main">{children}</main>
  </div>
}
