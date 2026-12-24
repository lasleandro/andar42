import { describe, expect, it } from 'vitest'
import { actionLabel } from '../panel/labels'
import { FOUNDER_WORDS } from '../test/words'
import { draftNoun, NO_WORDS, titled } from './words'

describe('the draft noun (roadmap WB5 step 2)', () => {
  it('reads the template noun, and the platform word when the template names none', () => {
    expect(titled(draftNoun('pt-BR', FOUNDER_WORDS, 2))).toBe('Minuta')
    expect(titled(draftNoun('pt-BR', NO_WORDS))).toBe('Rascunho')
    expect(draftNoun('en-US', NO_WORDS)).toBe('draft')
  })

  it('names the draft events of the trail with it', () => {
    expect(actionLabel('pt-BR', FOUNDER_WORDS, 'draft.prepared')).toBe('Preparação de minuta')
    expect(actionLabel('pt-BR', NO_WORDS, 'draft.linked')).toBe('Vínculo manual de rascunho')
  })
})
