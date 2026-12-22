/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// Read from disk: Vitest empties CSS imports, `?raw` included.
const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8')

/** The palette's tokens as `index.css` declares them (`--color-name: #rrggbb`). */
const palette = Object.fromEntries([...css.matchAll(/--color-([a-z-]+):\s*(#[0-9a-f]{6})/g)].map(([, name, hex]) => [name, hex]))

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(c => c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(foreground: string, background: string): number {
  const [light, dark] = [luminance(palette[foreground]), luminance(palette[background])].sort((a, b) => b - a)
  return (light + 0.05) / (dark + 0.05)
}

// The text the office and the panel set on each background (App.css): WCAG 2.2 AA asks 4.5:1 for normal text.
const TEXT_PAIRS: [string, string][] = [
  ['ink', 'surface'], ['ink', 'canvas'], ['ink-muted', 'surface'], ['ink-muted', 'canvas'], ['on-accent', 'accent'],
  ['danger', 'surface'], ['accent-secondary', 'sky'], ['warning', 'peach'], ['success', 'surface-raised'],
  ['warning', 'surface'], ['success', 'surface'], ['accent-secondary', 'surface'],
  // The shell and the role colours (FC6b step 1)
  ['navy', 'canvas'], ['navy', 'mint-soft'], ['accent', 'mint-soft'], ['ai', 'ai-soft'], ['ink-muted', 'mint-soft'],
]
// The desk's state stripe and the focus ring against the card: 3:1 for parts of the interface (1.4.11), except the
// free desk's mint stripe, which is decoration: the state is also written on the desk.
const INTERFACE_PAIRS: [string, string][] = [['danger', 'surface'], ['accent-secondary', 'surface'], ['warning', 'surface'], ['focus', 'surface'],
  // The bars of the Indicadores charts (roadmap MR2 step 3)
  ['accent', 'surface'], ['success', 'surface'], ['ai', 'surface']]

describe('palette contrast', () => {
  it.each(TEXT_PAIRS)('%s text on %s reaches 4.5:1', (foreground, background) => {
    expect(contrast(foreground, background)).toBeGreaterThanOrEqual(4.5)
  })

  it.each(INTERFACE_PAIRS)('%s on %s reaches 3:1', (foreground, background) => {
    expect(contrast(foreground, background)).toBeGreaterThanOrEqual(3)
  })
})
