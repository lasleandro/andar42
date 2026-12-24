import type { Locale } from '../localeContext'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { ROLES, TENANT_WIDE_ROLES, type GrantInput, type Project, type Role } from '../services/admin'
import { Field } from '../ui/controls'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { type OfficeWords } from '../words/words'
import { useWords } from '../words/WordsContext'

export function roleLabel(locale: Locale, role: Role): string {
  const key: `admin.role.${Role}` = `admin.role.${role}`
  return message(locale, key)
}

/** "Operador · Projeto / Carteira · função": the role and where it applies. */
export function grantLabel(locale: Locale, grant: GrantInput, projects: Project[]): string {
  const project = projects.find(item => item.id === grant.project_id)
  const carteira = project?.carteiras.find(item => item.id === grant.carteira_id)
  const scope = project ? [project.name, carteira?.name].filter(Boolean).join(' / ') : null
  return [roleLabel(locale, grant.role), scope, grant.function_key].filter(Boolean).join(' · ')
}

export function errorText(locale: Locale, code: string): string {
  if (code === 'CONFLICT') return message(locale, 'admin.error.CONFLICT')
  if (code === 'VALIDATION_FAILED') return message(locale, 'admin.error.VALIDATION_FAILED')
  if (code === 'ACCESS_DENIED') return message(locale, 'admin.error.ACCESS_DENIED')
  return message(locale, 'admin.error.generic')
}

export const emptyGrant = (): GrantInput => ({ role: 'tenant_admin', project_id: null, carteira_id: null, function_key: null })

/** The functions a project's flows give tasks to, with the office's names (roadmap WB5). */
const functionsOf = (words: OfficeWords, projectId: number | null) =>
  Object.entries(projectId === null ? {} : words.projects[String(projectId)]?.functions ?? {})

/** The grant after a change of role: only what that role takes is kept (the API's rules); an operator starts on the
 * project's first function. */
function withRole(grant: GrantInput, role: Role, projects: Project[], words: OfficeWords): GrantInput {
  if (TENANT_WIDE_ROLES.includes(role)) return { ...emptyGrant(), role }
  const projectId = grant.project_id ?? projects[0]?.id ?? null
  return { role, project_id: projectId, carteira_id: grant.carteira_id,
    function_key: role === 'operator' ? grant.function_key ?? functionsOf(words, projectId)[0]?.[0] ?? null : null }
}

/** Whether the grant can be sent: every role but the office-wide ones needs a project. */
export const grantComplete = (grant: GrantInput) =>
  TENANT_WIDE_ROLES.includes(grant.role) || (grant.project_id !== null && (grant.role !== 'operator' || !!grant.function_key))

export function GrantFields({ value, onChange, projects }: { value: GrantInput; onChange: (grant: GrantInput) => void; projects: Project[] }) {
  const { locale } = useLocale()
  const words = useWords()
  const project = projects.find(item => item.id === value.project_id)
  const functions = functionsOf(words, value.project_id)
  return <div className="flex flex-col gap-3">
    <Field label={message(locale, 'admin.grant.role')}>
      <NativeSelect value={value.role} onChange={event => onChange(withRole(value, event.target.value as Role, projects, words))}>
        {ROLES.map(role => <option key={role} value={role}>{roleLabel(locale, role)}</option>)}
      </NativeSelect>
    </Field>
    {!TENANT_WIDE_ROLES.includes(value.role) && projects.length === 0 &&
      <p className="text-sm text-warning">{message(locale, 'admin.grant.needsProject')}</p>}
    {!TENANT_WIDE_ROLES.includes(value.role) && projects.length > 0 && <>
      <Field label={message(locale, 'admin.grant.project')}>
        <NativeSelect value={value.project_id ?? ''}
          onChange={event => onChange({ ...value, project_id: Number(event.target.value), carteira_id: null })}>
          {projects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </NativeSelect>
      </Field>
      <Field label={message(locale, 'admin.grant.carteira')}>
        <NativeSelect value={value.carteira_id ?? ''}
          onChange={event => onChange({ ...value, carteira_id: event.target.value ? Number(event.target.value) : null })}>
          <option value="">{message(locale, 'admin.grant.allCarteiras')}</option>
          {project?.carteiras.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </NativeSelect>
      </Field>
    </>}
    {value.role === 'operator' &&
      <Field label={message(locale, 'admin.grant.function')}>
        {functions.length > 0
          ? <NativeSelect value={value.function_key ?? ''} onChange={event => onChange({ ...value, function_key: event.target.value || null })}>
            {functions.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </NativeSelect>
          : <Input value={value.function_key ?? ''} maxLength={64}
            onChange={event => onChange({ ...value, function_key: event.target.value.trim() || null })} />}
      </Field>}
  </div>
}
