import type { ReactNode } from 'react'
import { Label } from '../components/ui/label'
import { Switch } from '../components/ui/switch'
import { useLocale } from '../localeContext'
import { message } from '../messages'

/** An on/off control named by `label`, with its state in words beside it. */
export function Toggle({ checked, disabled, label, onChange }: { checked: boolean; disabled?: boolean; label: string; onChange: () => void }) {
  const { locale } = useLocale()
  return <span className="inline-flex items-center gap-2 text-sm font-bold">
    <Switch checked={checked} disabled={disabled} aria-label={label} onCheckedChange={onChange} />
    <span aria-hidden="true" className={checked ? 'text-accent' : 'text-ink-muted'}>
      {message(locale, checked ? 'shared.toggle.active' : 'shared.toggle.inactive')}</span>
  </span>
}

/** A labelled control: the label text names the control placed inside it. */
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <Label className="flex-col items-stretch gap-1.5 text-xs font-normal text-ink-muted"><span className="font-semibold">{label}</span>{children}</Label>
}
