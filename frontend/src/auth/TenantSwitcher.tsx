import { Button } from '../components/ui/button'
import { useEffect, useState } from 'react'
import { Building2, ChevronDown } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { reloadPage } from '../services/navigation'
import { listTenants, switchTenant, type TenantChoice } from '../services/session'
import { useToast } from '../ui/ToastContext'

/** The offices of this person; empty until read, or when the list cannot be read. */
export function useTenants(): TenantChoice[] {
  const [tenants, setTenants] = useState<TenantChoice[]>([])
  useEffect(() => {
    let active = true
    void listTenants().then(result => { if (active) setTenants(result) })
    return () => { active = false }
  }, [])
  return tenants
}

/** Move the session to another office and reload the page; a toast when the switch is refused. */
export function useTenantSwitch(): { switching: boolean; switchTo: (tenantId: number) => Promise<void> } {
  const toast = useToast()
  const [switching, setSwitching] = useState(false)

  async function switchTo(tenantId: number) {
    setSwitching(true)
    if (await switchTenant(tenantId)) {
      reloadPage()
      return
    }
    setSwitching(false)
    toast.error({ key: 'auth.tenant.switchFailed' })
  }

  return { switching, switchTo }
}

/** Office selector, shown only to a person with more than one office. A switch reloads the page. */
export default function TenantSwitcher({ currentName }: { currentName: string }) {
  const { locale } = useLocale()
  const tenants = useTenants()
  const { switching, switchTo } = useTenantSwitch()

  if (tenants.length < 2) return <strong>{currentName}</strong>
  const current = tenants.find(tenant => tenant.current)
  return <span className="relative inline-flex items-center gap-1.5 rounded-full border border-accent bg-mint-soft px-2.5 py-1 text-accent focus-within:ring-2 focus-within:ring-focus/30 hover:brightness-[.97]">
    <Building2 size={15} aria-hidden="true" />
    <select className="max-w-[220px] cursor-pointer appearance-none border-0 bg-transparent p-0 text-xs font-bold text-ink outline-none"
      aria-label={message(locale, 'auth.tenant.label')} disabled={switching} value={current?.id ?? ''}
      onChange={event => void switchTo(Number(event.target.value))}>
      {tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{tenant.display_name}</option>)}
    </select>
    <ChevronDown size={15} aria-hidden="true" />
  </span>
}

/** The person's other offices, each a button that switches to it: shown where the current office has nothing. */
export function OtherOffices() {
  const { locale } = useLocale()
  const others = useTenants().filter(tenant => !tenant.current)
  const { switching, switchTo } = useTenantSwitch()

  if (others.length === 0) return null
  return <div className="mt-4 flex flex-wrap items-center gap-2">
    <span>{message(locale, 'auth.tenant.others')}</span>
    {others.map(tenant => <Button key={tenant.id} type="button" disabled={switching}
      onClick={() => void switchTo(tenant.id)}>
      <Building2 size={15} aria-hidden="true" />{message(locale, 'auth.tenant.goTo', { office: tenant.display_name })}
    </Button>)}
  </div>
}
