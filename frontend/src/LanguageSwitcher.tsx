import { useLocale, type Locale } from './localeContext'
import { message } from './messages'
import { NativeSelect } from './components/ui/native-select'

export default function LanguageSwitcher() {
  const { locale, setLocale } = useLocale()
  return <div className="w-44 flex-none"><NativeSelect
    className="h-8 text-xs"
    aria-label={message(locale, 'shared.language.group')}
    value={locale}
    onChange={event => setLocale(event.target.value as Locale)}
  >
    <option value="pt-BR">{message(locale, 'shared.language.portuguese')}</option>
    <option value="en-US">{message(locale, 'shared.language.english')}</option>
  </NativeSelect></div>
}
