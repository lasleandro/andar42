import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Dices, Save } from 'lucide-react'
import { useSession } from '../auth/SessionContext'
import { Button } from '../components/ui/button'
import { Card } from '../components/ui/card'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import { getMyAvatar, saveMyAvatar, type MyAvatar } from '../services/me'
import { SIGN_IN_URL } from '../services/session'
import { useToast } from '../ui/ToastContext'
import { AvatarHead } from './AvatarHead'
import { drawFrame, sheet, SIT_COLUMN, swatch, WALK_FRAMES, type Avatar, type AvatarPart, type Facing, type Pose } from './sprites'

const PARTS: AvatarPart[] = ['body', 'skin', 'hair', 'hair_color', 'shirt', 'pants', 'shoes']
const TURN: Facing[] = ['down', 'left', 'up', 'right']
const PREVIEW = 80

/** The character, walking or seated, in the facing chosen. Still with reduced motion. */
function Preview({ avatar, pose, facing }: { avatar: Avatar; pose: Pose; facing: Facing }) {
  const { locale } = useLocale()
  const canvas = useRef<HTMLCanvasElement>(null)
  const key = JSON.stringify(avatar)
  useEffect(() => {
    let active = true
    let frame = 0
    sheet(JSON.parse(key) as Avatar, pose).then(composed => {
      const g = canvas.current?.getContext('2d')
      if (!active || !g) return
      const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
      const draw = (now: number) => {
        for (let y = 0; y < PREVIEW; y += 8) for (let x = 0; x < PREVIEW; x += 8) {
          g.fillStyle = (x + y) % 16 ? '#e3f2ed' : '#d6ebe3'
          g.fillRect(x, y, 8, 8)
        }
        if (pose === 'sit') {
          g.fillStyle = '#2e8b77'
          g.fillRect(27, 30, 26, 30)
        }
        const column = pose === 'sit' ? SIT_COLUMN : still ? 0 : 1 + Math.floor(now / 100) % WALK_FRAMES
        drawFrame(g, composed, facing, column, 8, 10)
        if (!still && pose === 'walk') frame = requestAnimationFrame(draw)
      }
      draw(performance.now())
    }, () => undefined)
    return () => { active = false; cancelAnimationFrame(frame) }
  }, [key, pose, facing])
  return <canvas ref={canvas} width={PREVIEW} height={PREVIEW} role="img" aria-label={message(locale, 'avatar.preview')}
    className="pixelated size-48 rounded-panel border border-line" />
}

function optionLabel(locale: 'pt-BR' | 'en-US', part: AvatarPart, id: string, index: number): string {
  if (part === 'body' || part === 'hair') return message(locale, `avatar.${part}.${id}` as MessageKey)
  return message(locale, 'avatar.option', { part: message(locale, `avatar.part.${part}`), number: index + 1 })
}

/** One part's choices: colour swatches, or small faces for the silhouette and the hair. */
function Choices({ part, options, avatar, onChoose }: { part: AvatarPart; options: string[]; avatar: Avatar; onChoose: (id: string) => void }) {
  const { locale } = useLocale()
  return <div role="group" aria-label={message(locale, `avatar.part.${part}`)} className="flex flex-col gap-2">
    <span className="text-xs font-extrabold tracking-widest text-ink-muted uppercase">{message(locale, `avatar.part.${part}`)}</span>
    <div className="flex flex-wrap gap-2">
      {options.map((id, index) => {
        const colour = swatch(part, id)
        const chosen = avatar[part] === id
        const label = optionLabel(locale, part, id, index)
        const ring = 'outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:ring-2 aria-pressed:ring-accent aria-pressed:ring-offset-2'
        return colour
          ? <button key={id} type="button" aria-pressed={chosen} aria-label={label} title={label} onClick={() => onChoose(id)}
            style={{ background: colour }} className={cn('size-8 rounded-full border border-line', ring)} />
          : <button key={id} type="button" aria-pressed={chosen} onClick={() => onChoose(id)}
            className={cn('flex items-center gap-2 rounded-control border border-line bg-surface py-1 pr-3 pl-1 text-sm font-bold text-navy hover:bg-mint-soft', ring)}>
            <AvatarHead avatar={{ ...avatar, [part]: id }} size={28} />{label}
          </button>
      })}
    </div>
  </div>
}

/** The person's pixel avatar (FC6b step 8): seven choices, saved for every office they belong to. */
export default function AvatarPage() {
  const { locale } = useLocale()
  const toast = useToast()
  const { session, setSession } = useSession()
  const [mine, setMine] = useState<MyAvatar | 'failed' | null>(null)
  const [draft, setDraft] = useState<Avatar | null>(null)
  const [pose, setPose] = useState<Pose>('walk')
  const [turn, setTurn] = useState(0)
  const [saving, setSaving] = useState(false)
  const signedIn = Boolean(session)

  useEffect(() => {
    if (!signedIn) return
    getMyAvatar().then(found => { setMine(found); setDraft(found.avatar) }, () => setMine('failed'))
  }, [signedIn])

  if (session === undefined) return null
  if (session === null) return <Button asChild className="w-fit"><a href={SIGN_IN_URL}>{message(locale, 'auth.signIn')}</a></Button>
  if (mine === 'failed') return <p role="alert" className="text-ink-muted">{message(locale, 'panel.loadFailed')}</p>
  if (!mine || !draft) return null

  function randomize() {
    if (!mine || mine === 'failed') return
    const pick = (list: string[]) => list[Math.floor(Math.random() * list.length)]
    setDraft(Object.fromEntries(PARTS.map(part => [part, pick(mine.options[part])])) as Avatar)
  }

  async function save() {
    if (!draft || !session) return
    setSaving(true)
    const result = await saveMyAvatar(draft)
    setSaving(false)
    if (!result.ok) {
      toast.error({ key: 'avatar.saveFailed' })
      return
    }
    setMine(current => current && current !== 'failed' ? { ...current, avatar: result.data.avatar, chosen: true } : current)
    setSession({ ...session, user: { ...session.user, avatar: result.data.avatar } })
    toast.success({ key: 'avatar.saved' })
  }

  return <section className="flex flex-col gap-6">
    <div>
      <p className="text-sm font-bold text-accent">{session.tenant.display_name}</p>
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy">{message(locale, 'avatar.title')}</h1>
      <p className="mt-2 max-w-3xl text-ink-muted">{message(locale, 'avatar.lead')}</p>
    </div>
    <Card className="grid gap-8 md:grid-cols-[14rem_minmax(0,1fr)]">
      <div className="flex flex-col items-center gap-4">
        <Preview avatar={draft} pose={pose} facing={TURN[turn]} />
        <div role="group" aria-label={message(locale, 'avatar.pose')} className="inline-flex gap-1 rounded-full border border-line p-1">
          {(['walk', 'sit'] as const).map(p => <button key={p} type="button" aria-pressed={pose === p} onClick={() => setPose(p)}
            className="rounded-full px-3 py-1 text-sm font-bold text-ink-muted outline-none focus-visible:ring-2 focus-visible:ring-focus aria-pressed:bg-navy aria-pressed:text-surface">
            {message(locale, `avatar.pose.${p}`)}</button>)}
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="icon" aria-label={message(locale, 'avatar.turnLeft')} onClick={() => setTurn(t => (t + 1) % 4)}>
            <ChevronLeft size={16} aria-hidden="true" /></Button>
          <Button variant="outline" size="icon" aria-label={message(locale, 'avatar.turnRight')} onClick={() => setTurn(t => (t + 3) % 4)}>
            <ChevronRight size={16} aria-hidden="true" /></Button>
        </div>
        <div className="flex flex-wrap justify-center gap-2">
          <Button variant="outline" onClick={randomize}><Dices size={16} aria-hidden="true" />{message(locale, 'avatar.random')}</Button>
          <Button onClick={() => void save()} disabled={saving}><Save size={16} aria-hidden="true" />{message(locale, 'avatar.save')}</Button>
        </div>
        {!mine.chosen && <p className="text-center text-sm text-ink-muted">{message(locale, 'avatar.notChosen')}</p>}
      </div>
      <div className="flex flex-col gap-5">
        {PARTS.map(part => <Choices key={part} part={part} options={mine.options[part]} avatar={draft}
          onChoose={id => setDraft({ ...draft, [part]: id })} />)}
        <p className="rounded-control bg-mint-soft p-3 text-sm text-accent">{message(locale, 'avatar.privacy')}</p>
        <a href="/avatar/credits" className="w-fit text-sm font-bold text-accent underline-offset-4 hover:underline">
          {message(locale, 'avatar.credits.link')}</a>
      </div>
    </Card>
  </section>
}
