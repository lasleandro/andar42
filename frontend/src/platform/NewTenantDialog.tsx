import { useState, type FormEvent } from 'react'
import { Plus } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { createPlatformTenant, type TenantInput } from '../services/platform'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'

const EMPTY: TenantInput = { key: '', name: '', domain: '', admin_email: '' }

/** A new tenant (FC7 step 0), opened from the offices page (roadmap PH2): its name, key, Workspace domain and first
 * administrator, who is invited. Closes once the tenant exists. */
export default function NewTenantDialog({ open, onOpenChange, onCreated }: {
  open: boolean; onOpenChange: (open: boolean) => void; onCreated: () => void
}) {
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
    onOpenChange(false)
    onCreated()
  }

  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent closeLabel={message(locale, 'shared.dialog.close')} className="max-w-2xl">
      <DialogTitle>{message(locale, 'admin.platform.new')}</DialogTitle>
      <DialogDescription>{message(locale, 'admin.platform.newHint')}</DialogDescription>
      <form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
        <div className="grid gap-3 sm:grid-cols-2">
          {field('name')}{field('key')}{field('domain')}{field('admin_email', 'email')}
        </div>
        <Button type="submit" className="w-fit"><Plus size={16} aria-hidden="true" />{message(locale, 'admin.platform.create')}</Button>
      </form>
    </DialogContent>
  </Dialog>
}
