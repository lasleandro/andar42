// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import App from './App'
import { LocaleProvider } from './locale'
import { ToastProvider } from './ui/ToastContext'

/** Answers the readiness probe with `body`; every other request (the session) as signed out. */
function answerHealth(status: number, body: unknown) {
  const fetchMock = vi.fn(async (path: string) => path === '/health/ready'
    ? new Response(JSON.stringify(body), { status })
    : new Response(JSON.stringify({ detail: { code: 'AUTH_REQUIRED' } }), { status: 401 }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderApp() {
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('application shell', () => {
  it('renders in Brazilian Portuguese by default', async () => {
    answerHealth(200, { status: 'ready' })
    renderApp()
    expect(await screen.findByRole('heading', { level: 1, name: 'Andar 42' })).toBeTruthy()
    expect(screen.getByRole('banner').textContent).toContain('Início')
    expect(screen.getByRole('combobox', { name: 'Idioma da interface' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Status da plataforma' })).toBeTruthy()
    expect(await screen.findByText('Pronta')).toBeTruthy()
    expect(document.documentElement.lang).toBe('pt-BR')
  })

  it('renders in English when that is the saved language', async () => {
    window.localStorage.setItem('andar42.ui.locale', 'en-US')
    answerHealth(200, { status: 'ready' })
    renderApp()
    expect(await screen.findByRole('heading', { level: 1, name: 'Andar 42' })).toBeTruthy()
    expect(screen.getByRole('banner').textContent).toContain('Home')
    expect(screen.getByRole('combobox', { name: 'Interface language' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Platform status' })).toBeTruthy()
    expect(await screen.findByText('Ready')).toBeTruthy()
    expect(document.documentElement.lang).toBe('en-US')
  })

  it('changes the visible text when the language is switched, and remembers the choice', async () => {
    answerHealth(200, { status: 'ready' })
    renderApp()
    expect(await screen.findByText('A plataforma está pronta para uso.')).toBeTruthy()
    fireEvent.change(screen.getByRole('combobox', { name: 'Idioma da interface' }), { target: { value: 'en-US' } })
    expect(screen.getByText('The platform is ready to use.')).toBeTruthy()
    expect(screen.getByText('Workflow automation for your team.')).toBeTruthy()
    expect(screen.queryByText('Status da plataforma')).toBeNull()
    expect(window.localStorage.getItem('andar42.ui.locale')).toBe('en-US')
    fireEvent.change(screen.getByRole('combobox', { name: 'Interface language' }), { target: { value: 'pt-BR' } })
    expect(screen.getByText('Automação de fluxos de trabalho para a sua equipe.')).toBeTruthy()
  })
})

describe('platform status card', () => {
  it('asks the readiness endpoint once and shows that the platform is ready', async () => {
    const fetchMock = answerHealth(200, { status: 'ready' })
    renderApp()
    expect(await screen.findByText('Verificando…')).toBeTruthy()
    expect(await screen.findByText('Pronta')).toBeTruthy()
    expect(screen.getByText('A plataforma está pronta para uso.')).toBeTruthy()
    const healthCalls = fetchMock.mock.calls.filter(([path]) => path === '/health/ready')
    expect(healthCalls).toEqual([['/health/ready', expect.objectContaining({ credentials: 'include' })]])
  })

  it.each([
    ['database_unavailable', 'O banco de dados não está respondendo.', 'The database is not responding.'],
    ['schema_not_current', 'O banco de dados ainda não foi atualizado para esta versão.', 'The database has not been updated to this version yet.'],
    ['disk_full', 'O servidor informou um motivo não reconhecido (disk_full).', 'The server reported an unrecognized reason (disk_full).'],
  ])('shows unavailable with the reason %s as translated text', async (reason, portuguese, english) => {
    answerHealth(503, { status: 'unavailable', reason })
    renderApp()
    expect(await screen.findByText('Indisponível')).toBeTruthy()
    expect(screen.getByText(portuguese)).toBeTruthy()
    fireEvent.change(screen.getByRole('combobox', { name: 'Idioma da interface' }), { target: { value: 'en-US' } })
    expect(screen.getByText('Unavailable')).toBeTruthy()
    expect(screen.getByText(english)).toBeTruthy()
  })

  it('shows unavailable when the server does not answer', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    renderApp()
    expect(await screen.findByText('Indisponível')).toBeTruthy()
    expect(screen.getByText('Não foi possível obter resposta do servidor.')).toBeTruthy()
  })
})
