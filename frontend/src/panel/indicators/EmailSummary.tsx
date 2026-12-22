import { useEffect, useState } from 'react'
import { NativeSelect } from '../../components/ui/native-select'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { getEmailSummary, setEmailSummary, type SummaryFrequency } from '../../services/indicators'
import { useToast } from '../../ui/ToastContext'

const CHOICES = ['none', 'daily', 'weekly'] as const

/** The manager's choice of the office's numbers by e-mail. Disabled, in place, until the choice is read. */
export default function EmailSummary() {
  const { locale } = useLocale()
  const toast = useToast()
  const [frequency, setFrequency] = useState<SummaryFrequency | undefined>(undefined)

  useEffect(() => {
    getEmailSummary().then(found => setFrequency(found.frequency), () => setFrequency(undefined))
  }, [])

  async function choose(value: string) {
    const next: SummaryFrequency = value === 'none' ? null : value as SummaryFrequency
    const before = frequency
    setFrequency(next)
    const result = await setEmailSummary(next)
    if (result.ok) toast.success({ key: 'reports.summary.saved' })
    else { setFrequency(before); toast.error({ key: 'reports.summary.failed' }) }
  }

  return <label className="flex flex-col gap-1 text-sm font-bold text-ink-muted">
    {message(locale, 'reports.summary.label')}
    <NativeSelect value={frequency === undefined ? 'none' : frequency ?? 'none'} disabled={frequency === undefined}
      onChange={event => choose(event.target.value)}>
      {CHOICES.map(c => <option key={c} value={c}>{message(locale, `reports.summary.${c}`)}</option>)}
    </NativeSelect>
  </label>
}
