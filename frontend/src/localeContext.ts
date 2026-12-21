import { createContext, useContext } from 'react'

export type Locale = 'pt-BR' | 'en-US'
export const LocaleContext = createContext<{ locale: Locale; setLocale: (locale: Locale) => void } | null>(null)

/** Read or change the presentation language without replacing the mounted app. */
export function useLocale() {
  const context = useContext(LocaleContext)
  if (!context) throw new Error('LocaleProvider is required')
  return context
}
