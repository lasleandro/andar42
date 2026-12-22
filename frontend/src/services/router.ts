import { useSyncExternalStore, type MouseEvent } from 'react'

/** Fired when the app opens another of its pages without loading the document again. */
const OPENED = 'andar42:page-opened'

function subscribe(changed: () => void): () => void {
  window.addEventListener(OPENED, changed)
  window.addEventListener('popstate', changed)
  return () => {
    window.removeEventListener(OPENED, changed)
    window.removeEventListener('popstate', changed)
  }
}

/** The current page's path, read again when the app opens another page or the person goes back or forward. */
export function usePath(): string {
  return useSyncExternalStore(subscribe, () => window.location.pathname)
}

/** Opens another page of the app in this document: the header and the session stay, so nothing blinks. */
export function openPage(href: string): void {
  window.history.pushState(null, '', href)
  window.scrollTo(0, 0)
  window.dispatchEvent(new Event(OPENED))
}

/** A link's click, followed in this document. A new tab or window, another site or the same page loads as usual. */
export function followLink(event: MouseEvent<HTMLAnchorElement>): void {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  const url = new URL(event.currentTarget.href)
  if (url.origin !== window.location.origin || url.pathname === window.location.pathname) return
  event.preventDefault()
  openPage(`${url.pathname}${url.search}`)
}
