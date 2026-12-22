import { Button } from '../components/ui/button'
import { useCallback, useEffect, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { addGrant, listMembers, newIdempotencyKey, removeGrant, setMemberProfile, setMemberStatus, type GrantInput,
  type Member, type Project } from '../services/admin'
import { Toggle } from '../ui/controls'
import PlatformDialog from '../ui/PlatformDialog'
import { emptyGrant, GrantFields, grantComplete, grantLabel, roleLabel } from './grants'
import ProfileFields, { useTeamProfile } from './ProfileFields'
import { useApply } from './useApply'
import { Badge } from '../components/ui/badge'

export default function MembersPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [members, setMembers] = useState<Member[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [adding, setAdding] = useState<Member | null>(null)
  const [grant, setGrant] = useState<GrantInput>(emptyGrant)
  const [key, setKey] = useState(newIdempotencyKey)
  const lists = useTeamProfile()

  const load = useCallback(() => {
    listMembers().then(rows => { setMembers(rows); setFailed(false) }, () => setFailed(true))
  }, [])
  useEffect(load, [load])
  const apply = useApply(load)

  async function confirmGrant() {
    if (!adding) return
    if (await apply(addGrant(adding.id, grant, key))) setAdding(null)
  }

  if (failed) return <p className="text-ink-muted">{message(locale, 'admin.loadFailed')}</p>
  if (!members) return null
  return <>
    <ul className="flex flex-col divide-y divide-line">
      {members.map(member => <li key={member.id} className="flex flex-wrap items-center gap-3 py-4">
        <div className="min-w-48 flex-1">
          <p className="font-semibold text-ink">{member.email}{member.is_me && <span className="ml-2 text-sm text-ink-muted">({message(locale, 'admin.members.you')})</span>}</p>
          <ul className="mt-2 flex flex-wrap gap-2">
            {member.grants.length === 0 && <li className="text-sm text-ink-muted">{message(locale, 'admin.members.noRoles')}</li>}
            {member.grants.map(item => <li key={item.id}><Badge className="gap-1.5 py-1 pr-1.5 pl-3 text-[13px] font-semibold">
              <a href={item.role === 'operator' && item.project_id && item.function_key
                ? `/settings/roles?project=${item.project_id}&function=${encodeURIComponent(item.function_key)}` : `/settings/roles?role=${item.role}`}
                className="rounded-full outline-none hover:underline focus-visible:ring-2 focus-visible:ring-focus">{grantLabel(locale, item, projects)}</a>
              <button type="button" aria-label={message(locale, 'admin.members.removeGrant', { role: roleLabel(locale, item.role) })}
                onClick={() => void apply(removeGrant(item.id))}
                className="flex rounded-full p-0.5 hover:bg-accent/15 focus-visible:outline-2 focus-visible:outline-focus"><X size={14} aria-hidden="true" /></button>
            </Badge></li>)}
          </ul>
          {lists && <div className="mt-3"><ProfileFields name={member.email} lists={lists} value={member}
            onChange={profile => void apply(setMemberProfile(member.id, profile))} /></div>}
        </div>
        <Button type="button" variant="outline" aria-label={message(locale, 'admin.members.addGrantTo', { email: member.email })}
          onClick={() => { setGrant(emptyGrant()); setKey(newIdempotencyKey()); setAdding(member) }}>
          <Plus size={16} aria-hidden="true" />{message(locale, 'admin.members.addGrant')}
        </Button>
        <Toggle checked={member.status === 'active'} disabled={member.is_me}
          label={message(locale, 'admin.members.access', { email: member.email })}
          onChange={() => void apply(setMemberStatus(member.id, member.status === 'active' ? 'inactive' : 'active'))} />
      </li>)}
    </ul>
    <PlatformDialog open={adding !== null} title={message(locale, 'admin.members.addGrant')} description={adding?.email ?? ''}
      confirmLabel={message(locale, 'admin.save')} confirmDisabled={!grantComplete(grant)}
      onCancel={() => setAdding(null)} onConfirm={() => void confirmGrant()}>
      <GrantFields value={grant} onChange={setGrant} projects={projects} />
    </PlatformDialog>
  </>
}
