import { useState, type FormEvent } from 'react'

import { useReconcile, useSummary, type SummaryPeriod } from '../api/queries'
import { useShopContext } from '../app/shop-context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState, LoadingState } from '../components/ui/StateViews'
import { useToast } from '../components/ui/toast-context'
import { cn } from '../lib/cn'
import { formatMoney } from '../lib/money'

const EXPENSE_LABELS: Record<string, string> = {
  RENT: 'Аренда',
  SALARY: 'Зарплата',
  DELIVERY: 'Доставка',
}

function Row({ label, value, strong, minus }: { label: string; value: string; strong?: boolean; minus?: boolean }) {
  return (
    <div className={cn('flex justify-between gap-4 py-1', strong && 'border-t border-slate-200 pt-2 font-semibold')}>
      <dt className={strong ? 'text-slate-900' : 'text-slate-600'}>{label}</dt>
      <dd className="tabular-nums">
        {minus ? '− ' : ''}
        {formatMoney(value)}
      </dd>
    </div>
  )
}

/** Отчёт за период: выручка − себестоимость − расходы = результат; изъятия и инвестиции отдельно. */
export function ReportPage() {
  const { game, store } = useShopContext()
  const [fromDay, setFromDay] = useState('1')
  const [toDay, setToDay] = useState(String(game.current_day))
  const [period, setPeriod] = useState<SummaryPeriod>({ from_day: 1, to_day: game.current_day })
  const summary = useSummary({ ...period, store: store.id })
  const reconcile = useReconcile()
  const toast = useToast()

  const apply = (event: FormEvent) => {
    event.preventDefault()
    setPeriod({ from_day: Number(fromDay) || 1, to_day: Number(toDay) || game.current_day })
  }

  const runReconcile = () =>
    reconcile.mutate(undefined, {
      onSuccess: (r) =>
        toast.show(
          r.ok
            ? { kind: 'success', title: `Сверка: расхождений 0 (операций ${r.operations_count})` }
            : { kind: 'error', title: `Сверка: расхождений ${r.discrepancies_count}`, lines: r.discrepancies.slice(0, 3).map((d) => d.message) },
        ),
      onError: toast.error,
    })

  return (
    <main className="mx-auto grid max-w-6xl gap-4 px-4 py-4 lg:grid-cols-2">
      <Card title={`Результат за период · ${store.name}`}>
        <form onSubmit={apply} className="mb-4 flex flex-wrap items-end gap-2 text-sm">
          <label>
            <span className="mb-1 block text-slate-600">С дня</span>
            <input
              type="number"
              min={1}
              value={fromDay}
              onChange={(e) => setFromDay(e.target.value)}
              className="w-24 rounded-lg border border-slate-300 px-2 py-1.5"
              data-testid="report-from"
            />
          </label>
          <label>
            <span className="mb-1 block text-slate-600">по день</span>
            <input
              type="number"
              min={1}
              value={toDay}
              onChange={(e) => setToDay(e.target.value)}
              className="w-24 rounded-lg border border-slate-300 px-2 py-1.5"
              data-testid="report-to"
            />
          </label>
          <Button type="submit" size="sm" variant="secondary">
            Показать
          </Button>
        </form>

        {summary.isPending ? (
          <LoadingState />
        ) : summary.isError ? (
          <ErrorState error={summary.error} onRetry={() => summary.refetch()} />
        ) : (
          <div data-testid="report">
            <dl className="text-sm">
              <Row label="Выручка (продажи)" value={summary.data.revenue} />
              <Row label="Себестоимость проданного" value={summary.data.cogs} minus />
              {Object.entries(summary.data.expenses).map(([kind, value]) => (
                <Row key={kind} label={`Расход: ${(EXPENSE_LABELS[kind] ?? kind).toLowerCase()}`} value={value} minus />
              ))}
              <Row label="Результат за период" value={summary.data.result} strong />
            </dl>
            <p className="mt-3 rounded-lg bg-slate-50 p-2 text-xs text-slate-600">{summary.data.formula}</p>
            <p className="mt-2 text-xs text-slate-500">
              Себестоимость — по средней закупочной цене проданных единиц. Расходы — аренда, зарплата и
              доставка заявок. Закупка товара сама по себе не расход: он попадает в себестоимость, когда
              продан.
            </p>
          </div>
        )}
      </Card>

      <div className="space-y-4">
        <Card title="Не входит в результат">
          {summary.data && (
            <dl className="text-sm">
              <Row label="Инвестиции (расширение)" value={summary.data.investments} />
              <Row label="Забрано владельцем" value={summary.data.withdrawals} />
              <Row label="Закуплено товара (деньги в запас)" value={summary.data.purchases} />
            </dl>
          )}
        </Card>
        <Card title="Деньги на конец периода">
          {summary.data && (
            <dl className="text-sm">
              <Row label="Касса точки" value={summary.data.cash_end} />
              <Row label="У владельца (отдельно от кассы)" value={summary.data.owner_balance} />
            </dl>
          )}
        </Card>
        <Card title="Сверка с журналом">
          <p className="mb-3 text-sm text-slate-600">
            Пересчитывает кассу, остатки, сумму у владельца и себестоимость по всем операциям всех
            точек сети и сравнивает с текущими значениями.
          </p>
          <Button onClick={runReconcile} loading={reconcile.isPending}>
            Сверить
          </Button>
          {reconcile.data && (
            <p
              className={cn('mt-3 text-sm font-medium', reconcile.data.ok ? 'text-emerald-700' : 'text-red-700')}
              data-testid="reconcile-result"
            >
              {reconcile.data.ok
                ? `✓ Расхождений нет · операций ${reconcile.data.operations_count}`
                : `✕ Расхождений: ${reconcile.data.discrepancies_count}`}
            </p>
          )}
        </Card>
      </div>
    </main>
  )
}
