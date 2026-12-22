import { useEffect, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getTeamProfile, saveTeamProfile, type ProfileEntry, type TeamProfile } from '../services/admin'
import { useToast } from '../ui/ToastContext'

const MAX_NAME = 40
const LISTS = [
  { list: 'professions', label: 'admin.teamProfile.professions' },
  { list: 'seniorities', label: 'admin.teamProfile.seniorities' },
] as const

/** One of the lists: each entry's name in place, a new one at the end, an entry left out with its button. */
function ListEditor({ label, entries, onChange }: { label: string; entries: ProfileEntry[]; onChange: (entries: ProfileEntry[]) => void }) {
  const { locale } = useLocale()
  return <fieldset className="flex flex-col gap-2">
    <legend className="mb-2 font-bold text-navy">{label}</legend>
    {entries.map((entry, index) => <div key={entry.key ?? `new-${index}`} className="flex items-center gap-2">
      <Input value={entry.name} maxLength={MAX_NAME} aria-label={message(locale, 'admin.teamProfile.entry', { list: label, position: index + 1 })}
        onChange={event => onChange(entries.map((other, at) => at === index ? { ...other, name: event.target.value } : other))} />
      <Button type="button" variant="ghost" size="icon" aria-label={message(locale, 'admin.teamProfile.remove', { name: entry.name || index + 1 })}
        onClick={() => onChange(entries.filter((_, at) => at !== index))}><X size={16} aria-hidden="true" /></Button>
    </div>)}
    <Button type="button" variant="outline" className="w-fit" onClick={() => onChange([...entries, { name: '' }])}>
      <Plus size={16} aria-hidden="true" />{message(locale, 'admin.teamProfile.add', { list: label })}
    </Button>
  </fieldset>
}

/** The office's lists of professions and seniorities (roadmap TP3), saved together. An entry someone holds cannot be
 * left out: the server refuses, and the person is told to change that profile first. */
export default function TeamProfilePanel() {
  const { locale } = useLocale()
  const toast = useToast()
  const [lists, setLists] = useState<TeamProfile | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => { getTeamProfile().then(setLists, () => setFailed(true)) }, [])

  async function save() {
    if (!lists) return
    const trimmed = { professions: lists.professions.map(e => ({ ...e, name: e.name.trim() })),
      seniorities: lists.seniorities.map(e => ({ ...e, name: e.name.trim() })) }
    const result = await saveTeamProfile(trimmed)
    if (!result.ok) {
      return toast.error({ key: result.code === 'CONFLICT' ? 'admin.teamProfile.inUse' : 'admin.teamProfile.invalid' })
    }
    setLists(result.data)
    toast.success({ key: 'admin.saved' })
  }

  if (failed) return <p className="text-ink-muted">{message(locale, 'admin.loadFailed')}</p>
  if (!lists) return null
  return <div className="flex flex-col gap-6">
    <p className="text-ink-muted">{message(locale, 'admin.teamProfile.lead')}</p>
    <div className="grid gap-6 md:grid-cols-2">
      {LISTS.map(({ list, label }) => <ListEditor key={list} label={message(locale, label)} entries={lists[list]}
        onChange={entries => setLists({ ...lists, [list]: entries })} />)}
    </div>
    <Button type="button" className="w-fit" onClick={() => void save()}>{message(locale, 'admin.save')}</Button>
  </div>
}
