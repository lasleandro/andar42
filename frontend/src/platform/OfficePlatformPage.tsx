import { useEffect, useState } from 'react'
import { useSession } from '../auth/SessionContext'
import { Badge } from '../components/ui/badge'
import { Card } from '../components/ui/card'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { listPlatformTenants, type PlatformTenant } from '../services/platform'
import InstallationsCard from './InstallationsCard'

/** `/platform/office` (roadmap PH3, D-PH2): what the platform does in the office the session is in, for Kognita's
 * operators: its situation and its installations, through the console's own routes, locked to this office. The
 * platform's sandbox is not in the console's list, so it gets a note instead. */
export default function OfficePlatformPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [tenant, setTenant] = useState<PlatformTenant | null | 'loading' | 'failed'>('loading')
  const operator = Boolean(session?.user.platform_operator)
  const tenantId = session?.tenant.id

  useEffect(() => {
    if (!operator) return
    listPlatformTenants().then(all => setTenant(all.find(item => item.id === tenantId) ?? null), () => setTenant('failed'))
  }, [operator, tenantId])

  if (session === undefined) return null
  if (!operator) return <p role="alert" className="text-ink-muted">{message(locale, 'admin.platform.notFound')}</p>
  return <section className="flex flex-col gap-6">
    <div>
      <p className="text-sm font-bold text-accent">{session?.tenant.display_name}</p>
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'admin.platform.office.title')}</h1>
      <p className="mt-2 max-w-3xl text-ink-muted">{message(locale, 'admin.platform.office.lead')}</p>
    </div>
    {tenant === 'failed' && <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>}
    {tenant === null && <Card><p className="text-ink-muted">{message(locale, 'admin.platform.office.notCustomer')}</p></Card>}
    {typeof tenant === 'object' && tenant !== null && <>
      <Card className="flex-row flex-wrap items-center gap-3">
        <span className="font-bold text-navy">{message(locale, 'admin.platform.office.situation')}</span>
        <Badge variant={tenant.status === 'active' ? 'rules' : tenant.status === 'suspended' ? 'danger' : 'outline'}>
          {message(locale, `admin.platform.status.${tenant.status}`)}</Badge>
        <code className="text-xs text-ink-muted">{tenant.key}</code>
      </Card>
      <InstallationsCard tenants={[tenant]} />
    </>}
  </section>
}
