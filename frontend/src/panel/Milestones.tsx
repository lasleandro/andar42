import { useEffect, useState } from 'react'
import { Circle, CircleCheck } from 'lucide-react'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getTaskMilestones, type Milestone } from '../services/panel'

/** The milestones of a case's plan (roadmap ON5), in the office's words, each reached or not. Nothing when the plan
 * has none. */
export function MilestoneList({ milestones }: { milestones: Milestone[] }) {
  const { locale } = useLocale()
  if (milestones.length === 0) return null
  return <ul aria-label={message(locale, 'panel.case.milestones')} className="flex flex-wrap gap-2">
    {milestones.map(milestone => <li key={milestone.key}
      className={cn('flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm',
        milestone.reached ? 'border-success bg-success/10 text-ink' : 'border-line text-ink-muted')}>
      {milestone.reached ? <CircleCheck size={14} aria-hidden="true" className="text-success" /> : <Circle size={14} aria-hidden="true" />}
      {milestone.label ?? milestone.key}
      <span className="sr-only">{message(locale, milestone.reached ? 'panel.case.milestoneReached' : 'panel.case.milestonePending')}</span>
    </li>)}
  </ul>
}

/** The milestones of the case a task works on, beside the task. */
export function TaskMilestones({ taskId }: { taskId: number }) {
  const { locale } = useLocale()
  const [milestones, setMilestones] = useState<Milestone[]>([])
  useEffect(() => { getTaskMilestones(taskId, locale).then(setMilestones, () => setMilestones([])) }, [taskId, locale])
  return <MilestoneList milestones={milestones} />
}
