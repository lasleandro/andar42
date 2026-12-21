import type { Locale } from './localeContext'
import { ptBR, enUS } from './i18n/catalogRegistry'
import { messageParameterNames, type MessageParameters, type MessageValue } from './i18n/messageParameters'

export type MessageKey = keyof typeof ptBR
type MessageArguments<K extends MessageKey> = K extends keyof MessageParameters
  ? [values: MessageParameters[K]]
  : [values?: undefined]
export type MessageDescriptor = {
  [K in MessageKey]: K extends keyof MessageParameters
    ? { key: K; args: MessageParameters[K] }
    : { key: K; args?: never }
}[MessageKey]
const NO_PARAMETERS: readonly string[] = []

/** Product-owned text only. Never use this for tenant or API prose. */
export function message<K extends MessageKey>(locale: Locale, key: K, ...args: MessageArguments<K>): string
export function message(locale: Locale, key: MessageKey, values?: Record<string, MessageValue>): string {
  return renderMessage(locale, key, values)
}

function renderMessage(locale: Locale, key: MessageKey, values?: Record<string, MessageValue>): string {
  const catalog = locale === 'pt-BR' ? ptBR : locale === 'en-US' ? enUS : undefined
  if (!catalog) throw new Error(`Unsupported locale: ${locale}`)
  if (!Object.hasOwn(catalog, key)) throw new Error(`Missing ${locale} translation for ${key}`)
  const text: string = catalog[key]
  const parameters: readonly string[] = Object.hasOwn(messageParameterNames, key)
    ? messageParameterNames[key as keyof typeof messageParameterNames] : NO_PARAMETERS
  if ((values ? Object.keys(values).length : 0) !== parameters.length ||
    parameters.some(name => !values || !Object.hasOwn(values, name))) {
    throw new Error(`Invalid translation parameters for ${key}`)
  }
  return parameters.length
    ? text.replace(/\{([A-Za-z_][A-Za-z_0-9]*)\}/g, (_match, name: string) => String(values![name]))
    : text
}

/** Resolve a backend-authored product message ID, never tenant or customer prose. */
export function productMessage(locale: Locale, key: string, values?: Record<string, MessageValue>): string {
  if (!Object.hasOwn(ptBR, key) || !Object.hasOwn(enUS, key)) {
    throw new Error(`Unknown product translation: ${key}`)
  }
  return renderMessage(locale, key as MessageKey, values)
}
