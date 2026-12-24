// A decision's conditions (roadmap MS1): each one is a comparison (`ref` and one operator) or `all` of several. The
// studio edits them as a list of comparisons; these functions turn that list into the definition's shape and back,
// and say which operators fit the type of the value read. The server checks the result, as for every edit.

export const OPERATORS = ['equals', 'in', 'above', 'below', 'present'] as const
export type Operator = typeof OPERATORS[number]
export type Comparison = { ref: string; operator: Operator; operand: unknown }
export type Condition = Record<string, unknown> & { then: string }

const ORDERED = ['number', 'money', 'date']
const isReference = (type: string) => type === 'external' || type === 'reference' || type.startsWith('ref<')

/** The operators that fit a value of `type`; an unknown type (a value not set on every path) is offered them all. */
export function operatorsFor(type: string | undefined): Operator[] {
  if (type === undefined) return [...OPERATORS]
  if (isReference(type)) return ['present']
  return OPERATORS.filter(op => (op !== 'above' && op !== 'below') || ORDERED.includes(type))
}

const operatorOf = (comparison: Record<string, unknown>): Operator =>
  OPERATORS.find(op => comparison[op] !== undefined) ?? 'equals'

/** The comparisons of a condition: its own, or each of its `all`. */
export function comparisonsOf(condition: Condition): Comparison[] {
  const tests = Array.isArray(condition.all) ? condition.all as Record<string, unknown>[] : [condition]
  return tests.map(test => {
    const operator = operatorOf(test)
    return { ref: String(test.ref ?? ''), operator, operand: test[operator] }
  })
}

const asDefinition = ({ ref, operator, operand }: Comparison) => ({ ref, [operator]: operand })

/** The condition for a list of comparisons: one comparison is the condition itself, several are its `all`. */
export function conditionFrom(comparisons: Comparison[], then: string): Condition {
  if (comparisons.length === 1) return { ...asDefinition(comparisons[0]), then }
  return { all: comparisons.map(asDefinition), then }
}

function literal(type: string | undefined, text: string): unknown {
  const trimmed = text.trim()
  if (trimmed === 'true' || trimmed === 'false') return trimmed === 'true'
  if (type === 'number' && trimmed !== '' && Number.isFinite(Number(trimmed))) return Number(trimmed)
  return trimmed
}

/** The operand typed in the field, as the definition holds it: a list for `in`, a flag for `present`, a number for a
 * number (money and dates stay text: a decimal string, an ISO date). */
export function operandFrom(operator: Operator, type: string | undefined, text: string): unknown {
  if (operator === 'present') return text !== 'false'
  if (operator === 'in') return text.split(',').map(item => literal(type, item)).filter(item => item !== '')
  return literal(type, text)
}

/** The operand as the field shows it. */
export function operandText(comparison: Comparison): string {
  const { operand } = comparison
  if (Array.isArray(operand)) return operand.map(String).join(', ')
  return operand === undefined || operand === null ? '' : String(operand)
}

const SYMBOL: Record<Operator, string> = { equals: '=', in: 'in', above: '>', below: '<', present: '' }

/** A condition as the canvas labels its exit: `open.case = true`, `invoice.amount > 500 & invoice.tax_id present`. */
export function describeCondition(condition: Condition): string {
  return comparisonsOf(condition).map(comparison => comparison.operator === 'present'
    ? `${comparison.ref} ${comparison.operand === false ? 'absent' : 'present'}`
    : `${comparison.ref} ${SYMBOL[comparison.operator]} ${comparison.operator === 'in' ? `[${operandText(comparison)}]` : operandText(comparison)}`)
    .join(' & ')
}
