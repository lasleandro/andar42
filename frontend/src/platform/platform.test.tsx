// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

const KOGNITA = { id: 1, display_name: 'Kognita' }
const session = (operator: boolean, tenant = KOGNITA) => ({ user: { id: 1, email: 'op@kognita.test', platform_operator: operator },
  tenant, roles: [] })
const TENANTS = [
  { id: 1, key: 'kognita', name: 'Kognita', status: 'active', domain: 'kognita.test', created_at: '2026-12-01T12:00:00+00:00' },
  { id: 3, key: 'escritorio', name: 'Escritório Modelo', status: 'active', domain: 'escritorio.test', created_at: '2026-12-21T12:00:00+00:00' },
]
const EVENTS = [{ id: 9, action: 'tenant.created', actor_email: 'op@kognita.test', tenant: 'Escritório Modelo', details: {},
  client_address: '10.0.0.1', created_at: '2026-12-21T12:00:00+00:00' }]

const OPERATORS = [{ user_id: 1, email: 'op@kognita.test' }, { user_id: 2, email: 'ana@kognita.test' }]

type Call = { method: string; path: string; body: unknown }

function stubServer(operator = true, tenant = KOGNITA) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(200, session(operator, tenant))
    if (path === '/api/v1/platform/tenants' && method === 'GET') return json(200, { data: TENANTS })
    if (path === '/api/v1/platform/events') return json(200, { data: EVENTS, next_cursor: null })
    if (path === '/api/v1/platform/operators' && method === 'GET') return json(200, { data: OPERATORS })
    if (path.startsWith('/api/v1/platform/operators/')) return new Response(null, { status: 204 })
    if (method !== 'GET') return json(path.endsWith('/tenants') ? 201 : 200, { data: TENANTS[1] })
    return json(200, { data: [] })
  }))
  return calls
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('platform console (FC7 step 0)', () => {
  it('opens on the templates, keeps the offices out (roadmap PH2) and shows its own trail', async () => {
    stubServer()
    renderAt('/platform')
    expect(await screen.findByRole('tab', { name: 'Modelos', selected: true })).toBeTruthy()
    expect(screen.queryByRole('tab', { name: 'Escritórios' })).toBeNull()
    fireEvent.mouseDown(screen.getByRole('tab', { name: 'Trilha' }), { button: 0 })
    expect(within(await screen.findByRole('list', { name: 'Trilha do console' })).getByText('Escritório criado: Escritório Modelo')).toBeTruthy()
    expect(window.location.search).toBe('?tab=trail')
    fireEvent.keyDown(screen.getByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
    expect(screen.getByRole('menuitem', { name: 'Configuração da plataforma' }).getAttribute('href')).toBe('/platform')
  })

  it('lists the platform roles, adds an operator by e-mail and removes another, never oneself', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=operators')
    expect(await screen.findByRole('tab', { name: 'Operadores', selected: true })).toBeTruthy()
    const list = within(await screen.findByRole('list', { name: 'Operadores da plataforma' }))
    expect(await list.findByText('ana@kognita.test')).toBeTruthy()
    expect(list.queryByRole('button', { name: 'Remover op@kognita.test' })).toBeNull()
    fireEvent.click(list.getByRole('button', { name: 'Remover ana@kognita.test' }))
    fireEvent.change(screen.getByLabelText('E-mail de quem já entrou no Andar 42'), { target: { value: 'bia@kognita.test' } })
    fireEvent.click(screen.getByRole('button', { name: 'Incluir operador' }))
    await waitFor(() => expect(calls.filter(c => c.method !== 'GET')).toEqual([
      { method: 'DELETE', path: '/api/v1/platform/operators/2', body: undefined },
      { method: 'PUT', path: '/api/v1/platform/operators', body: { email: 'bia@kognita.test' } }]))
  })

  it('shows an operator what the platform does in this office only, with no choice of office (roadmap PH3)', async () => {
    const calls = stubServer()
    renderAt('/platform/office')
    expect(await screen.findByRole('heading', { name: 'Plataforma neste escritório' })).toBeTruthy()
    await waitFor(() => expect(calls.some(c => c.path === '/api/v1/platform/tenants/1/projects')).toBe(true))
    expect(screen.queryByLabelText('Cliente')).toBeNull()
    expect(calls.some(c => c.path === '/api/v1/platform/tenants/3/projects')).toBe(false)
    expect(within(screen.getByRole('navigation', { name: 'Áreas' })).queryByRole('link', { name: 'Escritórios' })).toBeNull()  // a tenant's page
  })

  it('says the sandbox has no installations, and is not there for anyone who is not an operator', async () => {
    stubServer(true, { id: 8, display_name: 'Sandbox' })  // not in the console's list
    renderAt('/platform/office')
    expect(await screen.findByText(/Este é o sandbox da plataforma/)).toBeTruthy()
    cleanup()
    stubServer(false)
    renderAt('/platform/office')
    expect((await screen.findByRole('alert')).textContent).toBe('Página não encontrada.')
  })

  it('is not there for anyone who is not an operator', async () => {
    const calls = stubServer(false)
    renderAt('/platform')
    expect((await screen.findByRole('alert')).textContent).toBe('Página não encontrada.')
    fireEvent.keyDown(screen.getByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
    expect(screen.queryByRole('menuitem', { name: 'Configuração da plataforma' })).toBeNull()
    expect(calls.some(c => c.path.startsWith('/api/v1/platform'))).toBe(false)
  })
})
