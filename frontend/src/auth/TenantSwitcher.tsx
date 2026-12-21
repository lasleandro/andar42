import { useEffect, useState } from 'react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { reloadPage } from '../services/navigation'
import { listTenants, switchTenant, type TenantChoice } from '../services/session'
import { useToast } from '../ui/ToastContext'

/** Office selector, shown only to a person with more than one office. A switch reloads the page. */
export default function TenantSwitcher({ currentName }: { currentName: string }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [tenants, setTenants] = useState<TenantChoice[]>([])
  const [switching, setSwitching] = useState(false)

  useEffect(() => {
    let active = true
    void listTenants().then(result => { if (active) setTenants(result) })
    return () => { active = false }
  }, [])

  async function handleChange(tenantId: number) {
    setSwitching(true)
    if (await switchTenant(tenantId)) {
      reloadPage()
      return
    }
    setSwitching(false)
    toast.error({ key: 'auth.tenant.switchFailed' })
  }

  if (tenants.length < 2) return <strong>{currentName}</strong>
  const current = tenants.find(tenant => tenant.current)
  return <select className="tenant-switcher" aria-label={message(locale, 'auth.tenant.label')} disabled={switching}
    value={current?.id ?? ''} onChange={event => void handleChange(Number(event.target.value))}>
    {tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{tenant.display_name}</option>)}
  </select>
}
