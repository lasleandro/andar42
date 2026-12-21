// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from './App'
import { LocaleProvider } from './locale'
import { replacePage } from './services/navigation'
import { ToastProvider } from './ui/ToastContext'

vi.mock('./services/navigation', () => ({ reloadPage: vi.fn(), replacePage: vi.fn() }))

const session = (roles: string[]) => ({ user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles })

function renderAs(roles: string[], path = '/', projects: unknown[] = []) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/v1/auth/session') return new Response(JSON.stringify(session(roles)), { status: 200 })
    if (url === '/api/v1/office') return new Response(JSON.stringify({ data: projects }), { status: 200 })
    if (url.startsWith('/api/v1/cases?search=')) return new Response(JSON.stringify({ data: url.includes('maria')
      ? [{ id: 7, code: 'OF-2025-0001', reference: '0000001-01.2025.8.26.0100', title: 'Cível', status: 'open', simulated: false,
        folder_id: null, opened_at: null }] : [] }), { status: 200 })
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
    const settings = await screen.findByRole('link', { name: /Configuração Pessoas, papéis/ })
    expect(settings.getAttribute('href')).toBe('/settings')
    expect(screen.getByRole('link', { name: /Escritório As mesas/ }).getAttribute('href')).toBe('/office')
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
  it('shows the gestor de configuração no area of the office\'s work', async () => {
    renderAs(['settings_admin'], '/settings')
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(areas()).toEqual(['Início', 'Saúde', 'Configuração'])
    expect(screen.getByRole('link', { name: 'Configuração' }).getAttribute('aria-current')).toBe('page')
  })

  it('shows an operator the office and the tasks, not the settings', async () => {
    renderAs(['operator'], '/office')
    await screen.findByRole('navigation', { name: 'Áreas' })
    expect(areas()).toEqual(['Início', 'Escritório', 'Painel'])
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
