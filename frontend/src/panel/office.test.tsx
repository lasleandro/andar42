// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { reloadPage } from '../services/navigation'
import { REFRESH_MS } from './PanelPage'

vi.mock('../services/navigation', () => ({ reloadPage: vi.fn() }))

const SESSION = { user: { id: 1, email: 'bia@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }
const TRIAGE = { id: 40, run_id: 4, node: 'triage', title: 'Triagem da entrada', role: 'controladoria', decisions: ['existing', 'new'],
  bound_digest: 'a'.repeat(64), due_at: '2026-12-21T20:00:00+00:00', risk: 'late', status: 'open', decision: null, simulation: false,
  entry: null, project_id: 2, desk: 'recepcao', case: null, approval: false }
const CONFLICT = { ...TRIAGE, id: 41, run_id: 5, node: 'conflict', title: 'Verificação de conflito', risk: 'on_time', desk: 'cadastro' }
const DESKS = [
  { key: 'recepcao', title: 'Recepção', state: 'awaiting_data', tasks: 1, late: 1, stalled: 0 },
  { key: 'cadastro', title: 'Cadastro', state: 'awaiting_data', tasks: 1, late: 0, stalled: 0 },
  { key: 'arquivo', title: 'Arquivo', state: 'failure', tasks: 0, late: 0, stalled: 1 },
]
const OFFICE = { revision: 'r1', generated_at: '2026-12-21T12:00:00+00:00', items: [TRIAGE, CONFLICT],
  stalled: [{ run_id: 6, project_id: 2, status: 'suspended', node: 'file', desk: 'arquivo', simulation: false }],
  project: { id: 2, name: 'Ofícios' }, columns: 3, desks: DESKS, unplaced: 0 }
// The triage of run 4 was decided: the run now waits on the conflict check at the registry desk.
const MOVED = { ...OFFICE, revision: 'r2', items: [{ ...CONFLICT, id: 42, run_id: 4 }, CONFLICT],
  desks: [{ ...DESKS[0], state: 'free', tasks: 0, late: 0 }, { ...DESKS[1], tasks: 2 }, DESKS[2]] }

const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const RULES = { name: 'Triador', kind: 'rules', does: 'Cruza a entrada com os casos.' }
const TEAM = [
  { key: 'recepcao', title: 'Recepção', agent: RULES, people: [{ user_id: 1, name: 'Bia', avatar: AVATAR, you: true }] },
  { key: 'cadastro', title: 'Cadastro', agent: { ...RULES, name: 'Cadastrador' }, people: [] },
  { key: 'arquivo', title: 'Arquivo', agent: { name: 'Leitor', kind: 'ai', does: 'Lê o ofício com o modelo.' }, people: [] },
]

function stubServer(offices = [OFFICE]) {
  let reads = 0
  vi.stubGlobal('fetch', vi.fn(async (path: string) => {
    const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
    if (path === '/api/v1/auth/session') return json(SESSION)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/office') return json({ data: [{ id: 2, name: 'Ofícios', template_key: 'juridico_oficios' }] })
    if (path === '/api/v1/office/2') return json({ data: offices[Math.min(reads++, offices.length - 1)] })
    if (path === '/api/v1/office/2/team') return json({ data: TEAM })
    if (path.startsWith('/api/v1/office/2/network')) return json({ data: { days: Number(path.split('days=')[1]), since: '2026-12-14T12:00:00+00:00',
      desks: TEAM, total: path.endsWith('days=1') ? 0 : 5, edges: path.endsWith('days=1') ? [] : [
        { from: 'recepcao', to: 'cadastro', count: 3, approval: true }, { from: 'cadastro', to: 'arquivo', count: 2, approval: false }] } })
    if (path === '/api/v1/tasks/queue') return json({ data: [TRIAGE, CONFLICT], next: null, revision: 'r1', total: 2 })
    if (path === '/api/v1/tasks/40') return json({ data: { ...TRIAGE, bound: {}, candidates: [] } })
    if (path === '/api/v1/alerts') return json({ data: [] })
    return new Response('{}', { status: 404 })
  }))
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const desks = () => within(screen.getByRole('group', { name: 'Mesas do escritório' }))
const toggle = () => within(screen.getByRole('navigation', { name: 'Ver o trabalho como' }))

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); window.history.replaceState(null, '', '/') })

describe('office', () => {
  it('shows each desk with its state and counts, and a desk lists its tasks and its stalled runs', async () => {
    stubServer()
    renderAt('/office')
    const recepcao = await screen.findByRole('button', { name: /Recepção/ })
    expect(recepcao.textContent).toContain('Aguardando dados')
    expect(recepcao.textContent).toContain('1 atrasada(s)')
    expect(desks().getByRole('button', { name: /Arquivo/ }).textContent).toContain('Com falha')

    fireEvent.click(desks().getByRole('button', { name: /Arquivo/ }))
    expect((await screen.findByRole('status')).textContent).toContain('Execução 6 suspensa')
    expect(window.location.search).toBe('?desk=arquivo')

    fireEvent.click(desks().getByRole('button', { name: /Recepção/ }))
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(window.location.search).toBe('?desk=recepcao&task=40')
  })

  it('previews each desk\'s next tasks and opens one of the person\'s tasks on its desk', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Cartões' }))
    const group = await screen.findByRole('group', { name: 'Mesas do escritório' })
    expect(group.textContent).toContain('Verificação de conflito')
    expect(window.localStorage.getItem('andar42.office.look')).toBe('cards')

    const mine = (await screen.findByRole('heading', { name: 'Minhas tarefas' })).closest('[data-slot="card"]') as HTMLElement
    fireEvent.click(within(mine).getByRole('link', { name: /Triagem da entrada/ }))
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(desks().getByRole('button', { name: /Recepção/ }).getAttribute('aria-pressed')).toBe('true')
    expect(window.location.search).toBe('?desk=recepcao&task=40')
  })

  it('opens on the room, and a desk shows who works there and its agent', async () => {
    stubServer()
    renderAt('/office')
    expect((await screen.findByRole('button', { name: 'Sala' })).getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByRole('img', { name: /Sala do escritório em pixel art/ })).toBeTruthy()

    fireEvent.click(desks().getByRole('button', { name: /Recepção/ }))
    expect(await screen.findByRole('heading', { name: 'Recepção' })).toBeTruthy()
    expect(await screen.findByText('Bia')).toBeTruthy()
    expect(screen.getByText('Triador')).toBeTruthy()
    expect(screen.getByText('Automação')).toBeTruthy()
  })

  it('draws who passed cases to whom, with the same hand-offs in words, for the period chosen (FC6b step 7)', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Rede' }))
    expect(await screen.findByRole('img', { name: 'Rede do escritório: quem passa casos para quem' })).toBeTruthy()
    const words = (await screen.findByRole('heading', { name: 'As passagens em texto' })).closest('section') as HTMLElement
    expect([...words.querySelectorAll('li')].map(li => li.textContent)).toEqual([
      'Recepção → Cadastro: 3 caso(s), com decisão de uma pessoa', 'Cadastro → Arquivo: 2 caso(s)'])
    expect(window.localStorage.getItem('andar42.office.look')).toBe('network')

    fireEvent.click(screen.getByRole('button', { name: 'Hoje' }))
    expect(await screen.findByText('Nenhuma passagem neste período.')).toBeTruthy()
    expect(screen.getByText('0 passagem(ns) no período')).toBeTruthy()
  })

  it('shows the team, people and agents side by side by desk, in a dialog', async () => {
    stubServer()
    renderAt('/office')
    fireEvent.click(await screen.findByRole('button', { name: 'Equipe' }))
    const dialog = await screen.findByRole('dialog', { name: 'A equipe do escritório' })
    const recepcao = within(within(dialog).getByRole('list', { name: 'Quem trabalha em Recepção' }))
    expect(recepcao.getByText('Bia')).toBeTruthy()
    expect(recepcao.getByText('Triador')).toBeTruthy()
    const arquivo = within(within(dialog).getByRole('list', { name: 'Quem trabalha em Arquivo' }))
    expect(arquivo.getByText('Agente de IA')).toBeTruthy()
    expect(arquivo.getByText('Ninguém do escritório nesta mesa ainda.')).toBeTruthy()

    fireEvent.keyDown(dialog, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('keeps the selected task when the person switches between the panel and the office (H15)', async () => {
    stubServer()
    renderAt('/panel')
    fireEvent.click(await screen.findByRole('button', { name: /Triagem da entrada/ }))
    const toOffice = toggle().getByRole('link', { name: 'Escritório' })
    expect(toOffice.getAttribute('href')).toBe('/office?task=40')
    cleanup()

    renderAt('/office?task=40')
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
    expect(desks().getByRole('button', { name: /Recepção/ }).getAttribute('aria-pressed')).toBe('true')
    expect(toggle().getByRole('link', { name: 'Painel' }).getAttribute('href')).toBe('/panel?task=40')
    cleanup()

    renderAt('/panel?task=40')
    expect(await screen.findByRole('heading', { name: 'Triagem da entrada' })).toBeTruthy()
  })

  it('announces a case that moved to another desk and marks the desk that received it', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    stubServer([OFFICE, MOVED])
    renderAt('/office')
    await screen.findByRole('button', { name: /Cadastro/ })
    vi.advanceTimersByTime(REFRESH_MS)

    await waitFor(() => expect(document.querySelector('[aria-live="polite"]')?.textContent)
      .toBe('Um caso passou de Recepção para Cadastro.'))
    expect(desks().getByRole('button', { name: /Cadastro/ }).className).toContain('is-receiving')
    expect(desks().getByRole('button', { name: /Recepção/ }).className).not.toContain('is-receiving')
  })

  it('offers the person\'s other offices when this one has no project', async () => {
    const fetchMock = vi.fn(async (path: string) => {
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
      if (path === '/api/v1/auth/session') return json(SESSION)
      if (path === '/api/v1/auth/tenants') return json({ data: [{ id: 3, display_name: 'Escritório Modelo', current: true },
        { id: 4, display_name: 'Escritório de demonstração', current: false }] })
      if (path === '/api/v1/office') return json({ data: [] })
      if (path === '/api/v1/auth/tenant') return json(SESSION)
      return new Response('{}', { status: 404 })
    })
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/office')
    expect(await screen.findByText('Você ainda não tem acesso a nenhum projeto.')).toBeTruthy()
    fireEvent.click(await screen.findByRole('button', { name: 'Ir para Escritório de demonstração' }))
    await waitFor(() => expect(reloadPage).toHaveBeenCalledTimes(1))
    const [, init] = fetchMock.mock.calls.find(([path]) => path === '/api/v1/auth/tenant') as unknown as [string, RequestInit]
    expect(init.body).toBe(JSON.stringify({ tenant_id: 4 }))
  })
})
