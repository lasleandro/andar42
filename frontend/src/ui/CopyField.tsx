import { useState } from 'react'
import { Check, Copy } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'

/** A value to paste somewhere else, with its label and a copy button (after Kirya's `ChatClientGuide.CopyField`). */
export default function CopyField({ label, value }: { label: string; value: string }) {
  const { locale } = useLocale()
  const [copied, setCopied] = useState(false)
  const copy = () => void navigator.clipboard?.writeText(value).then(() => {
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1500)
  })
  return <div className="flex flex-col gap-1">
    <span className="text-xs font-bold text-ink-muted">{label}</span>
    <div className="flex items-center gap-2">
      <code className="min-w-0 flex-1 truncate rounded-control border border-line bg-mint-soft px-2 py-1.5 font-mono text-sm text-ink">{value}</code>
      <button type="button" onClick={copy} aria-label={message(locale, 'auth.copy.label', { label })}
        className="inline-flex items-center gap-1 rounded-control border border-line px-2 py-1.5 text-xs font-bold text-ink hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none">
        {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
        {message(locale, copied ? 'auth.copy.copied' : 'auth.copy.copy')}
      </button>
    </div>
  </div>
}
