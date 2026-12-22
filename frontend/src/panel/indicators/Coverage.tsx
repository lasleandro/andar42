import { ptBR } from '../../i18n/catalogRegistry'
import { useLocale } from '../../localeContext'
import { productMessage } from '../../messages'
import type { Answer } from '../../services/indicators'

/** What a number leaves out and why, under the number it concerns ("12 prazos ainda não vencidos não entram"). The
 * codes come from the server; one this page does not know yet shows as its code. */
export default function Coverage({ notes }: { notes: Answer['coverage'] }) {
  const { locale } = useLocale()
  if (notes.length === 0) return null
  return <ul className="flex flex-col gap-0.5 text-xs text-ink-muted">
    {notes.map(note => {
      const key = `reports.coverage.${note.code}`
      return <li key={note.code}>{Object.hasOwn(ptBR, key) ? productMessage(locale, key, { count: note.count }) : note.code}</li>
    })}
  </ul>
}
