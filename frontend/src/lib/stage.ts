import type { Stage } from '../api/types'

/** Визуальный вид точки по этапу: ларёк → магазин → сеть отличаются иконкой, цветом и подписью. */
export type StageTheme = {
  icon: string
  kind: string
  /** Цвет акцента: полоска шапки, бейдж этапа. */
  accent: string
  badge: string
}

export const STAGE_THEME: Record<Stage, StageTheme> = {
  KIOSK: {
    icon: '🛖',
    kind: 'Ларёк',
    accent: 'border-amber-400',
    badge: 'bg-amber-100 text-amber-900 ring-amber-300',
  },
  SHOP: {
    icon: '🏪',
    kind: 'Магазин',
    accent: 'border-indigo-500',
    badge: 'bg-indigo-100 text-indigo-900 ring-indigo-300',
  },
  CHAIN: {
    icon: '🏙️',
    kind: 'Сеть',
    accent: 'border-violet-500',
    badge: 'bg-violet-100 text-violet-900 ring-violet-300',
  },
}
