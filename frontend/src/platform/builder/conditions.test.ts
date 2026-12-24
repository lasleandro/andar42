import { describe, expect, it } from 'vitest'
import { comparisonsOf, conditionFrom, describeCondition, operandFrom, operatorsFor } from './conditions'

describe('operatorsFor', () => {
  it('offers ordering only for numbers, money and dates, and only presence for a reference', () => {
    expect(operatorsFor('money')).toEqual(['equals', 'in', 'above', 'below', 'present'])
    expect(operatorsFor('text')).toEqual(['equals', 'in', 'present'])
    expect(operatorsFor('ref<invoice>')).toEqual(['present'])
    expect(operatorsFor(undefined)).toHaveLength(5)
  })
})

describe('conditionFrom and comparisonsOf', () => {
  it('keeps one comparison as the condition itself and several as its all', () => {
    const one = conditionFrom([{ ref: 'read.amount', operator: 'above', operand: '500.00' }], 'pay')
    const two = conditionFrom([{ ref: 'read.amount', operator: 'above', operand: '500.00' },
      { ref: 'read.tax_id', operator: 'present', operand: true }], 'pay')

    expect(one).toEqual({ ref: 'read.amount', above: '500.00', then: 'pay' })
    expect(two).toEqual({ all: [{ ref: 'read.amount', above: '500.00' }, { ref: 'read.tax_id', present: true }], then: 'pay' })
    expect(comparisonsOf(two).map(c => c.operator)).toEqual(['above', 'present'])
    expect(comparisonsOf({ ref: 'open.case', equals: true, then: 'done' })).toEqual([{ ref: 'open.case', operator: 'equals', operand: true }])
  })
})

describe('operandFrom', () => {
  it('reads a number for a number, a list for in, and keeps money as text', () => {
    expect(operandFrom('above', 'number', ' 3 ')).toBe(3)
    expect(operandFrom('above', 'money', '500.00')).toBe('500.00')
    expect(operandFrom('in', 'choice', 'invoice, complaint,')).toEqual(['invoice', 'complaint'])
    expect(operandFrom('present', undefined, 'false')).toBe(false)
  })
})

describe('describeCondition', () => {
  it('labels an exit with every comparison', () => {
    expect(describeCondition({ ref: 'open.case', equals: true, then: 'done' })).toBe('open.case = true')
    expect(describeCondition({ all: [{ ref: 'read.amount', below: 500 }, { ref: 'read.tax_id', present: false }], then: 'x' }))
      .toBe('read.amount < 500 & read.tax_id absent')
    expect(describeCondition({ ref: 'classify.class', in: ['a', 'b'], then: 'x' })).toBe('classify.class in [a, b]')
  })
})
