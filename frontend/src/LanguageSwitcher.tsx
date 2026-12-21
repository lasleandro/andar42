import { useLocale, type Locale } from './localeContext'
import { message } from './messages'

export default function LanguageSwitcher() {
  const { locale, setLocale } = useLocale()
  return <select
    className="language-switcher"
    aria-label={message(locale, 'shared.language.group')}
    value={locale}
    onChange={event => setLocale(event.target.value as Locale)}
  >
    <option value="pt-BR">{message(locale, 'shared.language.portuguese')}</option>
    <option value="en-US">{message(locale, 'shared.language.english')}</option>
  </select>
}
