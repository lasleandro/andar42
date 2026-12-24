import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, FilePlus2, FileText, GitCompare, PlayCircle, Send, Workflow, X } from 'lucide-react'
import { useSession } from '../../auth/SessionContext'
import { Badge } from '../../components/ui/badge'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { NativeSelect } from '../../components/ui/native-select'
import { Textarea } from '../../components/ui/textarea'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import {
  checkDraft, compareVersions, decideSandboxTask, getDraft, getPalette, getSandboxRun, getStoredTemplate, publishVersion,
  saveDraftFile, saveLayout, simulateFlow, type Comparison, type Draft, type DraftCheck, type FlowContent, type Palette,
  type FlowChange, type ProblemResult, type SandboxRun, type StoredTemplate,
} from '../../services/builder'
import { openPage } from '../../services/router'
import { Field } from '../../ui/controls'
import { useToast } from '../../ui/ToastContext'
import FlowEditor from './FlowEditor'
import type { NodePlace } from './NodeInspector'
import { pruned } from './parts/fields'
import type { Office } from './parts/OfficeForm'
import PartEditor from './parts/PartEditor'
import type { Vocabulary } from './parts/WordsForm'
import { comparisonOverlay, runOverlay, type Overlay } from './overlay'

/** The parts of a template besides its flows (roadmap WB3): listed even before the draft has them, to be written. */
const PARTS = ['template.yaml', 'ontology.yaml', 'policies.yaml', 'plan.yaml', 'office.yaml', 'vocabulary.yaml', 'samples/objects.yaml']
const RUNNING = new Set(['running', 'waiting'])

/** A simulated run in the sandbox tenant (WB4 step 1): its path, the decisions of its tasks, its intended effects. */
function Simulation({ draft, flows, initial, onRun }: { draft: Draft; flows: string[]; initial?: string; onRun: (flow: string, run: SandboxRun) => void }) {
  const { locale } = useLocale()
  const toast = useToast()
  const [flow, setFlow] = useState(initial ?? flows[0] ?? '')
  const [fields, setFields] = useState('')
  const [run, setRun] = useState<SandboxRun | null>(null)
  const shown = useCallback((next: SandboxRun) => { setRun(next); onRun(flow, next) }, [flow, onRun])

  useEffect(() => {
    if (!run || !RUNNING.has(run.status) || run.tasks.some(task => task.status === 'open')) return
    const timer = window.setTimeout(() => { getSandboxRun(run.id).then(shown, () => undefined) }, 1500)
    return () => window.clearTimeout(timer)
  }, [run, shown])

  async function start() {
    const entry = Object.fromEntries(fields.split('\n').map(line => line.split(':')).filter(parts => parts.length > 1)
      .map(([name, ...rest]) => [name.trim(), rest.join(':').trim()]))
    const outcome = await simulateFlow(draft.template_key, draft.version, flow, entry)
    if (!outcome.ok) return toast.error(message(locale, 'admin.builder.simulateFailed'))
    shown(outcome.data)
  }
  async function decide(taskId: number, decision: string, digest: string) {
    const outcome = await decideSandboxTask(taskId, decision, digest)
    if (!outcome.ok || !run) return toast.error(message(locale, 'admin.builder.simulateFailed'))
    getSandboxRun(run.id).then(shown, () => undefined)
  }

  return <section aria-labelledby="builder-simulate" className="flex flex-col gap-3">
    <h3 id="builder-simulate" className="flex items-center gap-2 font-bold text-navy"><PlayCircle size={18} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.builder.simulate')}</h3>
    <p className="text-sm text-ink-muted">{message(locale, 'admin.builder.simulateLead')}</p>
    <div className="grid gap-3">
      <Field label={message(locale, 'admin.builder.flow')}>
        <NativeSelect value={flow} onChange={event => setFlow(event.target.value)}>{flows.map(id => <option key={id} value={id}>{id}</option>)}</NativeSelect>
      </Field>
      <Field label={message(locale, 'admin.builder.entryFields')}>
        <Textarea className="font-mono text-xs" value={fields} placeholder="subject: ..." onChange={event => setFields(event.target.value)} />
      </Field>
    </div>
    <Button className="self-start" disabled={!flow} onClick={() => void start()}><PlayCircle size={16} aria-hidden="true" />{message(locale, 'admin.builder.run')}</Button>
    {run && <div className="flex flex-col gap-2 rounded-panel border border-line bg-mint-soft p-4 text-sm">
      <p className="font-bold text-navy">{message(locale, 'admin.builder.runStatus', { status: run.status, outcome: run.outcome ?? '-' })}</p>
      <p className="text-ink-muted">{message(locale, 'admin.builder.path')}: {run.path.map(step => step.node).join(' → ')}</p>
      {run.tasks.filter(task => task.status === 'open').map(task => <div key={task.id} className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{task.node}:</span>
        {task.decisions.map(decision => <Button key={decision} size="sm" variant="outline" onClick={() => void decide(task.id, decision, task.digest)}>{decision}</Button>)}
      </div>)}
      {run.effects.length > 0 && <p className="text-ink-muted">{message(locale, 'admin.builder.effects')}: {run.effects.map(effect => `${effect.node} (${effect.capability})`).join(', ')}</p>}
    </div>}
  </section>
}

/** What changed from a published version to the draft (WB4 step 2), flow by flow. */
function Compare({ template, draft, onShow }: { template: StoredTemplate; draft: Draft; onShow: (change: FlowChange) => void }) {
  const { locale } = useLocale()
  const published = template.versions.filter(v => v.status === 'published').map(v => v.version)
  const [from, setFrom] = useState(draft.based_on ?? published.at(-1) ?? '')
  const [found, setFound] = useState<Comparison | null>(null)
  return <section aria-labelledby="builder-compare" className="flex flex-col gap-3">
    <h3 id="builder-compare" className="flex items-center gap-2 font-bold text-navy"><GitCompare size={18} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.builder.compare')}</h3>
    <div className="flex flex-wrap items-end gap-2">
      <Field label={message(locale, 'admin.builder.compareFrom')}>
        <NativeSelect value={from} onChange={event => setFrom(event.target.value)}>{published.map(v => <option key={v} value={v}>{v}</option>)}</NativeSelect>
      </Field>
      <Button variant="outline" disabled={!from} onClick={() => { compareVersions(draft.template_key, from, draft.version).then(setFound, () => setFound(null)) }}>
        {message(locale, 'admin.builder.compareRun')}</Button>
    </div>
    {found && <ul className="flex flex-col gap-1 text-sm">
      {found.flows.length === 0 && found.files_changed.length === 0 && <li className="text-ink-muted">{message(locale, 'admin.builder.noChanges')}</li>}
      {found.flows.map(change => <li key={change.flow} className="flex flex-wrap items-center gap-2">
        <span><strong>{change.flow}</strong>: {labelOr(locale, `admin.builder.change.${change.status}`, change.status)}
          {change.status === 'changed' && ` · ${message(locale, 'admin.builder.changeCounts', {
            added: change.nodes_added.length, removed: change.nodes_removed.length, changed: change.nodes_changed.length,
            routes: change.routes.length, words: change.words.length })}`}</span>
        {change.status !== 'removed' && <Button size="sm" variant="outline" onClick={() => onShow(change)}>{message(locale, 'admin.builder.showOnCanvas')}</Button>}
      </li>)}
      {found.files_changed.length > 0 && <li>{message(locale, 'admin.builder.filesChanged', { files: found.files_changed.join(', ') })}</li>}
    </ul>}
  </section>
}

/** A template's draft in the builder (roadmap WB1 to WB4): its flows on a canvas, its other parts as checked files,
 * a simulation in the sandbox, the comparison with a published version, and the publication. Operators only. */
export default function TemplateEditorPage({ templateKey, version }: { templateKey: string; version: string }) {
  const { locale } = useLocale()
  const { session } = useSession()
  const toast = useToast()
  const [template, setTemplate] = useState<StoredTemplate | null>(null)
  const [draft, setDraft] = useState<Draft | null | 'failed'>(null)
  const [check, setCheck] = useState<DraftCheck>({ revision: 0, problems: [], reach: {} })
  const [palette, setPalette] = useState<Palette | null>(null)
  const [open, setOpen] = useState<string>('')
  const [newFlow, setNewFlow] = useState('')
  const [notes, setNotes] = useState('')
  const [overlay, setOverlay] = useState<Overlay | null>(null)
  /** The drawer on the studio's right: a simulation (of a flow) or the comparison with a published version. */
  const [side, setSide] = useState<{ kind: 'simulate'; flow?: string } | { kind: 'compare' } | null>(null)
  const newFlowField = useRef<HTMLInputElement>(null)
  const operator = Boolean(session?.user.platform_operator)

  const reread = useCallback(() => {
    checkDraft(templateKey, version).then(setCheck, () => undefined)
    getPalette(templateKey, version).then(setPalette, () => undefined)
  }, [templateKey, version])
  const load = useCallback(() => {
    getDraft(templateKey, version).then(found => {
      setDraft(found)
      setOpen(current => current || Object.keys(found.files).find(path => path.startsWith('flows/')) || 'template.yaml')
    }, () => setDraft('failed'))
    getStoredTemplate(templateKey).then(setTemplate, () => undefined)
    reread()
  }, [templateKey, version, reread])
  useEffect(() => { if (operator) load() }, [operator, load])
  /** The draft may change elsewhere, as when an assistant writes it through the template builder (roadmap BM3,
   * D-BM7): it is read again when the window gets the focus back, before the person touches anything. */
  const revision = draft && draft !== 'failed' ? draft.revision : null
  useEffect(() => {
    if (!operator || revision === null) return
    const onFocus = () => void getDraft(templateKey, version).then(found => {
      if (found.revision === revision) return
      setDraft(found)
      reread()
      toast.info(message(locale, 'admin.builder.changedElsewhere'))
    }, () => undefined)
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [operator, revision, templateKey, version, reread, toast, locale])

  /** Save one file from the draft's revision; a stale revision reloads, problems are shown as the server gives them. */
  const save = useCallback(async (path: string, file: { text: string } | { content: unknown }): Promise<boolean> => {
    if (!draft || draft === 'failed') return false
    const outcome: ProblemResult<{ revision: number; text: string; content: unknown }> =
      await saveDraftFile(templateKey, version, path, draft.revision, file)
    if (!outcome.ok) {
      if (outcome.code === 'TEMPLATE_DRAFT_STALE') { toast.error(message(locale, 'admin.builder.stale')); load(); return false }
      const details = 'problems' in outcome ? outcome.problems.map(p => p.detail).join('; ') : ''
      toast.error(message(locale, 'admin.builder.refused', { details: details || outcome.code }))
      return false
    }
    setDraft({ ...draft, revision: outcome.data.revision, files: { ...draft.files, [path]: { text: outcome.data.text, content: outcome.data.content } } })
    reread()
    return true
  }, [draft, templateKey, version, toast, locale, load, reread])

  /** A simulated run drawn on its flow's canvas, which opens. */
  const drawRun = useCallback((flow: string, run: SandboxRun) => {
    const content = draft && draft !== 'failed' ? draft.files[`flows/${flow}.yaml`]?.content as FlowContent | undefined : undefined
    if (!content) return
    setOverlay(runOverlay(flow, content, palette, run))
    setOpen(`flows/${flow}.yaml`)
  }, [draft, palette])

  /** The starter parts a draft lacks, saved one after the other from the revision each save gives (a draft made
   * before new templates had them); a part the draft has keeps its own sections, the starter's are added beside them,
   * and the settings name the starter flow as the intake when they name none. */
  async function addStarter() {
    if (!draft || draft === 'failed' || !palette?.starter) return
    const settings = (draft.files['template.yaml']?.content ?? {}) as Record<string, unknown>
    const writes: [string, Record<string, unknown>][] = Object.entries(palette.starter).map(([path, starter]) => {
      const own = (draft.files[path]?.content ?? {}) as Record<string, Record<string, unknown>>
      return [path, { ...own, ...Object.fromEntries(Object.entries(starter).map(([section, value]) =>
        [section, value && typeof value === 'object' && !Array.isArray(value) && own[section] ? { ...value, ...own[section] } : own[section] ?? value])) }]
    })
    if (!settings.intake_flow) writes.push(['template.yaml', { ...settings, intake_flow: 'intake' }])
    let revision = draft.revision
    for (const [path, content] of writes) {
      const outcome = await saveDraftFile(templateKey, version, path, revision, { content })
      if (!outcome.ok) { toast.error(message(locale, 'admin.builder.refused', { details: outcome.code })); load(); return }
      revision = outcome.data.revision
    }
    toast.success(message(locale, 'admin.builder.starterAdded'))
    load()
  }

  async function publish() {
    const outcome = await publishVersion(templateKey, version, notes.trim())
    if (!outcome.ok) {
      toast.error(message(locale, 'admin.builder.publishRefused'))
      if ('problems' in outcome) setCheck(current => ({ ...current, problems: outcome.problems }))
      return
    }
    toast.success(message(locale, 'admin.builder.published', { version }))
    openPage('/platform?tab=templates')
  }

  function addFlow() {
    const id = newFlow.trim()
    if (!/^[a-z](?:_?[a-z0-9])*$/.test(id)) return
    const content: FlowContent = { id, version: 1, title: id, start: 'end', nodes: { end: { type: 'conclusion', outcome: 'done' } } }
    void save(`flows/${id}.yaml`, { content }).then(saved => { if (saved) { setOpen(`flows/${id}.yaml`); setNewFlow('') } })
  }

  if (session === undefined) return null
  if (!operator) return <p role="alert" className="text-ink-muted">{message(locale, 'admin.platform.notFound')}</p>
  if (draft === 'failed') return <p role="alert" className="text-ink-muted">{message(locale, 'admin.builder.notDraft')}</p>
  if (!draft) return null

  const flows = Object.keys(draft.files).filter(path => path.startsWith('flows/'))
  const others = [...PARTS, ...Object.keys(draft.files).filter(path => path.startsWith('samples/') && !PARTS.includes(path))]
  const flowContents = Object.fromEntries(flows.map(path => [path.slice(6, -5), draft.files[path].content as FlowContent]))
  const office = (draft.files['office.yaml']?.content ?? {}) as Office
  const vocabulary = (draft.files['vocabulary.yaml']?.content ?? {}) as Vocabulary

  /** A node's desk and words, saved into the office and the vocabulary (a node has one desk). */
  const placeOf = (flow: string) => (node: string): NodePlace => {
    const desks = office.desks ?? []
    const flowWords = vocabulary.flows?.[flow] ?? {}
    return {
      desks: desks.map(desk => [desk.key, desk.title || desk.key]),
      desk: desks.find(desk => desk.nodes?.includes(node))?.key,
      terms: Object.keys(vocabulary.terms ?? {}),
      words: flowWords.nodes?.[node],
      onDesk: key => void save('office.yaml', { content: { ...office, desks: desks.map(desk => ({ ...desk,
        nodes: desk.key === key ? [...(desk.nodes ?? []).filter(n => n !== node), node] : (desk.nodes ?? []).filter(n => n !== node) })) } }),
      onWords: words => void save('vocabulary.yaml', { content: pruned({ ...vocabulary, flows: { ...vocabulary.flows,
        [flow]: { ...flowWords, nodes: { ...flowWords.nodes, [node]: words } } } }) }),
    }
  }
  const problemsOf = (path: string) => check.problems.filter(problem => problem.file === path)
  const file = draft.files[open]
  const flowId = open.startsWith('flows/') ? open.slice('flows/'.length, -'.yaml'.length) : null

  const railButton = (path: string, label: string, icon: typeof Workflow) => {
    const Icon = icon
    return <Button key={path} size="sm" variant={open === path ? 'default' : 'ghost'} className="w-full justify-start" aria-current={open === path}
      onClick={() => setOpen(path)}><Icon size={14} aria-hidden="true" /><span className="truncate">{label}</span>
      {problemsOf(path).length > 0 && <span className="ml-auto rounded-full bg-danger px-1.5 text-[11px] text-white">{problemsOf(path).length}</span>}</Button>
  }
  const toggle = (kind: 'simulate' | 'compare') => setSide(current => current?.kind === kind ? null : kind === 'simulate' ? { kind, flow: flowId ?? undefined } : { kind })

  return <div className="studio">
    <header className="studio-bar">
      <a href="/platform?tab=templates" aria-label={message(locale, 'admin.platform.title')} title={message(locale, 'admin.platform.title')}
        className="rounded-control p-2 text-accent hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus outline-none"
        onClick={event => { event.preventDefault(); openPage('/platform?tab=templates') }}><ArrowLeft size={18} aria-hidden="true" /></a>
      <div className="min-w-0">
        <h1 className="truncate text-xl font-extrabold tracking-tight text-navy">{template?.name ?? templateKey}</h1>
        <p className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
          <Badge variant="outline">{message(locale, 'admin.builder.draftOf', { version })}</Badge>
          {message(locale, 'admin.builder.revision', { revision: draft.revision })}
          {check.problems.length === 0
            ? <Badge variant="success">{message(locale, 'admin.builder.ready')}</Badge>
            : <Badge variant="danger">{message(locale, 'admin.builder.problems', { count: check.problems.length })}</Badge>}
        </p>
      </div>
      <div className="ml-auto flex flex-wrap items-end gap-2">
        <Button variant={side?.kind === 'simulate' ? 'default' : 'outline'} aria-pressed={side?.kind === 'simulate'} disabled={flows.length === 0}
          onClick={() => toggle('simulate')}><PlayCircle size={16} aria-hidden="true" />{message(locale, 'admin.builder.openSimulate')}</Button>
        {template && <Button variant={side?.kind === 'compare' ? 'default' : 'outline'} aria-pressed={side?.kind === 'compare'}
          onClick={() => toggle('compare')}><GitCompare size={16} aria-hidden="true" />{message(locale, 'admin.builder.openCompare')}</Button>}
        <span className="mx-1 hidden h-9 w-px bg-line md:block" aria-hidden="true" />
        <Field label={message(locale, 'admin.builder.notes')}><Input className="h-9 w-64" value={notes} maxLength={2000} onChange={event => setNotes(event.target.value)} /></Field>
        <Button disabled={!notes.trim() || check.problems.length > 0} onClick={() => void publish()}><Send size={16} aria-hidden="true" />{message(locale, 'admin.builder.publish')}</Button>
      </div>
    </header>
    <div className="studio-body">
      <nav aria-label={message(locale, 'admin.builder.files')} className="studio-rail">
        <p className="studio-rail-title">{message(locale, 'admin.builder.flows')}</p>
        {flows.map(path => railButton(path, path.slice(6, -5), Workflow))}
        <form className="flex items-end gap-1" onSubmit={event => { event.preventDefault(); addFlow() }}>
          <Field label={message(locale, 'admin.builder.newFlow')}><Input ref={newFlowField} className="h-9" value={newFlow} pattern="[a-z](_?[a-z0-9])*" onChange={event => setNewFlow(event.target.value)} /></Field>
          <Button type="submit" variant="outline" size="sm" className="h-9" aria-label={message(locale, 'admin.builder.addFlow')}><FilePlus2 size={14} aria-hidden="true" /></Button>
        </form>
        <p className="studio-rail-title mt-4">{message(locale, 'admin.builder.parts')}</p>
        {others.map(path => railButton(path, labelOr(locale, `admin.builder.part.${path}`, path), FileText))}
      </nav>
      <main className="studio-main">
        {flowId && file && <FlowEditor key={open} flow={file.content as FlowContent} text={file.text} palette={palette}
          positions={draft.layout[flowId] ?? {}} problems={problemsOf(open)} reach={check.reach[flowId] ?? {}}
          onSave={change => save(open, change)}
          onLayout={positions => { void saveLayout(templateKey, version, flowId, positions) }}
          overlay={overlay?.flow === flowId ? overlay : null} onClearOverlay={() => setOverlay(null)} placeOf={placeOf(flowId)}
          onSimulate={() => setSide({ kind: 'simulate', flow: flowId })} />}
        {!flowId && <div className="studio-scroll"><div className="mx-auto max-w-6xl">
          <PartEditor key={open} path={open} label={labelOr(locale, `admin.builder.part.${open}`, open)} file={file} problems={problemsOf(open)}
            palette={palette} flows={flowContents} onSave={change => save(open, change)}
            onOpen={path => { if (path === 'flows/') newFlowField.current?.focus(); else setOpen(path) }} onStarter={() => void addStarter()} />
        </div></div>}
      </main>
      {side && <aside aria-label={message(locale, side.kind === 'simulate' ? 'admin.builder.simulate' : 'admin.builder.compare')} className="studio-side">
        <button type="button" aria-label={message(locale, 'admin.builder.closePanel')} onClick={() => setSide(null)}
          className="absolute top-3 right-3 rounded-control p-1 text-ink-muted hover:bg-mint-soft hover:text-navy focus-visible:ring-2 focus-visible:ring-focus outline-none"><X size={18} aria-hidden="true" /></button>
        {side.kind === 'simulate' && <Simulation key={side.flow ?? ''} draft={draft} flows={flows.map(path => path.slice(6, -5))} initial={side.flow} onRun={drawRun} />}
        {side.kind === 'compare' && template && <Compare template={template} draft={draft}
          onShow={change => { setOverlay(comparisonOverlay(change)); setOpen(`flows/${change.flow}.yaml`) }} />}
      </aside>}
    </div>
  </div>
}
