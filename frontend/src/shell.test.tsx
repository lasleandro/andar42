// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from './App'
import { LocaleProvider } from './locale'
import { replacePage } from './services/navigation'
import { ToastProvider } from './ui/ToastContext'

vi.mock('./services/navigation', () => ({ reloadPage: vi.fn(), replacePage: vi.fn() }))

const session = (roles: string[], operator: boolean) => ({
  user: { id: 1, email: 'ana@escritorio.test', platform_operator: operator }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles })

function renderAs(roles: string[], path = '/', projects: unknown[] = [], operator = false) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/v1/auth/session') return new Response(JSON.stringify(session(roles, operator)), { status: 200 })
    if (url === '/api/v1/office') return new Response(JSON.stringify({ data: projects }), { status: 200 })
    if (url.startsWith('/api/v1/cases?search=')) return new Response(JSON.stringify({ data: url.includes('maria')
      ? [{ id: 7, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
        folder_id: null, opened_at: null }] : [] }), { status: 200 })
    if (url === '/api/v1/ai-clients') return new Response(JSON.stringify({ data: { policy: { mode: 'allowlist', egress_acknowledged_at: null },
      assistants: [], setup: null, tools: { enabled: 0, total: 0 } } }), { status: 200 })
    return new Response(JSON.stringify({ data: [] }), { status: 200 })
  }))
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

const areas = () => within(screen.getByRole('navigation', { name: 'Áreas' })).getAllByRole('link').map(link => link.textContent)

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.mocked(replacePage).mockClear(); window.history.replaceState(null, '', '/') })

describe('where a person starts (FC6b step 1)', () => {
  it('offers the office administrator the settings and the office', async () => {
    renderAs(['tenant_admin'])
    const settings = await screen.findByRole('link', { name: /Configuração do escritório Pessoas, papéis/ })
    expect(settings.getAttribute('href')).toBe('/settings')
    expect(screen.getByRole('link', { name: /Escritório As mesas/ }).getAttribute('href')).toBe('/office')
    expect(screen.queryByRole('link', { name: /Configuração da plataforma/ })).toBeNull()
    expect(replacePage).not.toHaveBeenCalled()
  })

  it('offers a platform operator what the platform does in this office too', async () => {
    renderAs(['tenant_admin'], '/', [], true)
    expect((await screen.findByRole('link', { name: /Plataforma neste escritório A situação deste escritório/ })).getAttribute('href')).toBe('/platform/office')
    expect(screen.getByRole('link', { name: /Configuração do escritório Pessoas, papéis/ })).toBeTruthy()
  })

  it('offers a platform operator who only configures the office both settings', async () => {
    renderAs(['settings_admin'], '/', [], true)
    expect(await screen.findByRole('link', { name: /Plataforma neste escritório/ })).toBeTruthy()
    expect(screen.queryByRole('link', { name: /Escritório As mesas/ })).toBeNull()
    expect(replacePage).not.toHaveBeenCalled()
  })

  it('lists the projects on the office card when the office has more than one', async () => {
    renderAs(['tenant_admin'], '/', [{ id: 2, name: 'Ofícios', template_key: 'oficios' }, { id: 5, name: 'Contratos', template_key: 'oficios' }])
    const list = within(await screen.findByRole('list', { name: 'Projetos do escritório' }))
    expect(list.getByRole('link', { name: 'Contratos' }).getAttribute('href')).toBe('/office?project=5')
  })

  it.each([
    [['settings_admin'], '/settings'],
    [['operator'], '/office'],
    [[], '/office'],
  ])('takes a person with roles %j straight to %s', async (roles, target) => {
    renderAs(roles)
    await waitFor(() => expect(replacePage).toHaveBeenCalledWith(target))
  })
})

describe('the header areas', () => {
  it('shows the gestor de configuração no area of the office\'s work, and the settings in the office\'s menu', async () => {
    renderAs(['settings_admin'], '/settings')
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(areas()).toEqual(['Início'])
    fireEvent.keyDown(within(screen.getByRole('banner')).getByRole('button', { name: 'Escritório Modelo' }), { key: 'Enter' })
    expect(screen.getByRole('menuitem', { name: 'Configuração do escritório' }).getAttribute('href')).toBe('/settings')
  })

  it('shows an operator the start, the Painel and the office\'s places, not the settings (D-PU2)', async () => {
    renderAs(['operator'], '/office')
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(areas()).toEqual(['Início', 'Painel', 'Escritório', 'Rede', 'Eventos'])
  })

  it('marks each tab current on its own pages, and the Painel\'s opens the view used last (D-PU2)', async () => {
    const tab = async (name: string) => within(await screen.findByRole('navigation', { name: 'Áreas' })).getByRole('link', { name })
    renderAs(['operator'], '/panel/list')
    expect((await tab('Painel')).getAttribute('aria-current')).toBe('page')
    expect((await tab('Escritório')).getAttribute('aria-current')).toBeNull()
    cleanup()
    renderAs(['operator'], '/events')
    expect((await tab('Eventos')).getAttribute('aria-current')).toBe('page')
    expect((await tab('Escritório')).getAttribute('aria-current')).toBeNull()
    expect((await tab('Painel')).getAttribute('aria-current')).toBeNull()
    cleanup()
    renderAs(['operator'], '/avatar')
    expect((await tab('Painel')).getAttribute('href')).toBe('/panel/list')
    expect((await tab('Escritório')).getAttribute('href')).toBe('/office')
    expect((await tab('Painel')).getAttribute('aria-current')).toBeNull()
  })
})

describe('the header\'s search (FC6b step 1)', () => {
  it('finds the person\'s cases by party and opens the case page', async () => {
    renderAs(['operator'], '/panel')
    const box = await screen.findByRole('searchbox', { name: 'Buscar casos' })
    fireEvent.change(box, { target: { value: 'maria' } })
    const found = within(await screen.findByRole('list', { name: 'Casos encontrados' }))
    expect(found.getByRole('link', { name: /OF-2025-0001/ }).getAttribute('href')).toBe('/cases/7')
    fireEvent.change(box, { target: { value: 'zzz' } })
    expect(await screen.findByText('Nenhum caso encontrado.')).toBeTruthy()
  })

  it('is not offered to the gestor de configuração, who sees no cases', async () => {
    renderAs(['settings_admin'], '/settings')
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(screen.queryByRole('searchbox', { name: 'Buscar casos' })).toBeNull()
  })
})

describe('the platform\'s pages (roadmap PH0 and PH1)', () => {
  it('wear the platform header: no office, no case search, the platform\'s tabs', async () => {
    renderAs(['tenant_admin'], '/platform', [], true)
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(areas()).toEqual(['Escritórios', 'Configuração da plataforma'])
    const banner = within(screen.getByRole('banner'))
    expect(banner.getByText('Plataforma')).toBeTruthy()
    expect(banner.queryByText('Escritório Modelo')).toBeNull()
    expect(screen.queryByRole('searchbox', { name: 'Buscar casos' })).toBeNull()
    expect(banner.getByRole('link', { name: 'Andar 42' }).getAttribute('href')).toBe('/offices')
  })

  it.each([[true, '/offices'], [false, null]])('lead an operator back to the offices from the account menu (operator: %s)', async (operator, href) => {
    renderAs(['tenant_admin'], '/', [], operator)
    fireEvent.keyDown(await screen.findByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
    expect(screen.queryByRole('menuitem', { name: 'Escritórios' })?.getAttribute('href') ?? null).toBe(href)
  })
})
