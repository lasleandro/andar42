import { CircleCheck, Hourglass, Stamp, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { DeskState } from '../services/panel'

/** A desk's state: the colour of its edge, its badge, its icon and its text colour, wherever a desk is shown. */
export const STATES: Record<DeskState, { edge: string; badge: string; Icon: LucideIcon; text: string }> = {
  failure: { edge: 'border-l-danger', badge: 'border border-danger bg-surface text-danger', Icon: TriangleAlert, text: 'text-danger' },
  awaiting_approval: { edge: 'border-l-accent-secondary', badge: 'bg-sky text-accent-secondary', Icon: Stamp, text: 'text-accent-secondary' },
  awaiting_data: { edge: 'border-l-warning', badge: 'bg-peach text-warning', Icon: Hourglass, text: 'text-warning' },
  free: { edge: 'border-l-mint', badge: 'bg-surface-raised text-success', Icon: CircleCheck, text: 'text-success' },
}
