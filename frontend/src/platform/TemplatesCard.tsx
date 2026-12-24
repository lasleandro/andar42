import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { FilePlus2, LayoutTemplate, PencilRuler } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { createTemplate, listStoredTemplates, setAudience, startDraft, type StoredTemplate } from '../services/builder'
import type { PlatformTenant } from '../services/platform'
import { openPage } from '../services/router'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'

const editorOf = (key: string, version: string) => `/platform/templates/${key}/${version}`

/** The platform's templates (roadmap WB0): each with its versions, its draft to open in the builder, a new draft from
 * the last published version, and who may install it (every tenant, or the one it was built for, D-WB3). */
export default function TemplatesCard({ tenants }: { tenants: PlatformTenant[] }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [templates, setTemplates] = useState<StoredTemplate[] | 'failed'>([])
  const [form, setForm] = useState({ key: '', name: '', tenant: '' })

  const load = useCallback(() => { listStoredTemplates().then(setTemplates, () => setTemplates('failed')) }, [])
  useEffect(load, [load])

  async function create(event: FormEvent) {
    event.preventDefault()
    const outcome = await createTemplate(form.key.trim(), form.name.trim(), form.tenant ? Number(form.tenant) : null)
    if (!outcome.ok) return toast.error({ key: outcome.code === 'CONFLICT' ? 'admin.platform.conflict' : 'admin.platform.invalid' })
    openPage(editorOf(outcome.data.key, outcome.data.versions[0]?.version ?? '1'))
  }
  async function draftFrom(template: StoredTemplate, version: string) {
    const outcome = await startDraft(template.key, version)
    if (!outcome.ok) return toast.error({ key: outcome.code === 'CONFLICT' ? 'admin.templates.oneDraft' : 'admin.error.generic' })
    openPage(editorOf(template.key, outcome.data.version))
  }
  async function audience(template: StoredTemplate, tenant: string) {
    const outcome = await setAudience(template.key, tenant ? 'private' : 'public', tenant ? Number(tenant) : null)
    if (!outcome.ok) return toast.error({ key: 'admin.error.generic' })
    toast.success({ key: 'admin.saved' })
    load()
  }

  return <Card className="gap-4">
    <h2 className="flex items-center gap-2 text-lg font-bold text-navy"><LayoutTemplate size={18} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.templates.title')}</h2>
    {templates === 'failed' ? <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
      : <ul className="flex flex-col gap-3">{templates.map(template => {
        const draft = template.versions.find(v => v.status === 'draft')
        const published = template.versions.filter(v => v.status === 'published')
        const last = published.at(-1)
        return <li key={template.key} className="flex flex-col gap-2 rounded-control border border-line p-3">
          <div className="flex flex-wrap items-center gap-2">
            <strong className="text-navy">{template.name}</strong><span className="font-mono text-xs text-ink-muted">{template.key}</span>
            {published.map(v => <Badge key={v.version} variant="outline">v{v.version}</Badge>)}
            {draft && <Badge variant="warning">{message(locale, 'admin.templates.draft', { version: draft.version })}</Badge>}
          </div>
          <div className="flex flex-wrap items-end gap-2">
            {draft ? <Button size="sm" onClick={() => openPage(editorOf(template.key, draft.version))}>
              <PencilRuler size={14} aria-hidden="true" />{message(locale, 'admin.templates.openDraft', { version: draft.version })}</Button>
              : last && <Button size="sm" variant="outline" onClick={() => void draftFrom(template, last.version)}>
                <FilePlus2 size={14} aria-hidden="true" />{message(locale, 'admin.templates.newDraft', { version: last.version })}</Button>}
            <Field label={message(locale, 'admin.templates.audience')}>
              <NativeSelect value={template.for_tenant_id ?? ''} onChange={event => void audience(template, event.target.value)}>
                <option value="">{message(locale, 'admin.templates.public')}</option>
                {tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{message(locale, 'admin.templates.onlyFor', { name: tenant.name })}</option>)}
              </NativeSelect>
            </Field>
          </div>
        </li>
      })}</ul>}
    <form className="flex flex-col gap-3 border-t border-line pt-4" aria-labelledby="new-template" onSubmit={event => void create(event)}>
      <h3 id="new-template" className="font-bold text-navy">{message(locale, 'admin.templates.new')}</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={message(locale, 'admin.templates.name')}><Input required maxLength={255} value={form.name} onChange={event => setForm({ ...form, name: event.target.value })} /></Field>
        <Field label={message(locale, 'admin.templates.key')}><Input required pattern="[a-z][a-z0-9_]{1,62}" value={form.key} onChange={event => setForm({ ...form, key: event.target.value })} /></Field>
        <Field label={message(locale, 'admin.templates.audience')}>
          <NativeSelect value={form.tenant} onChange={event => setForm({ ...form, tenant: event.target.value })}>
            <option value="">{message(locale, 'admin.templates.public')}</option>
            {tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{message(locale, 'admin.templates.onlyFor', { name: tenant.name })}</option>)}
          </NativeSelect>
        </Field>
      </div>
      <Button type="submit" className="w-fit"><FilePlus2 size={16} aria-hidden="true" />{message(locale, 'admin.templates.create')}</Button>
    </form>
  </Card>
}
