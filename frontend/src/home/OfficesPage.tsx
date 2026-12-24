import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Boxes, ChevronDown, Pause, Play, Plus, ScrollText, Server } from 'lucide-react'
import { roleLabel } from '../admin/grants'
import { useSession } from '../auth/SessionContext'
import { useTenantSwitch } from '../auth/TenantSwitcher'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from '../components/ui/dropdown-menu'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { Role } from '../services/admin'
import { listPlatformTenants, setTenantStatus, type PlatformTenant } from '../services/platform'
import { openPage } from '../services/router'
import { readTenants, type TenantChoice } from '../services/session'
import PlatformDialog from '../ui/PlatformDialog'
import { useToast } from '../ui/ToastContext'

const CARD = 'flex min-h-48 flex-col justify-between gap-5 rounded-panel border border-line bg-surface p-6 shadow-sm'
const TONES = ['bg-mint-soft text-accent', 'bg-peach text-warning', 'bg-sky text-accent-secondary', 'bg-ai-soft text-ai']
/** The same office always gets the same colour. */
const toneOf = (id: number) => TONES[id % TONES.length]

type Loaded = { mine: TenantChoice[]; others: PlatformTenant[]; platform: Map<number, PlatformTenant> }

function Initial({ id, name }: { id: number; name: string }) {
  return <span aria-hidden="true" className={`flex size-12 flex-none items-center justify-center rounded-panel text-xl font-extrabold ${toneOf(id)}`}>
    {name.charAt(0).toUpperCase()}</span>
}

/** The console's actions on one office (roadmap TS3): what the platform does without the office's data. */
function AdministerMenu({ tenant, current, onStatus }: { tenant: PlatformTenant; current: boolean; onStatus: (tenant: PlatformTenant) => void }) {
  const { locale } = useLocale()
  return <DropdownMenu>
    <DropdownMenuTrigger asChild>
      <Button variant="outline" size="sm" aria-label={message(locale, 'offices.administerOf', { office: tenant.name })}>
        {message(locale, 'offices.administer')}<ChevronDown size={14} aria-hidden="true" />
      </Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent align="start" className="w-56">
      {!current && <DropdownMenuItem onSelect={() => onStatus(tenant)}>
        {tenant.status === 'active' ? <Pause size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />}
        {message(locale, tenant.status === 'active' ? 'admin.platform.suspend' : 'admin.platform.resume')}
      </DropdownMenuItem>}
      {tenant.status === 'active' && <DropdownMenuItem onSelect={() => openPage(`/platform?tab=installations&tenant=${tenant.id}`)}>
        <Server size={16} aria-hidden="true" />{message(locale, 'admin.platform.tab.installations')}
      </DropdownMenuItem>}
      <DropdownMenuItem onSelect={() => openPage('/platform?tab=templates')}>
        <Boxes size={16} aria-hidden="true" />{message(locale, 'admin.platform.tab.templates')}
      </DropdownMenuItem>
    </DropdownMenuContent>
  </DropdownMenu>
}

/** `/offices` (roadmap TS2): the offices the person belongs to, with their roles in each, and, for the platform's
 * operators, the other offices with the console's actions only. Opening an office still needs a membership. */
export default function OfficesPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const toast = useToast()
  const { switching, switchTo } = useTenantSwitch()
  const [loaded, setLoaded] = useState<Loaded | 'loading' | 'failed'>('loading')
  const [confirming, setConfirming] = useState<PlatformTenant | null>(null)
  const operator = Boolean(session?.user.platform_operator)

  const load = useCallback(async () => {
    setLoaded('loading')
    try {
      const [mine, all] = await Promise.all([readTenants(), operator ? listPlatformTenants() : Promise.resolve([])])
      const members = new Set(mine.map(tenant => tenant.id))
      const platform = new Map(all.map(tenant => [tenant.id, tenant]))
      // D-TS3: the retired ones are not shown; the sandbox is never in the console's list.
      setLoaded({ mine, platform, others: all.filter(tenant => !members.has(tenant.id) && tenant.status !== 'retired') })
    } catch {
      setLoaded('failed')
    }
  }, [operator])
  useEffect(() => { if (session) void load() }, [session, load])

  async function changeStatus(tenant: PlatformTenant) {
    setConfirming(null)
    const result = await setTenantStatus(tenant.id, tenant.status === 'active' ? 'suspended' : 'active')
    if (!result.ok) return toast.error({ key: result.code === 'CONFLICT' ? 'admin.platform.ownTenant' : 'admin.error.generic' })
    toast.success({ key: 'admin.saved' })
    void load()
  }

  function open(tenant: TenantChoice) {
    if (tenant.current) openPage('/')
    else void switchTo(tenant.id, '/')
  }

  if (!session) return null
  return <section className="flex flex-col gap-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">Andar 42</p>
        <h1 className="mt-1 text-4xl font-extrabold tracking-tight text-navy">{message(locale, 'offices.title')}</h1>
        <p className="mt-2 max-w-2xl text-ink-muted">{message(locale, 'offices.lead')}</p>
      </div>
      {operator && <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => openPage('/platform')}><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.new')}</Button>
        <Button variant="outline" onClick={() => openPage('/platform?tab=trail')}><ScrollText size={16} aria-hidden="true" />{message(locale, 'admin.platform.tab.trail')}</Button>
      </div>}
    </div>

    {loaded === 'loading' && <p aria-live="polite" className="text-ink-muted">{message(locale, 'offices.loading')}</p>}
    {loaded === 'failed' && <div role="alert" className="flex flex-wrap items-center gap-3 text-ink-muted">
      {message(locale, 'offices.loadFailed')}
      <Button variant="outline" size="sm" onClick={() => void load()}>{message(locale, 'offices.retry')}</Button>
    </div>}

    {typeof loaded === 'object' && <>
      <div className="flex flex-col gap-4">
        <h2 className="text-sm font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'offices.mine')}</h2>
        {loaded.mine.length === 0 ? <p className="text-ink-muted">{message(locale, 'offices.none')}</p>
          : <ul aria-label={message(locale, 'offices.mine')} className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
            {loaded.mine.map(tenant => {
              const platformTenant = loaded.platform.get(tenant.id)
              return <li key={tenant.id} className={CARD}>
                <div className="flex items-start gap-4">
                  <Initial id={tenant.id} name={tenant.display_name} />
                  <div className="min-w-0 flex-1">
                    <h3 className="truncate text-xl font-extrabold text-navy">{tenant.display_name}</h3>
                    {tenant.current && <Badge className="mt-1">{message(locale, 'offices.current')}</Badge>}
                  </div>
                </div>
                <ul className="flex flex-wrap gap-1.5" aria-label={tenant.display_name}>
                  {tenant.roles.length === 0 ? <li><Badge variant="outline">{message(locale, 'offices.noRoles')}</Badge></li>
                    : tenant.roles.map(role => <li key={role}><Badge variant="team">{roleLabel(locale, role as Role)}</Badge></li>)}
                </ul>
                <div className="flex items-center justify-between gap-2">
                  {platformTenant ? <AdministerMenu tenant={platformTenant} current={tenant.current} onStatus={setConfirming} /> : <span />}
                  <Button disabled={switching} onClick={() => open(tenant)} aria-label={message(locale, 'offices.openOf', { office: tenant.display_name })}>
                    {message(locale, 'offices.open')}<ArrowRight size={16} aria-hidden="true" />
                  </Button>
                </div>
              </li>
            })}
          </ul>}
      </div>

      {operator && loaded.others.length > 0 && <div className="flex flex-col gap-4">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'offices.others')}</h2>
          <p className="mt-1 text-sm text-ink-muted">{message(locale, 'offices.othersLead')}</p>
        </div>
        <ul aria-label={message(locale, 'offices.others')} className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {loaded.others.map(tenant => <li key={tenant.id} className={CARD}>
            <div className="flex items-start gap-4">
              <Initial id={tenant.id} name={tenant.name} />
              <div className="min-w-0 flex-1">
                <h3 className="truncate text-xl font-extrabold text-navy">{tenant.name}</h3>
                <code className="text-xs text-ink-muted">{tenant.key}</code>
              </div>
              <Badge variant={tenant.status === 'active' ? 'rules' : 'danger'}>{message(locale, `admin.platform.status.${tenant.status}`)}</Badge>
            </div>
            <p className="text-sm text-ink-muted">{message(locale, 'offices.notMember')}</p>
            <div><AdministerMenu tenant={tenant} current={false} onStatus={setConfirming} /></div>
          </li>)}
        </ul>
      </div>}
    </>}

    <PlatformDialog open={confirming !== null}
      title={confirming ? message(locale, confirming.status === 'active' ? 'offices.confirmSuspend' : 'offices.confirmResume', { office: confirming.name }) : ''}
      description={message(locale, confirming?.status === 'active' ? 'offices.confirmSuspendText' : 'offices.confirmResumeText')}
      confirmLabel={message(locale, confirming?.status === 'active' ? 'admin.platform.suspend' : 'admin.platform.resume')}
      destructive={confirming?.status === 'active'}
      onCancel={() => setConfirming(null)} onConfirm={() => { if (confirming) void changeStatus(confirming) }} />
  </section>
}
