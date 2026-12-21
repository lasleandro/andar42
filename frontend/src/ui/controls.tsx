import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { ReactNode } from 'react'

export function Toggle({ checked, disabled, label, onChange }: { checked: boolean; disabled?: boolean; label: string; onChange: () => void }) {
  const { locale } = useLocale()
  return <button type="button" className={`tenant-toggle ${checked ? 'is-on' : ''}`} aria-label={label} aria-pressed={checked} disabled={disabled} onClick={onChange}>
    <span>{message(locale, checked ? 'shared.toggle.active' : 'shared.toggle.inactive')}</span><span className="tenant-toggle-track" aria-hidden="true"><span /></span>
  </button>
}

/** A labelled control: the label text names the control placed inside it. */
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="tenant-field"><span>{label}</span>{children}</label>
}
