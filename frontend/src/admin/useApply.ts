import { useCallback } from 'react'
import { useLocale } from '../localeContext'
import type { WriteResult } from '../services/admin'
import { useToast } from '../ui/ToastContext'
import { errorText } from './grants'

/** Run a write: a toast says how it went, and `reload` runs after a success. Resolves to whether it succeeded. */
export function useApply(reload: () => void) {
  const { locale } = useLocale()
  const toast = useToast()
  return useCallback(async (result: Promise<WriteResult<unknown>>): Promise<boolean> => {
    const outcome = await result
    if (!outcome.ok) {
      toast.error(errorText(locale, outcome.code))
      return false
    }
    toast.success({ key: 'admin.saved' })
    reload()
    return true
  }, [locale, toast, reload])
}
