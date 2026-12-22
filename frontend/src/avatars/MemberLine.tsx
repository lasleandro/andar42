import { Badge } from '../components/ui/badge'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import type { StationMember } from '../services/panel'
import { AvatarHead, RobotFace } from './AvatarHead'
import type { AgentState } from './PixelRoom'

/** A member of a station, a person or an agent, drawn the same way (roadmap OR1): a face, a name, what they are, and
 * the profession and seniority the office gave them (roadmap TP5). */
export default function MemberLine({ member, state, size = 40 }: { member: StationMember; state?: AgentState | null; size?: number }) {
  const { locale } = useLocale()
  const agentKind = state === 'off' || state === 'problem' ? 'off' : member.kind === 'agent' ? member.agent.kind : null
  return <span className="flex min-w-0 items-center gap-3">
    {member.kind === 'person'
      ? <AvatarHead avatar={member.avatar} size={size} />
      : <span className="flex flex-none items-center justify-center rounded-full bg-surface" style={{ width: size, height: size }}>
        <RobotFace kind={agentKind ?? 'rules'} size={Math.round(size * 0.7)} /></span>}
    <span className="flex min-w-0 flex-col gap-0.5">
      <span className="font-bold text-ink">{member.name}
        {member.kind === 'person' && member.you && <span className="ml-2 text-xs font-bold text-accent">{message(locale, 'panel.office.team.you')}</span>}</span>
      <span className="flex flex-wrap gap-1">
        {member.kind === 'person'
          ? <Badge variant="team">{message(locale, 'panel.office.team.person')}</Badge>
          : <Badge variant={member.agent.kind}>{message(locale, `panel.office.agent.${member.agent.kind}`)}</Badge>}
        {[member.profession, member.seniority].filter(Boolean).map(tag => <Badge key={tag} variant="outline">{tag}</Badge>)}
        {state === 'off' && <Badge variant="outline">{message(locale, 'panel.office.agent.off')}</Badge>}
        {state === 'problem' && <Badge variant="outline" className="border-danger text-danger">{message(locale, 'panel.office.agentState.problem')}</Badge>}
      </span>
    </span>
  </span>
}
