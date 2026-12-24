// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { replacePage } from '../services/navigation'
import { ToastProvider } from '../ui/ToastContext'

vi.mock('../services/navigation', () => ({ reloadPage: vi.fn(), replacePage: vi.fn() }))

const session = (operator: boolean) => ({ user: { id: 1, email: 'op@kognita.test', platform_operator: operator },
  tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] })
const MINE = [
  { id: 3, display_name: 'Escritório Modelo', current: true, roles: ['tenant_admin'], sandbox: false },
  { id: 4, display_name: 'Sandbox', current: false, roles: [], sandbox: true },
]
const platformTenant = (id: number, name: string, status: string) =>
  ({ id, key: name.toLowerCase(), name, status, domain: null, created_at: '2026-12-01T12:00:00+00:00' })
const ALL = [platformTenant(3, 'Escritório Modelo', 'active'), platformTenant(5, 'Volume', 'active'),
  platformTenant(6, 'Parado', 'suspended'), platformTenant(7, 'Antigo', 'retired')]

type Call = { method: string; path: string; body: unknown }

function stubServer({ operator = false, tenantsStatus = 200 } = {}) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(200, session(operator))
    if (path === '/api/v1/auth/tenants') return json(tenantsStatus, { data: MINE })
    if (path === '/api/v1/auth/tenant') return json(200, session(operator))
    if (path === '/api/v1/platform/tenants' && method === 'GET') return json(200, { data: ALL })
    if (path.endsWith('/status')) return json(200, { data: ALL[2] })
    if (path === '/api/v1/platform/tenants' && method === 'POST') return json(201, { data: ALL[1] })
    return json(200, { data: [] })
  }))
  return calls
}

function renderOffices() {
  window.history.replaceState(null, '', '/offices')
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.mocked(replacePage).mockClear(); window.history.replaceState(null, '', '/') })

describe('offices page (roadmap TS2 and TS3)', () => {
  it('lists a member\'s offices with their roles, opens another through the switch and asks nothing of the console', async () => {
    const calls = stubServer()
    renderOffices()
    const mine = within(await screen.findByRole('list', { name: 'Meus escritórios' }))
    expect(mine.getByText('Administrador do escritório')).toBeTruthy()
    expect(mine.getByText('Sem papel ainda')).toBeTruthy()
    expect(screen.queryByRole('list', { name: 'Outros escritórios' })).toBeNull()
    expect(screen.queryByRole('button', { name: /^Administrar/ })).toBeNull()
    expect(calls.some(call => call.path.startsWith('/api/v1/platform'))).toBe(false)

    fireEvent.click(mine.getByRole('button', { name: 'Abrir Sandbox' }))
    await waitFor(() => expect(replacePage).toHaveBeenCalledWith('/'))
    expect(calls.find(call => call.path === '/api/v1/auth/tenant')?.body).toEqual({ tenant_id: 4 })
  })

  it('opens the current office without switching', async () => {
    const calls = stubServer()
    renderOffices()
    fireEvent.click(await screen.findByRole('button', { name: 'Abrir Escritório Modelo' }))
    await waitFor(() => expect(window.location.pathname).toBe('/'))
    expect(calls.some(call => call.path === '/api/v1/auth/tenant')).toBe(false)
  })

  it('shows an operator the other offices, without opening them, and resumes a suspended one after confirming', async () => {
    const calls = stubServer({ operator: true })
    renderOffices()
    const others = within(await screen.findByRole('list', { name: 'Outros escritórios' }))
    expect(others.getByText('Volume')).toBeTruthy()
    expect(others.queryByText('Antigo')).toBeNull()  // retired (D-TS3)
    expect(others.queryByText('Escritório Modelo')).toBeNull()  // a membership: under Meus escritórios
    expect(others.queryByRole('button', { name: /^Abrir/ })).toBeNull()

    fireEvent.keyDown(others.getByRole('button', { name: 'Administrar Parado' }), { key: 'Enter' })
    expect(screen.queryByRole('menuitem', { name: 'Instalações' })).toBeNull()  // only for an active office
    fireEvent.click(screen.getByRole('menuitem', { name: 'Reativar' }))
    const dialog = within(await screen.findByRole('dialog'))
    fireEvent.click(dialog.getByRole('button', { name: 'Reativar' }))
    await waitFor(() => expect(calls.filter(call => call.method !== 'GET')).toEqual([
      { method: 'PUT', path: '/api/v1/platform/tenants/6/status', body: { status: 'active' } }]))
  })

  it('opens the installations of an office from its menu, and says why the current one cannot be suspended', async () => {
    stubServer({ operator: true })
    renderOffices()
    const mine = within(await screen.findByRole('list', { name: 'Meus escritórios' }))
    expect(mine.getByText('Sandbox da plataforma')).toBeTruthy()
    fireEvent.keyDown(mine.getByRole('button', { name: 'Administrar Escritório Modelo' }), { key: 'Enter' })
    const suspend = screen.getByRole('menuitem', { name: /^Suspender Você está neste escritório agora/ })
    expect(suspend.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(screen.getByRole('menuitem', { name: 'Instalações' }))
    await waitFor(() => expect(window.location.search).toBe('?tab=installations&tenant=3'))
  })

  it('shows the retired offices only when asked, with no actions', async () => {
    stubServer({ operator: true })
    renderOffices()
    await screen.findByRole('list', { name: 'Outros escritórios' })
    fireEvent.click(screen.getByRole('switch', { name: 'Mostrar encerrados' }))
    const others = within(screen.getByRole('list', { name: 'Outros escritórios' }))
    expect(others.getByText('Antigo')).toBeTruthy()
    expect(others.queryByRole('button', { name: 'Administrar Antigo' })).toBeNull()
  })

  it('creates an office from its dialog and leads to the console\'s global parts (roadmap PH2)', async () => {
    const calls = stubServer({ operator: true })
    renderOffices()
    const platform = within(await screen.findByRole('list', { name: 'Plataforma' }))
    expect(platform.getByRole('link', { name: /^Operadores/ }).getAttribute('href')).toBe('/platform?tab=operators')
    expect(platform.getByRole('link', { name: /^Modelos/ }).getAttribute('href')).toBe('/platform')

    fireEvent.click(screen.getByRole('button', { name: 'Novo escritório' }))
    const dialog = within(await screen.findByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('Nome'), { target: { value: 'Novo' } })
    fireEvent.change(dialog.getByLabelText('Chave (letras minúsculas, números e hífen)'), { target: { value: 'Novo' } })
    fireEvent.change(dialog.getByLabelText('Domínio do Google Workspace'), { target: { value: 'novo.test' } })
    fireEvent.change(dialog.getByLabelText('E-mail do primeiro administrador'), { target: { value: 'socia@novo.test' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Criar escritório' }))
    await waitFor(() => expect(calls.filter(call => call.method === 'POST')).toEqual([{ method: 'POST', path: '/api/v1/platform/tenants',
      body: { key: 'novo', name: 'Novo', domain: 'novo.test', admin_email: 'socia@novo.test' } }]))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('says so when the offices cannot be read, and reads them again', async () => {
    const calls = stubServer({ tenantsStatus: 500 })
    renderOffices()
    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Não foi possível ler os escritórios.')
    const reads = () => calls.filter(call => call.path === '/api/v1/auth/tenants').length  // the header reads it too
    const before = reads()
    fireEvent.click(within(alert).getByRole('button', { name: 'Tentar de novo' }))
    await waitFor(() => expect(reads()).toBe(before + 1))
  })
})
