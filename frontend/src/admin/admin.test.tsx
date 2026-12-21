// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

const ADMIN = { user: { id: 1, email: 'socia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }
const MEMBERS = [
  { id: 10, user_id: 1, email: 'socia@escritorio.test', status: 'active', is_me: true, grants: [
    { id: 100, role: 'tenant_admin', project_id: null, carteira_id: null, function_key: null }] },
  { id: 11, user_id: 2, email: 'bia@escritorio.test', status: 'active', is_me: false, grants: [] },
]
const PROJECTS = [{ id: 5, project_key: 'oficios', name: 'Ofícios', template_key: 'oficios', carteiras: [{ id: 7, project_id: 5, name: 'Trabalhista' }] }]

type Call = { method: string; path: string; body: unknown; headers: Headers }

/** A server for the administration page. `writes` answers writes by "METHOD path" (default 201 with an empty body). */
function stubServer(session: unknown = ADMIN, writes: Record<string, () => Response> = {}) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined, headers: new Headers(init.headers) })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (method !== 'GET') return writes[`${method} ${path}`]?.() ?? json(201, { data: {} })
    if (path === '/api/v1/auth/session') return session ? json(200, session) : json(401, {})
    if (path === '/api/v1/auth/tenants') return json(200, { data: [] })
    if (path === '/api/v1/members') return json(200, { data: MEMBERS })
    if (path === '/api/v1/projects') return json(200, { data: PROJECTS })
    if (path === '/api/v1/projects/templates') return json(200, { data: [{ key: 'oficios', version: '1', name: 'Ofícios e controladoria' }] })
    if (path === '/api/v1/invitations') return json(200, { data: [{ id: 20, email: 'caio@escritorio.test', status: 'pending',
      expires_at: '2027-01-04T12:00:00+00:00', grants: [{ role: 'operator', project_id: 5, carteira_id: 7, function_key: 'controladoria' }] }] })
    return json(200, { status: 'ready' })
  }))
  return calls
}

function renderAdmin() {
  window.history.replaceState(null, '', '/admin')
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const writes = (calls: Call[]) => calls.filter(call => call.method !== 'GET')

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('administration access', () => {
  it('tells a member who is not an administrator that the page is not for them', async () => {
    stubServer({ ...ADMIN, roles: [] })
    renderAdmin()
    expect((await screen.findByRole('alert')).textContent).toBe('Esta página é só para administradores do escritório.')
    expect(screen.queryByRole('link', { name: 'Administração' })).toBeNull()
  })

  it('links administrators to the page from the header', async () => {
    stubServer()
    renderAdmin()
    expect((await screen.findByRole('link', { name: 'Administração' })).getAttribute('href')).toBe('/admin')
  })
})

describe('members', () => {
  it('lists members with their roles and deactivates another member', async () => {
    const calls = stubServer()
    renderAdmin()
    expect(await screen.findByText('Administrador do escritório')).toBeTruthy()
    expect(screen.getByText('Sem papéis')).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Acesso de socia@escritorio.test' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Acesso de bia@escritorio.test' }))
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'PATCH', path: '/api/v1/members/11', body: { status: 'inactive' } })]))
    expect(writes(calls)[0].headers.get('X-CSRF-Token')).toBe('abc123')
  })

  it('gives a member an operator role on a project, with an idempotency key', async () => {
    const calls = stubServer()
    renderAdmin()
    fireEvent.click(await screen.findByRole('button', { name: 'Adicionar papel a bia@escritorio.test' }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.change(within(dialog).getByRole('combobox', { name: 'Papel' }), { target: { value: 'operator' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    const [call] = writes(calls)
    expect(call).toMatchObject({ method: 'POST', path: '/api/v1/members/11/grants',
      body: { role: 'operator', project_id: 5, carteira_id: null, function_key: 'controladoria' } })
    expect(call.headers.get('Idempotency-Key')).toMatch(/^[0-9a-f-]{36}$/)
  })

  it('explains a refused change', async () => {
    stubServer(ADMIN, { 'DELETE /api/v1/access-grants/100': () => new Response(JSON.stringify({ detail: { code: 'CONFLICT' } }), { status: 409 }) })
    renderAdmin()
    fireEvent.click(await screen.findByRole('button', { name: 'Remover o papel Administrador do escritório' }))
    expect(await screen.findByText('Não foi possível: já existe, ou a mudança deixaria o escritório sem administrador.')).toBeTruthy()
  })
})

describe('invitations', () => {
  it('lists pending invitations with their roles and revokes one', async () => {
    const calls = stubServer()
    renderAdmin()
    fireEvent.click(await screen.findByRole('tab', { name: 'Convites' }))
    expect(await screen.findByText(/Operador · Ofícios \/ Trabalhista · controladoria/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Revogar o convite de caio@escritorio.test' }))
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'DELETE', path: '/api/v1/invitations/20' })]))
  })

  it('retries a failed invitation with the same idempotency key', async () => {
    let attempts = 0
    const calls = stubServer(ADMIN, { 'POST /api/v1/invitations': () => {
      attempts += 1
      if (attempts === 1) throw new TypeError('Failed to fetch')
      return new Response(JSON.stringify({ data: {} }), { status: 201 })
    } })
    renderAdmin()
    fireEvent.click(await screen.findByRole('tab', { name: 'Convites' }))
    fireEvent.change(await screen.findByLabelText('E-mail da conta Google'), { target: { value: 'dani@escritorio.test' } })
    const submit = screen.getByRole('button', { name: 'Convidar' })
    fireEvent.click(submit)
    expect(await screen.findByText('Não foi possível salvar. Tente de novo.')).toBeTruthy()
    fireEvent.click(submit)
    await waitFor(() => expect(writes(calls)).toHaveLength(2))
    const [first, retry] = writes(calls)
    expect(first.body).toEqual({ email: 'dani@escritorio.test', grants: [{ role: 'tenant_admin', project_id: null, carteira_id: null, function_key: null }] })
    expect(retry.headers.get('Idempotency-Key')).toBe(first.headers.get('Idempotency-Key'))
  })
})

describe('projects', () => {
  it('creates a project from the template and a carteira in it', async () => {
    const calls = stubServer()
    renderAdmin()
    fireEvent.click(await screen.findByRole('tab', { name: 'Projetos' }))
    await screen.findByRole('option', { name: 'Ofícios e controladoria' })
    fireEvent.change(screen.getByLabelText('Nome'), { target: { value: 'Ofícios 2027' } })
    fireEvent.change(screen.getByLabelText('Identificador (letras minúsculas, números e hífen)'), { target: { value: 'oficios-2027' } })
    fireEvent.click(screen.getByRole('button', { name: 'Novo projeto' }))
    fireEvent.change(screen.getByLabelText('Nome da carteira'), { target: { value: 'Cível' } })
    fireEvent.click(screen.getByRole('button', { name: 'Nova carteira em Ofícios' }))
    await waitFor(() => expect(writes(calls).map(call => [call.path, call.body])).toEqual([
      ['/api/v1/projects', { template_key: 'oficios', project_key: 'oficios-2027', name: 'Ofícios 2027' }],
      ['/api/v1/projects/5/carteiras', { name: 'Cível' }],
    ]))
  })
})
