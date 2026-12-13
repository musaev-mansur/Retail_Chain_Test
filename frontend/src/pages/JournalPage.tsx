import { Fragment, useState } from 'react'

import { useOperations, useStoreProducts, type OperationFilters, type OperationType } from '../api/queries'
import type { Operation } from '../api/types'
import { useShopContext } from '../app/shop-context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews'
import { cn } from '../lib/cn'
import { formatMoney, formatUnitCost } from '../lib/money'

const TYPES: { value: OperationType; label: string }[] = [
  { value: 'SALE', label: 'Продажа' },
  { value: 'PURCHASE', label: 'Поставка' },
  { value: 'EXPENSE', label: 'Расход' },
  { value: 'OWNER_WITHDRAWAL', label: 'Изъятие владельцем' },
  { value: 'UPGRADE', label: 'Инвестиция' },
  { value: 'CAPITAL_INIT', label: 'Стартовый капитал' },
  { value: 'CASH_TRANSFER_OUT', label: 'Перевод денег: списание' },
  { value: 'CASH_TRANSFER_IN', label: 'Перевод денег: зачисление' },
]

const field = 'rounded-lg border border-slate-300 px-2 py-1.5 text-sm'

function initiator(op: Operation): string {
  return op.triggered_by === 'RULE' && op.rule ? `правило #${op.rule}` : op.triggered_by_display.toLowerCase()
}

/** Раскрытая строка: как операция изменила остатки и деньги. */
function OperationDetails({ op }: { op: Operation }) {
  return (
    <div className="space-y-2 bg-slate-50 p-3 text-sm">
      <p>
        Касса: {formatMoney(op.cash_before)} → <span className="font-medium">{formatMoney(op.cash_after)}</span>
        {op.comment && <span className="text-slate-500"> · {op.comment}</span>}
      </p>
      {op.lines.length > 0 ? (
        <table className="w-full text-xs">
          <thead className="text-left text-slate-500">
            <tr>
              <th className="py-1 pr-2 font-medium">Товар</th>
              <th className="py-1 pr-2 font-medium">Кол-во</th>
              <th className="py-1 pr-2 font-medium">Цена</th>
              <th className="py-1 pr-2 font-medium">Сумма</th>
              <th className="py-1 pr-2 font-medium">Себест. ед.</th>
              <th className="py-1 font-medium">Остаток до → после</th>
            </tr>
          </thead>
          <tbody>
            {op.lines.map((line) => (
              <tr key={line.id}>
                <td className="py-1 pr-2">{line.product_name}</td>
                <td className="py-1 pr-2 tabular-nums">{line.qty > 0 ? `+${line.qty}` : line.qty}</td>
                <td className="py-1 pr-2 tabular-nums">{formatMoney(line.unit_price)}</td>
                <td className="py-1 pr-2 tabular-nums">{formatMoney(line.line_amount)}</td>
                <td className="py-1 pr-2 tabular-nums">{formatUnitCost(line.unit_cost)}</td>
                <td className="py-1 tabular-nums">
                  {line.stock_before} → <span className="font-medium">{line.stock_after}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-slate-500">Без позиций товара — меняет только деньги.</p>
      )}
    </div>
  )
}

/** Журнал операций: серверная пагинация, поиск, фильтры, раскрытие строки. */
export function JournalPage() {
  const { game } = useShopContext()
  const [filters, setFilters] = useState<OperationFilters>({ page: 1 })
  const [searchInput, setSearchInput] = useState('')
  const [open, setOpen] = useState<number | null>(null)
  const operations = useOperations(filters)
  const products = useStoreProducts(game.stores[0]?.id)
  const set = (patch: Partial<OperationFilters>) => setFilters((f) => ({ ...f, ...patch, page: 1 }))
  const num = (value: string) => (value ? Number(value) : undefined)

  return (
    <main className="mx-auto max-w-6xl px-4 py-4">
      <Card title="Журнал операций">
        <form
          className="mb-3 flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            set({ search: searchInput.trim() || undefined })
          }}
        >
          <input
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Поиск: товар или комментарий"
            aria-label="Поиск"
            className={cn(field, 'min-w-56 flex-1')}
            data-testid="journal-search"
          />
          <Button type="submit" size="sm" variant="secondary">
            Найти
          </Button>
          <select
            aria-label="Тип операции"
            className={field}
            value={filters.type ?? ''}
            onChange={(e) => set({ type: (e.target.value || undefined) as OperationType | undefined })}
            data-testid="journal-type"
          >
            <option value="">Все типы</option>
            {TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
          {game.stores.length > 1 && (
            <select
              aria-label="Точка"
              className={field}
              value={filters.store ?? ''}
              onChange={(e) => set({ store: num(e.target.value) })}
            >
              <option value="">Все точки</option>
              {game.stores.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          )}
          <select
            aria-label="Товар"
            className={field}
            value={filters.product ?? ''}
            onChange={(e) => set({ product: num(e.target.value) })}
          >
            <option value="">Все товары</option>
            {(products.data?.results ?? []).map((p) => (
              <option key={p.id} value={p.product}>
                {p.product_name}
              </option>
            ))}
          </select>
          <input
            type="number"
            min={1}
            placeholder="день с"
            aria-label="День с"
            className={cn(field, 'w-24')}
            value={filters.day_from ?? ''}
            onChange={(e) => set({ day_from: num(e.target.value) })}
          />
          <input
            type="number"
            min={1}
            placeholder="день по"
            aria-label="День по"
            className={cn(field, 'w-24')}
            value={filters.day_to ?? ''}
            onChange={(e) => set({ day_to: num(e.target.value) })}
          />
        </form>

        {operations.isPending ? (
          <LoadingState />
        ) : operations.isError ? (
          <ErrorState error={operations.error} onRetry={() => operations.refetch()} />
        ) : operations.data.results.length === 0 ? (
          <EmptyState title="Операций не найдено" hint="Измените поиск или фильтры." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm" data-testid="journal">
                <thead className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
                  <tr>
                    <th className="py-2 pr-3 font-medium">#</th>
                    <th className="py-2 pr-3 font-medium">День</th>
                    <th className="py-2 pr-3 font-medium">Тип</th>
                    <th className="py-2 pr-3 font-medium">Товары</th>
                    <th className="py-2 pr-3 text-right font-medium">Сумма</th>
                    <th className="py-2 pr-3 text-right font-medium">Касса после</th>
                    <th className="py-2 font-medium">Кто</th>
                  </tr>
                </thead>
                <tbody>
                  {operations.data.results.map((op) => {
                    const expanded = open === op.id
                    const amount = formatMoney(op.amount, { signed: true })
                    return (
                      <Fragment key={op.id}>
                        <tr
                          className="cursor-pointer border-b border-slate-100 hover:bg-slate-50"
                          onClick={() => setOpen(expanded ? null : op.id)}
                          aria-expanded={expanded}
                          data-testid={`op-${op.id}`}
                        >
                          <td className="py-2 pr-3 text-slate-500">
                            {expanded ? '▾' : '▸'} {op.id}
                          </td>
                          <td className="py-2 pr-3 tabular-nums">{op.game_day}</td>
                          <td className="py-2 pr-3">
                            {op.type_display}
                            {op.expense_kind && <span className="text-slate-500"> · {op.expense_kind_display.toLowerCase()}</span>}
                          </td>
                          <td className="py-2 pr-3 text-slate-600">
                            {op.lines.map((l) => `${l.product_name} ${l.qty > 0 ? '+' : ''}${l.qty}`).join(', ') || '—'}
                          </td>
                          <td
                            className={cn(
                              'py-2 pr-3 text-right tabular-nums',
                              op.amount.startsWith('-') ? 'text-red-700' : 'text-emerald-700',
                            )}
                          >
                            {amount}
                          </td>
                          <td className="py-2 pr-3 text-right tabular-nums">{formatMoney(op.cash_after)}</td>
                          <td className="py-2 text-slate-500">{initiator(op)}</td>
                        </tr>
                        {expanded && (
                          <tr>
                            <td colSpan={7}>
                              <OperationDetails op={op} />
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex items-center justify-between text-sm text-slate-600">
              <span>
                Операций: {operations.data.count} · страница {filters.page}
              </span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!operations.data.previous}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
                >
                  ← Назад
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!operations.data.next}
                  onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
                >
                  Дальше →
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </main>
  )
}
