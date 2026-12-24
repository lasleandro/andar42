import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Building2, Pause, Play, Plus } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { formatDateTime, labelOr } from '../panel/labels'
import {
  createPlatformTenant, listPlatformEvents, listPlatformTenants, setTenantStatus,
  type PlatformEvent, type PlatformTenant, type TenantInput,
} from '../services/platform'
import { Field } from '../ui/controls'
import InstallationsCard from './InstallationsCard'
import OperatorsCard from './OperatorsCard'
import TemplatesCard from './TemplatesCard'
import { useToast } from '../ui/ToastContext'
import { Input } from '../components/ui/input'
import { Timeline, TimelineItem } from '../components/ui/timeline'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table'

/** The console's tabs; the open one is kept in the address (`?tab=`), so going back to the console returns to it. */
const TABS = ['tenants', 'templates', 'installations', 'operators', 'trail'] as const
type Tab = typeof TABS[number]
const tabInAddress = (): Tab => {
  const value = new URLSearchParams(window.location.search).get('tab')
  return TABS.includes(value as Tab) ? value as Tab : 'tenants'
}

const EMPTY: TenantInput = { key: '', name: '', domain: '', admin_email: '' }

function NewTenant({ onCreated }: { onCreated: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [form, setForm] = useState(EMPTY)
  const field = (name: keyof TenantInput, type = 'text') => <Field label={message(locale, `admin.platform.field.${name}`)}>
    <Input type={type} required value={form[name]} onChange={event => setForm({ ...form, [name]: event.target.value })} />
  </Field>

  async function submit(event: FormEvent) {
    event.preventDefault()
    const result = await createPlatformTenant({ ...form, key: form.key.trim().toLowerCase(), domain: form.domain.trim().toLowerCase() })
    if (!result.ok) return toast.error({ key: result.code === 'CONFLICT' ? 'admin.platform.conflict' : 'admin.platform.invalid' })
    toast.success({ key: 'admin.platform.created' })
    setForm(EMPTY)
    onCreated()
  }

  return <form className="flex flex-col gap-4" aria-labelledby="new-tenant" onSubmit={event => void submit(event)}>
    <h2 id="new-tenant" className="text-lg font-bold text-navy">{message(locale, 'admin.platform.new')}</h2>
    <p className="text-sm text-ink-muted">{message(locale, 'admin.platform.newHint')}</p>
    <div className="grid gap-3 sm:grid-cols-2">
      {field('name')}{field('key')}{field('domain')}{field('admin_email', 'email')}
    </div>
    <Button type="submit" className="w-fit"><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.create')}</Button>
  </form>
}

/** The platform console (FC7 step 0), for Kognita's operators: the tenants, a new one, suspending and resuming, the
 * platform roles (TP2), and the console's own trail. It shows no tenant's data. */
export default function PlatformPage() {
  const { locale } = useLocale()
  const { session } = useSession()
  const toast = useToast()
  const [tenants, setTenants] = useState<PlatformTenant[] | 'failed'>([])
  const [events, setEvents] = useState<PlatformEvent[]>([])
  const [tab, setTab] = useState<Tab>(tabInAddress)
  const operator = Boolean(session?.user.platform_operator)

  const load = useCallback(() => {
    listPlatformTenants().then(setTenants, () => setTenants('failed'))
    listPlatformEvents().then(setEvents, () => setEvents([]))
  }, [])
  useEffect(() => { if (operator) load() }, [operator, load])

  async function toggle(tenant: PlatformTenant) {
    const result = await setTenantStatus(tenant.id, tenant.status === 'active' ? 'suspended' : 'active')
    if (!result.ok) return toast.error({ key: result.code === 'CONFLICT' ? 'admin.platform.ownTenant' : 'admin.error.generic' })
    toast.success({ key: 'admin.saved' })
    load()
  }
  function choose(next: string) {
    setTab(next as Tab)
    window.history.replaceState(null, '', next === 'tenants' ? '/platform' : `/platform?tab=${next}`)
  }

  if (session === undefined) return null
  if (!operator) return <p role="alert" className="text-ink-muted">{message(locale, 'admin.platform.notFound')}</p>
  return <section className="flex flex-col gap-6">
    <div>
      <p className="text-sm font-bold text-accent">Kognita</p>
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'admin.platform.title')}</h1>
      <p className="mt-2 text-ink-muted">{message(locale, 'admin.platform.lead')}</p>
    </div>
    <Tabs value={tab} onValueChange={choose}>
      <TabsList aria-label={message(locale, 'admin.platform.sections')}>
        {TABS.map(name => <TabsTrigger key={name} value={name}>{message(locale, `admin.platform.tab.${name}`)}</TabsTrigger>)}
      </TabsList>
      <TabsContent value="tenants" className="flex flex-col gap-6">
        <Card>
          {tenants === 'failed' ? <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
            : <Table aria-label={message(locale, 'admin.platform.tenants')}>
              <TableHeader><TableRow>
                {(['name', 'key', 'domain', 'created', 'status', 'actions'] as const).map(column =>
                  <TableHead key={column} scope="col">{message(locale, `admin.platform.column.${column}`)}</TableHead>)}
              </TableRow></TableHeader>
              <TableBody>{tenants.map(tenant => <TableRow key={tenant.id}>
                <TableCell className="font-bold text-navy"><span className="flex items-center gap-2"><Building2 size={14} aria-hidden="true" />{tenant.name}</span></TableCell>
                <TableCell className="font-mono text-xs">{tenant.key}</TableCell>
                <TableCell className="text-ink-muted">{tenant.domain ?? '-'}</TableCell>
                <TableCell className="whitespace-nowrap text-ink-muted">{formatDateTime(locale, tenant.created_at)}</TableCell>
                <TableCell><Badge variant={tenant.status === 'active' ? 'rules' : tenant.status === 'suspended' ? 'danger' : 'outline'}>{message(locale, `admin.platform.status.${tenant.status}`)}</Badge></TableCell>
                <TableCell>{tenant.id !== session?.tenant.id && tenant.status !== 'retired' && <Button size="sm" variant="outline" onClick={() => void toggle(tenant)}
                  aria-label={message(locale, tenant.status === 'active' ? 'admin.platform.suspendOf' : 'admin.platform.resumeOf', { name: tenant.name })}>
                  {tenant.status === 'active' ? <Pause size={14} aria-hidden="true" /> : <Play size={14} aria-hidden="true" />}
                  {message(locale, tenant.status === 'active' ? 'admin.platform.suspend' : 'admin.platform.resume')}</Button>}</TableCell>
              </TableRow>)}</TableBody>
            </Table>}
        </Card>
        <Card><NewTenant onCreated={load} /></Card>
      </TabsContent>
      <TabsContent value="templates">{tenants !== 'failed' && tenants.length > 0 && <TemplatesCard tenants={tenants} />}</TabsContent>
      <TabsContent value="installations">{tenants !== 'failed' && tenants.length > 0 && <InstallationsCard tenants={tenants.filter(tenant => tenant.status === 'active')} />}</TabsContent>
      <TabsContent value="operators"><OperatorsCard me={session?.user.id ?? 0} onChanged={load} /></TabsContent>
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
