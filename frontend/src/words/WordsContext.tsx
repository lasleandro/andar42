import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { useSession } from '../auth/SessionContext'
import { useLocale } from '../localeContext'
import { getWords, NO_WORDS, type OfficeWords } from './words'

export const WordsContext = createContext<OfficeWords>(NO_WORDS)
const ReloadContext = createContext<() => void>(() => undefined)

/** The office's words for the whole page, read once per session and language: every screen names a function, a
 * decision or a capability the same way, and a renaming in "Nomes e rótulos" reaches them all. */
export function WordsProvider({ children }: { children: ReactNode }) {
  const { session } = useSession()
  const { locale } = useLocale()
  const [words, setWords] = useState<OfficeWords>(NO_WORDS)
  const [reads, setReads] = useState(0)
  const tenant = session?.tenant.id
  useEffect(() => {
    if (tenant == null) return
    let active = true
    // A failed read keeps the keys on screen: the words are a courtesy, never a blocker.
    getWords(locale).then(found => { if (active) setWords(found) }, () => undefined)
    return () => { active = false }
  }, [tenant, locale, reads])
  const reload = useCallback(() => setReads(count => count + 1), [])
  return <ReloadContext.Provider value={reload}><WordsContext.Provider value={words}>{children}</WordsContext.Provider></ReloadContext.Provider>
}

export const useWords = () => useContext(WordsContext)
/** Reads the words again: after the office renames some (`LabelsPanel`). */
export const useReloadWords = () => useContext(ReloadContext)
