// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { EVENTS_REFRESH_MS } from './EventsPage'

const SESSION = { user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }
const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const RULES = { name: 'Triador', kind: 'rules', does: 'Cruza a entrada com os casos.' }
const TEAM = [
  { key: 'recepcao', title: 'Recepção', agent: RULES, people: [] },
  { key: 'redacao', title: 'Redação', agent: { name: 'Redator', kind: 'ai', does: 'Escreve a minuta.' }, people: [] },
]
const STATIONS = [{ key: 'conflitos', title: 'Conflitos', roles: ['conflitos'], separate_from: [], members: [
  { kind: 'person', user_id: 4, name: 'Ana Julia', avatar: AVATAR, you: false, grant_id: 7, carteira_id: null, role: 'conflitos' }] }]

const ANA = { kind: 'member', user_id: 4, name: 'Ana Julia', avatar: AVATAR }
const CASE = { id: 7, code: 'OF-2026-0001' }
const event = (id: number, fields: Record<string, unknown>) => ({ id, at: new Date(Date.now() - (10 - id) * 60_000).toISOString(),
  object_type: 'task', object_id: null, outcome: null, simulation: false, term: null, phrase: null, task_title: null, to: null,
  desk: null, case: CASE, ...fields })

/** The summary's four examples (roadmap EV4), as the API answers them in each language: it sends the parts, the
 * template's words already in the reader's language. */
function examples(locale: string) {
  const en = locale === 'en-US'
  return [
    event(6, { verb: 'produced', object_type: 'document', actor: { kind: 'agent', key: 'redacao', name: 'Redator', agent_kind: 'ai' },
      term: en ? 'the reply draft' : 'a minuta da resposta', phrase: en ? 'wrote the reply draft' : 'escreveu a minuta da resposta',
      desk: { key: 'redacao', title: 'Redação' } }),
    event(5, { verb: 'decided', actor: ANA, outcome: 'cleared', task_title: 'Verificação de conflito',
      phrase: en ? 'approved going ahead' : 'aprovou a continuidade', to: { role: 'conflitos', label: 'Conflitos', person: null } }),
    event(4, { verb: 'assigned', actor: { kind: 'system' }, outcome: 'continuity', task_title: 'Verificação de conflito',
      to: { role: 'conflitos', label: 'Conflitos', person: { user_id: 4, name: 'Ana Julia' } } }),
    event(3, { verb: 'routed', actor: { kind: 'agent', key: 'recepcao', name: 'Triador', agent_kind: 'rules' }, task_title: 'Verificação de conflito',
      to: { role: 'conflitos', label: 'Conflitos', person: null }, desk: { key: 'recepcao', title: 'Recepção' } }),
    event(2, { verb: 'received', object_type: 'entry', actor: { kind: 'external', name: 'xyz@email.com' }, term: en ? 'an e-mail' : 'um e-mail', case: null }),
  ]
}

type Answer = { status?: number; data?: unknown[]; next_cursor?: number | null }

function stubServer(answer: (params: URLSearchParams) => Answer = params => ({ data: examples(params.get('locale') ?? 'pt-BR') })) {
  const fetchMock = vi.fn(async (path: string) => {
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(SESSION)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'juridico_oficios' }] })
    if (path === '/api/v1/office/2/team') return json({ data: TEAM })
    if (path === '/api/v1/office/2/stations') return json({ data: STATIONS })
    if (path.startsWith('/api/v1/office/2/events?')) {
      const { status = 200, data = [], next_cursor = null } = answer(new URLSearchParams(path.split('?')[1]))
      return json(status === 200 ? { data, next_cursor } : { detail: { code: 'VALIDATION_FAILED' } }, status)
    }
    return json({}, 404)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const sentences = () => [...screen.getByRole('region', { name: /Eventos do escritório|The office's events/ }).querySelectorAll('li p:first-child')]
  .map(p => p.textContent)
const eventCalls = (fetchMock: ReturnType<typeof stubServer>) =>
  fetchMock.mock.calls.map(([path]) => String(path)).filter(path => path.startsWith('/api/v1/office/2/events?'))

beforeEach(() => {
  window.localStorage.clear()
  // The "Só os meus" switch (Radix) measures itself; jsdom has no ResizeObserver.
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); window.history.replaceState(null, '', '/') })

describe('events view', () => {
  it.each([
    ['pt-BR', ['Redator escreveu a minuta da resposta', 'Ana Julia aprovou a continuidade',
      '“Verificação de conflito” ficou com Ana Julia (já acompanha o caso)', 'Triador encaminhou “Verificação de conflito” para Conflitos',
      'Um e-mail de xyz@email.com chegou']],
    ['en-US', ['Redator wrote the reply draft', 'Ana Julia approved going ahead',
      '“Verificação de conflito” went to Ana Julia (already follows the case)', 'Triador passed “Verificação de conflito” to Conflitos',
      'An e-mail from xyz@email.com arrived']],
  ])('writes the four examples of the roadmap in %s, under the day\'s heading, with desk and case', async (locale, expected) => {
    window.localStorage.setItem('andar42.ui.locale', locale)
    stubServer()
    renderAt('/events')
    await screen.findByText(expected[0])
    expect(sentences()).toEqual(expected)
    expect(screen.getByRole('heading', { name: locale === 'en-US' ? 'Today' : 'Hoje' })).toBeTruthy()
    expect(screen.getAllByRole('link', { name: 'OF-2026-0001' })[0].getAttribute('href')).toBe('/cases/7')
    expect(screen.getAllByText('Redação').length).toBeGreaterThan(0)
  })

  it('shows a face for each kind of actor and names a removed member', async () => {
    stubServer(() => ({ data: [
      event(3, { verb: 'decided', actor: { kind: 'member', user_id: 9, name: null, removed: true }, outcome: 'new', decision_label: 'Caso novo', task_title: 'Triagem' }),
      event(2, { verb: 'completed', object_type: 'run', actor: { kind: 'system' } }),
      event(1, { verb: 'validated', object_type: 'document', term: 'a minuta', actor: { kind: 'agent', key: 'redacao', name: 'Redator', agent_kind: 'ai' } }),
    ] }))
    const { container } = renderAt('/events')
    await screen.findByText('O fluxo terminou')
    expect(sentences()).toEqual(['Um membro removido decidiu “Triagem”: Caso novo', 'O fluxo terminou', 'Redator validou a minuta'])
    expect(container.querySelector('.lucide-cog')).toBeTruthy()
    expect(container.querySelector('.lucide-user-round')).toBeTruthy()
    expect(container.querySelectorAll('canvas').length).toBeGreaterThan(0)
  })

  it('keeps the filters in the address and asks the API with them', async () => {
    const fetchMock = stubServer()
    renderAt('/events?who=agent:recepcao&mine=true')
    await screen.findByText('Um e-mail de xyz@email.com chegou')
    expect(eventCalls(fetchMock)[0]).toContain('agent=recepcao')
    expect(eventCalls(fetchMock)[0]).toContain('mine=true')
    const filters = within(screen.getByRole('search', { name: 'Filtrar eventos' }))
    await waitFor(() => expect(filters.getByRole('option', { name: 'Redação' })).toBeTruthy())
    fireEvent.change(filters.getByRole('combobox', { name: 'Mesa' }), { target: { value: 'redacao' } })
    await waitFor(() => expect(eventCalls(fetchMock).at(-1)).toContain('desk=redacao'))
    expect(window.location.search).toContain('desk=redacao')
    expect(window.location.search).toContain('who=agent%3Arecepcao')
    fireEvent.click(filters.getByRole('button', { name: 'Limpar filtros' }))
    await waitFor(() => expect(window.location.search).toBe(''))
  })

  it('holds new events behind a button, announced, until the person shows them', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = stubServer(params => ({ data: params.get('after') === '6'
      ? [event(7, { verb: 'taken', actor: ANA, task_title: 'Revisar e aprovar o envio' })] : examples('pt-BR') }))
    renderAt('/events')
    await screen.findByText('Redator escreveu a minuta da resposta')
    vi.advanceTimersByTime(EVENTS_REFRESH_MS)
    const button = await screen.findByRole('button', { name: '1 novo evento' })
    expect(eventCalls(fetchMock).at(-1)).toContain('after=6')
    expect(screen.getByText('1 novo evento', { selector: '[aria-live="polite"]' })).toBeTruthy()
    expect(sentences()).toHaveLength(5)
    fireEvent.click(button)
    expect(sentences()[0]).toBe('Ana Julia assumiu “Revisar e aprovar o envio”')
    expect(screen.queryByRole('button', { name: '1 novo evento' })).toBeNull()
  })

  it.each([
    [{ data: [] }, 'Nada aconteceu neste período.'],
    [{ status: 500 }, 'Não foi possível carregar. Tente de novo.'],
    [{ status: 400 }, 'Este filtro não vale para este projeto.'],
  ])('says when there is nothing, when reading failed and when a filter is refused (%o)', async (answer, text) => {
    stubServer(() => answer)
    renderAt('/events?desk=nenhuma')
    expect(await screen.findByText(text)).toBeTruthy()
  })
})
