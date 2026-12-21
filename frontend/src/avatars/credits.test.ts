import { readdirSync, readFileSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'
import { credits, parseCsv } from './credits'

const LPC = join(__dirname, '..', '..', 'public', 'lpc')

function sheets(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry => entry.isDirectory()
    ? sheets(join(dir, entry.name))
    : entry.name.endsWith('.png') ? [relative(join(LPC, 'spritesheets'), join(dir, entry.name))] : [])
}

describe('LPC credits', () => {
  it('has a row, with authors and licences, for every shipped sheet and no other', () => {
    const rows = credits(readFileSync(join(LPC, 'CREDITS.csv'), 'utf-8'))
    expect(rows.map(r => r.file).sort()).toEqual(sheets(join(LPC, 'spritesheets')).sort())
    for (const row of rows) {
      expect(row.authors.length, row.file).toBeGreaterThan(0)
      expect(row.licences.length, row.file).toBeGreaterThan(0)
    }
  })

  it('reads quoted cells with commas and quotes', () => {
    expect(parseCsv('a,b\n"x, y","say ""hi"""\n')).toEqual([{ a: 'x, y', b: 'say "hi"' }])
  })
})
