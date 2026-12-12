import { cn } from '../../lib/cn'

type Props = {
  value: number
  max: number
  /** Подпись для скринридеров, например «Заполнение полки». */
  label: string
  className?: string
}

/** Полоска заполнения: красная — пусто, жёлтая — меньше 25 %, зелёная — остальное. */
export function ProgressBar({ value, max, label, className }: Props) {
  const percent = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0
  const color = value === 0 ? 'bg-red-500' : percent < 25 ? 'bg-amber-500' : 'bg-emerald-500'
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
      className={cn('h-2 w-full overflow-hidden rounded-full bg-slate-200', className)}
    >
      <div className={cn('h-full rounded-full transition-all', color)} style={{ width: `${percent}%` }} />
    </div>
  )
}
