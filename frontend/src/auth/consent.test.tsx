// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

const SESSION = { user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }

const SETUP = { mcp_url: 'https://api.test/mcp/', authorization_url: 'https://api.test/authorize', token_url: 'https://api.test/token', scopes: 'andar42:read' }
const TOOL = { family: 'my_work', action: 'assistant.work', roles: ['operator', 'tenant_admin'], read_only: true, enabled: true }

function stubServer(allowed: boolean, builder = false) {
  const writes: { path: string; method: string; body: unknown }[] = []
  let tools = [{ ...TOOL, name: 'list_my_tasks', description: 'Your open tasks.' }, { ...TOOL, name: 'get_case', description: 'One case.' }]
  let assistants = [
    { key: 'claude-ai', name: 'Claude', kind: 'platform', allowed, people: [{ user_id: 9, name: 'Bruno', connected_at: '2026-12-20T10:00:00+00:00' }], open_url: 'https://claude.ai/settings/connectors' },
    { key: 'gemini-enterprise', name: 'Gemini Enterprise', kind: 'office', allowed: false, people: [], open_url: 'https://docs.test/gemini', office_clients: [] },
  ]
  let apps = [{ tenant_id: 3, tenant: 'Escritório Modelo', connection_id: 'f'.repeat(32), client_name: 'Claude', connected_at: '2026-12-20T10:00:00+00:00' }]
  const screenOf = () => ({ policy: { mode: 'allowlist', egress_acknowledged_at: null }, assistants, setup: SETUP,
    tools: { enabled: tools.filter(t => t.enabled).length, total: tools.length } })
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    const method = init.method ?? 'GET'
    if (method !== 'GET') {
      const body = init.body ? JSON.parse(init.body as string) : null
      writes.push({ path, method, body })
      if (path.startsWith('/api/v1/oauth/connected-apps/')) { apps = []; return new Response(null, { status: 204 }) }
      if (path.startsWith('/api/v1/mcp-tools/')) {
        tools = tools.map(t => path.endsWith(t.name) ? { ...t, enabled: body.enabled } : t)
        return json({ data: tools })
      }
      if (path.startsWith('/api/v1/ai-clients/')) {
        assistants = assistants.map(a => path.endsWith(a.key) ? { ...a, allowed: body.allowed } : a)
        return json({ data: screenOf() })
      }
      return json({ data: { redirect_to: 'http://127.0.0.1:7777/cb?code=c1&state=s1' } })
    }
    if (path === '/api/v1/auth/session') return json(SESSION)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/oauth/requests/r1') return json({ data: { client_name: 'Gemini CLI', scopes: [builder ? 'andar42:build' : 'andar42:read'], tenant: 'Escritório Modelo', builder, allowed } })
    if (path === '/api/v1/ai-clients') return json({ data: screenOf() })
    if (path === '/api/v1/mcp-tools') return json({ data: tools })
    if (path === '/api/v1/oauth/connected-apps') return json({ data: apps })
    if (path === '/api/v1/oauth/chat-clients') return json({ data: { mcp_url: SETUP.mcp_url, clients: [{ client_id: 'claude-ai', client_name: 'Claude', kind: 'platform', open_url: 'https://claude.ai' }] } })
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
    expect(writes).toEqual([{ path: '/api/v1/oauth/requests/r1/decision', method: 'POST', body: { approve: true } }])
  })

  it('offers only to deny an assistant the office does not allow', async () => {
    stubServer(false)
    vi.spyOn(window, 'location', 'get').mockReturnValue({ ...window.location, search: '?request_id=r1', pathname: '/oauth/consent' })
    renderAt('/oauth/consent?request_id=r1')
    expect((await screen.findByRole('alert')).textContent).toContain('ainda não permite')
    expect(screen.queryByRole('button', { name: 'Permitir' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Recusar' })).toBeTruthy()
  })

  it('asks an operator to let an assistant draft templates, and says it publishes nothing (roadmap BM1)', async () => {
    stubServer(true, true)
    vi.spyOn(window, 'location', 'get').mockReturnValue({ ...window.location, search: '?request_id=r1', pathname: '/oauth/consent' })
    renderAt('/oauth/consent?request_id=r1')
    expect(await screen.findByRole('heading', { name: 'Permitir que Gemini CLI escreva rascunhos de templates?' })).toBeTruthy()
    expect(screen.getByText(/Não pode publicar, instalar/)).toBeTruthy()
    expect(screen.queryByText(/No escritório Escritório Modelo/)).toBeNull()
    expect(screen.getByRole('button', { name: 'Permitir' })).toBeTruthy()
  })

  it('lets the tenant admin allow an assistant once the egress is acknowledged', async () => {
    const writes = stubServer(false)
    renderAt('/settings/assistants')
    fireEvent.click(await screen.findByRole('switch', { name: 'Permitir Claude neste escritório' }))
    const confirm = await screen.findByRole('button', { name: 'Permitir' })
    expect((confirm as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(confirm)
    await waitFor(() => expect(writes).toEqual([{ path: '/api/v1/ai-clients/claude-ai', method: 'PUT', body: { allowed: true, acknowledge_egress: true } }]))
    expect((await screen.findByRole('switch', { name: 'Permitir Claude neste escritório' })).getAttribute('aria-checked')).toBe('true')
  })

  it('shows the assistant panel without tools, and the office-wide tools screen switches one off', async () => {
    const writes = stubServer(true)
    renderAt('/settings/assistants')
    expect(await screen.findByText('Ferramentas MCP: 2 de 2 ligadas, as mesmas para todos os assistentes.')).toBeTruthy()
    fireEvent.click((await screen.findAllByRole('button', { name: /Pessoas e configuração/ }))[0])
    expect(await screen.findByText('Bruno')).toBeTruthy()
    expect(screen.getByText('https://api.test/mcp/')).toBeTruthy()
    expect(screen.queryByRole('switch', { name: /get_case/ })).toBeNull()
    cleanup()

    renderAt('/settings/mcp-tools')
    expect(await screen.findByRole('heading', { name: 'O trabalho da pessoa' })).toBeTruthy()
    expect(screen.getAllByText('Quem usa: Consultar o próprio trabalho pelo assistente de IA (Operador, Administrador do escritório)')).toHaveLength(2)
    expect(screen.getByText('2 de 2 ferramentas ligadas')).toBeTruthy()
    fireEvent.click(screen.getByRole('switch', { name: 'Ligar get_case para todos os assistentes' }))
    await waitFor(() => expect(writes).toEqual([{ path: '/api/v1/mcp-tools/get_case', method: 'PUT', body: { enabled: false } }]))
    await waitFor(() => expect(screen.getByRole('switch', { name: 'Ligar get_case para todos os assistentes' }).getAttribute('aria-checked')).toBe('false'))
    expect(screen.getByText('1 de 2 ferramentas ligadas')).toBeTruthy()
  })

  it('signs a signed-out person in and back to the same request', async () => {
    stubServer(true)
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({}), { status: 401 })))
    vi.spyOn(window, 'location', 'get').mockReturnValue({ ...window.location, search: '?request_id=r1', pathname: '/oauth/consent' })
    renderAt('/oauth/consent?request_id=r1')
    const links = await screen.findAllByRole('link', { name: 'Entrar com Google' })
    expect(links.map(link => link.getAttribute('href'))).toContain('/api/v1/auth/google/start?return_to=%2Foauth%2Fconsent%3Frequest_id%3Dr1')
  })

  it('lists the assistants connected under the person and disconnects one', async () => {
    const writes = stubServer(true)
    renderAt('/panel')
    fireEvent.keyDown(await screen.findByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Assistentes conectados' }))
    expect(await screen.findByText('Escritório Modelo · desde 20/12/2026')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Desconectar' }))
    await waitFor(() => expect(writes).toEqual([{ path: `/api/v1/oauth/connected-apps/3/${'f'.repeat(32)}`, method: 'DELETE', body: null }]))
    expect(await screen.findByText('Nenhum assistente conectado com a sua conta.')).toBeTruthy()
  })
})
