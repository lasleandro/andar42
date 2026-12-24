import type { Locale } from '../localeContext'
import { labelOr } from '../panel/labels'
import { message } from '../messages'
import { readData } from '../services/api'

/** A project's words the screens look up by key (roadmap WB5): resolved by the server, the office's labels first. */
export type ProjectWords = {
  functions: Record<string, string>; decisions: Record<string, string>; capabilities: Record<string, string>
  /** The template's noun of each kernel type a screen is named after (`draft`), without its article. */
  nouns?: Record<string, string>
}
/** The words of each project of the tenant by id, and the platform's capability words for a screen with no project. */
export type OfficeWords = { projects: Record<string, ProjectWords>; capabilities: Record<string, string> }
export type WordKind = keyof ProjectWords

export const NO_WORDS: OfficeWords = { projects: {}, capabilities: {} }

/** The office's words; an answer without them reads as none, so the screens show the keys. */
export async function getWords(locale: Locale): Promise<OfficeWords> {
  const found = await readData<Partial<OfficeWords> | null>(`/api/v1/words?locale=${locale}`)
  return found && typeof found.projects === 'object' && typeof found.capabilities === 'object'
    ? found as OfficeWords : NO_WORDS
}

/** The office's word for `key`: the project's when it is known, else the first project that names it, else the
 * platform's (a capability); undefined when nobody names it. */
export function findWord(words: OfficeWords, kind: WordKind, key: string, projectId?: number | null): string | undefined {
  const own = projectId == null ? undefined : words.projects[String(projectId)]?.[kind]?.[key]
  if (own) return own
  for (const project of Object.values(words.projects)) if (project[kind]?.[key]) return project[kind]?.[key]
  return kind === 'capabilities' ? words.capabilities[key] : undefined
}

/** The office's word for `key`, or the key itself. */
export const wordOr = (words: OfficeWords, kind: WordKind, key: string, projectId?: number | null): string =>
  findWord(words, kind, key, projectId) ?? key

/** A function's name: the office's word, else the access role's (the external approver), else its key. */
export const functionWord = (locale: Locale, words: OfficeWords, role: string, projectId?: number | null): string =>
  findWord(words, 'functions', role, projectId) ?? labelOr(locale, `admin.role.${role}`, role)

/** The noun of the run's draft on the screens, as the template names it, else the platform's word. */
export const draftNoun = (locale: Locale, words: OfficeWords, projectId?: number | null): string =>
  findWord(words, 'nouns', 'draft', projectId) ?? message(locale, 'panel.draft.noun')

/** A noun as a title: its first letter in capitals. */
export const titled = (noun: string): string => noun.charAt(0).toLocaleUpperCase() + noun.slice(1)
