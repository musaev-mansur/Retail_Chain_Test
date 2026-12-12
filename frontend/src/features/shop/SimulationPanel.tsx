import type { SimulationResult } from '../../api/types'
import { Card } from '../../components/ui/Card'
import { cn } from '../../lib/cn'
import { formatMoney } from '../../lib/money'

/** Итог симуляции N дней + результат автоматической сверки. */
export function SimulationPanel({ result }: { result: SimulationResult }) {
  const r = result.reconcile
  return (
    <Card title="Итог симуляции" className="border-l-4 border-violet-400">
      <p className={cn('text-sm font-medium', result.bankrupt ? 'text-red-700' : 'text-slate-900')}>
        {result.message}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
        <dt className="text-slate-500">Дней</dt>
        <dd className="tabular-nums">
          {result.days_simulated} из {result.days_requested} (дни {result.start_day}–{result.end_day})
        </dd>
        <dt className="text-slate-500">Операций</dt>
        <dd className="tabular-nums">{result.operations_count}</dd>
        <dt className="text-slate-500">Покупателей</dt>
        <dd className="tabular-nums">{result.customers_total}</dd>
        <dt className="text-slate-500">Продано / упущено</dt>
        <dd className="tabular-nums">
          {result.units_sold} / {result.units_lost} шт.
        </dd>
        <dt className="text-slate-500">Выручка</dt>
        <dd className="tabular-nums">{formatMoney(result.revenue)}</dd>
        <dt className="text-slate-500">Результат</dt>
        <dd className={cn('font-semibold tabular-nums', result.result.startsWith('-') ? 'text-red-700' : 'text-emerald-700')}>
          {formatMoney(result.result, { signed: true })}
        </dd>
        <dt className="text-slate-500">Касса на конец</dt>
        <dd className="tabular-nums">{formatMoney(result.days.at(-1)?.cash_after ?? '0')}</dd>
      </dl>
      <p
        className={cn(
          'mt-3 rounded-lg px-3 py-2 text-sm',
          r.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-800',
        )}
      >
        Сверка: {r.ok ? '✓ расхождений 0' : `✕ расхождений ${r.discrepancies_count}`} (операций в партии{' '}
        {r.operations_count})
      </p>
    </Card>
  )
}
