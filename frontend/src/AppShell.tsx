import type { ReactNode } from 'react'
import AppHeader from './AppHeader'

/** Frame of every page: the header and the page area. It renders without a signed-in user. */
export default function AppShell({ title, children }: { title: string; children: ReactNode }) {
  return <div className="app-shell">
    <AppHeader title={title} />
    <main className="shell-main">{children}</main>
  </div>
}
