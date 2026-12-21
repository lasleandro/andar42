/** Load the page again from the server: after a tenant switch, nothing read for the previous tenant may stay on screen. */
export function reloadPage(): void {
  window.location.reload()
}
