// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../../App'
import { LocaleProvider } from '../../locale'
import { ToastProvider } from '../../ui/ToastContext'

const SESSION = { user: { id: 1, email: 'op@kognita.test', platform_operator: true }, tenant: { id: 1, display_name: 'Kognita' }, roles: [] }
const TENANTS = [
  { id: 1, key: 'kognita', name: 'Kognita', status: 'active', domain: 'kognita.test', created_at: '2026-12-01T12:00:00+00:00' },
  { id: 3, key: 'escritorio', name: 'Escritório Modelo', status: 'active', domain: 'escritorio.test', created_at: '2026-12-21T12:00:00+00:00' },
]
const version = (v: string, status: string) => ({ version: v, status, revision: 1, digest: null, based_on: null, notes: null,
  created_at: '2026-12-20T12:00:00+00:00', published_at: null })
const TEMPLATES = [
  { key: 'oficios', name: 'Ofícios', visibility: 'public', for_tenant_id: null, created_at: '2026-12-20T12:00:00+00:00',
    versions: [version('1', 'published'), version('2', 'published'), version('3', 'draft')] },
  { key: 'contas', name: 'Contas a pagar', visibility: 'public', for_tenant_id: null, created_at: '2026-12-20T12:00:00+00:00',
    versions: [version('1', 'published')] },
]
const PROJECTS = [{ id: 7, project_key: 'oficios', name: 'Ofícios do escritório', template_key: 'oficios', template_version: '1',
  template_name: 'Ofícios', status: 'active', missing: [], carteiras: [],
  history: [{ action: 'installed', at: '2026-12-21T12:00:00+00:00', to: '1', notes: null }] }]
const FLOW = { id: 'intake', version: 1, title: 'Entrada', start: 'ask',
  nodes: { ask: { type: 'human.task', title: 'Conferir', role: 'controladoria', decisions: ['ok'], routes: { ok: 'end' } },
    end: { type: 'conclusion', outcome: 'done' } } }
const DRAFT = { template_key: 'oficios', version: '3', status: 'draft', revision: 4, based_on: '2', layout: {},
  files: { 'flows/intake.yaml': { text: 'id: intake\n', content: FLOW }, 'template.yaml': { text: 'key: oficios\n', content: {} },
    'office.yaml': { text: 'columns: 2\n', content: { columns: 2, desks: [{ key: 'triagem', title: 'Triagem', nodes: ['ask'] }, { key: 'arquivo', title: 'Arquivo', nodes: [] }] } },
    'vocabulary.yaml': { text: 'terms: {}\n', content: { terms: { oficio: { 'pt-BR': 'o ofício', 'en-US': 'the letter' } } } } } }
const PALETTE = { node_types: [], functions: [], flows: [], types: [], roles: ['controladoria'], desks: [],
  capabilities: [{ key: 'mail.send_approved', system: 'gmail', protected: true, parameters: [] }] }
const COMPARISON = { files_changed: [], flows: [{ flow: 'intake', status: 'changed', nodes_added: ['end'], nodes_removed: ['old'],
  nodes_changed: [], words: [], routes: [{ node: 'ask', label: 'ok', from: 'old', to: 'end' }] }] }

type Call = { method: string; path: string; body: unknown; ifMatch?: string }

function stubServer(problems: unknown[] = [], draft: unknown = DRAFT, palette: unknown = PALETTE) {
  const calls: Call[] = []
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    const ifMatch = new Headers(init.headers).get('If-Match') ?? undefined
    calls.push({ method, path, body: init.body ? JSON.parse(init.body as string) : undefined, ifMatch })
    const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(200, SESSION)
    if (path === '/api/v1/platform/tenants') return json(200, { data: TENANTS })
    if (path.startsWith('/api/v1/platform/templates?')) return json(200, { data: TEMPLATES, next_cursor: null })
    if (path === '/api/v1/platform/templates/oficios') return json(200, { data: TEMPLATES[0] })
    if (path === '/api/v1/platform/templates/oficios/drafts/3') return json(200, { data: draft })
    if (path.endsWith('/drafts/3/problems')) return json(200, { data: { revision: 4, problems, reach: {} } })
    if (path.endsWith('/drafts/3/catalog')) return json(200, { data: palette })
    if (path.startsWith('/api/v1/platform/templates/oficios/compare?')) return json(200, { data: COMPARISON })
    if (path === '/api/v1/platform/tenants/3/projects' && method === 'GET') return json(200, { data: PROJECTS })
    if (path.includes('/drafts/3/files/')) {
      const body = JSON.parse(init.body as string) as { text?: string; content?: unknown }
      return json(200, { data: { revision: 5, path, text: body.text ?? 'id: intake\n', content: body.content ?? {} } })
    }
    if (path === '/api/v1/platform/templates' && method === 'POST') {
      return json(201, { data: { ...TEMPLATES[1], key: 'novo', name: 'Novo', versions: [version('1', 'draft')] } })
    }
    if (method !== 'GET') return json(200, { data: PROJECTS[0] })
    return json(200, { data: [] })
  }))
  return calls
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}
const writes = (calls: Call[]) => calls.filter(call => call.method !== 'GET')

beforeEach(() => {
  window.localStorage.clear()
  document.cookie = 'csrf_token=abc123'
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('templates on the platform console (WB0)', () => {
  it('lists templates with their versions, opens the draft, creates one and sets who may install it', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=templates')
    expect(await screen.findByText('Rascunho v3')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Novo rascunho a partir da v1' })).toBeTruthy()  // contas has no draft

    fireEvent.click(screen.getByRole('button', { name: 'Novo rascunho a partir da v1' }))
    await waitFor(() => expect(writes(calls)[0]).toEqual(
      { method: 'POST', path: '/api/v1/platform/templates/contas/drafts', body: { from_version: '1' }, ifMatch: undefined }))
  })

  it('creates a template and opens it in the builder', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=templates')
    await screen.findByText('Rascunho v3')
    fireEvent.change(screen.getByLabelText('Nome do modelo'), { target: { value: 'Novo' } })
    fireEvent.change(screen.getByLabelText('Chave do modelo'), { target: { value: 'novo' } })
    fireEvent.click(screen.getByRole('button', { name: 'Criar e abrir no construtor' }))
    await waitFor(() => expect(window.location.pathname).toBe('/platform/templates/novo/1'))
    expect(writes(calls)[0].body).toEqual({ key: 'novo', name: 'Novo', visibility: 'public', for_tenant_id: null })
  })
})

describe('installations in a tenant (WB4)', () => {
  it('upgrades a project only after the operator types the tenant name', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=installations')
    fireEvent.change(await screen.findByLabelText('Cliente'), { target: { value: '3' } })
    const list = within(await screen.findByRole('list', { name: 'Projetos do cliente' }))
    fireEvent.click(list.getByRole('button', { name: 'Atualizar para v2' }))
    expect(list.queryByRole('button', { name: 'Desfazer a atualização' })).toBeNull()  // no upgrade yet

    const dialog = within(await screen.findByRole('dialog'))
    const apply = dialog.getByRole('button', { name: 'Aplicar' }) as HTMLButtonElement
    fireEvent.change(dialog.getByLabelText('Digite o nome do cliente para confirmar: Escritório Modelo'), { target: { value: 'Kognita' } })
    expect(apply.disabled).toBe(true)
    fireEvent.change(dialog.getByLabelText('Digite o nome do cliente para confirmar: Escritório Modelo'), { target: { value: 'Escritório Modelo' } })
    fireEvent.click(apply)
    await waitFor(() => expect(writes(calls)).toEqual([{ method: 'POST', path: '/api/v1/platform/tenants/3/projects/7/upgrade',
      body: { tenant_name: 'Escritório Modelo', notes: null, version: '2' }, ifMatch: undefined }]))
  })

  it('starts on the tenant named in the address, as the offices page opens it', async () => {
    stubServer()
    renderAt('/platform?tab=installations&tenant=3')
    expect(((await screen.findByLabelText('Cliente')) as HTMLSelectElement).value).toBe('3')
  })

  it('installs a published version as a new project', async () => {
    const calls = stubServer()
    renderAt('/platform?tab=installations')
    fireEvent.change(await screen.findByLabelText('Cliente'), { target: { value: '3' } })
    await screen.findByRole('list', { name: 'Projetos do cliente' })
    fireEvent.change(screen.getByLabelText('Modelo'), { target: { value: 'oficios' } })
    expect((screen.getByLabelText('Versão') as HTMLSelectElement).value).toBe('2')  // the last published, never the draft
    fireEvent.change(screen.getByLabelText('Nome do projeto'), { target: { value: 'Ofícios 2' } })
    fireEvent.change(screen.getByLabelText('Chave do projeto'), { target: { value: 'oficios-2' } })
    fireEvent.click(screen.getByRole('button', { name: 'Instalar' }))
    const dialog = within(await screen.findByRole('dialog'))
    fireEvent.change(dialog.getByLabelText(/Digite o nome do cliente/), { target: { value: 'Escritório Modelo' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Aplicar' }))
    await waitFor(() => expect(writes(calls)[0]).toEqual({ method: 'POST', path: '/api/v1/platform/tenants/3/projects', ifMatch: undefined,
      body: { tenant_name: 'Escritório Modelo', notes: null, template_key: 'oficios', version: '2', project_key: 'oficios-2', name: 'Ofícios 2' } }))
  })
})

describe('template builder (WB2, WB3)', () => {
  it('edits a step from the list and saves the flow from the draft revision', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    expect(await screen.findByRole('heading', { name: 'Ofícios' }, { timeout: 3000 })).toBeTruthy()
    expect(screen.getByText('Pronto para publicar')).toBeTruthy()
    fireEvent.click(screen.getByRole('tab', { name: 'Lista' }))
    fireEvent.click(screen.getByRole('button', { name: /Conferir/ }))
    const inspector = within(screen.getByRole('complementary', { name: 'Passo ask' }))
    const title = inspector.getByLabelText('Título')
    fireEvent.change(title, { target: { value: 'Conferir o ofício' } })
    fireEvent.blur(title)
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    const [saved] = writes(calls)
    expect(saved.path).toBe('/api/v1/platform/templates/oficios/drafts/3/files/flows/intake.yaml')
    expect(saved.ifMatch).toBe('4')
    expect((saved.body as { content: typeof FLOW }).content.nodes.ask.title).toBe('Conferir o ofício')
  })

  it('reads the draft again when the window gets the focus back and it changed elsewhere (roadmap BM3)', async () => {
    const current = structuredClone(DRAFT)
    const calls = stubServer([], current)
    renderAt('/platform/templates/oficios/3')
    expect(await screen.findByRole('heading', { name: 'Ofícios' }, { timeout: 3000 })).toBeTruthy()
    const reads = () => calls.filter(call => call.path === '/api/v1/platform/templates/oficios/drafts/3').length
    const before = reads()
    fireEvent.focus(window)  // nothing changed: the draft is read, and the screen stays as it is
    await waitFor(() => expect(reads()).toBe(before + 1))
    current.revision = 6
    current.files['flows/intake.yaml'].content.nodes.ask.title = 'Conferir pelo assistente'
    fireEvent.focus(window)
    expect(await screen.findByText(/O rascunho mudou em outro lugar/)).toBeTruthy()
    fireEvent.click(screen.getByRole('tab', { name: 'Lista' }))
    expect(screen.getByRole('button', { name: /Conferir pelo assistente/ })).toBeTruthy()
    expect(screen.getAllByText(/O rascunho mudou em outro lugar/)).toHaveLength(1)
    expect(writes(calls)).toEqual([])
  })

  it('saves another part as checked text and keeps publishing closed while there are problems', async () => {
    const calls = stubServer([{ rule: 'route', node: 'ask', detail: 'A decisão ok não leva a lugar nenhum.', file: 'flows/intake.yaml' }])
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('button', { name: '1 problema(s) para publicar' }, { timeout: 3000 }))
    expect(screen.getByRole('heading', { name: '1 problema(s) para publicar' })).toBeTruthy()
    fireEvent.change(screen.getByLabelText('O que muda nesta versão'), { target: { value: 'Nova etapa' } })
    expect((screen.getByRole('button', { name: 'Publicar' }) as HTMLButtonElement).disabled).toBe(true)

    fireEvent.click(within(screen.getByRole('navigation', { name: 'Partes do modelo' })).getByRole('button', { name: 'Modelo' }))
    fireEvent.click(screen.getByRole('tab', { name: 'YAML' }))  // the settings open as a form
    fireEvent.change(screen.getByRole('textbox', { name: 'Modelo' }), { target: { value: 'key: oficios\nname: Ofícios\n' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    await waitFor(() => expect(writes(calls)).toEqual([{ method: 'PUT', path: '/api/v1/platform/templates/oficios/drafts/3/files/template.yaml',
      body: { text: 'key: oficios\nname: Ofícios\n' }, ifMatch: '4' }]))
  })

  it('adds an action from the palette, grouped by its system, ending the flow until it is drawn elsewhere', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('button', { name: 'Incluir passo' }, { timeout: 3000 }))
    const palette = within(screen.getByRole('region', { name: 'Peças do fluxo' }))
    expect(palette.getByText('Gmail')).toBeTruthy()
    fireEvent.click(palette.getByRole('button', { name: /mail.send_approved/ }))
    const flowWrites = () => writes(calls).filter(call => call.path.endsWith('flows/intake.yaml'))
    await waitFor(() => expect(flowWrites()).toHaveLength(1))
    const { content } = flowWrites()[0].body as { content: typeof FLOW }
    expect(content.nodes).toHaveProperty('send_approved')
    expect((content.nodes as Record<string, unknown>).send_approved).toMatchObject({ type: 'connector.call', capability: 'mail.send_approved',
      routes: { ok: 'end', unknown: 'end', denied: 'end' } })
  })

  it('draws a comparison with a published version on the flow, with the removed steps named', async () => {
    stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('button', { name: 'Comparar versões' }, { timeout: 3000 }))
    fireEvent.click(screen.getByRole('button', { name: 'Comparar' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Ver no desenho' }))
    fireEvent.click(screen.getByRole('tab', { name: 'Lista' }))
    const status = await screen.findByRole('status')
    expect(within(status).getByText('Diferenças em relação à versão publicada')).toBeTruthy()
    expect(within(status).getByText('Passos retirados: old')).toBeTruthy()
    expect(within(screen.getByRole('button', { name: /^Conferir/ })).getByText('mudou')).toBeTruthy()
    expect(within(screen.getByRole('button', { name: /^end/ })).getByText('novo')).toBeTruthy()
  })

  it('moves a step to another desk from its inspector, saving the office', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('tab', { name: 'Lista' }, { timeout: 3000 }))
    fireEvent.click(screen.getByRole('button', { name: /^Conferir/ }))
    const inspector = within(screen.getByRole('complementary', { name: 'Passo ask' }))
    expect((inspector.getByLabelText('Mesa') as HTMLSelectElement).value).toBe('triagem')
    fireEvent.change(inspector.getByLabelText('Mesa'), { target: { value: 'arquivo' } })
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect(writes(calls)[0].path).toBe('/api/v1/platform/templates/oficios/drafts/3/files/office.yaml')
    expect((writes(calls)[0].body as { content: { desks: { nodes: string[] }[] } }).content.desks.map(desk => desk.nodes)).toEqual([[], ['ask']])
  })

  it('puts a new step on an exit from its "+", chaining it to where the exit went', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    await screen.findByRole('heading', { name: 'Ofícios' }, { timeout: 3000 })
    fireEvent.click(screen.getByLabelText('Incluir passo na saída ok'))
    const palette = within(screen.getByRole('region', { name: 'Peças do fluxo' }))
    expect(palette.getByText('Entra depois de Conferir, na saída ok')).toBeTruthy()
    fireEvent.change(palette.getByRole('textbox', { name: 'Buscar passos e ações' }), { target: { value: 'espera' } })
    expect(palette.queryByText('Gmail')).toBeNull()
    fireEvent.click(palette.getByRole('button', { name: /Espera/ }))
    await waitFor(() => expect(writes(calls).filter(call => call.path.endsWith('flows/intake.yaml'))).toHaveLength(1))
    const { content } = writes(calls).find(call => call.path.endsWith('flows/intake.yaml'))?.body as { content: typeof FLOW }
    expect(content.nodes.ask.routes).toEqual({ ok: 'timer' })
    expect((content.nodes as Record<string, unknown>).timer).toMatchObject({ type: 'wait.timer', next: 'end' })
  })

  it('adds the starting point to a draft without types nor flows, from the case plan, one save after the other', async () => {
    const starter = { 'ontology.yaml': { types: { item: { states: ['received', 'done'] } } }, 'flows/intake.yaml': { id: 'intake' },
      'vocabulary.yaml': { terms: { item: { 'pt-BR': 'o item' } } } }
    const words = { terms: { oficio: { 'pt-BR': 'o ofício' } }, sources: { gmail: { 'pt-BR': 'a caixa' } } }
    const draft = { ...DRAFT, files: { ...DRAFT.files, 'vocabulary.yaml': { text: 'terms: {}\n', content: words } } }
    const calls = stubServer([], draft, { ...PALETTE, starter })
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(within(await screen.findByRole('navigation', { name: 'Partes do modelo' }, { timeout: 3000 })).getByRole('button', { name: 'Plano do caso' }))
    fireEvent.click(screen.getByRole('button', { name: 'Usar o ponto de partida' }))
    await waitFor(() => expect(writes(calls).map(call => call.path.split('/drafts/3/files/')[1])).toEqual(
      ['ontology.yaml', 'flows/intake.yaml', 'vocabulary.yaml', 'template.yaml']))
    expect(writes(calls).map(call => call.ifMatch)).toEqual(['4', '5', '5', '5'])  // each from the revision the last gave
    // the draft's own words stay beside the starter's, and its sections the starter lacks stay too
    const saved = (writes(calls)[2].body as { content: { terms: Record<string, unknown>; sources?: unknown } }).content
    expect(saved.terms).toEqual({ item: { 'pt-BR': 'o item' }, oficio: { 'pt-BR': 'o ofício' } })
    expect(saved.sources).toEqual(words.sources)
    expect((writes(calls)[3].body as { content: { intake_flow: string } }).content.intake_flow).toBe('intake')
  })

  it('makes the first step put in a new template\'s flow its start, going to the end it started at', async () => {
    const starter = { id: 'intake', version: 1, title: 'Entrada', start: 'end', nodes: { end: { type: 'conclusion', outcome: 'done' } } }
    const calls = stubServer([], { ...DRAFT, files: { ...DRAFT.files, 'flows/intake.yaml': { text: 'id: intake\n', content: starter } } })
    renderAt('/platform/templates/oficios/3')
    const palette = within(await screen.findByRole('region', { name: 'Peças do fluxo' }, { timeout: 3000 }))  // open on a near-empty flow
    fireEvent.click(palette.getByRole('button', { name: /Tarefa de uma pessoa/ }))
    const flowWrites = () => writes(calls).filter(call => call.path.endsWith('flows/intake.yaml'))
    await waitFor(() => expect(flowWrites()).toHaveLength(1))
    const { content } = flowWrites()[0].body as { content: typeof FLOW }
    expect(content.start).toBe('task')
    expect(content.nodes).toMatchObject({ task: { type: 'human.task', routes: { done: 'end' } } })
  })

  it('takes a selected step away with Delete and brings it back with Ctrl+Z, as in a drawing tool', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    await screen.findByRole('heading', { name: 'Ofícios' }, { timeout: 3000 })
    const flowWrites = () => writes(calls).filter(call => call.path.endsWith('flows/intake.yaml'))
    fireEvent.click(document.querySelector('.react-flow__node[data-id="ask"]') as HTMLElement)
    fireEvent.keyDown(document.querySelector('.studio-stage') as HTMLElement, { key: 'Delete' })
    await waitFor(() => expect(flowWrites()).toHaveLength(1))
    expect(Object.keys((flowWrites()[0].body as { content: typeof FLOW }).content.nodes)).toEqual(['end'])
    fireEvent.keyDown(document.querySelector('.studio-stage') as HTMLElement, { key: 'z', ctrlKey: true })
    await waitFor(() => expect(flowWrites()).toHaveLength(2))
    expect((flowWrites()[1].body as { content: typeof FLOW }).content).toEqual(FLOW)
  })

  it('opens a step in full and connects an exit by choosing where it goes', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('tab', { name: 'Lista' }, { timeout: 3000 }))
    fireEvent.click(screen.getByRole('button', { name: /^end/ }))
    const details = within(screen.getByRole('dialog'))
    expect(details.getByText('Vem de')).toBeTruthy()
    expect(details.getByRole('button', { name: 'Conferir' })).toBeTruthy()
    fireEvent.click(details.getByRole('button', { name: 'Conferir' }))  // goes to the step before
    fireEvent.change(within(screen.getByRole('dialog')).getByLabelText('ok vai para'), { target: { value: 'ask' } })
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    expect((writes(calls)[0].body as { content: typeof FLOW }).content.nodes.ask.routes).toEqual({ ok: 'ask' })
  })

  it('keeps a task\'s exits in step with its decisions, so the definition the server parses names one route each', async () => {
    const calls = stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(await screen.findByRole('tab', { name: 'Lista' }, { timeout: 3000 }))
    fireEvent.click(screen.getByRole('button', { name: /^Conferir/ }))
    const decisions = within(screen.getByRole('dialog')).getByLabelText('Decisões (separadas por vírgula)')
    fireEvent.change(decisions, { target: { value: 'ok, returned' } })
    fireEvent.blur(decisions)
    await waitFor(() => expect(writes(calls)).toHaveLength(1))
    const { content } = writes(calls)[0].body as { content: typeof FLOW }
    expect(content.nodes.ask).toMatchObject({ decisions: ['ok', 'returned'], routes: { ok: 'end', returned: 'end' } })
    // an exit that must go somewhere offers no empty choice
    expect(within(screen.getByRole('dialog')).getByLabelText('ok vai para').querySelector('option[value=""]')).toBeNull()
  })

  it('says what the case plan needs when the draft has no types nor flows yet, instead of empty lists', async () => {
    stubServer()
    renderAt('/platform/templates/oficios/3')
    fireEvent.click(within(await screen.findByRole('navigation', { name: 'Partes do modelo' }, { timeout: 3000 })).getByRole('button', { name: 'Plano do caso' }))
    expect(screen.getByRole('note').textContent).toContain('O plano do caso escolhe entre os tipos e os fluxos do modelo')
    fireEvent.click(screen.getByRole('button', { name: 'Incluir gatilho' }))
    const type = screen.getByLabelText('Tipo') as HTMLSelectElement
    expect(type.disabled).toBe(true)
    expect(type.textContent).toBe('Sem tipos ainda')
    fireEvent.click(screen.getByRole('button', { name: /Declarar tipos/ }))
    expect(screen.getByRole('button', { name: 'Tipos', current: true })).toBeTruthy()
  })
})
