import { useCallback, useEffect, useState } from 'react'
import { Bot } from 'lucide-react'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { labelOr } from '../panel/labels'
import { getAutomation, setAutomation, type AutomationStep, type Project } from '../services/admin'
import { Field } from '../ui/controls'
import { useApply } from './useApply'

/** The project's tasks a rule may decide (roadmap MS4): for each, how much a person sees, among the levels its template
 * allows, and the numbers that tell whether the level is right. Nothing shows when the template automates no task. */
export default function AutomationSection({ project }: { project: Project }) {
  const { locale } = useLocale()
  const [steps, setSteps] = useState<AutomationStep[]>([])
  const load = useCallback(() => { getAutomation(project.id).then(setSteps).catch(() => setSteps([])) }, [project.id])
  useEffect(load, [load])
  const apply = useApply(load)
  if (steps.length === 0) return null
  return <section aria-label={message(locale, 'admin.projects.automation.title', { project: project.name })} className="flex flex-col gap-2">
    <p className="flex items-center gap-2 text-sm font-semibold text-navy"><Bot size={16} aria-hidden="true" className="text-accent" />
      {message(locale, 'admin.projects.automation.heading')}</p>
    <p className="text-sm text-ink-muted">{message(locale, 'admin.projects.automation.lead')}</p>
    <ul className="flex flex-col gap-2">{steps.map(step => <li key={`${step.flow}.${step.node}`}
      className="flex flex-wrap items-end justify-between gap-3 rounded-control bg-mint-soft p-3">
      <div className="flex flex-col gap-1">
        <p className="font-semibold text-ink">{step.title}</p>
        <p className="text-xs text-ink-muted">{message(locale, 'admin.projects.automation.counts',
          { rule: step.by_rule, person: step.by_person, corrected: step.corrected })}</p>
      </div>
      <Field label={message(locale, 'admin.projects.automation.level')}>
        <NativeSelect value={step.level} disabled={step.levels.length < 2}
          onChange={event => void apply(setAutomation(project.id, step.flow, step.node, event.target.value))}>
          {step.levels.map(level => <option key={level} value={level}>{labelOr(locale, `admin.projects.automation.level.${level}`, level)}</option>)}
        </NativeSelect>
      </Field>
    </li>)}</ul>
  </section>
}
