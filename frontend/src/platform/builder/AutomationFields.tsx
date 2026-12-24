import { Plus } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import { comparisonsOf, conditionFrom, type Comparison } from './conditions'
import { ComparisonRow } from './DecisionFields'
import { Select, asText } from './inspectorFields'
import { Check } from './parts/fields'

const LEVELS = ['always', 'on_doubt', 'never'] as const
type Automation = Record<string, unknown> & { level?: string; levels?: string[]; decision: string; when?: Record<string, unknown>[] }

const comparisonOf = (test: Record<string, unknown>): Comparison => comparisonsOf({ ...test, then: '' })[0]
const testOf = (comparison: Comparison) => { const { then: _, ...test } = conditionFrom([comparison], ''); return test }

/** A task a rule may decide (roadmap MS4): the decision the rule takes, after which model step and under which
 * comparisons (an operand may be `param.<name>`, a policy parameter the tenant sets), the level the template ships
 * with and the levels the tenant may choose instead. The server checks the whole rule, as for every edit. */
export default function AutomationFields({ automation, decisions, modelSteps, reach, refs, onChange }: {
  automation: Automation | undefined; decisions: string[]; modelSteps: string[]; reach: Record<string, string>; refs: string
  onChange: (automation: Automation | undefined) => void
}) {
  const { locale } = useLocale()
  const label = (field: string) => labelOr(locale, `admin.builder.field.${field}`, field)
  const level = (key: string) => labelOr(locale, `admin.builder.level.${key}`, key)
  const enable = (on: boolean) => onChange(on ? { level: 'always', decision: decisions[0] ?? '',
    ...(modelSteps.length ? { after: modelSteps[0] } : { when: [{ ref: Object.keys(reach)[0] ?? '', present: true }] }) } : undefined)
  const set = (field: string, value: unknown) => automation && onChange({ ...automation, [field]: value })
  const when = (automation?.when ?? []).map(comparisonOf)
  const putWhen = (comparisons: Comparison[]) => set('when', comparisons.length ? comparisons.map(testOf) : undefined)
  const levels = automation?.levels ?? []
  const toggle = (key: string, on: boolean) => {
    const chosen = LEVELS.filter(l => l === key ? on : levels.includes(l))
    set('levels', chosen.length ? chosen : undefined)
  }
  return <fieldset className="flex flex-col gap-2 rounded-panel border border-line p-2">
    <legend className="text-xs font-bold text-navy">{message(locale, 'admin.builder.automation.title')}</legend>
    <Check label={message(locale, 'admin.builder.automation.enabled')} value={automation !== undefined} onChange={enable} />
    {automation && <>
      <Select label={label('ruleDecision')} value={automation.decision} options={decisions.map(d => [d, d])} onChange={d => set('decision', d)} />
      <Select label={label('after')} value={asText(automation.after)} options={[['', '-'], ...modelSteps.map(s => [s, s] as [string, string])]}
        onChange={step => set('after', step || undefined)} />
      <div role="group" aria-label={label('ruleWhen')} className="flex flex-col gap-2">
        <p className="text-xs font-bold text-navy">{label('ruleWhen')}</p>
        {when.map((comparison, at) => <ComparisonRow key={at} comparison={comparison} index={at} reach={reach} refs={refs}
          onChange={changed => putWhen(when.map((c, i) => i === at ? changed : c))}
          onRemove={() => putWhen(when.filter((_, i) => i !== at))} />)}
        <Button variant="outline" size="sm" className="self-start"
          onClick={() => putWhen([...when, { ref: Object.keys(reach)[0] ?? '', operator: 'present', operand: true }])}>
          <Plus size={14} aria-hidden="true" />{message(locale, 'admin.builder.addComparison')}</Button>
      </div>
      <Select label={label('level')} value={automation.level ?? 'always'} options={LEVELS.map(l => [l, level(l)])} onChange={l => set('level', l)} />
      <p className="text-xs font-bold text-navy">{label('levels')}</p>
      {LEVELS.map(l => <Check key={l} label={level(l)} value={levels.includes(l)} onChange={on => toggle(l, on)} />)}
      {(automation.level === 'never' || levels.includes('never')) && <Select label={label('doubtDecision')}
        value={asText(automation.doubt_decision)} options={[['', '-'], ...decisions.map(d => [d, d] as [string, string])]}
        onChange={d => set('doubt_decision', d || undefined)} />}
    </>}
  </fieldset>
}
