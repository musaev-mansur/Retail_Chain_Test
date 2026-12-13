import type { CSSProperties } from 'react'

import type { DaySummary, Stage } from '../../api/types'
import { cn } from '../../lib/cn'
import { STAGE_THEME } from '../../lib/stage'

const MAX_ICONS = 30 // больше — иконка обозначает несколько покупателей

type Props = { stage: Stage; storeName: string; summary: DaySummary | null; networkWide: boolean }

/** Сцена «магазин и покупатели» по итогам последнего дня: купил — зелёный, ушёл ни с чем — серый. */
export function StoreScene({ stage, storeName, summary, networkWide }: Props) {
  const theme = STAGE_THEME[stage]
  const c = summary?.customers
  const bought = c ? c.served_full + c.served_partial : 0
  const empty = c?.left_empty ?? 0
  const scale = Math.max(1, Math.ceil((bought + empty) / MAX_ICONS))
  const icons = [
    ...Array<boolean>(Math.round(bought / scale)).fill(true),
    ...Array<boolean>(Math.round(empty / scale)).fill(false),
  ]

  return (
    <section
      className="overflow-hidden rounded-xl bg-gradient-to-b from-sky-50 to-white ring-1 ring-slate-200"
      aria-label="Магазин и покупатели"
      data-testid="store-scene"
    >
      <div className="flex items-end gap-3 px-4 pt-4">
        <div className="flex flex-col items-center">
          <span className="text-5xl" aria-hidden="true">
            {theme.icon}
          </span>
          <span className="mt-1 rounded bg-amber-700 px-3 py-0.5 text-xs text-amber-50">прилавок</span>
        </div>
        {/* key: новый день — анимация с начала */}
        <div key={summary?.batch_id ?? 'none'} className="flex min-h-14 flex-1 flex-wrap items-end gap-1 pb-1">
          {icons.map((ok, i) => (
            <span
              key={i}
              className={cn('text-2xl', ok ? 'customer' : 'customer-empty grayscale')}
              style={{ animationDelay: `${i * 70}ms, ${i * 70 + 900}ms` } as CSSProperties}
              title={ok ? 'Купил' : 'Ушёл ни с чем — товара не было'}
              data-testid={ok ? 'customer-bought' : 'customer-empty'}
            >
              {ok ? '🧑' : '🚶'}
            </span>
          ))}
        </div>
      </div>
      <div className="h-2 bg-slate-300" aria-hidden="true" />
      <p className="px-4 py-2 text-sm text-slate-600">
        {c ? (
          <>
            День {summary.day}
            {networkWide ? ' (вся сеть)' : ` · ${storeName}`}: пришло {c.total}, купили{' '}
            <span className="font-medium text-emerald-700">{bought}</span>, ушли ни с чем{' '}
            <span className="font-medium text-slate-500">{empty}</span>
            {scale > 1 && ` · одна фигурка = ${scale} покупателя`}
          </>
        ) : (
          'Нажмите «Следующий день» — покупатели придут к прилавку.'
        )}
      </p>
    </section>
  )
}
