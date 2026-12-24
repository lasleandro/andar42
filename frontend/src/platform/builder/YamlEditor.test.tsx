// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, render } from '@testing-library/react'
import YamlEditor from './YamlEditor'

afterEach(cleanup)

describe('YAML editor', () => {
  it('colours keys, scalars, strings and comments, and keeps the text as typed', () => {
    const text = 'nodes:\n  ask:  # the first step\n    due: P1D\n    max_visits: 3\n    title: "Conferir"\n    - done'
    const { container } = render(<YamlEditor value={text} onChange={() => undefined} />)
    expect([...container.querySelectorAll('.yaml-key')].map(node => node.textContent)).toEqual(['nodes', 'ask', 'due', 'max_visits', 'title'])
    expect(container.querySelector('.yaml-scalar')?.textContent).toBe('3')
    expect(container.querySelector('.yaml-string')?.textContent).toBe('"Conferir"')
    expect(container.querySelector('.yaml-comment')?.textContent).toBe(' # the first step')
    expect((container.querySelector('textarea') as HTMLTextAreaElement).value).toBe(text)
    expect(container.querySelector('pre')?.textContent).toBe(`${text}\n`)
  })
})
