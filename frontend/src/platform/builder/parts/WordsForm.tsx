import type { ReactNode } from 'react'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { FlowContent, Palette } from '../../../services/builder'
import { Add, Choice, Group, KeyText, LOCALES, Remove, Where, Words, freeName, renamed, systemsOf, useLabel, type Locales } from './fields'

// A template's words (`vocabulary.yaml`, roadmap WB3 step 5): its terms, the steps' phrases and the decisions' as the
// office's events read them, its types', functions' and decisions' names, in each locale. What has no word in some
// locale is listed first, and each phrase shows the sentence an event would read.

type NodeWords = { term?: string; where?: string | Record<string, string>; phrase?: Locales }
type FlowWords = { nodes?: Record<string, NodeWords>; decisions?: Record<string, Locales> }
type TypeWords = { term?: string; attributes?: Record<string, Locales>; states?: Record<string, Locales> }
export type Vocabulary = {
  terms?: Record<string, Locales>; kernel?: Record<string, string>; sources?: Record<string, string>
  flows?: Record<string, FlowWords>; objects?: { types?: Record<string, TypeWords>; links?: Record<string, Locales> }
  milestones?: Record<string, Locales>; functions?: Record<string, Locales>; decisions?: Record<string, Locales>
  capabilities?: Record<string, Locales>
} & Record<string, unknown>

/** Steps that act (and so read as an event of the office): not tasks, rules or ends, which read by their decision. */
const ACTING = new Set(['connector.call', 'native.step', 'wait.timer', 'subflow'])
const SOURCES = ['gmail', 'sheet']

const missing = (words: Locales | undefined) => LOCALES.some(locale => !words?.[locale]?.trim())
/** Keys with a word missing in some locale first, the others after, each group in its order. */
const missingFirst = (keys: string[], wordsOf: (key: string) => Locales | undefined) =>
  [...keys.filter(key => missing(wordsOf(key))), ...keys.filter(key => !missing(wordsOf(key)))]

/** A word per locale for each key: a function, a decision, a state... */
function WordTable({ title, keys, value, onChange, sample }: {
  title: string; keys: string[]; value: Record<string, Locales> | undefined; onChange: (value: Record<string, Locales>) => void
  sample?: (words: Locales | undefined) => ReactNode
}) {
  if (keys.length === 0) return null
  return <Group title={title}>
    {missingFirst(keys, key => value?.[key]).map(key => <div key={key} className="flex flex-col gap-1">
      <Words label={key} value={value?.[key]} onChange={words => onChange({ ...value, [key]: words })} />
      {sample?.(value?.[key])}
    </div>)}
  </Group>
}

export default function WordsForm({ value, flows, palette, onChange }: {
  value: Vocabulary; flows: Record<string, FlowContent>; palette: Palette | null; onChange: (value: Vocabulary) => void
}) {
  const { locale } = useLocale()
  const label = useLabel()
  const terms = value.terms ?? {}
  const termKeys = Object.keys(terms)
  const set = <K extends keyof Vocabulary>(key: K, part: Vocabulary[K]) => onChange({ ...value, [key]: part })
  const sentence = (words: Locales | undefined) => words?.[locale]
    ? <p className="text-xs italic text-ink-muted">{message(locale, 'admin.builder.form.sample', { phrase: words[locale] ?? '' })}</p> : null
  const tasks = Object.values(flows).flatMap(flow => Object.values(flow.nodes).filter(node => node.type === 'human.task'))
  const roles = [...new Set(tasks.map(task => String(task.role)))]
  const decisions = [...new Set(tasks.flatMap(task => (task.decisions ?? []) as string[]))]
  const types = palette?.types ?? []
  const objects = value.objects ?? {}
  const gaps = [
    ...termKeys.filter(key => missing(terms[key])).map(key => `term.${key}`),
    ...roles.filter(key => missing(value.functions?.[key])).map(key => `function.${key}`),
    ...decisions.filter(key => missing(value.decisions?.[key])).map(key => `decision.${key}`),
  ]

  return <div className="flex flex-col gap-4">
    {gaps.length > 0 && <p role="note" className="rounded-panel border border-warning bg-surface p-3 text-sm text-warning">
      {message(locale, 'admin.builder.form.missingWords', { keys: gaps.join(', ') })}</p>}
    <Group title={label('terms')}>
      {missingFirst(termKeys, key => terms[key]).map(key => <div key={key} className="grid items-end gap-2 md:grid-cols-[10rem_1fr_auto]">
        <KeyText label={label('key')} value={key} onChange={next => set('terms', renamed(terms, key, next))} />
        <Words label={label('word')} value={terms[key]} onChange={words => set('terms', { ...terms, [key]: words })} />
        <Remove label={message(locale, 'admin.builder.form.removeOf', { name: key })} onClick={() => { const rest = { ...terms }; delete rest[key]; set('terms', rest) }} />
      </div>)}
      <Add label={message(locale, 'admin.builder.form.addTerm')} onClick={() => set('terms', { ...terms, [freeName(terms, 'term')]: {} })} />
    </Group>
    <Group title={label('termsOfThePlatform')}>
      <div className="grid gap-3 md:grid-cols-3">
        <Choice label={label('draftNoun')} value={value.kernel?.draft} empty="-" options={termKeys}
          onChange={term => set('kernel', term ? { ...value.kernel, draft: term } : undefined)} />
        {SOURCES.map(source => <Choice key={source} label={label(`source.${source}`)} value={value.sources?.[source]} empty="-" options={termKeys}
          onChange={term => set('sources', { ...value.sources, [source]: term })} />)}
      </div>
    </Group>
    {Object.entries(flows).map(([id, flow]) => {
      const own = value.flows?.[id] ?? {}
      const putFlow = (change: FlowWords) => set('flows', { ...value.flows, [id]: { ...own, ...change } })
      const acting = Object.entries(flow.nodes).filter(([, node]) => ACTING.has(node.type)).map(([key]) => key)
      const decided = Object.entries(flow.nodes).filter(([, node]) => node.type === 'human.task')
        .flatMap(([key, node]) => ((node.decisions ?? []) as string[]).map(decision => `${key}.${decision}`))
      return <Group key={id} title={message(locale, 'admin.builder.form.flowWords', { flow: flow.title || id })}>
        {missingFirst(acting, key => own.nodes?.[key]?.phrase).map(key => {
          const node = own.nodes?.[key] ?? {}
          const putNode = (change: NodeWords) => putFlow({ nodes: { ...own.nodes, [key]: { ...node, ...change } } })
          return <div key={key} className="flex flex-col gap-2 rounded-control border border-line p-2">
            <p className="font-mono text-xs font-bold text-navy">{key}</p>
            <div className="grid gap-2 md:grid-cols-2">
              <Choice label={label('term')} value={node.term} empty="-" options={termKeys} onChange={term => putNode({ term: term || undefined })} />
              <Where value={node.where} terms={termKeys} systems={systemsOf(palette, flow.nodes[key].capability)} onChange={where => putNode({ where })} />
            </div>
            <Words label={label('phrase')} value={node.phrase} onChange={phrase => putNode({ phrase })} />
            {sentence(node.phrase)}
          </div>
        })}
        <WordTable title={label('decisionPhrases')} keys={decided} value={own.decisions} sample={sentence} onChange={next => putFlow({ decisions: next })} />
      </Group>
    })}
    {types.map(type => {
      const own = objects.types?.[type.key] ?? {}
      const putType = (change: TypeWords) => set('objects', { ...objects, types: { ...objects.types, [type.key]: { ...own, ...change } } })
      return <Group key={type.key} title={message(locale, 'admin.builder.form.typeWords', { type: type.key })}>
        <Choice label={label('term')} value={own.term} empty="-" options={termKeys} onChange={term => putType({ term: term || undefined })} />
        <WordTable title={label('attributes')} keys={(type.attributes ?? []).map(a => a.name)} value={own.attributes} onChange={attributes => putType({ attributes })} />
        <WordTable title={label('states')} keys={type.states} value={own.states} onChange={states => putType({ states })} />
      </Group>
    })}
    <WordTable title={label('links')} keys={(palette?.links ?? []).map(link => link.key)} value={objects.links} onChange={links => set('objects', { ...objects, links })} />
    <WordTable title={label('milestones')} keys={Object.keys(value.milestones ?? {})} value={value.milestones} onChange={next => set('milestones', next)} />
    <WordTable title={label('functions')} keys={roles} value={value.functions} onChange={next => set('functions', next)} />
    <WordTable title={label('decisions')} keys={decisions} value={value.decisions} onChange={next => set('decisions', next)} />
    <WordTable title={label('capabilities')} keys={Object.keys(value.capabilities ?? {})} value={value.capabilities} onChange={next => set('capabilities', next)} />
    <Choice label={label('addCapabilityWords')} value="" empty="-"
      options={(palette?.capabilities ?? []).map(c => c.key).filter(key => !(key in (value.capabilities ?? {})))}
      onChange={key => { if (key) set('capabilities', { ...value.capabilities, [key]: {} }) }} />
  </div>
}
