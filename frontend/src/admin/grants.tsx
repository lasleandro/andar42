import type { Locale } from '../localeContext'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { ROLES, type GrantInput, type Project, type Role } from '../services/admin'
import { Field } from '../ui/controls'

const DEFAULT_FUNCTION = 'controladoria'

export function roleLabel(locale: Locale, role: Role): string {
  const key: `admin.role.${Role}` = `admin.role.${role}`
  return message(locale, key)
}

/** "Operador · Ofícios / Trabalhista · controladoria": the role and where it applies. */
export function grantLabel(locale: Locale, grant: GrantInput, projects: Project[]): string {
  const project = projects.find(item => item.id === grant.project_id)
  const carteira = project?.carteiras.find(item => item.id === grant.carteira_id)
  const scope = project ? [project.name, carteira?.name].filter(Boolean).join(' / ') : null
  return [roleLabel(locale, grant.role), scope, grant.function_key].filter(Boolean).join(' · ')
}

export function errorText(locale: Locale, code: string): string {
  if (code === 'CONFLICT') return message(locale, 'admin.error.CONFLICT')
  if (code === 'VALIDATION_FAILED') return message(locale, 'admin.error.VALIDATION_FAILED')
  return message(locale, 'admin.error.generic')
}

export const emptyGrant = (): GrantInput => ({ role: 'tenant_admin', project_id: null, carteira_id: null, function_key: null })

/** The grant after a change of role: only what that role takes is kept (the API's rules). */
function withRole(grant: GrantInput, role: Role, projects: Project[]): GrantInput {
  if (role === 'tenant_admin') return emptyGrant()
  return { role, project_id: grant.project_id ?? projects[0]?.id ?? null, carteira_id: grant.carteira_id,
    function_key: role === 'operator' ? grant.function_key ?? DEFAULT_FUNCTION : null }
}

/** Whether the grant can be sent: every role but the tenant administrator needs a project. */
export const grantComplete = (grant: GrantInput) =>
  grant.role === 'tenant_admin' || (grant.project_id !== null && (grant.role !== 'operator' || !!grant.function_key))

export function GrantFields({ value, onChange, projects }: { value: GrantInput; onChange: (grant: GrantInput) => void; projects: Project[] }) {
  const { locale } = useLocale()
  const project = projects.find(item => item.id === value.project_id)
  return <div className="flex flex-col gap-3">
    <Field label={message(locale, 'admin.grant.role')}>
      <select className="tenant-input" value={value.role} onChange={event => onChange(withRole(value, event.target.value as Role, projects))}>
        {ROLES.map(role => <option key={role} value={role}>{roleLabel(locale, role)}</option>)}
      </select>
    </Field>
    {value.role !== 'tenant_admin' && projects.length === 0 &&
      <p className="text-sm text-warning">{message(locale, 'admin.grant.needsProject')}</p>}
    {value.role !== 'tenant_admin' && projects.length > 0 && <>
      <Field label={message(locale, 'admin.grant.project')}>
        <select className="tenant-input" value={value.project_id ?? ''}
          onChange={event => onChange({ ...value, project_id: Number(event.target.value), carteira_id: null })}>
          {projects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </Field>
      <Field label={message(locale, 'admin.grant.carteira')}>
        <select className="tenant-input" value={value.carteira_id ?? ''}
          onChange={event => onChange({ ...value, carteira_id: event.target.value ? Number(event.target.value) : null })}>
          <option value="">{message(locale, 'admin.grant.allCarteiras')}</option>
          {project?.carteiras.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </Field>
    </>}
    {value.role === 'operator' &&
      <Field label={message(locale, 'admin.grant.function')}>
        <input className="tenant-input" value={value.function_key ?? ''} maxLength={64}
          onChange={event => onChange({ ...value, function_key: event.target.value.trim() || null })} />
      </Field>}
  </div>
}
