// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'

vi.mock('../services/navigation', () => ({ reloadPage: vi.fn(), replacePage: vi.fn() }))

const AVATAR = { body: 'female', skin: 'bronze', hair: 'bob', hair_color: 'black', shirt: 'teal', pants: 'navy', shoes: 'brown' }
const OPTIONS = { body: ['female', 'male'], skin: ['light', 'bronze'], hair: ['bob', 'afro'], hair_color: ['black', 'ginger'],
  shirt: ['teal', 'rose'], pants: ['navy', 'slate'], shoes: ['brown', 'black'] }
const SESSION = { user: { id: 1, email: 'bia@escritorio.test', avatar: AVATAR }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: [] }

function stubServer(saveStatus = 200) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
    if (path === '/api/v1/auth/session') return json(SESSION)
    if (path === '/api/v1/auth/tenants') return json({ data: [] })
    if (path === '/api/v1/me/avatar' && init?.method === 'PUT') {
      return saveStatus === 200 ? json({ data: { avatar: JSON.parse(String(init.body)), chosen: true } })
        : json({ error: { code: 'VALIDATION_FAILED' } }, saveStatus)
    }
    if (path === '/api/v1/me/avatar') return json({ data: { avatar: AVATAR, chosen: false, options: OPTIONS } })
    return new Response('{}', { status: 404 })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  window.history.replaceState(null, '', path)
  return render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)
}

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('avatar', () => {
  it('opens from the header, and a person picks a hair and saves the seven choices', async () => {
    const fetchMock = stubServer()
    renderAt('/avatar')
    fireEvent.keyDown(await screen.findByRole('button', { name: 'Menu da conta' }), { key: 'Enter' })
    expect(screen.getByRole('menuitem', { name: /Meu avatar/ }).getAttribute('href')).toBe('/avatar')
    fireEvent.keyDown(screen.getByRole('menu'), { key: 'Escape' })
    expect(await screen.findByText('Este personagem foi sorteado para você. Escolha o seu e salve.')).toBeTruthy()

    const hair = within(screen.getByRole('group', { name: 'Cabelo' }))
    fireEvent.click(hair.getByRole('button', { name: /Black power/ }))
    expect(hair.getByRole('button', { name: /Black power/ }).getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(within(screen.getByRole('group', { name: 'Camisa' })).getByRole('button', { name: 'Camisa, opção 2' }))
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    expect(await screen.findByText('Avatar salvo.')).toBeTruthy()
    const put = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT')
    expect(JSON.parse(String(put?.[1]?.body))).toEqual({ ...AVATAR, hair: 'afro', shirt: 'rose' })
    await waitFor(() => expect(screen.queryByText('Este personagem foi sorteado para você. Escolha o seu e salve.')).toBeNull())
  })

  it('says so when the choices could not be saved', async () => {
    stubServer(400)
    renderAt('/avatar')
    fireEvent.click(await screen.findByRole('button', { name: 'Salvar' }))
    expect(await screen.findByText('Não foi possível salvar o avatar. Tente de novo.')).toBeTruthy()
  })
})
