import { useCallback, useEffect, useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { Card } from '../components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { formatDateTime, labelOr } from '../panel/labels'
import { listAiClientNotices, listPlatformEvents, listPlatformTenants, type AiClientNotice, type PlatformEvent, type PlatformTenant } from '../services/platform'
import AssistantsCard from './AssistantsCard'
import InstallationsCard from './InstallationsCard'
import OperatorsCard from './OperatorsCard'
import TemplatesCard from './TemplatesCard'
import { Timeline, TimelineItem } from '../components/ui/timeline'

/** The console's tabs; the open one is kept in the address (`?tab=`), so going back to the console returns to it. */
const TABS = ['templates', 'installations', 'operators', 'assistants', 'trail'] as const
type Tab = typeof TABS[number]
const tabInAddress = (): Tab => {
  const value = new URLSearchParams(window.location.search).get('tab')
  return TABS.includes(value as Tab) ? value as Tab : 'templates'
}

/** The platform console (FC7 step 0), for Kognita's operators: the templates, their installations in the tenants, the
 * platform roles (TP2), the AI assistants the platform knows (roadmap CA), and the console's own trail. A change of an
 * assistant's return addresses is shown to every operator above the tabs for a few days. The tenants themselves, a new one, suspending and resuming are on
 * the offices page (roadmap PH2). It shows no tenant's data. */
export default function PlatformPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const [tenants, setTenants] = useState<PlatformTenant[] | 'failed'>([])
  const [events, setEvents] = useState<PlatformEvent[]>([])
  const [notices, setNotices] = useState<AiClientNotice[]>([])
  const [tab, setTab] = useState<Tab>(tabInAddress)
  const operator = Boolean(session?.user.platform_operator)

  const load = useCallback(() => {
    listPlatformTenants().then(setTenants, () => setTenants('failed'))
    listPlatformEvents().then(setEvents, () => setEvents([]))
    listAiClientNotices().then(setNotices, () => setNotices([]))
  }, [])
  useEffect(() => { if (operator) load() }, [operator, load])

  function choose(next: string) {
    setTab(next as Tab)
    window.history.replaceState(null, '', next === 'templates' ? '/platform' : `/platform?tab=${next}`)
  }

  if (session === undefined) return null
  if (!operator) return <p role="alert" className="text-ink-muted">{message(locale, 'admin.platform.notFound')}</p>
  return <section className="flex flex-col gap-6">
    <div>
      <p className="text-sm font-bold text-accent">Kognita</p>
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'admin.platform.title')}</h1>
      <p className="mt-2 text-ink-muted">{message(locale, 'admin.platform.lead')}</p>
    </div>
    {notices.length > 0 && <div role="status" className="flex flex-col gap-1 rounded-panel border border-warning bg-peach px-4 py-3">
      {notices.map(notice => <p key={notice.id} className="flex items-start gap-2 text-sm text-ink">
        <ShieldAlert size={16} aria-hidden="true" className="mt-0.5 flex-none text-warning" />
        <span>{message(locale, 'admin.platform.assistants.notice', {
          name: notice.name, who: notice.actor_email ?? 'Andar 42', when: formatDateTime(locale, notice.created_at),
          added: notice.added.length, removed: notice.removed.length })}</span>
      </p>)}
    </div>}
    <Tabs value={tab} onValueChange={choose}>
      <TabsList aria-label={message(locale, 'admin.platform.sections')}>
        {TABS.map(name => <TabsTrigger key={name} value={name}>{message(locale, `admin.platform.tab.${name}`)}</TabsTrigger>)}
      </TabsList>
      <TabsContent value="templates">{tenants !== 'failed' && tenants.length > 0 && <TemplatesCard tenants={tenants} />}</TabsContent>
      <TabsContent value="installations">{tenants !== 'failed' && tenants.length > 0 && <InstallationsCard tenants={tenants.filter(tenant => tenant.status === 'active')} />}</TabsContent>
      <TabsContent value="operators"><OperatorsCard me={session?.user.id ?? 0} onChanged={load} /></TabsContent>
      <TabsContent value="assistants"><AssistantsCard onChanged={load} /></TabsContent>
      <TabsContent value="trail">
        <Card className="gap-3">
          <h2 className="text-lg font-bold text-navy">{message(locale, 'admin.platform.trail')}</h2>
          {events.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'admin.platform.noEvents')}</p>
            : <Timeline aria-label={message(locale, 'admin.platform.trail')}>{events.map(event => <TimelineItem key={event.id}>
              <span className="font-semibold text-ink">{labelOr(locale, `admin.platform.action.${event.action}`, event.action)}{event.tenant && `: ${event.tenant}`}</span>
              <span className="text-xs text-ink-muted">{formatDateTime(locale, event.created_at)} · {event.actor_email ?? 'Andar 42'}{event.client_address && ` · ${event.client_address}`}</span>
            </TimelineItem>)}</Timeline>}
        </Card>
      </TabsContent>
    </Tabs>
  </section>
}
