import { useCallback, useEffect, useState } from 'react'
import { ArrowRight, Boxes, ChevronDown, Pause, Play, Plus, ScrollText, Server, Users, type LucideIcon } from 'lucide-react'
import { roleLabel } from '../admin/grants'
import { useSession } from '../auth/SessionContext'
import { useTenantSwitch } from '../auth/TenantSwitcher'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from '../components/ui/dropdown-menu'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import NewTenantDialog from '../platform/NewTenantDialog'
import type { Role } from '../services/admin'
import { listPlatformTenants, setTenantStatus, type PlatformTenant } from '../services/platform'
import { followLink, openPage } from '../services/router'
import { readTenants, type TenantChoice } from '../services/session'
import PlatformDialog from '../ui/PlatformDialog'
import { useToast } from '../ui/ToastContext'

const CARD = 'flex min-h-48 flex-col justify-between gap-5 rounded-panel border border-line bg-surface p-6 shadow-sm'
const TONES = ['bg-mint-soft text-accent', 'bg-peach text-warning', 'bg-sky text-accent-secondary', 'bg-ai-soft text-ai']
/** The same office always gets the same colour. */
const toneOf = (id: number) => TONES[id % TONES.length]

/** The console's global parts, reached from here (roadmap PH2). */
const PLATFORM_CARDS: { tab: string; title: MessageKey; description: MessageKey; Icon: LucideIcon }[] = [
  { tab: 'templates', title: 'admin.platform.tab.templates', description: 'offices.card.templates', Icon: Boxes },
  { tab: 'installations', title: 'admin.platform.tab.installations', description: 'offices.card.installations', Icon: Server },
  { tab: 'operators', title: 'admin.platform.tab.operators', description: 'offices.card.operators', Icon: Users },
  { tab: 'trail', title: 'admin.platform.tab.trail', description: 'offices.card.trail', Icon: ScrollText },
]
const consoleTab = (tab: string) => tab === 'templates' ? '/platform' : `/platform?tab=${tab}`

type Loaded = { mine: TenantChoice[]; others: PlatformTenant[]; platform: Map<number, PlatformTenant> }

function Initial({ id, name }: { id: number; name: string }) {
  return <span aria-hidden="true" className={`flex size-12 flex-none items-center justify-center rounded-panel text-xl font-extrabold ${toneOf(id)}`}>
    {name.charAt(0).toUpperCase()}</span>
}

/** The console's actions on one office (roadmap TS3): what the platform does without the office's data. The office the
 * session is in cannot be suspended, which would end the operator's own session: the action says so (D-PH6). */
function AdministerMenu({ tenant, current, onStatus }: { tenant: PlatformTenant; current: boolean; onStatus: (tenant: PlatformTenant) => void }) {
  const { locale } = useLocale()
  return <DropdownMenu>
    <DropdownMenuTrigger asChild>
      <Button variant="outline" size="sm" aria-label={message(locale, 'offices.administerOf', { office: tenant.name })}>
        {message(locale, 'offices.administer')}<ChevronDown size={14} aria-hidden="true" />
      </Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent align="start" className="w-64">
      {current ? <DropdownMenuItem disabled className="flex-col items-start gap-0.5">
        <span className="flex items-center gap-2"><Pause size={16} aria-hidden="true" />{message(locale, 'admin.platform.suspend')}</span>
        <span className="text-xs text-ink-muted">{message(locale, 'offices.cannotSuspendCurrent')}</span>
      </DropdownMenuItem>
        : <DropdownMenuItem onSelect={() => onStatus(tenant)}>
          {tenant.status === 'active' ? <Pause size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />}
          {message(locale, tenant.status === 'active' ? 'admin.platform.suspend' : 'admin.platform.resume')}
        </DropdownMenuItem>}
      {tenant.status === 'active' && <DropdownMenuItem onSelect={() => openPage(`/platform?tab=installations&tenant=${tenant.id}`)}>
        <Server size={16} aria-hidden="true" />{message(locale, 'admin.platform.tab.installations')}
      </DropdownMenuItem>}
      <DropdownMenuItem onSelect={() => openPage('/platform')}>
        <Boxes size={16} aria-hidden="true" />{message(locale, 'admin.platform.tab.templates')}
      </DropdownMenuItem>
    </DropdownMenuContent>
  </DropdownMenu>
}

/** `/offices` (roadmaps TS2 and PH2): the offices the person belongs to, with their roles in each, and, for the
 * platform's operators, the other offices with the console's actions only, a new office, and the console's global
 * parts. Opening an office still needs a membership. */
export default function OfficesPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const toast = useToast()
  const { switching, switchTo } = useTenantSwitch()
  const [loaded, setLoaded] = useState<Loaded | 'loading' | 'failed'>('loading')
  const [confirming, setConfirming] = useState<PlatformTenant | null>(null)
  const [creating, setCreating] = useState(false)
  const [showRetired, setShowRetired] = useState(false)
  const operator = Boolean(session?.user.platform_operator)

  const load = useCallback(async () => {
    setLoaded('loading')
    try {
      const [mine, all] = await Promise.all([readTenants(), operator ? listPlatformTenants() : Promise.resolve([])])
      const members = new Set(mine.map(tenant => tenant.id))
      const platform = new Map(all.map(tenant => [tenant.id, tenant]))
      setLoaded({ mine, platform, others: all.filter(tenant => !members.has(tenant.id)) })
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
  // D-PH5: the retired ones only when asked; the sandbox is never in the console's list.
  const others = typeof loaded === 'object' ? loaded.others.filter(tenant => showRetired || tenant.status !== 'retired') : []
  const hasRetired = typeof loaded === 'object' && loaded.others.some(tenant => tenant.status === 'retired')
  return <section className="flex flex-col gap-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-sm font-bold text-accent">Andar 42</p>
        <h1 className="mt-1 text-4xl font-extrabold tracking-tight text-navy">{message(locale, 'offices.title')}</h1>
        <p className="mt-2 max-w-2xl text-ink-muted">{message(locale, 'offices.lead')}</p>
      </div>
      {operator && <Button variant="outline" onClick={() => setCreating(true)}><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.new')}</Button>}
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
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {tenant.current && <Badge>{message(locale, 'offices.current')}</Badge>}
                      {tenant.sandbox && <Badge variant="simulation">{message(locale, 'offices.sandbox')}</Badge>}
                    </div>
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

      {operator && (others.length > 0 || hasRetired) && <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'offices.others')}</h2>
            <p className="mt-1 text-sm text-ink-muted">{message(locale, 'offices.othersLead')}</p>
          </div>
          {hasRetired && <label className="flex items-center gap-2 text-sm font-semibold text-navy">
            <Switch checked={showRetired} onCheckedChange={setShowRetired} />{message(locale, 'offices.showRetired')}
          </label>}
        </div>
        {others.length > 0 && <ul aria-label={message(locale, 'offices.others')} className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {others.map(tenant => <li key={tenant.id} className={`${CARD} ${tenant.status === 'retired' ? 'opacity-70' : ''}`}>
            <div className="flex items-start gap-4">
              <Initial id={tenant.id} name={tenant.name} />
              <div className="min-w-0 flex-1">
                <h3 className="truncate text-xl font-extrabold text-navy">{tenant.name}</h3>
                <code className="text-xs text-ink-muted">{tenant.key}</code>
              </div>
              <Badge variant={tenant.status === 'active' ? 'rules' : tenant.status === 'suspended' ? 'danger' : 'outline'}>
                {message(locale, `admin.platform.status.${tenant.status}`)}</Badge>
            </div>
            <p className="text-sm text-ink-muted">{message(locale, 'offices.notMember')}</p>
            {tenant.status !== 'retired' && <div><AdministerMenu tenant={tenant} current={false} onStatus={setConfirming} /></div>}
          </li>)}
        </ul>}
      </div>}

      {operator && <div className="flex flex-col gap-4">
        <div>
          <h2 className="text-sm font-bold uppercase tracking-wide text-ink-muted">{message(locale, 'offices.platform')}</h2>
          <p className="mt-1 text-sm text-ink-muted">{message(locale, 'offices.platformLead')}</p>
        </div>
        <ul aria-label={message(locale, 'offices.platform')} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {PLATFORM_CARDS.map(({ tab, title, description, Icon }) => <li key={tab}>
            <a href={consoleTab(tab)} onClick={followLink}
              className="flex h-full flex-col gap-3 rounded-panel border border-line bg-surface p-5 shadow-sm outline-none transition hover:-translate-y-0.5 hover:border-accent hover:shadow-md focus-visible:ring-2 focus-visible:ring-focus motion-reduce:transition-none motion-reduce:hover:translate-y-0">
              <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-control bg-sky text-accent-secondary"><Icon size={20} /></span>
              <span className="text-lg font-extrabold text-navy">{message(locale, title)}</span>
              <span className="text-sm text-ink-muted">{message(locale, description)}</span>
            </a>
          </li>)}
        </ul>
      </div>}
    </>}

    {operator && <NewTenantDialog open={creating} onOpenChange={setCreating} onCreated={() => void load()} />}
    <PlatformDialog open={confirming !== null}
      title={confirming ? message(locale, confirming.status === 'active' ? 'offices.confirmSuspend' : 'offices.confirmResume', { office: confirming.name }) : ''}
      description={message(locale, confirming?.status === 'active' ? 'offices.confirmSuspendText' : 'offices.confirmResumeText')}
      confirmLabel={message(locale, confirming?.status === 'active' ? 'admin.platform.suspend' : 'admin.platform.resume')}
      destructive={confirming?.status === 'active'}
      onCancel={() => setConfirming(null)} onConfirm={() => { if (confirming) void changeStatus(confirming) }} />
  </section>
}
