/** Load the page again from the server: after a tenant switch, nothing read for the previous tenant may stay on screen. */
export function reloadPage(): void {
  window.location.reload()
}

/** Open another page of the app in place of this one (the back button skips this one). */
export function replacePage(path: string): void {
  window.location.replace(path)
}
