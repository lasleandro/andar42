// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { founderWords } from '../test/words'

const ADMIN = { user: { id: 1, email: 'socia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }
const MEMBERS = [
  { id: 10, user_id: 1, email: 'socia@escritorio.test', status: 'active', is_me: true, grants: [
    { id: 100, role: 'tenant_admin', project_id: null, carteira_id: null, function_key: null }] },
  { id: 11, user_id: 2, email: 'bia@escritorio.test', status: 'active', is_me: false, grants: [], profession: 'advogado', seniority: null },
]
const LISTS = { professions: [{ key: 'advogado', name: 'Advogado' }, { key: 'financeiro', name: 'Financeiro' }],
  seniorities: [{ key: 'junior', name: 'Júnior' }, { key: 'pleno', name: 'Pleno' }] }
const PROJECTS = [{ id: 5, project_key: 'oficios', name: 'Ofícios', template_key: 'oficios', carteiras: [{ id: 7, project_id: 5, name: 'Trabalhista' }],
  template_version: '2', template_name: 'Ofícios e controladoria', status: 'awaiting_connection', missing: ['google_workspace'],
  history: [{ action: 'installed', at: '2026-12-01T12:00:00+00:00', to: '1', notes: null },
    { action: 'upgraded', at: '2026-12-20T12:00:00+00:00', from: '1', to: '2', notes: 'Novo prazo' }] }]

const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const MARINA = { user_id: 3, name: 'Marina Costa', avatar: AVATAR, project: 'Ofícios', function: null }
const ROLES = {
  access_roles: [
    { key: 'tenant_admin', areas: [{ key: 'people', actions: [{ key: 'members.manage', kind: 'change' }] }], people: [] },
    { key: 'settings_admin', areas: [
      { key: 'people', actions: [{ key: 'members.view', kind: 'view' }, { key: 'invitations.manage', kind: 'change' }] },
      { key: 'connections', actions: [{ key: 'model.manage', kind: 'change' }] }], people: [] },
    { key: 'external_approver', areas: [{ key: 'work', actions: [{ key: 'tasks.decide', kind: 'decide' }] }], people: [MARINA] },
  ],
  projects: [{ id: 5, name: 'Ofícios', functions: [{ key: 'external_approver', access_role: true, people: [MARINA],
    agents: [{ key: 'secretaria', name: 'Mensageiro', kind: 'rules', does: 'Envia.' }], tasks: [{
    node: 'review_send', title: 'Revisar e aprovar o envio',
    desk: { key: 'secretaria', title: 'Secretaria', agent: { name: 'Mensageiro', kind: 'rules', does: 'Envia.' } },
    decisions: [
      { key: 'approved', effects: [{ node: 'send', title: 'Enviar a resposta aprovada', capability: 'mail.send_approved', tool: 'gmail', protected: true }] },
      { key: 'changes', effects: [] }] }] }] }],
}
const TRAIL = [
  { id: 42, action: 'project.template_upgraded', resource_type: 'project', resource_id: '5', actor_user_id: 1, actor_email: 'ops@andar42.test',
    actor_avatar: AVATAR, details: { by: 'platform', template: 'oficios', from: '1', to: '2' }, case_id: null, client_address: '10.0.0.1', created_at: '2026-12-21T12:00:00+00:00' },
  { id: 41, action: 'flow.effect_executed', resource_type: 'flow_run', resource_id: '9', actor_user_id: null, actor_email: null,
    actor_avatar: null, details: { capability: 'drive.file_case' }, case_id: 7, client_address: null, created_at: '2026-12-21T11:00:00+00:00' },
]

const AUTOMATION = [{ flow: 'intake', node: 'review', title: 'Conferir a leitura do ofício', level: 'always', default: 'always',
  levels: ['always', 'on_doubt'], by_rule: 4, by_person: 9, corrected: 1 }]

const MODELS = [
  { id: 1, provider: 'gemini', model: 'gemini-2.5-flash', is_default: true, state: 'failing', last_error: 'authentication_failed', checked_at: null, last_success_at: null },
  { id: 2, provider: 'gemini', model: 'gemini-2.5-pro', is_default: false, state: 'unchecked', last_error: null, checked_at: null, last_success_at: null }]
const PROFILES = { profiles: [{ key: 'careful', description: 'Ler ofícios: mais preciso', model: null }], models: ['gemini-2.5-flash', 'gemini-2.5-pro'],
  default: 'gemini-2.5-flash', usage: [{ flow: 'oficio_intake', node: 'read', profile: 'careful', model: 'gemini-2.5-flash', calls: 3, input_tokens: 900, output_tokens: 60 }] }

const CONNECTION = { id: 9, project_id: 5, kind: 'google_workspace', operator_subject: 'andar42@escritorio.test',
  mailboxes: ['controladoria@escritorio.test'], state: 'read_only', paused: false, checked_at: '2026-12-21T12:00:00+00:00',
  last_success_at: null, checks: { 'controladoria@escritorio.test': { 'https://www.googleapis.com/auth/gmail.send': 'denied' } } }
const CONNECTIONS: unknown[] = [CONNECTION]
const MAPPINGS = { drive_root_folder_id: 'root-1', answer_template_id: null, intake_sheet: null, register_sheet: null }

type Call = { method: string; path: string; body: unknown; headers: Headers }

const LABELS = [
  { key: 'project.name', kind: 'project', default: 'Ofícios e controladoria', value: null, form: 'plain', localized: false },
  { key: 'term.oficio', kind: 'term', default: 'o ofício', value: null, form: 'article', localized: true },
  { key: 'function.controladoria', kind: 'function', default: 'Controladoria', value: null, form: 'plain', localized: true },
  { key: 'desk.recepcao', kind: 'desk', default: 'Recepção', value: 'Entrada', form: 'plain', localized: false },
]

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
    if (path.startsWith('/api/v1/words?')) return json(200, { data: founderWords(5) })
    if (path === '/api/v1/members') return json(200, { data: MEMBERS })
    if (path === '/api/v1/projects') return json(200, { data: PROJECTS })
    if (path === '/api/v1/projects/5/labels?locale=pt-BR') return json(200, { data: LABELS })
    if (path === '/api/v1/projects/5/desks') return json(200, { data: [
      { key: 'recepcao', title: 'Recepção', template_title: 'Recepção' },
      { key: 'controladoria', title: 'Prazos', template_title: 'Controladoria', agent: { name: 'Leitor', profession: null, seniority: null } }] })
    if (path === '/api/v1/team-profile') return json(200, { data: LISTS })
    if (path === '/api/v1/invitations') return json(200, { data: [{ id: 20, email: 'caio@escritorio.test', status: 'pending',
      expires_at: '2027-01-04T12:00:00+00:00', grants: [{ role: 'operator', project_id: 5, carteira_id: 7, function_key: 'controladoria' }] }] })
    if (path === '/api/v1/model-credential') return json(200, { data: { configured: true, provider: 'gemini', model: 'gemini-2.5-flash',
      state: 'failing', last_error: 'authentication_failed', checked_at: null, last_success_at: null, models: MODELS } })
    if (path === '/api/v1/projects/5/model-profiles') return json(200, { data: PROFILES })
    if (path === '/api/v1/projects/5/connections') return json(200, { data: CONNECTIONS })
    if (path === '/api/v1/projects/5/mappings') return json(200, { data: MAPPINGS })
    if (path === '/api/v1/projects/5/automation') return json(200, { data: AUTOMATION })
    if (path === '/api/v1/roles') return json(200, { data: ROLES })
    if (path === '/api/v1/ai-clients') return json(200, { data: { policy: { mode: 'allowlist', egress_acknowledged_at: null },
      assistants: [{ key: 'claude-ai', name: 'Claude', kind: 'platform', allowed: true, people: [], open_url: null }],
      setup: { mcp_url: 'https://api.test/mcp/', authorization_url: 'https://api.test/authorize', token_url: 'https://api.test/token', scopes: 'andar42:read' },
      tools: { enabled: 13, total: 14 } } })
    if (path.startsWith('/api/v1/audit/events')) return json(200, path.includes('before=')
      ? { data: [TRAIL[1]], next_cursor: null } : { data: [TRAIL[0]], next_cursor: '41' })
    return json(200, { status: 'ready' })
  }))
  return calls
}

function renderAdmin(path = '/settings/members') {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const writes = (calls: Call[]) => calls.filter(call => call.method !== 'GET')

beforeEach(() => { window.localStorage.clear(); document.cookie = 'csrf_token=abc123' })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('administration access', () => {
  it('tells a member who is not an administrator that the page is not for them', async () => {
    stubServer({ ...ADMIN, roles: [] })
    renderAdmin()
    expect((await screen.findByRole('alert')).textContent).toBe('Esta página é só para o administrador e o gestor de configuração do escritório.')
    expect(screen.queryByRole('button', { name: 'Escritório Modelo' })).toBeNull()
  })

  it('links administrators to the page from the office\'s menu', async () => {
    stubServer()
    renderAdmin()
    fireEvent.keyDown(await screen.findByRole('button', { name: 'Escritório Modelo' }), { key: 'Enter' })
    expect(screen.getByRole('menuitem', { name: 'Configuração do escritório' }).getAttribute('href')).toBe('/settings')
  })
})

describe('members', () => {
  it('lists members with their roles and deactivates another member', async () => {
    const calls = stubServer()
    renderAdmin()
    expect(await screen.findByText('Administrador do escritório')).toBeTruthy()
    expect(screen.getByText('Sem papéis')).toBeTruthy()
    expect((screen.getByRole('switch', { name: 'Acesso de socia@escritorio.test' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('switch', { name: 'Acesso de bia@escritorio.test' }))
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
  it('shows what the Andar 42 team installed, what is missing and the history, and adds a carteira', async () => {
    const calls = stubServer()
    renderAdmin('/settings/projects')
    expect(await screen.findByText('Ofícios e controladoria · versão 2')).toBeTruthy()
    expect(screen.getByText('Aguardando conexão')).toBeTruthy()
    expect(screen.getByText('Falta conectar: Google Workspace')).toBeTruthy()
    expect(screen.getByText(/^Atualizado · versão 2 · /)).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Novo projeto' })).toBeNull()
    fireEvent.change(screen.getByLabelText('Nome da carteira'), { target: { value: 'Cível' } })
    fireEvent.click(screen.getByRole('button', { name: 'Nova carteira em Ofícios' }))
    await waitFor(() => expect(writes(calls).map(call => [call.path, call.body])).toEqual([
      ['/api/v1/projects/5/carteiras', { name: 'Cível' }],
    ]))
  })

  it('maps a model profile of the template to one of the office\'s models and shows what each step spent', async () => {
    const calls = stubServer()
    renderAdmin('/settings/projects')
    const section = await screen.findByRole('region', { name: 'Modelos de IA de Ofícios' })
    expect(within(section).getByText('Ler ofícios: mais preciso')).toBeTruthy()
    expect(within(section).getByText('oficio_intake.read com gemini-2.5-flash: 3 chamadas, 900 tokens de entrada e 60 de saída')).toBeTruthy()
    const model = within(section).getByLabelText('Modelo usado') as HTMLSelectElement
    expect(Array.from(model.options).map(option => option.text)).toEqual(['O padrão do escritório (gemini-2.5-flash)', 'gemini-2.5-flash', 'gemini-2.5-pro'])
    fireEvent.change(model, { target: { value: 'gemini-2.5-pro' } })
    await waitFor(() => expect(writes(calls).map(call => [call.path, call.body])).toEqual([
      ['/api/v1/projects/5/model-profiles', { profile: 'careful', model: 'gemini-2.5-pro' }],
    ]))
  })

  it('shows how many tasks a rule decided and saves the level the administrator chooses', async () => {
    const calls = stubServer(ADMIN, { 'PUT /api/v1/projects/5/automation': () => new Response(JSON.stringify({ data: AUTOMATION }), { status: 200 }) })
    renderAdmin('/settings/projects')
    const section = await screen.findByRole('region', { name: 'Automação de Ofícios' })
    expect(within(section).getByText('Decididas pela regra: 4 · por uma pessoa: 9 · aceitas pela regra e corrigidas depois: 1')).toBeTruthy()
    const level = within(section).getByLabelText('Uma pessoa confere') as HTMLSelectElement
    expect(Array.from(level.options).map(option => option.text)).toEqual(['Sempre', 'Só quando houver dúvida'])
    fireEvent.change(level, { target: { value: 'on_doubt' } })
    await waitFor(() => expect(writes(calls).map(call => [call.path, call.body])).toEqual([
      ['/api/v1/projects/5/automation', { flow: 'intake', node: 'review', level: 'on_doubt' }],
    ]))
  })
})

describe('AI model', () => {
  it('shows why the key fails and saves a new one without showing it back', async () => {
    const calls = stubServer(ADMIN, { 'POST /api/v1/model-credential/checks': () => new Response(JSON.stringify({
      data: { outcome: 'quota_exhausted', configured: true, provider: 'gemini', model: 'gemini-2.5-flash' } }), { status: 200 }) })
    renderAdmin()
    fireEvent.click(await screen.findByRole('tab', { name: 'Modelo de IA' }))
    expect((await screen.findByRole('status')).textContent).toContain('A chave foi recusada')

    const key = screen.getByLabelText('Chave de API do Gemini') as HTMLInputElement
    expect(key.type).toBe('password')
    fireEvent.change(key, { target: { value: 'A'.repeat(39) } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar chave' }))
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect([writes(calls)[0].method, writes(calls)[0].body]).toEqual(['PUT', { api_key: 'A'.repeat(39), model: 'gemini-2.5-flash' }])
    await waitFor(() => expect(key.value).toBe(''))

    fireEvent.click(screen.getByRole('button', { name: 'Testar a chave' }))
    expect((await screen.findByText('A cota da chave acabou ou o limite de uso foi atingido.'))).toBeTruthy()
  })

  it('lists the other models registered under the key, tests and removes one, and registers another', async () => {
    const calls = stubServer()
    renderAdmin()
    fireEvent.click(await screen.findByRole('tab', { name: 'Modelo de IA' }))
    const others = await screen.findByRole('region', { name: 'Outros modelos' })
    expect(within(others).getByText('gemini-2.5-pro')).toBeTruthy()
    expect(within(others).queryByText('gemini-2.5-flash')).toBeNull()  // the default is shown above, with the key
    fireEvent.click(within(others).getByRole('button', { name: 'Testar a chave com gemini-2.5-pro' }))
    fireEvent.click(within(others).getByRole('button', { name: 'Remover gemini-2.5-pro' }))
    fireEvent.change(within(others).getByLabelText('Novo modelo'), { target: { value: 'gemini-2.5-flash-lite' } })
    fireEvent.click(within(others).getByRole('button', { name: 'Cadastrar modelo' }))
    await waitFor(() => expect(writes(calls).map(call => [call.method, call.path, call.body])).toEqual([
      ['POST', '/api/v1/model-credential/checks', { model: 'gemini-2.5-pro' }],
      ['DELETE', '/api/v1/model-credential/models/2', undefined],
      ['POST', '/api/v1/model-credential/models', { model: 'gemini-2.5-flash-lite' }],
    ]))
  })
})

describe('settings home (FC6b step 5)', () => {
  it('groups the sections as cards and opens one in place', async () => {
    stubServer({ ...ADMIN, roles: ['settings_admin'] })
    renderAdmin('/settings')
    expect(await screen.findByRole('heading', { name: 'Pessoas' })).toBeTruthy()
    expect(screen.getByRole('link', { name: /Saúde O que impede/ }).getAttribute('href')).toBe('/project-health')
    fireEvent.click(screen.getByRole('link', { name: /Mesas O agente/ }))
    expect(await screen.findByRole('tab', { name: 'Mesas', selected: true })).toBeTruthy()
    expect(window.location.pathname).toBe('/settings/desks')
  })
})

describe('names and labels (roadmap WB6)', () => {
  it('previews the words as they are typed, resets one to the template\'s and saves only the changes', async () => {
    const calls = stubServer()
    renderAdmin('/settings/labels')
    const term = await screen.findByLabelText('No modelo: o ofício') as HTMLInputElement
    expect(screen.getByText('Ana aprovou o ofício')).toBeTruthy()
    expect(screen.getByText('Comece com o artigo (o, a, os, as, um, uma).')).toBeTruthy()
    const save = screen.getByRole('button', { name: 'Salvar' }) as HTMLButtonElement
    expect(save.disabled).toBe(true)

    fireEvent.change(term, { target: { value: 'a notificação' } })
    expect(screen.getByText('Ana aprovou a notificação')).toBeTruthy()
    expect(writes(calls)).toEqual([])
    expect((screen.getByLabelText('No modelo: Recepção') as HTMLInputElement).value).toBe('Entrada')
    fireEvent.click(screen.getByRole('button', { name: 'Voltar a Recepção' }))
    expect((screen.getByLabelText('No modelo: Recepção') as HTMLInputElement).value).toBe('Recepção')
    fireEvent.click(save)
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'PUT', path: '/api/v1/projects/5/labels',
      body: { locale: 'pt-BR', labels: { 'term.oficio': 'a notificação', 'desk.recepcao': null } } })]))
  })
})

describe('the gestor de configuração role', () => {
  it('is given over the whole office, without a project', async () => {
    const calls = stubServer()
    renderAdmin()
    fireEvent.click(await screen.findByRole('button', { name: 'Adicionar papel a bia@escritorio.test' }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.change(within(dialog).getByRole('combobox', { name: 'Papel' }), { target: { value: 'settings_admin' } })
    expect(within(dialog).queryByRole('combobox', { name: 'Projeto' })).toBeNull()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0].body).toEqual({ role: 'settings_admin', project_id: null, carteira_id: null, function_key: null })
  })

  it('explains that only an administrator can make a change', async () => {
    stubServer(ADMIN, { 'DELETE /api/v1/access-grants/100': () => new Response(JSON.stringify({ detail: { code: 'ACCESS_DENIED' } }), { status: 403 }) })
    renderAdmin()
    fireEvent.click(await screen.findByRole('button', { name: 'Remover o papel Administrador do escritório' }))
    expect(await screen.findByText('Só o administrador do escritório pode fazer essa mudança.')).toBeTruthy()
  })
})

describe('audit trail (FC6b step 5)', () => {
  it('shows who did what and from where, filters by kind and loads the next page', async () => {
    const calls = stubServer()
    renderAdmin('/settings/trail')
    const table = await screen.findByRole('table', { name: 'Trilha de auditoria' })
    expect(await within(table).findByText('Modelo atualizado')).toBeTruthy()
    expect(within(table).getByText('Equipe Andar 42 · ops@andar42.test')).toBeTruthy()
    expect(within(table).getByText('Projeto #5')).toBeTruthy()
    expect(within(table).getByText('10.0.0.1')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Carregar mais' }))
    expect(await within(table).findByText('Ação executada: arquivar no Drive')).toBeTruthy()
    expect(within(table).getByText('Andar 42')).toBeTruthy()
    expect(within(table).getByRole('link', { name: 'Caso #7' }).getAttribute('href')).toBe('/cases/7')
    expect(screen.queryByRole('button', { name: 'Carregar mais' })).toBeNull()
    fireEvent.change(screen.getByLabelText('Tipo de evento'), { target: { value: 'project' } })
    await waitFor(() => expect(calls.some(call => call.path.includes('action=project'))).toBe(true))
  })

  it('offers the gestor de configuração only the kinds of setting the office up', async () => {
    stubServer({ ...ADMIN, roles: ['settings_admin'] })
    renderAdmin('/settings/trail')
    const kinds = await screen.findByLabelText('Tipo de evento')
    const values = [...kinds.querySelectorAll('option')].map(option => option.getAttribute('value'))
    expect(values).toContain('project')
    expect(values).not.toContain('case')
  })
})

describe('connectors (FC6b step 6)', () => {
  it('shows each connector with its state on the settings home', async () => {
    stubServer()
    renderAdmin('/settings')
    const workspace = await screen.findByRole('link', { name: /Google Workspace/ })
    await waitFor(() => expect(workspace.textContent).toContain('Só leitura'))
    expect(screen.getByRole('link', { name: /Avisos pelo Chat/ }).textContent).toContain('Dependem do Workspace')
    expect(screen.getByRole('link', { name: /Assistentes de IA/ }).textContent).toContain('1 permitido(s)')
    expect(screen.getByRole('link', { name: /Ferramentas MCP/ }).textContent).toContain('13 de 14 ligadas')
    await waitFor(() => expect(screen.getByRole('link', { name: /Modelo de IA/ }).textContent).toContain('Com problema'))
  })

  it('tests, pauses and replaces the key of the connection, sending the key once and never showing it', async () => {
    const calls = stubServer()
    renderAdmin('/settings/workspace')
    expect(await screen.findByText('gmail.send: negada')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Testar agora' }))
    fireEvent.click(screen.getByRole('button', { name: 'Pausar' }))
    const key = '{"type": "service_account", "private_key": "secret"}'
    fireEvent.change(screen.getByLabelText('Arquivo da chave da conta de serviço (.json)'), { target: { files: [new File([key], 'k.json')] } })
    const replace = screen.getAllByRole('button', { name: 'Trocar a chave' }).at(-1)!
    await waitFor(() => expect((replace as HTMLButtonElement).disabled).toBe(false))
    fireEvent.click(replace)
    await waitFor(() => expect(writes(calls).map(call => `${call.method} ${call.path}`)).toEqual([
      'POST /api/v1/connections/9/checks', 'PUT /api/v1/connections/9/paused', 'PUT /api/v1/connections/9/key']))
    expect(writes(calls)[2].body).toEqual({ service_account_key: key })
    expect(writes(calls)[2].headers.get('Idempotency-Key')).toBeTruthy()
    expect(document.body.textContent).not.toContain('secret')
  })

  it('saves where the flow reads and writes, with the columns as field=Header lines', async () => {
    const calls = stubServer()
    renderAdmin('/settings/workspace')
    const form = await screen.findByRole('form', { name: 'Onde o fluxo lê e grava' })
    const intake = within(form).getByRole('group', { name: 'Planilha de entrada' })
    fireEvent.change(within(intake).getByLabelText('Identificador da planilha'), { target: { value: 'sheet-1' } })
    fireEvent.change(within(intake).getByLabelText('Aba'), { target: { value: 'Entrada' } })
    fireEvent.change(within(intake).getByLabelText('Coluna de identificação'), { target: { value: 'Linha' } })
    fireEvent.change(within(intake).getByLabelText('Colunas'), { target: { value: 'reference=Processo\nparty_name = Parte' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0]).toEqual(expect.objectContaining({ method: 'PUT', path: '/api/v1/projects/5/mappings', body: {
      drive_root_folder_id: 'root-1', answer_template_id: null, intake_sheet: { spreadsheet_id: 'sheet-1', tab: 'Entrada',
        key_column: 'Linha', columns: { reference: 'Processo', party_name: 'Parte' }, release_column: null, release_value: null } } }))
  })

  it('connects a project that has no connection yet', async () => {
    const calls = stubServer()
    CONNECTIONS.pop()
    renderAdmin('/settings/workspace')
    fireEvent.change(await screen.findByLabelText('Conta operadora (Drive, planilhas e Docs)'), { target: { value: 'andar42@escritorio.test' } })
    fireEvent.change(screen.getByLabelText('Caixas de entrada lidas (separadas por vírgula)'), { target: { value: 'a@escritorio.test, b@escritorio.test' } })
    fireEvent.change(screen.getByLabelText('Arquivo da chave da conta de serviço (.json)'), { target: { files: [new File(['{}'], 'k.json')] } })
    const connect = screen.getByRole('button', { name: 'Conectar' }) as HTMLButtonElement
    await waitFor(() => expect(connect.disabled).toBe(false))
    fireEvent.click(connect)
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0].body).toEqual({ operator_subject: 'andar42@escritorio.test', service_account_key: '{}',
      mailboxes: ['a@escritorio.test', 'b@escritorio.test'] })
    CONNECTIONS.push(CONNECTION)
  })
})

describe('roles page (FC6b step 9)', () => {
  beforeEach(() => { vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }) })

  it('lists the roles and opens one with its diagram and what it does by area', async () => {
    stubServer()
    renderAdmin('/settings/roles')
    fireEvent.click(await screen.findByRole('link', { name: /Gestor de configuração/ }))
    expect(screen.getByRole('heading', { level: 2, name: 'Gestor de configuração' })).toBeTruthy()
    expect(window.location.search).toBe('?role=settings_admin')
    expect(screen.getByRole('img', { name: 'Diagrama: Gestor de configuração' })).toBeTruthy()
    const does = within(screen.getByRole('region', { name: 'O que vê e faz' }))
    expect(does.getByRole('heading', { name: 'Conexões' })).toBeTruthy()
    expect(does.getByText('Convidar pessoas e cancelar convites')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Todos os papéis' }))
    expect(await screen.findByRole('heading', { name: 'Funções no projeto Ofícios' })).toBeTruthy()
  })

  it('shows the tasks of a function, the tools after each decision and who holds it', async () => {
    stubServer()
    renderAdmin('/settings/roles?project=5&function=external_approver')
    expect(await screen.findByRole('heading', { level: 2, name: 'Aprovador externo · Ofícios' })).toBeTruthy()
    const tasks = within(screen.getByRole('region', { name: 'Tarefas e o que vem depois' }))
    expect(tasks.getByText('Depois de “Aprovar e enviar”')).toBeTruthy()
    expect(tasks.getByText(/Enviar a resposta aprovada · só com aprovação/)).toBeTruthy()
    expect(tasks.getByText('nada em ferramentas: o caso volta a uma pessoa ou termina.')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Quem tem (1)' })).getByText('Marina Costa')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Quem tem (1)' })).getByText('Mensageiro').closest('li')?.textContent).toBe('MensageiroAutomação')
  })

  it('links each role on the members page to its page', async () => {
    stubServer()
    renderAdmin('/settings/members')
    expect((await screen.findByRole('link', { name: 'Administrador do escritório' })).getAttribute('href')).toBe('/settings/roles?role=tenant_admin')
  })
})

describe('the team profile (TP3, TP4)', () => {
  it('sets a member\'s seniority, keeping the profession', async () => {
    const calls = stubServer()
    renderAdmin()
    const seniority = await screen.findByLabelText('Senioridade de bia@escritorio.test') as HTMLSelectElement
    expect((screen.getByLabelText('Profissão de bia@escritorio.test') as HTMLSelectElement).value).toBe('advogado')
    fireEvent.change(seniority, { target: { value: 'pleno' } })
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'PUT', path: '/api/v1/members/11/profile',
      body: { profession: 'advogado', seniority: 'pleno' } })]))
  })

  it('sets a desk agent\'s profession, as a person\'s', async () => {
    const calls = stubServer()
    renderAdmin('/settings/desks')
    fireEvent.change(await screen.findByLabelText('Profissão de Leitor'), { target: { value: 'financeiro' } })
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'PUT',
      path: '/api/v1/projects/5/agents/controladoria/profile', body: { profession: 'financeiro', seniority: null } })]))
  })

  it('renames, adds and leaves out entries of the lists, and says when someone holds one left out', async () => {
    const calls = stubServer(ADMIN, { 'PUT /api/v1/team-profile': () => new Response(JSON.stringify({ detail: { code: 'CONFLICT' } }), { status: 409 }) })
    renderAdmin('/settings/team-profile')
    fireEvent.change(await screen.findByLabelText('Profissões: item 1'), { target: { value: ' Advogada ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Remover Financeiro' }))
    fireEvent.click(screen.getByRole('button', { name: 'Incluir em Senioridades' }))
    fireEvent.change(screen.getByLabelText('Senioridades: item 3'), { target: { value: 'Sênior' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(writes(calls)).toEqual([expect.objectContaining({ method: 'PUT', path: '/api/v1/team-profile', body: {
      professions: [{ key: 'advogado', name: 'Advogada' }],
      seniorities: [{ key: 'junior', name: 'Júnior' }, { key: 'pleno', name: 'Pleno' }, { name: 'Sênior' }] } })]))
    expect(await screen.findByText(/Alguém da equipe tem um item que saiu da lista/)).toBeTruthy()
  })
})
