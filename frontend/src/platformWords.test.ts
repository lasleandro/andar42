import { readdirSync, readFileSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'

// The screens speak no template's language (roadmap WB5 step 2), the twin of `tests/test_platform_vocabulary.py`: a
// template's business words come from `/api/v1/words` and the API's resolved labels, never from the platform's
// catalog or code. Tests and their fixtures may name them.
const SRC = __dirname
const BUSINESS_WORDS = /of[ií]cios?|minutas?|\bcnj\b|controladoria|jur[ií]dic/gi

/** Occurrences that predate the rule, per file. Lower these; never raise them. Empty since the draft's noun became
 * the template's (`kernel: {draft: ...}` in its vocabulary). */
const ALLOWLIST: Record<string, number> = {}

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry => entry.isDirectory()
    ? entry.name === 'test' ? [] : files(join(dir, entry.name))
    : /\.(tsx?|json)$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name) ? [join(dir, entry.name)] : [])
}

const occurrences = Object.fromEntries(files(SRC)
  .map(path => [relative(SRC, path), readFileSync(path, 'utf-8').match(BUSINESS_WORDS)?.length ?? 0] as const)
  .filter(([, count]) => count > 0))

describe('platform words', () => {
  it('has no new business word of a template in the screens', () => {
    const over = Object.entries(occurrences).filter(([path, count]) => count > (ALLOWLIST[path] ?? 0))
    expect(over, 'move them to the template’s vocabulary.yaml and read them through /api/v1/words').toEqual([])
  })

  it('keeps the allowlist at the counts found, so it only shrinks', () => {
    const stale = Object.entries(ALLOWLIST).filter(([path, allowed]) => (occurrences[path] ?? 0) < allowed)
    expect(stale, 'lower these allowlist entries to the counts found').toEqual([])
  })
})
