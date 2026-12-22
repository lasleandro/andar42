import { useEffect, useState } from 'react'
import { NativeSelect } from '../components/ui/native-select'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { getTeamProfile, type Profile, type TeamProfile } from '../services/admin'

/** The office's lists of professions and seniorities; null until read, or when they cannot be read. */
export function useTeamProfile(): TeamProfile | null {
  const [lists, setLists] = useState<TeamProfile | null>(null)
  useEffect(() => { getTeamProfile().then(setLists, () => setLists(null)) }, [])
  return lists
}

/** A person's or an agent's profession and seniority, from the office's lists; each choice is saved at once. */
export default function ProfileFields({ name, lists, value, onChange }: {
  name: string; lists: TeamProfile; value: Profile; onChange: (profile: Profile) => void
}) {
  const { locale } = useLocale()
  const fields = [
    { field: 'profession', label: 'admin.profile.profession', entries: lists.professions },
    { field: 'seniority', label: 'admin.profile.seniority', entries: lists.seniorities },
  ] as const
  return <div className="flex flex-wrap gap-2">
    {fields.map(({ field, label, entries }) => <div key={field} className="w-44"><NativeSelect aria-label={message(locale, label, { name })}
      value={value[field] ?? ''} onChange={event => onChange({ profession: value.profession, seniority: value.seniority, [field]: event.target.value || null })}>
      <option value="">{message(locale, 'admin.profile.none')}</option>
      {entries.map(entry => <option key={entry.key} value={entry.key}>{entry.name}</option>)}
    </NativeSelect></div>)}
  </div>
}
