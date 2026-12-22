import { useEffect, useState } from 'react'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { assignTask, getEligible, type Person } from '../services/panel'

/** A manager's "Atribuir a" (roadmap EV2): the members who may decide the task, the chosen one assigned at once. */
export default function AssignControl({ taskId, assigneeId, onAssigned }: { taskId: number; assigneeId: number | null; onAssigned: () => void }) {
  const { locale } = useLocale()
  const [people, setPeople] = useState<Person[]>([])
  const [refusal, setRefusal] = useState('')
  useEffect(() => { getEligible(taskId).then(setPeople, () => setPeople([])) }, [taskId])

  async function assign(userId: number) {
    setRefusal('')
    const result = await assignTask(taskId, userId)
    if (result.ok) onAssigned()
    else setRefusal(message(locale, result.code === 'TASK_ALREADY_ASSIGNED' ? 'panel.assign.alreadyTaken' : 'panel.assign.failed'))
  }

  return <div className="flex flex-col gap-1">
    <label className="flex items-center gap-2 text-sm font-bold text-navy">{message(locale, 'panel.assign.assign')}
      <NativeSelect value={assigneeId ?? ''} onChange={event => assign(Number(event.target.value))} className="max-w-60 bg-surface font-normal">
        <option value="" disabled>{message(locale, 'panel.assign.choose')}</option>
        {people.map(person => <option key={person.user_id} value={person.user_id}>{person.name}</option>)}
      </NativeSelect>
    </label>
    {refusal && <p role="alert" className="text-sm text-danger">{refusal}</p>}
  </div>
}
