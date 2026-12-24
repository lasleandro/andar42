import { Plus, Trash2 } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import { labelOr } from '../../panel/labels'
import { comparisonsOf, conditionFrom, operandFrom, operandText, operatorsFor, type Comparison, type Condition, type Operator } from './conditions'
import { CommitInput, Select } from './inspectorFields'

/** One comparison: the value read, the operator (only those that fit its type), and what it is compared with. */
export function ComparisonRow({ comparison, index, reach, refs, onChange, onRemove }: {
  comparison: Comparison; index: number; reach: Record<string, string>; refs: string
  onChange: (comparison: Comparison) => void; onRemove?: () => void
}) {
  const { locale } = useLocale()
  const label = (field: string) => labelOr(locale, `admin.builder.field.${field}`, field)
  const type = reach[comparison.ref]
  const operators = operatorsFor(type)
  const choose = (operator: Operator) => onChange({ ...comparison, operator, operand: operator === 'present' ? true : operator === 'in' ? [] : '' })
  return <div className="flex flex-wrap items-end gap-2">
    <CommitInput label={message(locale, 'admin.builder.field.ref', { n: index + 1 })} value={comparison.ref} list={refs}
      onCommit={text => onChange({ ...comparison, ref: text.trim() })} />
    <Select label={label('operator')} value={comparison.operator}
      options={operators.map(operator => [operator, labelOr(locale, `admin.builder.operator.${operator}`, operator)])}
      onChange={operator => choose(operator as Operator)} />
    {comparison.operator === 'present'
      ? <Select label={label('operand')} value={String(comparison.operand !== false)}
          options={[['true', message(locale, 'admin.builder.operand.present')], ['false', message(locale, 'admin.builder.operand.absent')]]}
          onChange={text => onChange({ ...comparison, operand: text === 'true' })} />
      : <CommitInput label={label(comparison.operator === 'in' ? 'operandList' : 'operand')} value={operandText(comparison)}
          onCommit={text => onChange({ ...comparison, operand: operandFrom(comparison.operator, type, text) })} />}
    {onRemove && <Button variant="outline" size="sm" aria-label={message(locale, 'admin.builder.removeComparison', { n: index + 1 })}
      onClick={onRemove}><Trash2 size={14} aria-hidden="true" /></Button>}
  </div>
}

/** A decision's conditions (roadmap MS1): the first that holds names the next step. A condition holds when every one
 * of its comparisons does. */
export default function DecisionFields({ when, reach, refs, onChange }: {
  when: Condition[]; reach: Record<string, string>; refs: string; onChange: (when: Condition[]) => void
}) {
  const { locale } = useLocale()
  const put = (index: number, comparisons: Comparison[]) =>
    onChange(when.map((condition, i) => i === index ? conditionFrom(comparisons, condition.then) : condition))
  return <fieldset className="flex flex-col gap-3"><legend className="text-xs font-bold text-navy">{labelOr(locale, 'admin.builder.field.when', 'when')}</legend>
    {when.map((condition, index) => {
      const comparisons = comparisonsOf(condition)
      return <div key={index} role="group" aria-label={message(locale, 'admin.builder.condition', { n: index + 1 })}
        className="flex flex-col gap-2 rounded-panel border border-line p-2">
        {comparisons.map((comparison, at) => <ComparisonRow key={at} comparison={comparison} index={at} reach={reach} refs={refs}
          onChange={changed => put(index, comparisons.map((c, i) => i === at ? changed : c))}
          onRemove={comparisons.length > 1 ? () => put(index, comparisons.filter((_, i) => i !== at)) : undefined} />)}
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => put(index, [...comparisons, { ref: comparisons[0].ref, operator: 'present', operand: true }])}>
            <Plus size={14} aria-hidden="true" />{message(locale, 'admin.builder.addComparison')}</Button>
          {when.length > 1 && <Button variant="outline" size="sm" aria-label={message(locale, 'admin.builder.removeCondition', { n: index + 1 })}
            onClick={() => onChange(when.filter((_, i) => i !== index))}><Trash2 size={14} aria-hidden="true" /></Button>}
        </div>
      </div>
    })}
    <Button variant="outline" size="sm" className="self-start"
      onClick={() => onChange([...when, conditionFrom([{ ...comparisonsOf(when[0])[0], operator: 'equals', operand: '' }], when[0].then)])}>
      <Plus size={14} aria-hidden="true" />{message(locale, 'admin.builder.addCondition')}</Button>
  </fieldset>
}
