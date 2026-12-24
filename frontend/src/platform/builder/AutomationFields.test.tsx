// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { LocaleProvider } from '../../locale'
import AutomationFields from './AutomationFields'

afterEach(cleanup)

const REACH = { 'read.outcome': 'string', 'read.amount': 'money' }

function renderFields(automation: Parameters<typeof AutomationFields>[0]['automation'], onChange = vi.fn()) {
  render(<LocaleProvider><AutomationFields automation={automation} decisions={['approved', 'changes']} modelSteps={['read']}
    reach={REACH} refs="refs" onChange={onChange} /></LocaleProvider>)
  return onChange
}

describe('a task a rule may decide (MS4)', () => {
  it('turns the rule on after the model step, deciding the first decision, with a person always checking', () => {
    const onChange = renderFields(undefined)
    expect(screen.queryByLabelText('A regra decide')).toBeNull()
    fireEvent.click(screen.getByLabelText('Uma regra pode decidir esta tarefa'))
    expect(onChange).toHaveBeenCalledWith({ level: 'always', decision: 'approved', after: 'read' })
  })

  it('adds a comparison to the rule and lets the office choose among the levels ticked', () => {
    const onChange = renderFields({ level: 'always', decision: 'approved', after: 'read' })
    fireEvent.click(screen.getByRole('button', { name: 'Incluir comparação (todas valem)' }))
    expect(onChange).toHaveBeenLastCalledWith({ level: 'always', decision: 'approved', after: 'read', when: [{ ref: 'read.outcome', present: true }] })
    fireEvent.click(screen.getByLabelText('Só quando houver dúvida'))
    expect(onChange).toHaveBeenLastCalledWith({ level: 'always', decision: 'approved', after: 'read', levels: ['on_doubt'] })
    expect(screen.queryByLabelText('Decisão quando há dúvida (nível nunca)')).toBeNull()
  })

  it('asks for the decision on doubt once the level never may be chosen', () => {
    const onChange = renderFields({ level: 'always', decision: 'approved', after: 'read', levels: ['always', 'never'] })
    fireEvent.change(screen.getByLabelText('Decisão quando há dúvida (nível nunca)'), { target: { value: 'changes' } })
    expect(onChange).toHaveBeenLastCalledWith({ level: 'always', decision: 'approved', after: 'read', levels: ['always', 'never'], doubt_decision: 'changes' })
  })
})
