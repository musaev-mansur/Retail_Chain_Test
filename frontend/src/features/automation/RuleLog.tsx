import { useState } from 'react'

import { useRuleLogs, type RuleLogFilters } from '../../api/queries'
import type { AutomationRule, StoreProduct } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { EmptyState, ErrorState, LoadingState } from '../../components/ui/StateViews'
import { cn } from '../../lib/cn'

type Props = { storeId: number; rules: readonly AutomationRule[]; products: readonly StoreProduct[] }

const ORDER_STATUS: Record<string, string> = {
  CREATED: 'в пути',
  DELIVERED: 'доставлено',
  REJECTED: 'отклонено',
}

const selectClass = 'rounded-lg border border-slate-300 px-2 py-1.5 text-sm'

/** Лог срабатываний и пропусков правил с фильтрами и серверной пагинацией. */
export function RuleLog({ storeId, rules, products }: Props) {
  const [filters, setFilters] = useState<RuleLogFilters>({ page: 1 })
  const logs = useRuleLogs({ ...filters, store: storeId }, true)
  const set = (patch: Partial<RuleLogFilters>) => setFilters((f) => ({ ...f, ...patch, page: 1 }))
  const num = (value: string) => (value ? Number(value) : undefined)

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2" aria-label="Фильтры лога">
        <select
          aria-label="Правило"
          className={selectClass}
          value={filters.rule ?? ''}
          onChange={(e) => set({ rule: num(e.target.value) })}
        >
          <option value="">Все правила</option>
          {rules.map((r) => (
            <option key={r.id} value={r.id}>
              #{r.id} · {r.product_name ?? 'все товары'}
            </option>
          ))}
        </select>
        <select
          aria-label="Товар"
          className={selectClass}
          value={filters.product ?? ''}
          onChange={(e) => set({ product: num(e.target.value) })}
        >
          <option value="">Все товары</option>
          {products.map((p) => (
            <option key={p.id} value={p.product}>
              {p.product_name}
            </option>
          ))}
        </select>
        <select
          aria-label="Результат"
          className={selectClass}
          value={filters.result ?? ''}
          onChange={(e) => set({ result: (e.target.value || undefined) as RuleLogFilters['result'] })}
          data-testid="log-result-filter"
        >
          <option value="">Срабатывания и пропуски</option>
          <option value="ORDER_CREATED">Только срабатывания</option>
          <option value="SKIPPED">Только пропуски</option>
        </select>
        <input
          type="number"
          min={1}
          placeholder="день с"
          aria-label="День с"
          className={cn(selectClass, 'w-24')}
          value={filters.day_from ?? ''}
          onChange={(e) => set({ day_from: num(e.target.value) })}
        />
        <input
          type="number"
          min={1}
          placeholder="день по"
          aria-label="День по"
          className={cn(selectClass, 'w-24')}
          value={filters.day_to ?? ''}
          onChange={(e) => set({ day_to: num(e.target.value) })}
        />
      </div>

      {logs.isPending ? (
        <LoadingState />
      ) : logs.isError ? (
        <ErrorState error={logs.error} onRetry={() => logs.refetch()} />
      ) : logs.data.results.length === 0 ? (
        <EmptyState
          title="Записей нет"
          hint="Правила проверяются вечером — нажмите «Следующий день» на экране магазина."
        />
      ) : (
        <>
          <ul className="space-y-1.5" data-testid="rule-log">
            {logs.data.results.map((log) => {
              const fired = log.result === 'ORDER_CREATED'
              return (
                <li key={log.id} className="flex flex-wrap items-start gap-2 rounded-lg p-2 text-sm ring-1 ring-slate-200">
                  <span className="w-16 shrink-0 text-xs text-slate-500">день {log.game_day}</span>
                  <span
                    className={cn(
                      'shrink-0 rounded px-1.5 py-0.5 text-xs',
                      fired ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-700',
                    )}
                  >
                    {fired ? `правило #${log.rule} сработало` : `#${log.rule}: ${log.skip_reason_display.toLowerCase()}`}
                  </span>
                  <span className="min-w-0 flex-1 text-slate-700">
                    {log.message}
                    {fired && log.purchase_order && (
                      <span className="text-slate-500">
                        {' '}
                        → заявка #{log.purchase_order}: {ORDER_STATUS[log.order_status ?? ''] ?? log.order_status}
                        {log.order_status === 'REJECTED' && log.order_reject_reason && ` (${log.order_reject_reason})`}
                      </span>
                    )}
                  </span>
                </li>
              )
            })}
          </ul>
          <div className="flex items-center justify-between text-sm text-slate-600">
            <span>Записей: {logs.data.count}</span>
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="secondary"
                disabled={!logs.data.previous}
                onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) - 1 }))}
              >
                ← Назад
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={!logs.data.next}
                onClick={() => setFilters((f) => ({ ...f, page: (f.page ?? 1) + 1 }))}
              >
                Дальше →
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
