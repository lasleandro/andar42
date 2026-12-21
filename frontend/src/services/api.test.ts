// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiFetch } from './api'

function sentRequest(fetchMock: ReturnType<typeof vi.fn>): RequestInit & { headers: Headers } {
  return fetchMock.mock.calls[0][1]
}

describe('apiFetch', () => {
  let fetchMock: ReturnType<typeof vi.fn>
  beforeEach(() => {
    fetchMock = vi.fn(async () => new Response('{}'))
    vi.stubGlobal('fetch', fetchMock)
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    document.cookie = 'csrf_token=; Max-Age=0; Path=/'
  })

  it('sends the session cookies and the CSRF token on a write', async () => {
    document.cookie = 'csrf_token=token-123; Path=/'
    await apiFetch('/api/cases', { method: 'POST', body: '{}' })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/cases')
    expect(sentRequest(fetchMock).credentials).toBe('include')
    expect(sentRequest(fetchMock).headers.get('X-CSRF-Token')).toBe('token-123')
  })

  it('sends no CSRF token on a GET', async () => {
    document.cookie = 'csrf_token=token-123; Path=/'
    await apiFetch('/api/cases')
    expect(sentRequest(fetchMock).credentials).toBe('include')
    expect(sentRequest(fetchMock).headers.has('X-CSRF-Token')).toBe(false)
  })

  it('sends no CSRF header on a write when the cookie is absent', async () => {
    await apiFetch('/api/cases', { method: 'DELETE' })
    expect(sentRequest(fetchMock).headers.has('X-CSRF-Token')).toBe(false)
  })
})
