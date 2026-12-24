// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

const SESSION = { user: { id: 1, email: 'op@kognita.test', platform_operator: true }, tenant: { id: 1, display_name: 'Kognita' }, roles: [] }
const CLAUDE = { client_id: 'claude-ai', name: 'Claude', status: 'active', scopes: ['andar42:read'],
  redirect_uris: ['https://claude.ai/api/mcp/auth_callback'], reach: { offices: 3, connections: 12 }, created_at: '2026-12-22T12:00:00+00:00' }
const CODE = { client_id: 'claude-code', name: 'Claude Code', status: 'active', scopes: ['andar42:build'],
  redirect_uris: ['http://127.0.0.1:33418/callback'], reach: { offices: 0, connections: 0 }, created_at: '2026-12-24T12:00:00+00:00' }
const SETUP = { mcp_url: 'https://andar42.test/mcp/', builder_url: 'https://andar42.test/mcp-build/',
  authorization_url: 'https://andar42.test/authorize', token_url: 'https://andar42.test/token' }
const NOTICE = { id: 7, client_id: 'claude-ai', name: 'Claude', added: ['https://claude.com/cb'], removed: [], actor_email: 'ana@kognita.test',
  created_at: '2026-12-24T12:00:00+00:00' }

type Call = { method: string; path: string; body: unknown }
type Answer = { status: number; body: unknown }

/** The API, with the answer of each write given by `writes` (path to answer); a write not listed succeeds. */
function stubServer(writes: Record<string, Answer> = {}, notices: unknown[] = []) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(200, SESSION)
    if (path === '/api/v1/platform/ai-clients' && method === 'GET') return json(200, { data: { assistants: [CLAUDE, CODE], setup: SETUP } })
    if (path === '/api/v1/platform/ai-clients/notices') return json(200, { data: notices })
    if (method !== 'GET') {
      const answer = writes[path] ?? { status: 200, body: { data: CLAUDE } }
      return json(answer.status, answer.body)
    }
    return json(200, { data: [] })
  }))
  return calls
}

const writesOf = (calls: Call[]) => calls.filter(c => c.method !== 'GET')

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

async function assistants() {
  return within(await screen.findByRole('list', { name: 'Assistentes de IA' }))
}

beforeEach(() => {
  window.localStorage.clear()
  window.sessionStorage.clear()
  document.cookie = 'csrf_token=abc123'
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })  // the switches measure themselves
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('assistants on the platform console (roadmap CA)', () => {
  it('lists each assistant with its uses and reach, and marks a refused return address when registering', async () => {
    const calls = stubServer({ '/api/v1/platform/ai-clients': { status: 400, body: { detail: {
      code: 'VALIDATION_FAILED', message: 'Check the marked field.', field: 'redirect_uris.1' } } } })
    renderAt('/platform?tab=assistants')
    const list = await assistants()
    expect(await list.findByText('3 escritório(s) · 12 conexão(ões)')).toBeTruthy()
    expect(list.getByText('Construtor de templates')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Registrar assistente' }))
    const dialog = within(await screen.findByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('Nome'), { target: { value: 'Gemini CLI' } })
    fireEvent.change(dialog.getByLabelText('Client ID'), { target: { value: 'gemini-cli' } })
    fireEvent.change(dialog.getByLabelText('Endereços de retorno (um por linha)'),
      { target: { value: 'http://127.0.0.1:7777/cb\nhttp://example.com/cb' } })
    fireEvent.click(dialog.getByRole('switch', { name: 'Oferecido aos escritórios' }))
    fireEvent.click(dialog.getByRole('button', { name: 'Registrar' }))

    await waitFor(() => expect(dialog.getByLabelText('Endereços de retorno (um por linha)').getAttribute('aria-invalid')).toBe('true'))
    expect(writesOf(calls)).toEqual([{ method: 'POST', path: '/api/v1/platform/ai-clients', body: {
      client_id: 'gemini-cli', name: 'Gemini CLI', redirect_uris: ['http://127.0.0.1:7777/cb', 'http://example.com/cb'], scopes: ['andar42:read'] } }])
  })

  it('takes the offices use away only with the name typed, and disables an assistant in use the same way', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=assistants')
    fireEvent.click((await assistants()).getByRole('button', { name: 'Editar Claude' }))
    let dialog = within(await screen.findByRole('dialog'))
    fireEvent.click(dialog.getByRole('switch', { name: 'Oferecido aos escritórios' }))
    fireEvent.change(dialog.getByLabelText(/Digite Claude para confirmar/), { target: { value: 'Claude' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())

    fireEvent.click((await assistants()).getByRole('button', { name: 'Desativar Claude' }))
    dialog = within(await screen.findByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('Digite Claude para confirmar'), { target: { value: 'Claude' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Desativar' }))

    await waitFor(() => expect(writesOf(calls)).toEqual([
      { method: 'PUT', path: '/api/v1/platform/ai-clients/claude-ai', body: { name: 'Claude', scopes: [], confirm_name: 'Claude' } },
      { method: 'PUT', path: '/api/v1/platform/ai-clients/claude-ai/status', body: { status: 'disabled', confirm_name: 'Claude' } }]))
  })

  it('asks to sign in again before changing return addresses, then reopens the step with the addresses kept', async () => {
    const calls = stubServer({ '/api/v1/platform/ai-clients/claude-ai/redirect-uris': { status: 403, body: { detail: {
      code: 'RECENT_SIGN_IN_REQUIRED', message: 'Sign in again to continue.' } } } })
    renderAt('/platform?tab=assistants')
    fireEvent.click((await assistants()).getByRole('button', { name: 'Endereços de retorno de Claude' }))
    const dialog = within(await screen.findByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('Endereços de retorno (um por linha)'), { target: { value: 'https://claude.com/cb' } })
    expect(dialog.getByText('+ https://claude.com/cb')).toBeTruthy()
    fireEvent.change(dialog.getByLabelText('Digite Claude para confirmar'), { target: { value: 'Claude' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Alterar endereços de retorno' }))

    const link = await dialog.findByRole('link', { name: 'Entrar de novo com o Google' })
    expect(link.getAttribute('href')).toBe(`/api/v1/auth/google/start?return_to=${encodeURIComponent('/platform?tab=assistants&redirects=claude-ai')}`)
    expect(writesOf(calls)).toHaveLength(1)
    cleanup()

    stubServer()
    renderAt('/platform?tab=assistants&redirects=claude-ai')
    const back = within(await screen.findByRole('dialog'))
    expect((back.getByLabelText('Endereços de retorno (um por linha)') as HTMLTextAreaElement).value).toBe('https://claude.com/cb')
    expect(window.location.search).toBe('?tab=assistants')
  })

  it('shows every operator a recent change of return addresses, and the values to paste for each use', async () => {
    stubServer({}, [NOTICE])
    renderAt('/platform?tab=assistants')
    expect((await screen.findByRole('status')).textContent).toContain('Os endereços de retorno de Claude foram alterados por ana@kognita.test')
    fireEvent.click((await assistants()).getByRole('button', { name: 'Configurar Claude Code' }))
    const dialog = within(await screen.findByRole('dialog'))
    expect(dialog.getByText('https://andar42.test/mcp-build/')).toBeTruthy()
    expect(dialog.queryByText('https://andar42.test/mcp/')).toBeNull()
  })
})
