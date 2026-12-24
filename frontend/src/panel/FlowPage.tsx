import { useEffect, useMemo, useState } from 'react'
import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Workflow } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getFlowGraph, getRun, type FlowGraph, type FlowRunView } from '../services/flows'
import { formatDateTime, labelOr } from './labels'
import { layers, takenEdges } from './flowLayout'
import { numberParam } from './ViewToggle'
import { Timeline, TimelineItem } from '../components/ui/timeline'
import { wordOr } from '../words/words'
import { useWords } from '../words/WordsContext'

/** The run's flow, read-only, with the path the run took highlighted; the same path as a list, step by step. */
export default function FlowPage() {
  const { locale } = useLocale()
  const words = useWords()
  const runId = numberParam('run')
  const [view, setView] = useState<{ run: FlowRunView; graph: FlowGraph } | 'failed' | null>(null)

  useEffect(() => {
    if (runId === null) return
    getRun(runId).then(run => getFlowGraph(run.flow_version_id).then(graph => setView({ run, graph })))
      .catch(() => setView('failed'))
  }, [runId])

  const elements = useMemo(() => {
    if (!view || view === 'failed') return { nodes: [] as Node[], edges: [] as Edge[] }
    const path = view.run.path.map(step => step.node)
    const visited = new Set(path)
    const taken = takenEdges(path)
    const positions = layers(view.graph)
    const nodes: Node[] = view.graph.nodes.map(node => ({
      id: node.key, position: positions.get(node.key) ?? { x: 0, y: 0 },
      data: { label: node.title || node.key },
      className: `flow-node ${visited.has(node.key) ? 'is-path' : ''} ${node.key === path.at(-1) ? 'is-current' : ''}`,
      draggable: false, connectable: false,
    }))
    const edges: Edge[] = view.graph.edges.map(edge => {
      const onPath = taken.has(`${edge.source}>${edge.target}`)
      return { id: `${edge.source}>${edge.target}:${edge.label}`, source: edge.source, target: edge.target,
        label: wordOr(words, 'decisions', edge.label, view.run.project_id), className: onPath ? 'is-path' : '',
        markerEnd: { type: MarkerType.ArrowClosed }, animated: onPath }
    })
    return { nodes, edges }
  }, [view, words])

  const loaded = view && view !== 'failed' ? view : null
  return <section className="flex flex-col gap-6">
    <h1 className="flex items-center gap-3 text-3xl font-extrabold tracking-tight text-ink">
      <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-control bg-accent text-on-accent"><Workflow size={20} /></span>
      {loaded ? message(locale, 'panel.flow.titleOf', { flow: loaded.graph.title, version: loaded.graph.version }) : message(locale, 'panel.flow.title')}
    </h1>
    {(runId === null || view === 'failed') && <p role="alert" className="text-ink-muted">{message(locale, 'panel.flow.unavailable')}</p>}
    {loaded && <>
      <p className="text-ink-muted">{message(locale, 'panel.flow.run', { run: loaded.run.id, status: labelOr(locale, `panel.flow.status.${loaded.run.status}`, loaded.run.status) })}
        {loaded.run.simulation && ` · ${message(locale, 'panel.simulation')}`}</p>
      <div className="flow-canvas" role="group" aria-label={message(locale, 'panel.flow.graph')}>
        <ReactFlow nodes={elements.nodes} edges={elements.edges} fitView nodesDraggable={false} nodesConnectable={false}
          elementsSelectable={false} nodesFocusable={false} edgesFocusable={false}>
          <Background gap={24} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      <section aria-labelledby="flow-path" className="flex flex-col gap-3">
        <h2 id="flow-path" className="text-xl font-bold text-ink">{message(locale, 'panel.flow.path')}</h2>
        <Timeline>
          {loaded.run.path.map(step => <TimelineItem key={`${step.node}-${step.visit}`}>
            <span className="font-bold text-ink">{loaded.graph.nodes.find(n => n.key === step.node)?.title || step.node}</span>
            <span className="text-sm text-ink-muted">{formatDateTime(locale, step.entered_at)}</span>
          </TimelineItem>)}
        </Timeline>
      </section>
    </>}
  </section>
}
