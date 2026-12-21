// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { REFRESH_MS } from './PanelPage'

const SESSION = { user: { id: 1, email: 'bia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }
const ENTRY = { id: 9, source: 'sheet', sender: null, subject: 'L1', received_at: '2026-12-21T12:00:00+00:00', status: 'started',
  case: null as { id: number; code: string } | null }
const TRIAGE = { id: 40, run_id: 4, node: 'triage', title: 'Triagem da entrada', role: 'controladoria',
  decisions: ['existing', 'new', 'discard'], bound_digest: 'a'.repeat(64), due_at: '2026-12-21T20:00:00+00:00', risk: 'late',
  status: 'open', decision: null, simulation: false, entry: ENTRY }
const CONFLICT = { ...TRIAGE, id: 41, node: 'conflict', title: 'Verificação de conflito', decisions: ['cleared', 'blocked'], risk: 'on_time' }
const DETAIL = { ...TRIAGE, bound: {}, entry: { ...ENTRY, text: '', fields: { party_name: 'Maria Silva', reference: '' }, documents: [],
  proposed_link: 'doubtful' }, candidates: [
  { id: 7, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
    folder_id: null, opened_at: null, parties: [{ name: 'Maria Silva', document: '111.111.111-11' }] }] }
const CASE_SENDS: unknown[] = []
const CASE = { id: 7, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
  folder_id: 'drive-1', opened_at: null, parties: [{ name: 'Maria Silva', document: '111.111.111-11' }],
  deadlines: [{ id: 3, kind: 'protocolo', due_at: '2026-12-15T23:59:00-03:00', status: 'active', revision: 2, previous_id: 1, reason: null, basis: {} }],
  drafts: [], sends: CASE_SENDS,
  path: [{ key: 'recepcao', title: 'Recepção', state: 'done', agent: null }, { key: 'controladoria', title: 'Controladoria', state: 'current', agent: null },
    { key: 'secretaria', title: 'Secretaria', state: 'ahead', agent: null }],
  next: [{ task_id: 31, title: 'Confirmar prazos', role: 'controladoria', due_at: '2026-12-15T23:59:00-03:00', risk: 'late', desk: 'controladoria',
    desk_title: 'Controladoria', people: [{ user_id: 4, name: 'Ana Lima', you: false,
      avatar: { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' } }] }],
  entries: [{ ...ENTRY, documents: [{ id: 2, filename: 'oficio.pdf', mime_type: 'application/pdf', size: 10, url: 'https://drive.google.com/file/d/f1/view' }] }],
  handoffs: [{ from: 'recepcao', from_title: 'Recepção', to: 'controladoria', to_title: 'Controladoria', at: '2026-12-21T12:01:00+00:00',
    approval: true, by: { user_id: 4, name: 'Bia Souza', avatar: { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' } } }],
  timeline: [{ id: 1, at: '2026-12-21T12:00:00+00:00', action: 'flow.effect_executed', actor: null, details: { capability: 'drive.file_case' } },
    { id: 2, at: '2026-12-21T12:01:00+00:00', action: 'task.decided', actor: 'bia@escritorio.test', details: { decision: 'existing' } }] }

const CONFIRM = { ...CONFLICT, node: 'confirm_deadlines', title: 'Confirmar prazos', decisions: ['confirmed'], bound: {},
  entry: { ...DETAIL.entry, case: { id: 7, code: 'OF-2025-0001' } }, candidates: [], deadlines: [
    { id: 5, kind: 'protocolo', due_at: '2026-12-15T23:59:00-03:00', status: 'proposed', revision: 1, previous_id: null, reason: null,
      basis: { term: '10 dias', assumed_unit: true } },
    { id: 6, kind: 'interno', due_at: null, status: 'proposed', revision: 1, previous_id: null, reason: null, basis: {} }] }

const DRAFT = { id: 4, status: 'ready', manual: false, simulated: false, document_url: 'https://docs.google.com/document/d/doc-1/edit',
  fields: [{ name: 'processo', value: '0000001-01.2025.8.26.0100' }, { name: 'numero_oficio', value: null }],
  recipients: ['vara@tribunal.test'], subject: 'Re: Ofício', sent_by: null, sent_at: null, versions: [],
  review: { id: 2, revision_id: 'rev-3', digest: 'd'.repeat(64), created_at: '2026-12-21T12:00:00+00:00', text: 'Ofício 77/2026\n',
    differences: [{ change: 'removed', text: 'Ofício [PREENCHER: numero_oficio]' }, { change: 'added', text: 'Ofício 77/2026' }] } }
const REVIEW = { ...CONFLICT, id: 43, node: 'review_send', title: 'Revisar e aprovar o envio', decisions: ['approved', 'changes', 'denied'],
  bound: {}, entry: null, draft: DRAFT }
const SEND = { draft_id: 4, effect_id: 9, simulated: false,
  rule: { flow: 'oficio_intake', flow_version: 1, node: 'send', visit: 1, capability: 'mail.send_approved', message_class: 'resposta_oficio', follow_up_rules: ['retorno_oficio'] },
  author: { email: 'ana@escritorio.test', manual_document: false }, version: { id: 2, revision_id: 'rev-3', digest: 'd'.repeat(64) },
  approval: { task_id: 43, approved_by: 'rui@escritorio.test', decided_at: '2026-12-21T13:00:00+00:00', digest: 'd'.repeat(64), matches: true },
  receipt: { status: 'done', refusal: null, reference: 'gmail-msg-1', settled_by_lookup: false, completed_at: '2026-12-21T13:00:05+00:00' },
  follow_ups: [{ rule: 'retorno_oficio', due_at: '2026-12-31T13:00:00+00:00', status: 'open', manual: false }] }
const ALERT = { id: 12, case_id: 7, case_code: 'OF-2025-0001', kind: 'milestone', subject_key: 'protocolo',
  title: 'Prazo protocolo do caso OF-2025-0001', due_at: '2026-12-15T23:59:00-03:00', status: 'delivered', escalation: true,
  delivered_at: '2026-12-14T12:00:00+00:00', acknowledged_at: null }

type Call = { method: string; path: string; body: unknown; headers: Headers }

function stubServer(writes: Record<string, () => Response> & { queue?: () => Response } = {}) {
  const calls: Call[] = []
  let detail = DETAIL
  let alerts = [ALERT]
  const queue = writes.queue ? [REVIEW] : [TRIAGE, CONFLICT]
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined, headers: new Headers(init.headers) })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (method === 'POST' && path === '/api/v1/tasks/40/case') detail = { ...DETAIL, entry: { ...DETAIL.entry, case: { id: 7, code: 'OF-2025-0001' } } }
    if (method === 'POST' && path === '/api/v1/alerts/12/acknowledgements') alerts = []
    if (method !== 'GET') return writes[`${method} ${path}`]?.() ?? json(201, { data: {} })
    if (path === '/api/v1/auth/session') return json(200, SESSION)
    if (path === '/api/v1/auth/tenants') return json(200, { data: [] })
    if (path === '/api/v1/tasks/queue') return json(200, { data: queue, next: null })
    if (path === '/api/v1/tasks/40') return json(200, { data: detail })
    if (path === '/api/v1/tasks/41') return json(200, { data: CONFIRM })
    if (path === '/api/v1/cases/7') return json(200, { data: CASE })
    if (path === '/api/v1/tasks/43') return json(200, { data: REVIEW })
    if (path === '/api/v1/alerts') return json(200, { data: alerts })
    return json(404, {})
  }))
  return calls
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const gets = (calls: Call[], path: string) => calls.filter(call => call.method === 'GET' && call.path === path).length

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); window.history.replaceState(null, '', '/') })

describe('panel', () => {
  it('lists the tasks as a table sorted by due time, with the risk of each task', async () => {
    stubServer()
    renderAt('/panel')
    const table = await screen.findByRole('table', { name: 'Fila de tarefas' })
    await within(table).findByRole('button', { name: /Triagem da entrada/ })
    const rows = within(table).getAllByRole('row').slice(1).map(row => row.textContent)
    expect(rows).toEqual([expect.stringContaining('Triagem da entrada'), expect.stringContaining('Verificação de conflito')])
    expect(rows[0]).toContain('Atrasada')
    expect(rows[1]).toContain('No prazo')
  })

  it('filters by a quick filter and by text, sorts by a column, and keeps a view the person saves', async () => {
    stubServer()
    renderAt('/panel')
    const table = await screen.findByRole('table', { name: 'Fila de tarefas' })
    await within(table).findByRole('button', { name: /Triagem da entrada/ })
    const titles = () => within(table).queryAllByRole('button', { name: /Triagem|Verificação/ }).map(b => b.textContent)

    fireEvent.click(within(screen.getByRole('group', { name: 'Filtros rápidos' })).getByRole('button', { name: /Atrasadas/ }))
    expect(titles()).toEqual([expect.stringContaining('Triagem da entrada')])
    fireEvent.click(screen.getByRole('button', { name: 'Salvar esta visão' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Nome da visão' }), { target: { value: 'Urgentes' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    expect(JSON.parse(window.localStorage.getItem('andar42.tasks.views') ?? '[]')[0]).toMatchObject({ name: 'Urgentes', quick: 'late' })

    fireEvent.click(within(screen.getByRole('group', { name: 'Filtros rápidos' })).getByRole('button', { name: /Todas/ }))
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar nesta lista' }), { target: { value: 'conflito' } })
    expect(titles()).toEqual([expect.stringContaining('Verificação de conflito')])
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar nesta lista' }), { target: { value: '' } })

    fireEvent.click(within(table).getByRole('button', { name: 'Tarefa' }))
    fireEvent.click(within(table).getByRole('button', { name: 'Tarefa' }))
    expect(within(table).getByRole('columnheader', { name: 'Tarefa' }).getAttribute('aria-sort')).toBe('descending')
    expect(titles()).toEqual([expect.stringContaining('Verificação'), expect.stringContaining('Triagem')])

    fireEvent.click(screen.getByRole('button', { name: 'Urgentes' }))
    expect(titles()).toEqual([expect.stringContaining('Triagem da entrada')])
  })

  it('has the person link the entry to a case before deciding it is about an existing case', async () => {
    const calls = stubServer()
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    expect((await screen.findByText(/Em dúvida/)).textContent).toContain('mais de um caso')
    const existing = screen.getByRole('button', { name: 'Caso existente' }) as HTMLButtonElement
    expect(existing.disabled).toBe(true)

    fireEvent.click(screen.getByRole('button', { name: 'Vincular a entrada ao caso OF-2025-0001' }))
    await waitFor(() => expect((screen.getByRole('button', { name: 'Caso existente' }) as HTMLButtonElement).disabled).toBe(false))
    fireEvent.click(screen.getByRole('button', { name: 'Caso existente' }))

    await screen.findByText('Decisão registrada.')
    const [choose, decide] = calls.filter(call => call.method === 'POST')
    expect([choose.path, choose.body]).toEqual(['/api/v1/tasks/40/case', { case_id: 7 }])
    expect([decide.path, decide.body]).toEqual(['/api/v1/tasks/40/decisions', { decision: 'existing', bound_digest: 'a'.repeat(64) }])
    expect(decide.headers.get('Idempotency-Key')).toBeTruthy()
    expect(decide.headers.get('X-CSRF-Token')).toBe('abc123')
  })

  it('reloads a task that changed since the person opened it', async () => {
    const calls = stubServer({ 'POST /api/v1/tasks/40/decisions': () =>
      new Response(JSON.stringify({ detail: { code: 'TASK_STALE' } }), { status: 409 }) })
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Descartar' }))
    expect((await screen.findByRole('alert')).textContent).toContain('A tarefa mudou')
    await waitFor(() => expect(gets(calls, '/api/v1/tasks/40')).toBe(2))
  })

  it('reads the queue again while the page is open', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const calls = stubServer()
    renderAt('/panel')
    await screen.findByRole('button', { name: /Triagem da entrada/ })
    expect(gets(calls, '/api/v1/tasks/queue')).toBe(1)
    await vi.advanceTimersByTimeAsync(REFRESH_MS)
    expect(gets(calls, '/api/v1/tasks/queue')).toBe(2)
  })
})

describe('deadlines', () => {
  it('lets the person correct the suggestion or say why a deadline does not apply', async () => {
    const calls = stubServer()
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Verificação de conflito/ }))  // item 41's detail is the confirmation
    expect((await screen.findByRole('note')).textContent).toContain('supõe dias úteis')
    expect(screen.getByText('Prazo no documento: 10 dias')).toBeTruthy()

    fireEvent.click(screen.getAllByRole('checkbox', { name: 'Não se aplica' })[1])
    fireEvent.change(screen.getByLabelText('Por que Interno não se aplica'), { target: { value: 'O cliente responde direto.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar prazos' }))

    await screen.findByText('Prazos salvos. Confirme quando estiverem certos.')
    const put = calls.find(call => call.method === 'PUT')!
    expect(put.path).toBe('/api/v1/tasks/41/deadlines')
    expect(put.body).toEqual({ deadlines: [
      { kind: 'protocolo', due_at: new Date('2026-12-15T23:59:00-03:00').toISOString() },
      { kind: 'interno', not_applicable_reason: 'O cliente responde direto.' }] })
  })
})

describe('case page', () => {
  it('shows the parties, the documents and the history in words', async () => {
    stubServer()
    renderAt('/cases/7')
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('OF-2025-0001')
    const open = (name: RegExp) => fireEvent.mouseDown(screen.getByRole('tab', { name }), { button: 0 })
    open(/Documentos/)
    expect((await screen.findByRole('link', { name: 'Abrir oficio.pdf no Drive' })).getAttribute('rel')).toBe('noopener noreferrer')
    open(/Trilha|Histórico/)
    expect(await screen.findByRole('tabpanel')).toBeTruthy()
    expect(within(screen.getByRole('tabpanel')).getByText('Ação executada: arquivar no Drive')).toBeTruthy()
    expect(within(screen.getByRole('tabpanel')).getByText('Tarefa decidida: Caso existente')).toBeTruthy()
    open(/Prazos/)
    expect(await screen.findByText('Revisão 2')).toBeTruthy()
  })

  it('shows the case\'s network with its hand-offs in order and who passed it on (FC6b step 7)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/cases/7')
    fireEvent.mouseDown(await screen.findByRole('tab', { name: 'Rede' }), { button: 0 })
    expect(await screen.findByRole('img', { name: 'Rede do caso: as mesas por onde passou, em ordem' })).toBeTruthy()
    const list = screen.getByRole('list', { name: 'As passagens do caso, em ordem' })
    expect(list.textContent).toContain('Recepção → Controladoria')
    expect(list.textContent).toContain('por Bia Souza')
  })

  it('shows where the case is on its way through the desks and who decides the next step', async () => {
    stubServer()
    renderAt('/cases/7')
    const path = await screen.findByRole('list', { name: 'Etapas do caso' })
    const current = within(path).getAllByRole('listitem').find(item => item.getAttribute('aria-current') === 'step')
    expect(current?.textContent).toContain('Controladoria')
    expect(screen.getByText('Próximo passo: Confirmar prazos, na Controladoria.')).toBeTruthy()
    expect(screen.getByText('Ana Lima')).toBeTruthy()
    expect(screen.getByRole('link', { name: /Abrir a tarefa/ }).getAttribute('href')).toBe('/panel?task=31')
  })

  it('shows the alerts waiting for notice and records the notice', async () => {
    const calls = stubServer()
    renderAt('/panel')
    const strip = await screen.findByRole('region', { name: 'Avisos para você' })
    expect(strip.textContent).toContain('Prazo protocolo do caso OF-2025-0001')
    expect(strip.textContent).toContain('Escalado')
    fireEvent.click(screen.getByRole('button', { name: 'Ciente' }))
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Avisos para você' })).toBeNull())
    expect(calls.some(call => call.method === 'POST' && call.path === '/api/v1/alerts/12/acknowledgements')).toBe(true)
  })

  it('shows the approver the version they approve, what changed, and the fields that had no source', async () => {
    stubServer({ queue: () => new Response() })
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Revisar e aprovar o envio/ }))
    const draft = await screen.findByRole('region', { name: 'Minuta' })
    expect(draft.textContent).toContain('Campos sem fonte, a preencher no documento: numero_oficio')
    const differences = screen.getByRole('list', { name: 'Diferenças em relação à versão anterior' })
    expect([...differences.querySelectorAll('li')].map(line => line.className)).toEqual(['diff-removed', 'diff-added'])
    expect(differences.textContent).toContain('Incluído: Ofício 77/2026')
    expect(screen.getByRole('button', { name: 'Aprovar e enviar' })).toBeTruthy()
    expect(screen.queryByText('Vincular documento ou alterar destinatários')).toBeNull()  // nothing to edit under review
  })

  it('reconstructs each send of the case without its body', async () => {
    stubServer()
    CASE_SENDS.push(SEND)
    renderAt('/cases/7')
    const sends = await screen.findByRole('region', { name: 'Envios' })
    for (const text of ['oficio_intake v1 · send · resposta_oficio', 'ana@escritorio.test', 'rev-3', 'rui@escritorio.test',
      'conteúdo igual ao aprovado', 'gmail-msg-1', 'retorno_oficio']) expect(sends.textContent).toContain(text)
    CASE_SENDS.pop()
  })
})
