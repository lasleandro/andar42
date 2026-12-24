import { useEffect, useState, type ReactNode } from 'react'
import { Button } from '../../../components/ui/button'
import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { DraftFile, FlowContent, Palette, Problem } from '../../../services/builder'
import YamlEditor from '../YamlEditor'
import { pruned } from './fields'
import OfficeForm, { type Office } from './OfficeForm'
import OntologyForm, { type Ontology } from './OntologyForm'
import PlanForm, { type Plan } from './PlanForm'
import PoliciesForm, { type Policies } from './PoliciesForm'
import SamplesForm, { type Samples } from './SamplesForm'
import SettingsForm, { type Settings } from './SettingsForm'
import WordsForm, { type Vocabulary } from './WordsForm'

// One part of a template besides its flows (roadmap WB3): as a form where the part has one, or as the YAML the server
// checks. The form edits the part's content and saves it whole; the problems the server finds in it are listed.

type Content = Record<string, unknown>
type FormProps = { value: Content; onChange: (value: Content) => void; palette: Palette | null; flows: Record<string, FlowContent>; onOpen?: (path: string) => void; onStarter?: () => void }

/** The parts with a form; the others (the intake samples) are edited as YAML. */
const FORMS: Record<string, (props: FormProps) => ReactNode> = {
  'template.yaml': ({ value, onChange, palette, flows }) => <SettingsForm value={value as Settings} flows={flows} palette={palette} onChange={onChange} />,
  'ontology.yaml': ({ value, onChange, palette }) => <OntologyForm value={value as Ontology} palette={palette} onChange={onChange} />,
  'policies.yaml': ({ value, onChange, palette }) => <PoliciesForm value={value as Policies} palette={palette} onChange={onChange} />,
  'plan.yaml': ({ value, onChange, palette, onOpen, onStarter }) => <PlanForm value={value as Plan} palette={palette} onChange={onChange} onOpen={onOpen} onStarter={onStarter} />,
  'office.yaml': ({ value, onChange, palette, flows }) => <OfficeForm value={value as Office} palette={palette} onChange={onChange}
    steps={[...new Set(Object.values(flows).flatMap(flow => Object.keys(flow.nodes)))]} />,
  'vocabulary.yaml': ({ value, onChange, palette, flows }) => <WordsForm value={value as Vocabulary} flows={flows} palette={palette} onChange={onChange} />,
  'samples/objects.yaml': ({ value, onChange, palette }) => <SamplesForm value={value as Samples} palette={palette} onChange={onChange as (value: Samples) => void} />,
}
export const hasForm = (path: string) => path in FORMS

const asContent = (file: DraftFile | undefined): Content =>
  file?.content && typeof file.content === 'object' && !Array.isArray(file.content) ? file.content as Content : {}

export default function PartEditor({ path, label, file, problems, palette, flows, onSave, onOpen, onStarter }: {
  path: string; label: string; file: DraftFile | undefined; problems: Problem[]; palette: Palette | null; flows: Record<string, FlowContent>
  /** Open another part (`flows/` asks for a new flow), where a form needs something the draft does not have yet. */
  onOpen?: (path: string) => void
  onStarter?: () => void
  onSave: (change: { text: string } | { content: unknown }) => Promise<boolean>
}) {
  const { locale } = useLocale()
  const form = hasForm(path) ? FORMS[path] : undefined
  const [view, setView] = useState<'form' | 'yaml'>(form ? 'form' : 'yaml')
  const [content, setContent] = useState<Content>(() => asContent(file))
  const [text, setText] = useState(file?.text ?? '')
  useEffect(() => { setContent(asContent(file)); setText(file?.text ?? '') }, [file])
  const changed = view === 'form' ? JSON.stringify(content) !== JSON.stringify(asContent(file)) : text !== (file?.text ?? '')

  return <div className="flex flex-col gap-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="font-bold text-navy">{label}{!file && <span className="ml-2 text-xs font-normal text-ink-muted">{message(locale, 'admin.builder.form.newPart')}</span>}</h3>
      {form && <div role="tablist" aria-label={message(locale, 'admin.builder.views')} className="flex gap-2">
        {(['form', 'yaml'] as const).map(name => <Button key={name} role="tab" size="sm" aria-selected={view === name} disabled={changed && view !== name}
          variant={view === name ? 'default' : 'outline'} onClick={() => setView(name)}>{message(locale, `admin.builder.form.view.${name}`)}</Button>)}
      </div>}
    </div>
    {view === 'form' && form ? form({ value: content, onChange: setContent, palette, flows, onOpen, onStarter })
      : <YamlEditor className="min-h-[28rem]" label={label} value={text} onChange={setText} />}
    <Button className="self-start" disabled={!changed} onClick={() => void onSave(view === 'form' ? { content: pruned(content) } : { text })}>
      {message(locale, 'admin.save')}</Button>
    {problems.length > 0 && <ul role="alert" className="flex flex-col gap-1 rounded-panel border border-danger/40 p-3 text-sm text-danger">
      {problems.map((problem, index) => <li key={index}><strong>{problem.rule}</strong>: {problem.detail}</li>)}</ul>}
  </div>
}
