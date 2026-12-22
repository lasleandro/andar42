import { useEffect, useState, type FormEvent } from 'react'
import { Plus, ShieldCheck, X } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { grantPlatformOperator, listPlatformOperators, removePlatformOperator, type PlatformOperator } from '../services/platform'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'

/** The platform roles (roadmap TP2): who holds the operator role, adding one by e-mail, removing another. An operator
 * cannot remove their own role. Each change goes to the console's trail, so `onChanged` reloads it. */
export default function OperatorsCard({ me, onChanged }: { me: number; onChanged: () => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [operators, setOperators] = useState<PlatformOperator[]>([])
  const [email, setEmail] = useState('')

  const load = () => { listPlatformOperators().then(setOperators, () => setOperators([])) }
  useEffect(load, [])

  async function changed(ok: boolean) {
    if (!ok) return
    toast.success({ key: 'admin.saved' })
    load()
    onChanged()
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    const result = await grantPlatformOperator(email.trim())
    if (!result.ok) return toast.error({ key: result.code === 'VALIDATION_FAILED' ? 'admin.platform.operatorUnknown' : 'admin.error.generic' })
    setEmail('')
    await changed(true)
  }

  async function remove(operator: PlatformOperator) {
    const result = await removePlatformOperator(operator.user_id)
    if (!result.ok) toast.error({ key: 'admin.error.generic' })
    await changed(result.ok)
  }

  return <Card className="gap-4">
    <div>
      <h2 className="text-lg font-bold text-navy">{message(locale, 'admin.platform.roles')}</h2>
      <p className="mt-1 text-sm text-ink-muted">{message(locale, 'admin.platform.rolesLead')}</p>
    </div>
    <ul aria-label={message(locale, 'admin.platform.operators')} className="flex flex-col gap-2">
      {operators.map(operator => <li key={operator.user_id} className="flex items-center justify-between gap-3 rounded-control border border-line px-3 py-2">
        <span className="flex min-w-0 items-center gap-2">
          <ShieldCheck size={16} aria-hidden="true" className="flex-none text-accent-secondary" />
          <span className="truncate font-semibold text-navy">{operator.email}</span>
          <Badge variant="outline">{message(locale, 'admin.platform.operator')}</Badge>
          {operator.user_id === me && <span className="text-xs text-ink-muted">({message(locale, 'admin.platform.you')})</span>}
        </span>
        {operator.user_id !== me && <Button size="sm" variant="ghost" onClick={() => void remove(operator)}
          aria-label={message(locale, 'admin.platform.removeOperator', { email: operator.email })}><X size={14} aria-hidden="true" /></Button>}
      </li>)}
    </ul>
    <form className="flex flex-wrap items-end gap-3" onSubmit={event => void add(event)}>
      <div className="min-w-64 flex-1">
        <Field label={message(locale, 'admin.platform.operatorEmail')}>
          <Input type="email" required value={email} onChange={event => setEmail(event.target.value)} />
        </Field>
      </div>
      <Button type="submit"><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.addOperator')}</Button>
    </form>
  </Card>
}
