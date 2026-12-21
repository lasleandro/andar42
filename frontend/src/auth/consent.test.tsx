// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

const SESSION = { user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }

function stubServer(allowed: boolean) {
  const writes: { path: string; body: unknown }[] = []
  let clients = [{ client_id: 'gemini-cli', client_name: 'Gemini CLI', allowed }]
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    if ((init.method ?? 'GET') !== 'GET') {
      const body = JSON.parse(init.body as string)
      writes.push({ path, body })
      if (path.startsWith('/api/v1/ai-clients/')) {
        clients = clients.map(c => ({ ...c, allowed: body.allowed }))
        return json({ data: clients })
      }
      return json({ data: { redirect_to: 'http://127.0.0.1:7777/cb?code=c1&state=s1' } })
    }
    if (path === '/api/v1/auth/session') return json(SESSION)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/oauth/requests/r1') return json({ data: { client_name: 'Gemini CLI', scopes: ['andar42:read'], tenant: 'Escritório Modelo', allowed } })
    if (path === '/api/v1/ai-clients') return json({ data: clients })
    if (path === '/api/v1/projects') return json({ data: [] })
    if (path === '/api/v1/members') return json({ data: [] })
    return json({}, 404)
  }))
  return writes
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks(); window.history.replaceState(null, '', '/') })

describe('AI assistant', () => {
  it('asks the person, then sends the browser back to the assistant with the answer', async () => {
    const writes = stubServer(true)
    const assign = vi.fn()
    vi.spyOn(window, 'location', 'get').mockReturnValue({ ...window.location, search: '?request_id=r1', pathname: '/oauth/consent', assign })
    renderAt('/oauth/consent?request_id=r1')

    expect(await screen.findByRole('heading', { name: 'Permitir que Gemini CLI leia o seu trabalho?' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Permitir' }))
    await waitFor(() => expect(assign).toHaveBeenCalledWith('http://127.0.0.1:7777/cb?code=c1&state=s1'))
    expect(writes).toEqual([{ path: '/api/v1/oauth/requests/r1/decision', body: { approve: true } }])
  })

  it('offers only to deny an assistant the office does not allow', async () => {
    stubServer(false)
    vi.spyOn(window, 'location', 'get').mockReturnValue({ ...window.location, search: '?request_id=r1', pathname: '/oauth/consent' })
    renderAt('/oauth/consent?request_id=r1')
    expect((await screen.findByRole('alert')).textContent).toContain('ainda não permite')
    expect(screen.queryByRole('button', { name: 'Permitir' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Recusar' })).toBeTruthy()
  })

  it('lets the tenant admin allow an assistant', async () => {
    const writes = stubServer(false)
    renderAt('/settings/assistants')
    fireEvent.click(await screen.findByRole('tab', { name: 'Assistentes de IA' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Permitir' }))
    await waitFor(() => expect(writes).toEqual([{ path: '/api/v1/ai-clients/gemini-cli', body: { allowed: true } }]))
    expect(await screen.findByRole('button', { name: 'Retirar a permissão' })).toBeTruthy()
  })
})
