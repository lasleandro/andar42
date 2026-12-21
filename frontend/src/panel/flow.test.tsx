// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, within } from '@testing-library/react'
import App from '../App'
import { LocaleProvider } from '../locale'
import { ToastProvider } from '../ui/ToastContext'
import { LAYER_GAP, layers, takenEdges } from './flowLayout'

const SESSION = { user: { id: 1, email: 'ana@escritorio.test' }, tenant: { id: 3, display_name: 'Escritório Modelo' }, roles: ['tenant_admin'] }
const GRAPH = { id: 7, flow_key: 'oficio_intake', version: 1, title: 'Entrada de ofício', start: 'propose',
  nodes: [{ key: 'propose', type: 'connector.call', title: 'Propor vínculo' }, { key: 'triage', type: 'human.task', title: 'Triagem da entrada' },
    { key: 'conflict', type: 'human.task', title: 'Verificação de conflito' }, { key: 'block', type: 'connector.call', title: 'Bloquear por conflito' },
    { key: 'orphan', type: 'conclusion', title: '' }],
  edges: [{ source: 'propose', target: 'triage', label: 'unknown' }, { source: 'propose', target: 'conflict', label: 'ok' },
    { source: 'triage', target: 'conflict', label: 'new' }, { source: 'conflict', target: 'block', label: 'blocked' }] }
const RUN = { id: 4, project_id: 2, flow_version_id: 7, flow_key: 'oficio_intake', version: 1, status: 'done', outcome: 'blocked', simulation: false,
  path: ['propose', 'conflict', 'block'].map((node, i) => ({ node, visit: 1, entered_at: `2026-12-21T12:0${i}:00+00:00` })) }

beforeEach(() => {
  window.localStorage.clear()
  // React Flow measures its pane; jsdom has no layout.
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.history.replaceState(null, '', '/') })

describe('flow view', () => {
  it('lays each node out in the column of its distance from the start, unreachable ones last', () => {
    const positions = layers(GRAPH)
    expect([positions.get('propose')?.x, positions.get('triage')?.x, positions.get('conflict')?.x, positions.get('block')?.x])
      .toEqual([0, LAYER_GAP, LAYER_GAP, 2 * LAYER_GAP])
    expect(positions.get('conflict')?.y).toBeGreaterThan(positions.get('triage')?.y ?? 0)
    expect(positions.get('orphan')?.x).toBe(3 * LAYER_GAP)
  })

  it('highlights the edges the run took and lists its path in the order of its trail', async () => {
    expect([...takenEdges(RUN.path.map(step => step.node))]).toEqual(['propose>conflict', 'conflict>block'])
    vi.stubGlobal('fetch', vi.fn(async (path: string) => {
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 })
      if (path === '/api/v1/auth/session') return json(SESSION)
      if (path === '/api/v1/auth/tenants') return json({ data: [] })
      if (path === '/api/v1/runs/4') return json({ data: RUN })
      if (path === '/api/v1/flow-versions/7/graph') return json({ data: GRAPH })
      return new Response('{}', { status: 404 })
    }))
    window.history.replaceState(null, '', '/flow?run=4')
    render(<LocaleProvider><ToastProvider><App /></ToastProvider></LocaleProvider>)

    expect(await screen.findByRole('heading', { name: 'Entrada de ofício (versão 1)' })).toBeTruthy()
    const steps = within(screen.getByRole('list')).getAllByRole('listitem').map(item => item.querySelector('.font-bold')?.textContent)
    expect(steps).toEqual(['Propor vínculo', 'Verificação de conflito', 'Bloquear por conflito'])
    expect(screen.getByText('Execução 4: concluída')).toBeTruthy()
  })
})
