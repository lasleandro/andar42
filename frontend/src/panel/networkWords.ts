import type { Locale } from '../localeContext'
import { message } from '../messages'
import type { Arrival, NetworkPerson, NetworkTask, SystemKey, Touchpoint } from '../services/panel'
import { labelOr } from './labels'

/** The words of the office's actor network (roadmap RA2): shared by the drawing, its words version and the panel. */

export const systemLabel = (locale: Locale, system: SystemKey) => labelOr(locale, `panel.network.system.${system}`, system)

/** "Drive · pasta do caso", or the system alone when the template names no place. */
export function placeLabel(locale: Locale, system: SystemKey, place: string | null) {
  return place ? message(locale, 'panel.network.place', { system: systemLabel(locale, system), place }) : systemLabel(locale, system)
}

export const personName = (locale: Locale, person: NetworkPerson) => person.name ?? message(locale, 'panel.network.removed')

const verbWord = (locale: Locale, verb: string) => labelOr(locale, `panel.events.verb.${verb}`, verb)

/** The verb of a touchpoint's most used step, or `received` for an arrival. */
export function touchVerb(locale: Locale, touch: Touchpoint | undefined, arrival: Arrival | undefined) {
  if (arrival || !touch) return verbWord(locale, 'received')
  const step = [...touch.steps].sort((a, b) => b.done + b.failed - (a.done + a.failed))[0]
  return verbWord(locale, step?.verb ?? 'executed')
}

/** "2 decidida(s) · 1 aberta(s)", leaving out a zero. */
export function taskCounts(locale: Locale, tasks: NetworkTask[]) {
  const decided = tasks.reduce((n, t) => n + t.decided, 0)
  const open = tasks.reduce((n, t) => n + t.open, 0)
  return [decided ? message(locale, 'panel.network.task.decided', { count: decided }) : '',
    open ? message(locale, 'panel.network.task.open', { count: open }) : ''].filter(Boolean).join(' · ')
}

/** The first task's title, with how many others: "Triagem da entrada +1". */
export function taskTitle(locale: Locale, tasks: NetworkTask[]) {
  const titles = [...new Set(tasks.flatMap(t => t.titles))]
  if (titles.length <= 1) return titles[0] ?? ''
  return message(locale, 'panel.network.task.more', { title: titles[0], count: titles.length - 1 })
}

/** How each decision reads: the template's phrase, else the platform's label of the decision. */
export function decisionWords(locale: Locale, task: NetworkTask) {
  return task.outcomes.map(o => message(locale, 'panel.network.panel.count', {
    text: o.phrase ?? labelOr(locale, `panel.decision.${o.outcome}`, o.outcome), count: o.count }))
}

/** A step's words: the template's phrase, else the platform's verb. */
export const stepWords = (locale: Locale, step: Touchpoint['steps'][number]) => step.phrase ?? verbWord(locale, step.verb)
