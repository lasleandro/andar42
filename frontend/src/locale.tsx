import { message } from './messages'
import { useEffect, useLayoutEffect, useState, type ReactNode } from 'react'
import { LocaleContext, type Locale } from './localeContext'

const STORAGE_KEY = 'andar42.ui.locale'

function savedLocale(): Locale {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === 'en-US' ? 'en-US' : 'pt-BR'
  } catch {
    return 'pt-BR'
  }
}

/** Browser-wide UI preference; it is independent of session and tenant. */
export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, updateLocale] = useState<Locale>(savedLocale)

  useLayoutEffect(() => {
    document.documentElement.lang = locale
    document.title = message(locale, 'shared.document.title')
    const description = document.querySelector<HTMLMetaElement>('meta[name="description"]')
    if (description) description.content = message(locale, 'shared.document.description')
  }, [locale])

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === STORAGE_KEY || event.key === null) updateLocale(savedLocale())
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const setLocale = (next: Locale) => {
    if (next !== 'pt-BR' && next !== 'en-US') throw new Error(`Unsupported locale: ${next}`)
    try { window.localStorage.setItem(STORAGE_KEY, next) } catch { /* Storage may be disabled; this tab still switches. */ }
    updateLocale(next)
  }

  return <LocaleContext.Provider value={{ locale, setLocale }}>{children}</LocaleContext.Provider>
}
