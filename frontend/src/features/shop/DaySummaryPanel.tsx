import type { DayEvent, DaySummary } from '../../api/types'
import { Card } from '../../components/ui/Card'
import { cn } from '../../lib/cn'
import { formatMoney } from '../../lib/money'
import { EVENT_LABELS, EVENT_STYLES } from './changes'

function Stat({ label, value, tone }: { label: string; value: string; tone?: 'good' | 'bad' }) {
  return (
    <div className="rounded-lg bg-slate-50 p-2">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd
        className={cn(
          'font-semibold tabular-nums',
          tone === 'good' && 'text-emerald-700',
          tone === 'bad' && 'text-red-700',
        )}
      >
        {value}
      </dd>
    </div>
  )
}

function Events({ events }: { events: readonly DayEvent[] }) {
  if (events.length === 0) return null
  return (
    <ul className="space-y-1">
      {events.map((event, index) => (
        <li key={`${event.kind}-${index}`} className="flex items-start gap-2 text-sm">
          <span
            className={cn(
              'shrink-0 rounded px-1.5 py-0.5 text-xs',
              EVENT_STYLES[event.kind] ?? 'bg-slate-100 text-slate-700',
            )}
          >
            {EVENT_LABELS[event.kind] ?? event.kind}
          </span>
          <span className="text-slate-700">{event.message}</span>
        </li>
      ))}
    </ul>
  )
}

/** Сводка обработанного дня: покупатели, деньги, упущенный спрос, события, утренние доставки. */
export function DaySummaryPanel({ summary }: { summary: DaySummary }) {
  const c = summary.customers
  // Пропусков правил бывает много — прячем под раскрытие, сработавшие показываем сразу.
  const skippedRules = summary.events.filter((e) => e.kind === 'RULE_SKIPPED')
  const mainEvents = summary.events.filter((e) => e.kind !== 'RULE_SKIPPED')
  const result = summary.result.startsWith('-') ? 'bad' : 'good'
  return (
    <Card title={`Итоги дня ${summary.day}`} className="border-l-4 border-indigo-400">
      <dl className="grid grid-cols-3 gap-2 text-sm">
        <Stat label="Пришло покупателей" value={String(c.total)} />
        <Stat label="Купили" value={`${c.served_full + c.served_partial}`} />
        <Stat label="Ушли без покупки" value={String(c.left_empty)} tone={c.left_empty ? 'bad' : undefined} />
        <Stat label="Выручка" value={formatMoney(summary.revenue)} />
        <Stat label="Расходы" value={formatMoney(summary.expenses_total)} />
        <Stat label="Результат дня" value={formatMoney(summary.result, { signed: true })} tone={result} />
      </dl>
      <p className="mt-2 text-xs text-slate-500">
        Продано {c.units_sold} шт.
        {c.served_partial > 0 && `, ${c.served_partial} купили не всё`}
        {c.units_lost > 0 && `, упущено ${c.units_lost} шт.`} · себестоимость {formatMoney(summary.cogs)} ·
        касса {formatMoney(summary.cash_before)} → {formatMoney(summary.cash_end_of_day)}
      </p>

      {summary.lost_sales.length > 0 && (
        <div className="mt-3 text-sm">
          <h3 className="mb-1 font-medium text-slate-700">Упущенный спрос</h3>
          <p className="text-slate-600">
            {summary.lost_sales.map((l) => `${l.product_name} — ${l.qty} шт.`).join('; ')}
          </p>
        </div>
      )}

      {mainEvents.length > 0 && (
        <div className="mt-3">
          <h3 className="mb-1 text-sm font-medium text-slate-700">События</h3>
          <Events events={mainEvents} />
        </div>
      )}
      {skippedRules.length > 0 && (
        <details className="mt-2 text-sm" data-testid="skipped-rules">
          <summary className="cursor-pointer text-slate-600">
            Правил без заказа: {skippedRules.length} — почему
          </summary>
          <div className="mt-1">
            <Events events={skippedRules} />
          </div>
        </details>
      )}

      <div className="mt-3 rounded-lg bg-indigo-50 p-3">
        {summary.morning ? (
          <>
            <h3 className="text-sm font-medium text-indigo-900">
              Утро дня {summary.morning.day}: доставлено {summary.morning.delivered_count}, отклонено{' '}
              {summary.morning.rejected_count}
              {summary.morning.delivered_count > 0 && `, оплачено ${formatMoney(summary.morning.paid)}`}
            </h3>
            <div className="mt-1">
              <Events events={summary.morning.events} />
            </div>
            <p className="mt-1 text-xs text-indigo-800">
              Касса на начало дня {summary.morning.day}: {formatMoney(summary.cash_after)}
            </p>
          </>
        ) : (
          <p className="text-sm text-red-800">Утро не наступило — партия завершена банкротством.</p>
        )}
      </div>
    </Card>
  )
}
