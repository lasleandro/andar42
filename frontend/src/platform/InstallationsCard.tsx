import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { ArrowUpCircle, Archive, PackagePlus, Undo2 } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { labelOr } from '../panel/labels'
import type { Project } from '../services/admin'
import {
  installTemplate, listInstallations, listStoredTemplates, undoUpgrade, upgradeProject, withdrawProject, type StoredTemplate,
} from '../services/builder'
import type { PlatformTenant } from '../services/platform'
import { Field } from '../ui/controls'
import PlatformDialog from '../ui/PlatformDialog'
import { useToast } from '../ui/ToastContext'

type Pending =
  | { kind: 'install'; template_key: string; version: string; project_key: string; name: string }
  | { kind: 'upgrade'; project: Project; version: string }
  | { kind: 'undo' | 'withdraw'; project: Project }
const EMPTY = { template_key: '', version: '', project_key: '', name: '' }

const publishedOf = (template: StoredTemplate | undefined) => template?.versions.filter(v => v.status === 'published').map(v => v.version) ?? []
const installable = (template: StoredTemplate, tenantId: number) => template.visibility === 'public' || template.for_tenant_id === tenantId
const later = (template: StoredTemplate | undefined, version: string | undefined) => publishedOf(template).filter(v => Number(v) > Number(version ?? 0))

/** A tenant's installations (roadmap WB4 steps 3 to 6): the Andar 42 team installs a published version as a project,
 * upgrades it, undoes the last upgrade or withdraws it. Every write is confirmed by typing the tenant's name, which the
 * server checks again, so it never lands in the wrong tenant. Given one tenant (a tenant's own page, roadmap PH3), it
 * offers no choice of tenant. */
export default function InstallationsCard({ tenants }: { tenants: PlatformTenant[] }) {
  const { locale } = useLocale()
  const toast = useToast()
  // The Escritórios page opens this tab on one tenant (`?tenant=`, roadmap TS3); otherwise the first.
  const [tenantId, setTenantId] = useState(() => {
    const asked = Number(new URLSearchParams(window.location.search).get('tenant'))
    return tenants.some(t => t.id === asked) ? asked : tenants[0]?.id ?? 0
  })
  const [projects, setProjects] = useState<Project[] | 'failed'>([])
  const [templates, setTemplates] = useState<StoredTemplate[]>([])
  const [form, setForm] = useState(EMPTY)
  const [pending, setPending] = useState<Pending | null>(null)
  const [typed, setTyped] = useState('')
  const [notes, setNotes] = useState('')
  const tenant = tenants.find(t => t.id === tenantId)

  useEffect(() => { if (!tenant && tenants[0]) setTenantId(tenants[0].id) }, [tenant, tenants])
  useEffect(() => { listStoredTemplates().then(setTemplates, () => setTemplates([])) }, [])
  const load = useCallback(() => {
    if (tenantId) listInstallations(tenantId).then(setProjects, () => setProjects('failed'))
  }, [tenantId])
  useEffect(load, [load])

  const offered = templates.filter(template => installable(template, tenantId) && publishedOf(template).length > 0)
  const templateOf = (key: string) => templates.find(template => template.key === key)

  function ask(next: Pending) {
    setTyped('')
    setNotes('')
    setPending(next)
  }
  function submitInstall(event: FormEvent) {
    event.preventDefault()
    ask({ kind: 'install', ...form, project_key: form.project_key.trim(), name: form.name.trim() })
  }

  async function apply() {
    if (!pending || !tenant) return
    const body = { tenant_name: typed, notes: notes.trim() || null }
    const outcome = pending.kind === 'install'
      ? await installTemplate(tenantId, { ...body, template_key: pending.template_key, version: pending.version, project_key: pending.project_key, name: pending.name })
      : pending.kind === 'upgrade' ? await upgradeProject(tenantId, pending.project.id, { ...body, version: pending.version })
        : pending.kind === 'undo' ? await undoUpgrade(tenantId, pending.project.id, body)
          : await withdrawProject(tenantId, pending.project.id, body)
    if (!outcome.ok) return toast.error({ key: outcome.code === 'CONFLICT' ? 'admin.installations.conflict' : 'admin.installations.refused' })
    toast.success({ key: 'admin.saved' })
    if (pending.kind === 'install') setForm(EMPTY)
    setPending(null)
    load()
  }

  const what = pending === null ? '' : pending.kind === 'install'
    ? message(locale, 'admin.installations.confirm.install', { name: pending.name, template: templateOf(pending.template_key)?.name ?? pending.template_key, version: pending.version })
    : pending.kind === 'upgrade' ? message(locale, 'admin.installations.confirm.upgrade', { name: pending.project.name, version: pending.version })
      : message(locale, `admin.installations.confirm.${pending.kind}`, { name: pending.project.name })

  return <Card className="gap-4">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <h2 className="flex items-center gap-2 text-lg font-bold text-navy"><PackagePlus size={18} aria-hidden="true" className="text-accent" />
        {message(locale, 'admin.installations.title')}</h2>
      {tenants.length > 1 && <Field label={message(locale, 'admin.installations.tenant')}>
        <NativeSelect value={tenantId} onChange={event => setTenantId(Number(event.target.value))}>
          {tenants.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
        </NativeSelect>
      </Field>}
    </div>
    {projects === 'failed' ? <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
      : projects.length === 0 ? <p className="text-sm text-ink-muted">{message(locale, 'admin.installations.none')}</p>
        : <ul aria-label={message(locale, 'admin.installations.list')} className="flex flex-col gap-2">{projects.map(project => {
          const newer = later(templateOf(project.template_key), project.template_version)
          const upgraded = project.history?.at(-1)?.action === 'upgraded'
          const archived = project.status === 'archived'
          return <li key={project.id} className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-line px-3 py-2">
            <span className="flex flex-wrap items-center gap-2">
              <strong className="text-navy">{project.name}</strong>
              <span className="text-sm text-ink-muted">{project.template_name ?? project.template_key} · v{project.template_version}</span>
              {project.status && project.status !== 'active' && <Badge variant="outline">{labelOr(locale, `admin.projects.status.${project.status}`, project.status)}</Badge>}
            </span>
            {!archived && <span className="flex flex-wrap gap-2">
              {newer.map(version => <Button key={version} size="sm" variant="outline" onClick={() => ask({ kind: 'upgrade', project, version })}>
                <ArrowUpCircle size={14} aria-hidden="true" />{message(locale, 'admin.installations.upgradeTo', { version })}</Button>)}
              {upgraded && <Button size="sm" variant="outline" onClick={() => ask({ kind: 'undo', project })}>
                <Undo2 size={14} aria-hidden="true" />{message(locale, 'admin.installations.undo')}</Button>}
              <Button size="sm" variant="ghost" onClick={() => ask({ kind: 'withdraw', project })}
                aria-label={message(locale, 'admin.installations.withdrawOf', { name: project.name })}>
                <Archive size={14} aria-hidden="true" />{message(locale, 'admin.installations.withdraw')}</Button>
            </span>}
          </li>
        })}</ul>}
    <form className="flex flex-col gap-3 border-t border-line pt-4" aria-labelledby="new-installation" onSubmit={submitInstall}>
      <h3 id="new-installation" className="font-bold text-navy">{message(locale, 'admin.installations.new')}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={message(locale, 'admin.installations.template')}>
          <NativeSelect required value={form.template_key}
            onChange={event => setForm({ ...form, template_key: event.target.value, version: publishedOf(templateOf(event.target.value)).at(-1) ?? '' })}>
            <option value="" />
            {offered.map(template => <option key={template.key} value={template.key}>{template.name}</option>)}
          </NativeSelect>
        </Field>
        <Field label={message(locale, 'admin.installations.version')}>
          <NativeSelect required value={form.version} onChange={event => setForm({ ...form, version: event.target.value })}>
            {publishedOf(templateOf(form.template_key)).map(version => <option key={version} value={version}>v{version}</option>)}
          </NativeSelect>
        </Field>
        <Field label={message(locale, 'admin.installations.name')}>
          <Input required maxLength={255} value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} />
        </Field>
        <Field label={message(locale, 'admin.installations.key')}>
          <Input required pattern="[a-z][a-z0-9\-]{1,62}" value={form.project_key} onChange={event => setForm({ ...form, project_key: event.target.value })} />
        </Field>
      </div>
      <Button type="submit" className="w-fit" disabled={!tenant}><PackagePlus size={16} aria-hidden="true" />{message(locale, 'admin.installations.install')}</Button>
    </form>
    <PlatformDialog open={pending !== null} title={message(locale, 'admin.installations.confirm.title')} description={what}
      confirmLabel={message(locale, 'admin.installations.apply')} destructive={pending?.kind === 'withdraw'}
      confirmDisabled={!tenant || typed.trim() !== tenant.name.trim()} initialFocusId="confirm-tenant"
      onCancel={() => setPending(null)} onConfirm={() => void apply()}>
      <div className="flex flex-col gap-3">
        <Field label={message(locale, 'admin.installations.typeTenant', { name: tenant?.name ?? '' })}>
          <Input id="confirm-tenant" autoComplete="off" value={typed} onChange={event => setTyped(event.target.value)} />
        </Field>
        <Field label={message(locale, 'admin.installations.notes')}>
          <Input maxLength={2000} value={notes} onChange={event => setNotes(event.target.value)} />
        </Field>
      </div>
    </PlatformDialog>
  </Card>
}
