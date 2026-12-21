function csrfToken(): string | undefined {
  return document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/)?.[1]
}

/** Call the Andar 42 API with the session cookies; writes carry the CSRF token of the `csrf_token` cookie. */
export function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  const token = (init.method ?? 'GET').toUpperCase() === 'GET' ? undefined : csrfToken()
  if (token) headers.set('X-CSRF-Token', decodeURIComponent(token))
  return fetch(path, { ...init, headers, credentials: 'include' })
}
