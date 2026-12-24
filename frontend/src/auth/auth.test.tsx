// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { reloadPage, replacePage } from '../services/navigation'

vi.mock('../services/navigation', () => ({ reloadPage: vi.fn(), replacePage: vi.fn() }))

const SESSION = { user: { id: 1, email: 'socia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }

function json(status: number, body: unknown = {}) {
  return new Response(status === 204 ? null : JSON.stringify(body), { status })
}

/** Opens the header's account menu, as a keyboard user does (Radix opens it on Enter). */
async function openAccountMenu() {
  fireEvent.keyDown(await screen.findByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
}

const TWO_OFFICES = [{ id: 3, display_name: 'Escritório Modelo', current: true }, { id: 4, display_name: 'Outro Escritório', current: false }]

/** A server where the session answers `session` (null: signed out), the office list `tenants`, sign-out
 * `logoutStatus` and the office switch `switchStatus`. */
function stubServer(session: unknown, logoutStatus = 204, tenants: unknown[] = [], switchStatus = 200, localStatus = 404) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/v1/auth/local') return init?.method === 'POST' ? json(localStatus === 404 ? 404 : localStatus) : json(localStatus === 404 ? 404 : 200, { enabled: true })
    if (path === '/api/v1/auth/session') return session ? json(200, session) : json(401)
    if (path === '/api/v1/auth/tenants') return json(200, { data: tenants })
    if (path === '/api/v1/auth/tenant') return json(switchStatus, SESSION)
    if (path === '/api/v1/auth/refresh') return json(401)
    if (path === '/api/v1/auth/logout') return json(logoutStatus)
    if (path === '/api/v1/office') return json(200, { data: [] })
    return json(200, { status: 'ready' })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderApp() {
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear(); window.history.replaceState(null, '', '/') })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.mocked(reloadPage).mockClear(); document.cookie = 'csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT' })

describe('session menu', () => {
  it('offers Google sign-in when no one is signed in', async () => {
    stubServer(null)
    renderApp()
    const link = await screen.findByRole('link', { name: 'Entrar com Google' })
    expect(link.getAttribute('href')).toBe('/api/v1/auth/google/start')
  })

  it('shows the office and the address of the signed-in person', async () => {
    stubServer(SESSION)
    renderApp()
    expect(await within(screen.getByRole('banner')).findByText('Escritório Modelo')).toBeTruthy()
    await openAccountMenu()
    expect(screen.getByRole('menuitem', { name: /socia@escritorio.test/ }).getAttribute('href')).toBe('/avatar')
    expect(screen.queryByRole('link', { name: 'Entrar com Google' })).toBeNull()
  })

  it('signs out with the CSRF token and offers sign-in again', async () => {
    document.cookie = 'csrf_token=abc123'
    const fetchMock = stubServer(SESSION)
    renderApp()
    await openAccountMenu()
    fireEvent.click(screen.getByRole('menuitem', { name: 'Sair' }))
    expect(await screen.findByRole('link', { name: 'Entrar com Google' })).toBeTruthy()
    const [, init] = fetchMock.mock.calls.find(([path]) => path === '/api/v1/auth/logout')!
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('abc123')
  })

  it('keeps the session and tells the person when sign-out fails', async () => {
    stubServer(SESSION, 500)
    renderApp()
    await openAccountMenu()
    fireEvent.click(screen.getByRole('menuitem', { name: 'Sair' }))
    expect(await screen.findByText('Não foi possível sair. Tente de novo.')).toBeTruthy()
    expect(within(screen.getByRole('banner')).getByText('Escritório Modelo')).toBeTruthy()
  })

  it('switches the interface language from the account menu', async () => {
    stubServer(SESSION)
    renderApp()
    await openAccountMenu()
    expect(screen.getByRole('menuitemradio', { name: 'Português (Brasil)' }).getAttribute('aria-checked')).toBe('true')
    fireEvent.click(screen.getByRole('menuitemradio', { name: 'Inglês (Estados Unidos)' }))
    expect(await screen.findByRole('button', { name: 'Account menu' })).toBeTruthy()
    expect(document.documentElement.lang).toBe('en-US')
  })
})

async function openOfficeMenu() {
  fireEvent.keyDown(await within(screen.getByRole('banner')).findByRole('button', { name: 'Escritório Modelo' }), { key: 'Enter' })
}

describe('office menu', () => {
  it.each([
    ['a member of two offices', { ...SESSION, roles: ['operator'] }, TWO_OFFICES, true],
    ['an operator with one office', { ...SESSION, roles: ['operator'], user: { ...SESSION.user, platform_operator: true } }, [TWO_OFFICES[0]], true],
    ['a member of one office who configures it', SESSION, [TWO_OFFICES[0]], false],
  ])('links to all the offices for %s only when they have several or operate the platform', async (_who, session, tenants, shown) => {
    stubServer(session, 204, tenants)
    renderApp()
    await openOfficeMenu()
    const link = screen.queryByRole('menuitem', { name: 'Ver todos os escritórios' })
    expect(link?.getAttribute('href') ?? null).toBe(shown ? '/offices' : null)
  })

  it('offers an administrator with one office only the office\'s settings', async () => {
    stubServer(SESSION, 204, [TWO_OFFICES[0]])
    renderApp()
    await openOfficeMenu()
    expect(screen.getByRole('menuitem', { name: 'Configuração do escritório' }).getAttribute('href')).toBe('/settings')
    expect(screen.queryByRole('menuitemradio')).toBeNull()
  })

  it('is only the office\'s name for a member with one office who does not configure it', async () => {
    stubServer({ ...SESSION, roles: ['operator'] }, 204, [TWO_OFFICES[0]])
    renderApp()
    expect(await within(screen.getByRole('banner')).findByText('Escritório Modelo')).toBeTruthy()
    expect(within(screen.getByRole('banner')).queryByRole('button', { name: 'Escritório Modelo' })).toBeNull()
  })

  it('switches office with the CSRF token and reloads the page', async () => {
    document.cookie = 'csrf_token=abc123'
    const fetchMock = stubServer(SESSION, 204, TWO_OFFICES)
    renderApp()
    await openOfficeMenu()
    fireEvent.click(await screen.findByRole('menuitemradio', { name: 'Outro Escritório' }))
    await waitFor(() => expect(reloadPage).toHaveBeenCalledTimes(1))
    const [, init] = fetchMock.mock.calls.find(([path]) => path === '/api/v1/auth/tenant')!
    expect(init?.body).toBe(JSON.stringify({ tenant_id: 4 }))
    expect(new Headers(init?.headers).get('X-CSRF-Token')).toBe('abc123')
  })

  it('stays and tells the person when the switch fails', async () => {
    stubServer(SESSION, 204, TWO_OFFICES, 403)
    renderApp()
    await openOfficeMenu()
    fireEvent.click(await screen.findByRole('menuitemradio', { name: 'Outro Escritório' }))
    expect(await screen.findByText('Não foi possível trocar de escritório. Tente de novo.')).toBeTruthy()
    expect(reloadPage).not.toHaveBeenCalled()
  })
})

describe('development administrator sign-in', () => {
  it('is offered only where the server enables it and no one is signed in', async () => {
    stubServer(SESSION, 204, [], 200, 204)
    renderApp()
    expect(await within(screen.getByRole('banner')).findByText('Escritório Modelo')).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Conta de administrador (desenvolvimento)' })).toBeNull()
  })

  it('signs in with the e-mail and password and opens the offices', async () => {
    const fetchMock = stubServer(null, 204, [], 200, 204)
    renderApp()
    fireEvent.change(await screen.findByLabelText('E-mail'), { target: { value: 'admin@andar42.local' } })
    fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'a-long-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
    await waitFor(() => expect(replacePage).toHaveBeenCalledWith('/offices'))
    const [, init] = fetchMock.mock.calls.find(([path, request]) => path === '/api/v1/auth/local' && request?.method === 'POST')!
    expect(JSON.parse(init!.body as string)).toEqual({ email: 'admin@andar42.local', password: 'a-long-password' })
  })

  it('says so when the password is wrong', async () => {
    stubServer(null, 204, [], 200, 401)
    renderApp()
    fireEvent.change(await screen.findByLabelText('E-mail'), { target: { value: 'admin@andar42.local' } })
    fireEvent.change(screen.getByLabelText('Senha'), { target: { value: 'wrong-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
    expect((await screen.findByRole('alert')).textContent).toBe('E-mail ou senha incorretos.')
    expect(reloadPage).not.toHaveBeenCalled()
  })
})

describe('sign-in notice', () => {
  it.each([
    ['not_invited', 'Sua conta Google ainda não foi convidada para este escritório. Peça um convite a um administrador.'],
    ['no_tenant', 'O domínio da sua conta Google não está cadastrado no Andar 42. Use a conta do seu escritório.'],
    ['something_else', 'Não foi possível concluir a entrada. Tente de novo.'],
  ])('explains the refusal %s and takes it out of the address', async (reason, text) => {
    window.history.replaceState(null, '', `/?signin=${reason}`)
    stubServer(null)
    renderApp()
    expect((await screen.findByRole('alert')).textContent).toContain(text)
    expect(window.location.search).toBe('')
    fireEvent.click(screen.getByRole('button', { name: 'Fechar aviso' }))
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  })
})
