// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { REFRESH_MS } from './PanelPage'
import { FOUNDER_WORDS } from '../test/words'

const SESSION = { user: { id: 1, email: 'bia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }
const ENTRY = { id: 9, source: 'sheet', sender: null, subject: 'L1', received_at: '2026-12-21T12:00:00+00:00', status: 'started',
  case: null as { id: number; code: string } | null }
const TRIAGE = { id: 40, run_id: 4, node: 'triage', title: 'Triagem da entrada', role: 'controladoria',
  decisions: ['existing', 'new', 'discard'], bound_digest: 'a'.repeat(64), due_at: '2026-12-21T20:00:00+00:00', risk: 'late',
  status: 'open', decision: null, simulation: false, entry: ENTRY, assignee_user_id: null, assignment_reason: null, assignee: null, mine: true, decidable: true }
const CONFLICT = { ...TRIAGE, id: 41, node: 'conflict', title: 'Verificação de conflito', decisions: ['cleared', 'blocked'], risk: 'on_time' }
const DETAIL = { ...TRIAGE, bound: {}, entry: { ...ENTRY, text: '', fields: { party_name: 'Maria Silva', reference: '' }, documents: [],
  proposed_link: 'doubtful' }, candidates: [
  { id: 7, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
    folder_id: null, opened_at: null, parties: [{ name: 'Maria Silva', document: '111.111.111-11' }] }] }
const CASE_SENDS: unknown[] = []
const CASE = { id: 7, project_id: 2, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
  folder_id: 'drive-1', opened_at: null, parties: [{ name: 'Maria Silva', document: '111.111.111-11' }],
  deadlines: [{ id: 3, kind: 'protocolo', due_at: '2026-12-15T23:59:00-03:00', status: 'active', revision: 2, previous_id: 1, reason: null, basis: {} }],
  drafts: [], sends: CASE_SENDS,
  path: [{ key: 'recepcao', title: 'Recepção', state: 'done', agent: null }, { key: 'controladoria', title: 'Controladoria', state: 'current', agent: null },
    { key: 'secretaria', title: 'Secretaria', state: 'ahead', agent: null }],
  next: [{ task_id: 31, title: 'Confirmar prazos', role: 'controladoria', due_at: '2026-12-15T23:59:00-03:00', risk: 'late', desk: 'controladoria',
    desk_title: 'Controladoria', people: [{ user_id: 4, name: 'Ana Lima', you: false,
      avatar: { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' } }],
    assignee: null, assignment_reason: null }],
  can_assign: false,
  entries: [{ ...ENTRY, documents: [{ id: 2, filename: 'oficio.pdf', mime_type: 'application/pdf', size: 10, url: 'https://drive.google.com/file/d/f1/view' }] }],
  handoffs: [{ from: 'recepcao', from_title: 'Recepção', to: 'controladoria', to_title: 'Controladoria', at: '2026-12-21T12:01:00+00:00',
    approval: true, by: { user_id: 4, name: 'Bia Souza', avatar: { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' } } }],
}
const AGENT = { kind: 'agent', key: 'arquivo', name: 'Rita', agent_kind: 'rules' }
const BIA = { kind: 'member', user_id: 4, name: 'Bia Souza', avatar: CASE.handoffs[0].by.avatar }
const event = (id: number, at: string, fields: Record<string, unknown>) => ({ id, at, object_id: null, outcome: null, simulation: false,
  term: null, phrase: null, task_title: null, to: null, desk: null, case: { id: 7, code: 'OF-2025-0001' }, object_type: 'task', ...fields })
const CASE_EVENTS = [
  event(3, '2026-12-21T12:02:00+00:00', { verb: 'stored', object_type: 'document', actor: AGENT, term: 'o ofício',
    phrase: 'arquivou o ofício na pasta do caso', desk: { key: 'arquivo', title: 'Arquivo' } }),
  event(2, '2026-12-21T12:01:00+00:00', { verb: 'decided', actor: BIA, outcome: 'existing', phrase: 'vinculou a entrada a um caso existente',
    task_title: 'Triagem da entrada' }),
  event(1, '2026-12-21T12:00:00+00:00', { verb: 'received', object_type: 'entry', actor: { kind: 'external', name: 'vara@tribunal.test' },
    term: 'um e-mail' }),
]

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

function stubServer(writes: Record<string, () => Response> & { queue?: () => Response } = {}, reads: Record<string, unknown> = {}) {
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
    if (path in reads) return json(200, { data: reads[path] })
    if (path === '/api/v1/auth/session') return json(200, SESSION)
    if (path === '/api/v1/auth/tenants') return json(200, { data: [] })
    if (path.startsWith('/api/v1/words?')) return json(200, { data: FOUNDER_WORDS })
    if (path === '/api/v1/tasks/queue') return json(200, { data: queue, next: null })
    if (path === '/api/v1/tasks/40') return json(200, { data: detail })
    if (path === '/api/v1/tasks/41') return json(200, { data: CONFIRM })
    if (path === '/api/v1/cases/7?locale=pt-BR') return json(200, { data: CASE })
    if (path.startsWith('/api/v1/cases/7/events?')) return json(200, { data: CASE_EVENTS, next_cursor: null })
    if (path.startsWith('/api/v1/office/2/network?') && path.includes('case_id=7')) return json(200, { data: { days: 7, since: '',
      desks: [], total: 0, edges: [], actions: 1, case_id: 7, case_code: 'OF-2025-0001', people: [], tasks: [], touchpoints: [], arrivals: [],
      systems: [], agents: [{ key: 'arquivo', title: 'Arquivo', agent: { name: 'Rita', kind: 'rules', does: '' }, queue: 0 }] } })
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

  it('does not say the list is empty before the queue is read', async () => {
    stubServer()
    const served = vi.mocked(fetch)
    vi.stubGlobal('fetch', vi.fn((path: string, init?: RequestInit) => path === '/api/v1/tasks/queue' ? new Promise(() => undefined) : served(path, init)))
    renderAt('/panel')
    expect(await screen.findByRole('heading', { level: 1, name: 'Painel' })).toBeTruthy()
    expect(screen.queryByText(/Nenhuma tarefa aberta/)).toBeNull()
    expect(screen.queryByRole('table', { name: 'Fila de tarefas' })).toBeNull()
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

  it('says a rule of the office refused the decision', async () => {
    stubServer({ 'POST /api/v1/tasks/40/decisions': () =>
      new Response(JSON.stringify({ detail: { code: 'POLICY_FORBIDS', policy: 'second_approval' } }), { status: 403 }) })
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Descartar' }))
    expect((await screen.findByRole('alert')).textContent).toContain('Uma regra do escritório não permite')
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

  it('shows each value the assistant read beside its source, marks a value with none as a doubt, and confirms the correction', async () => {
    const attribute = (name: string, label: string, range: string, value: string | null, excerpt: string | null) => ({
      name, label, range, required: range !== 'date', choices: [], value,
      evidence: excerpt ? { excerpt, page: 2, document_id: 5 } : null, doubt: excerpt === null })
    const calls = stubServer({ 'PUT /api/v1/tasks/40/objects/77': () => new Response(JSON.stringify({ data: { object_id: 77, revision: 2 } })) },
      { '/api/v1/tasks/40/objects?locale=pt-BR': [{ id: 77, type: 'invoice', label: 'nota fiscal', identifier: 'NF-1', state: null,
        state_label: null, revision: 1, basis: 'proposed', attributes: [
          attribute('number', 'Número', 'text', 'NF-1', 'Nota fiscal NF-1'),
          attribute('amount', 'Valor', 'money', '100.00', null),
          attribute('due_on', 'Vencimento', 'date', null, null)] }] })
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))

    const form = await screen.findByRole('form', { name: /nota fiscal/ })
    expect(within(form).getByText('Lido pelo assistente')).toBeTruthy()
    const number = within(form).getByLabelText('Número')
    expect(document.getElementById(number.getAttribute('aria-describedby')!)!.textContent).toBe('Página 2: Nota fiscal NF-1')
    const amount = within(form).getByLabelText('Valor')
    expect(document.getElementById(amount.getAttribute('aria-describedby')!)!.textContent).toBe('Sem fonte encontrada: confira este valor')
    for (const control of within(form).getAllByRole('textbox')) expect(control.tabIndex).toBe(0)  // reachable by Tab

    fireEvent.change(amount, { target: { value: '110.00' } })
    fireEvent.submit(form)  // what Enter in a field does

    await screen.findByText('Valores confirmados.')
    const put = calls.find(call => call.method === 'PUT')!
    expect(put.body).toEqual({ revision: 1, attributes: { number: 'NF-1', amount: '110.00' } })
  })

  it('shows the milestones of the task\'s case beside the task', async () => {
    stubServer({}, { '/api/v1/tasks/40/milestones?locale=pt-BR': [
      { key: 'approved', label: 'Aprovada', reached: true }, { key: 'paid', label: 'Paga', reached: false }] })
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))

    const list = await screen.findByRole('list', { name: 'Marcos' })
    expect(within(list).getAllByRole('listitem').map(item => item.textContent)).toEqual(['Aprovada(alcançado)', 'Paga(ainda não)'])
  })
})

describe('case page', () => {
  it('shows the plan\'s milestones in the office\'s words, reached or not', async () => {
    stubServer({}, { '/api/v1/cases/7?locale=pt-BR': { ...CASE, milestones: [
      { key: 'respondido', label: 'Respondido', reached: true }, { key: 'arquivado', label: 'Arquivado', reached: false }] } })
    renderAt('/cases/7')
    const milestones = await screen.findByRole('list', { name: 'Marcos' })
    expect([...milestones.querySelectorAll('li')].map(item => item.textContent)).toEqual(
      ['Respondido(alcançado)', 'Arquivado(ainda não)'])
  })

  it('shows the parties, the documents and the history in the office\'s words', async () => {
    stubServer()
    renderAt('/cases/7')
    // A case belongs to the Painel's area (D-PU11).
    const painel = within(await screen.findByRole('navigation', { name: 'Áreas' })).getByRole('link', { name: 'Painel' })
    expect(painel.getAttribute('aria-current')).toBe('page')
    expect((await screen.findByRole('heading', { level: 1 })).textContent).toBe('OF-2025-0001')
    const open = (name: RegExp) => fireEvent.mouseDown(screen.getByRole('tab', { name }), { button: 0 })
    open(/Documentos/)
    expect((await screen.findByRole('link', { name: 'Abrir oficio.pdf no Drive' })).getAttribute('rel')).toBe('noopener noreferrer')
    open(/Trilha|Histórico/)
    expect(await screen.findByRole('tabpanel')).toBeTruthy()
    const sentences = [...within(screen.getByRole('tabpanel')).getAllByRole('listitem')].map(item => item.querySelector('p')?.textContent)
    // Newest first, the entry's arrival (before the case existed) at the end (roadmap EV5).
    expect(sentences).toEqual(['Rita arquivou o ofício na pasta do caso', 'Bia Souza vinculou a entrada a um caso existente',
      'Um e-mail de vara@tribunal.test chegou'])
    open(/Prazos/)
    expect(await screen.findByText('Revisão 2')).toBeTruthy()
  })

  it('shows the actor network following the case, with its hand-offs in order and who passed it on (RA4)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/cases/7')
    fireEvent.mouseDown(await screen.findByRole('tab', { name: 'Rede' }), { button: 0 })
    const net = within(await screen.findByRole('group', { name: 'Rede do escritório: pessoas, agentes e sistemas' }))
    expect(await net.findByRole('button', { name: 'Rita, Arquivo' })).toBeTruthy()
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

describe('assignment (roadmap EV2)', () => {
  const ANA = CASE.next[0].people[0]

  it('shows who has each task, and "Minhas" and "Do departamento" split the queue', async () => {
    stubServer({}, { '/api/v1/tasks/queue': [{ ...TRIAGE, assignee_user_id: 1, assignment_reason: 'continuity',
      assignee: { user_id: 1, name: 'Bia', avatar: ANA.avatar } }, CONFLICT] })
    renderAt('/panel')
    const table = await screen.findByRole('table', { name: 'Fila de tarefas' })
    const rows = () => within(table).getAllByRole('row').slice(1).map(row => row.textContent)
    await waitFor(() => expect(rows()[0]).toContain('Bia'))
    expect(rows()[1]).toContain('Fila')
    const quick = within(screen.getByRole('group', { name: 'Filtros rápidos' }))
    fireEvent.click(quick.getByRole('button', { name: /Minhas/ }))
    expect(rows()).toEqual([expect.stringContaining('Triagem da entrada')])
    fireEvent.click(quick.getByRole('button', { name: /Do departamento/ }))
    expect(rows()).toEqual([expect.stringContaining('Verificação de conflito')])
  })

  it('lets the person take a task waiting in the department\'s queue', async () => {
    const calls = stubServer()
    renderAt('/panel?task=40')
    expect(await screen.findByText('Na fila do departamento')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Assumir' }))
    await waitFor(() => expect(calls.some(call => call.method === 'PUT')).toBe(true))
    const take = calls.find(call => call.method === 'PUT')!
    expect([take.path, take.body]).toEqual(['/api/v1/tasks/40/assignee', { user_id: 1 }])
  })

  it('shows a task that is with someone else without its decisions', async () => {
    stubServer({}, { '/api/v1/tasks/40': { ...DETAIL, assignee_user_id: 4, assignment_reason: 'manager', assignee: ANA, mine: false } })
    renderAt('/panel?task=40')
    expect(await screen.findByText('Esta tarefa está com Ana Lima. Só essa pessoa pode decidi-la.')).toBeTruthy()
    expect(screen.getByText('Com Ana Lima')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Descartar' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Assumir' })).toBeNull()
  })

  it('lets a manager assign the case\'s next task to an eligible member', async () => {
    const calls = stubServer({}, { '/api/v1/cases/7?locale=pt-BR': { ...CASE, can_assign: true },
      '/api/v1/tasks/31/eligible': [{ user_id: 4, name: 'Ana Lima', avatar: ANA.avatar }] })
    renderAt('/cases/7')
    const select = await screen.findByRole('combobox', { name: /Atribuir a/ })
    await within(select).findByRole('option', { name: 'Ana Lima' })
    fireEvent.change(select, { target: { value: '4' } })
    await waitFor(() => expect(calls.some(call => call.method === 'PUT')).toBe(true))
    const assign = calls.find(call => call.method === 'PUT')!
    expect([assign.path, assign.body]).toEqual(['/api/v1/tasks/31/assignee', { user_id: 4 }])
  })

  it('offers no assignment to a member who is not a manager', async () => {
    stubServer()
    renderAt('/cases/7')
    expect(await screen.findByText(/Ana Lima/)).toBeTruthy()
    expect(screen.queryByRole('combobox', { name: /Atribuir a/ })).toBeNull()
  })
})

describe('the whole team\'s queue (roadmap MR0)', () => {
  function stubManager() {
    const paths: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (path: string) => {
      paths.push(path)
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
      if (path === '/api/v1/auth/session') return json({ ...SESSION, roles: ['project_admin'] })
      if (path === '/api/v1/auth/tenants') return json({ data: [] })
      if (path === '/api/v1/tasks/queue') return json({ data: [], next: null })
      if (path === '/api/v1/tasks/queue?scope=office') return json({ data: [{ ...TRIAGE, decidable: false }], next: null })
      if (path === '/api/v1/tasks/40/eligible') return json({ data: [{ user_id: 4, name: 'Ana Lima', avatar: null }] })
      return json({ data: [] })
    }))
    return paths
  }

  it('starts a manager on the whole team (D-PU5) and lets them assign a task they cannot decide', async () => {
    const paths = stubManager()
    renderAt('/panel/list')
    const scope = within(await screen.findByRole('group', { name: 'Tarefas de quem' }))
    expect(scope.getByRole('button', { name: 'Toda a equipe' }).getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    expect(await screen.findByText(/você não a decide, mas pode atribuí-la/)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Assumir' })).toBeNull()
    expect(await screen.findByRole('option', { name: 'Ana Lima' })).toBeTruthy()
    expect(paths).toContain('/api/v1/tasks/queue?scope=office')

    fireEvent.click(scope.getByRole('button', { name: 'Minhas tarefas' }))
    await waitFor(() => expect(paths).toContain('/api/v1/tasks/queue'))
    expect(window.localStorage.getItem('andar42.work.scope')).toBe('mine')
  })

  it('offers no switch to someone who does not manage', async () => {
    stubServer()
    renderAt('/panel')
    await screen.findByRole('table', { name: 'Fila de tarefas' })
    expect(screen.queryByRole('group', { name: 'Tarefas de quem' })).toBeNull()
  })
})
