// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { FOUNDER_WORDS } from '../test/words'

const SESSION = { user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['project_admin'] }
const CONNECTION = { id: 5, kind: 'google_workspace', state: 'failing', paused: false, checked_at: null, last_success_at: '2026-12-20T12:00:00+00:00',
  channel_expires_at: '2026-12-21T14:00:00+00:00', last_notification_at: null, oldest_pending_at: null,
  causes: ['connection_failing', 'channel_expiring'], acts: 'tenant_admin' }
const HEALTH = { project: { id: 2, name: 'Ofícios', status: 'active' }, connections: [CONNECTION],
  model: { state: 'ok', model: 'gemini-test', last_error: null, last_success_at: null, causes: [], acts: 'tenant_admin' },
  runs: [{ run_id: 8, status: 'suspended', simulation: false, error: null, causes: ['connection_unusable'], acts: 'tenant_admin' }],
  alerts: [], effects: [{ id: 3, run_id: 9, node: 'send', capability: 'mail.send_approved', created_at: null, causes: ['effect_unknown'], acts: 'controladoria' }],
  summaries: [{ id: 6, period: 'weekly:2026-12-14', attempts: 3, causes: ['summary_undelivered'], acts: 'tenant_admin' }],
  problems: 3 }

function stubServer(session = SESSION, health: unknown = HEALTH) {
  const writes: { path: string; body: unknown }[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
    if ((init.method ?? 'GET') === 'PUT') {
      const body = JSON.parse(init.body as string)
      writes.push({ path, body })
      return json({ data: { ...HEALTH, connections: [{ ...CONNECTION, paused: body.paused, causes: [...CONNECTION.causes, 'connection_paused'] }] } })
    }
    if (path === '/api/v1/auth/session') return json(session)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path.startsWith('/api/v1/words?')) return json({ data: FOUNDER_WORDS })
    if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'juridico_oficios' }] })
    if (path === '/api/v1/projects') return json({ data: [{ id: 2, project_key: 'oficios', name: 'Ofícios', template_key: 'oficios', carteiras: [] }] })
    if (path === '/api/v1/projects/2/health') return json({ data: health })
    return new Response('{}', { status: 404 })
  }))
  return writes
}

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('project health', () => {
  it('shows each problem with its cause and who acts, and pauses a connection', async () => {
    const writes = stubServer()
    window.history.replaceState(null, '', '/project-health')
    render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)

    expect(await screen.findByText('3 problema(s) parando o trabalho.')).toBeTruthy()
    expect(screen.getByText(/A conexão falhou/)).toBeTruthy()
    expect(screen.getByText(/O canal de notificação expira/)).toBeTruthy()
    expect(screen.getByText(/Suspensa: a conexão/)).toBeTruthy()
    expect(screen.getByText('Resumo semanal por e-mail de 14/12/2026')).toBeTruthy()
    expect(screen.getByText(/Nenhuma das três tentativas entregou o resumo/)).toBeTruthy()
    expect(screen.getAllByText('Quem age: Administrador do escritório').length).toBe(3)
    expect(screen.getByText('Quem age: Controladoria')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Pausar' }))
    await waitFor(() => expect(writes).toEqual([{ path: '/api/v1/connections/5/paused', body: { paused: true } }]))
    expect(await screen.findByRole('button', { name: 'Retomar' })).toBeTruthy()
    expect(screen.getByText('A conexão está pausada.')).toBeTruthy()
  })
  it('shows the gestor de configuração the projects from the settings, and an alert without its case', async () => {
    stubServer({ ...SESSION, roles: ['settings_admin'] }, { ...HEALTH, alerts: [{ id: 4, case_code: null, kind: 'urgent', channel: 'chat',
      attempts: 3, causes: ['alert_undelivered'], acts: 'tenant_admin' }], problems: 4 })
    window.history.replaceState(null, '', '/project-health')
    render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)

    expect(await screen.findByText('Aviso de um caso que não foi entregue')).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Ver o caminho no fluxo' })).toBeNull()
  })
})
