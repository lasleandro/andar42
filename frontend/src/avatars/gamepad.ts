import { useEffect, useRef } from 'react'
import type { Facing } from './sprites'

// A game controller walks the avatar like the arrows (Gamepad API, "standard" mapping): the left stick or the d-pad
// steps, the A button (the bottom one) does what Enter does, the B button (the right one) what Escape does. Holding a
// direction keeps walking, one tile per STEP_MS.
const DEAD_ZONE = 0.5
const STEP_MS = 120
const A_BUTTON = 0
const B_BUTTON = 1
const DPAD: [number, Facing][] = [[12, 'up'], [13, 'down'], [14, 'left'], [15, 'right']]

export type PadState = { towards: Facing | null; press: boolean; back: boolean }

/** Where a controller points and whether its A and B buttons are down. The stronger stick axis wins a diagonal. */
export function readPad(pad: Pick<Gamepad, 'axes' | 'buttons' | 'mapping'>): PadState {
  const buttons = { press: pad.buttons[A_BUTTON]?.pressed ?? false, back: pad.buttons[B_BUTTON]?.pressed ?? false }
  return { towards: pointing(pad), ...buttons }
}

function pointing(pad: Pick<Gamepad, 'axes' | 'buttons' | 'mapping'>): Facing | null {
  if (pad.mapping === 'standard') {
    const dpad = DPAD.find(([index]) => pad.buttons[index]?.pressed)
    if (dpad) return dpad[1]
  }
  const [x = 0, y = 0] = pad.axes
  if (Math.max(Math.abs(x), Math.abs(y)) < DEAD_ZONE) return null
  if (Math.abs(x) >= Math.abs(y)) return x > 0 ? 'right' : 'left'
  return y > 0 ? 'down' : 'up'
}

function firstPad(): Gamepad | null {
  if (typeof navigator.getGamepads !== 'function') return null
  return navigator.getGamepads().find((pad): pad is Gamepad => pad !== null && pad.connected) ?? null
}

/** Polls the first connected controller while enabled, calling onStep while a direction is held, and onPress and
 * onBack once per A and B press. */
export function useGamepad(enabled: boolean, onStep: (towards: Facing) => void, onPress: () => void, onBack: () => void): void {
  const handlers = useRef({ onStep, onPress, onBack })
  useEffect(() => { handlers.current = { onStep, onPress, onBack } })
  useEffect(() => {
    if (!enabled) return
    let frame = 0
    let lastStep = -Infinity
    let wasPressed = false
    let wasBack = false
    const poll = (now: number) => {
      const pad = firstPad()
      const state = pad ? readPad(pad) : { towards: null, press: false, back: false }
      if (state.towards && now - lastStep >= STEP_MS) {
        lastStep = now
        handlers.current.onStep(state.towards)
      }
      if (!state.towards) lastStep = -Infinity
      if (state.press && !wasPressed) handlers.current.onPress()
      wasPressed = state.press
      if (state.back && !wasBack) handlers.current.onBack()
      wasBack = state.back
      frame = requestAnimationFrame(poll)
    }
    frame = requestAnimationFrame(poll)
    return () => cancelAnimationFrame(frame)
  }, [enabled])
}
