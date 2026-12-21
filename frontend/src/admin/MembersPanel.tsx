import { useCallback, useEffect, useState } from 'react'
import { Plus, X } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { addGrant, listMembers, newIdempotencyKey, removeGrant, setMemberStatus, type GrantInput, type Member,
  type Project } from '../services/admin'
import { Toggle } from '../ui/controls'
import PlatformDialog from '../ui/PlatformDialog'
import { emptyGrant, GrantFields, grantComplete, grantLabel, roleLabel } from './grants'
import { useApply } from './useApply'

export default function MembersPanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [members, setMembers] = useState<Member[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [adding, setAdding] = useState<Member | null>(null)
  const [grant, setGrant] = useState<GrantInput>(emptyGrant)
  const [key, setKey] = useState(newIdempotencyKey)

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
            {member.grants.map(item => <li key={item.id} className="grant-chip">
              <span>{grantLabel(locale, item, projects)}</span>
              <button type="button" aria-label={message(locale, 'admin.members.removeGrant', { role: roleLabel(locale, item.role) })}
                onClick={() => void apply(removeGrant(item.id))}><X size={14} aria-hidden="true" /></button>
            </li>)}
          </ul>
        </div>
        <button type="button" className="btn" aria-label={message(locale, 'admin.members.addGrantTo', { email: member.email })}
          onClick={() => { setGrant(emptyGrant()); setKey(newIdempotencyKey()); setAdding(member) }}>
          <Plus size={16} aria-hidden="true" />{message(locale, 'admin.members.addGrant')}
        </button>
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
