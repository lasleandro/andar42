import { useState } from 'react'
import { manages } from '../auth/roles'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { WorkScope } from '../services/panel'

const SCOPE_KEY = 'andar42.work.scope'

/** Whose open tasks the Painel and the office show (roadmap MR0): kept in this browser, so switching views keeps it.
 *  Only a manager has the choice, and starts on the whole team's until they choose (D-PU5): on the Quadro, a
 *  manager's own tasks are usually few. Everyone else always reads their own. */
export function useWorkScope(roles: string[]): [WorkScope, (scope: WorkScope) => void] {
  const allowed = manages(roles)
  const [kept, setScope] = useState<WorkScope | null>(() => {
    const value = window.localStorage.getItem(SCOPE_KEY)
    return value === 'office' || value === 'mine' ? value : null
  })
  const scope = kept ?? 'office'
  function choose(next: WorkScope) {
    window.localStorage.setItem(SCOPE_KEY, next)
    setScope(next)
  }
  return [allowed ? scope : 'mine', choose]
}

/** "Minhas tarefas" or "Toda a equipe", for a manager; nothing for anyone else. */
export default function ScopeSwitch({ roles, scope, onChange }: { roles: string[]; scope: WorkScope; onChange: (scope: WorkScope) => void }) {
  const { locale } = useLocale()
  if (!manages(roles)) return null
  return <div role="group" aria-label={message(locale, 'panel.scope.label')} className="flex rounded-full border border-line bg-surface p-0.5">
    {(['mine', 'office'] as const).map(option => <button key={option} type="button" aria-pressed={scope === option}
      onClick={() => onChange(option)}
      className="rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-mint-soft aria-pressed:text-accent">
      {message(locale, option === 'mine' ? 'panel.scope.mine' : 'panel.scope.office')}</button>)}
  </div>
}
