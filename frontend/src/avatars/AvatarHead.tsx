import { useEffect, useRef } from 'react'
import { cn } from '../lib/utils'
import { drawHead, drawRobot, HEAD_SIZE, ROBOT_SIZE, sheet, type Avatar, type RobotKind } from './sprites'

/** A person's face, cropped from their composed sprite. Decoration unless `label` names it. */
export function AvatarHead({ avatar, size = 32, label, className }: { avatar: Avatar; size?: number; label?: string; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const key = JSON.stringify(avatar)
  useEffect(() => {
    let active = true
    sheet(JSON.parse(key) as Avatar, 'walk').then(composed => {
      const g = canvas.current?.getContext('2d')
      if (active && g) drawHead(g, composed)
    }, () => undefined)
    return () => { active = false }
  }, [key])
  return <canvas ref={canvas} width={HEAD_SIZE} height={HEAD_SIZE} style={{ width: size, height: size }}
    className={cn('pixelated flex-none rounded-full bg-mint-soft', className)}
    {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })} />
}

/** A desk's robot: green for rules, lavender for AI, grey when its work is stopped. */
export function RobotFace({ kind, size = 32, label, className }: { kind: RobotKind; size?: number; label?: string; className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const g = canvas.current?.getContext('2d')
    if (!g) return
    g.clearRect(0, 0, ROBOT_SIZE.width, ROBOT_SIZE.height)
    drawRobot(g, kind, 0, 0)
  }, [kind])
  return <canvas ref={canvas} width={ROBOT_SIZE.width} height={ROBOT_SIZE.height}
    style={{ width: Math.round(size * 0.75), height: size }} className={cn('pixelated flex-none', className)}
    {...(label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true })} />
}
