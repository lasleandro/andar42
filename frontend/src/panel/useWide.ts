import { useEffect, useState } from 'react'

const WIDE = '(min-width: 768px)'

/** Whether the screen is wide enough for the Sala and the Quadro (OR0, D-PU4): narrower, the Sala is not offered and
 *  the Painel opens on the Lista. */
export function useWide(): boolean {
  const [wide, setWide] = useState(() => typeof window.matchMedia !== 'function' || window.matchMedia(WIDE).matches)
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const query = window.matchMedia(WIDE)
    const changed = () => setWide(query.matches)
    query.addEventListener('change', changed)
    return () => query.removeEventListener('change', changed)
  }, [])
  return wide
}
