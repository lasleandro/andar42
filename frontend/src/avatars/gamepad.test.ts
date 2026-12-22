import { describe, expect, it } from 'vitest'
import { readPad } from './gamepad'

function pad(axes: number[], pressed: number[] = [], mapping: GamepadMappingType = 'standard') {
  return { axes, mapping, buttons: Array.from({ length: 17 }, (_, i) => ({ pressed: pressed.includes(i), touched: false, value: 0 })) }
}

describe('readPad', () => {
  it.each([
    ['the stick at rest', pad([0.1, -0.2]), null],
    ['the stick up', pad([0, -0.9]), 'up'],
    ['the stick right', pad([0.8, 0]), 'right'],
    ['a diagonal, by its stronger axis', pad([-0.9, 0.6]), 'left'],
    ['the d-pad down', pad([0, 0], [13]), 'down'],
    ['the d-pad over the stick', pad([0.9, 0], [12]), 'up'],
    ['buttons 12 to 15 of a non-standard pad, which are not its d-pad', pad([0, 0], [12], ''), null],
  ])('readPad_%s_pointsThere', (_, state, towards) => {
    expect(readPad(state).towards).toBe(towards)
  })

  it('readPad_aOrBButtonDown_pressesOrGoesBack', () => {
    expect(readPad(pad([0, 0], [0]))).toMatchObject({ press: true, back: false })
    expect(readPad(pad([0, 0], [1]))).toMatchObject({ press: false, back: true })
  })
})
