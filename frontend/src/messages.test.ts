import { describe, expect, it } from 'vitest'
import { ptBR, enUS } from './i18n/catalogRegistry'
import { messageParameterNames } from './i18n/messageParameters'
import { message, productMessage } from './messages'

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{([A-Za-z_][A-Za-z_0-9]*)\}/g)].map(match => match[1]).sort()
}

describe('translation catalogs', () => {
  it('have the same messages in both languages', () => {
    expect(Object.keys(enUS).sort()).toEqual(Object.keys(ptBR).sort())
  })

  it('declare exactly the parameters their texts use, in both languages', () => {
    const declared: Record<string, readonly string[]> = messageParameterNames
    for (const key of Object.keys(ptBR) as (keyof typeof ptBR)[]) {
      const expected = [...(declared[key] ?? [])].sort()
      expect(placeholders(ptBR[key]), `pt-BR ${key}`).toEqual(expected)
      expect(placeholders(enUS[key]), `en-US ${key}`).toEqual(expected)
    }
    expect(Object.keys(declared).filter(key => !Object.hasOwn(ptBR, key))).toEqual([])
  })
})

describe('product message interpolation', () => {
  it('keeps parameter characters as literal text and rejects unknown keys and wrong arguments', () => {
    const value = '<script>{evil}&"'
    expect(message('pt-BR', 'home.status.reason.unknown', { code: value })).toContain(value)
    expect(() => productMessage('en-US', 'home.status.reason.unknown')).toThrow('Invalid translation parameters')
    expect(() => productMessage('pt-BR', 'home.status.reason.unknown', { code: 2, surplus: 1 })).toThrow('Invalid translation parameters')
    expect(() => productMessage('en-US', '__proto__')).toThrow('Unknown product translation')
  })
})
