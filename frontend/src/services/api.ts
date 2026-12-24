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

/** The outcome of a write: ok, or the API's error code (`NETWORK` when there was no answer), with the field at fault
 * when the API names one. */
export type WriteResult<T = null> = { ok: true; data: T } | { ok: false; code: string; field?: string }

/** A new idempotency key. A form keeps one until its creation succeeds, so a retry cannot create twice. */
export function newIdempotencyKey(): string {
  return crypto.randomUUID()
}

/** The `data` of a GET answer; throws when the answer is not a success. */
export async function readData<T>(path: string): Promise<T> {
  const response = await apiFetch(path)
  if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`)
  return (await response.json() as { data: T }).data
}

/** A JSON write: its `data`, or the API's error code. */
export async function writeJson<T>(path: string, method: string, body?: unknown, idempotencyKey?: string): Promise<WriteResult<T>> {
  const headers: Record<string, string> = body === undefined ? {} : { 'Content-Type': 'application/json' }
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey
  try {
    const response = await apiFetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
    if (response.status === 204) return { ok: true, data: null as T }
    const payload = await response.json().catch(() => null) as { data?: T; detail?: { code?: string; field?: string | null } } | null
    if (response.ok) return { ok: true, data: payload?.data as T }
    return { ok: false, code: payload?.detail?.code ?? 'INTERNAL_ERROR', ...(payload?.detail?.field ? { field: payload.detail.field } : {}) }
  } catch {
    return { ok: false, code: 'NETWORK' }
  }
}
