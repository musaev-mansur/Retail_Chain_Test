import type { StoreProduct } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { ProgressBar } from '../../components/ui/ProgressBar'
import { EmptyState } from '../../components/ui/StateViews'
import { cn } from '../../lib/cn'
import { formatUnitCost } from '../../lib/money'
import { PriceEditor } from './PriceEditor'

type Props = {
  items: readonly StoreProduct[]
  inTransit: Record<number, number>
  busy: boolean
  onSell: (item: StoreProduct) => void
  onOrder: (item: StoreProduct) => void
}

function StockBadge({ item }: { item: StoreProduct }) {
  if (item.stock === 0) {
    return <span className="rounded bg-red-100 px-1.5 py-0.5 text-xs text-red-800">нет в наличии</span>
  }
  if (item.stock * 4 < item.capacity) {
    return <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-800">мало</span>
  }
  return null
}

function RuleBadge({ item }: { item: StoreProduct }) {
  if (!item.automation_rule) return null
  return (
    <span
      className="ml-1 rounded bg-indigo-50 px-1 py-0.5 text-xs text-indigo-700"
      title={`Товар под автоправилом #${item.automation_rule}: дозаказывается по вечерам`}
      data-testid={`rule-badge-${item.product_code}`}
    >
      ⚙ #{item.automation_rule}
    </span>
  )
}

function Stock({ item, inTransit }: { item: StoreProduct; inTransit: number }) {
  return (
    <div className="min-w-32">
      <div className="mb-1 flex items-center gap-2 text-sm tabular-nums">
        <span>
          <span className="font-medium">{item.stock}</span> / {item.capacity}
        </span>
        <StockBadge item={item} />
      </div>
      <ProgressBar value={item.stock} max={item.capacity} label={`Заполнение полки «${item.product_name}»`} />
      {inTransit > 0 && <p className="mt-1 text-xs text-indigo-700">в пути: {inTransit} шт.</p>}
    </div>
  )
}

/** Товары точки: таблица на широком экране, карточки — на узком. */
export function ProductsList({ items, inTransit, busy, onSell, onOrder }: Props) {
  if (items.length === 0) {
    return <EmptyState title="В ассортименте пока нет товаров" />
  }
  const actions = (item: StoreProduct) => (
    <div className="flex gap-2">
      <Button size="sm" onClick={() => onSell(item)} disabled={busy || item.stock === 0}>
        Продать
      </Button>
      <Button size="sm" variant="secondary" onClick={() => onOrder(item)} disabled={busy}>
        Заказать
      </Button>
    </div>
  )

  return (
    <>
      <table className="hidden w-full text-sm md:table">
        <thead className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
          <tr>
            <th className="py-2 pr-3 font-medium">Товар</th>
            <th className="py-2 pr-3 font-medium">Остаток / вместимость</th>
            <th className="py-2 pr-3 font-medium">Цена продажи</th>
            <th className="py-2 pr-3 font-medium" title="Средняя себестоимость единицы">
              Себест. (ср.)
            </th>
            <th className="py-2 font-medium">
              <span className="sr-only">Действия</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className="border-b border-slate-100 last:border-0" data-testid={`product-row-${item.product_code}`}>
              <td className="py-3 pr-3">
                <p className="font-medium text-slate-900">
                  {item.product_name}
                  <RuleBadge item={item} />
                </p>
                <p className="text-xs text-slate-500">{item.category}</p>
              </td>
              <td className="py-3 pr-3">
                <Stock item={item} inTransit={inTransit[item.product] ?? 0} />
              </td>
              <td className="py-3 pr-3">
                <PriceEditor item={item} disabled={busy} />
              </td>
              <td className="py-3 pr-3 text-slate-600 tabular-nums">{formatUnitCost(item.avg_cost)}</td>
              <td className="py-3">{actions(item)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="space-y-3 md:hidden">
        {items.map((item) => (
          <li
            key={item.id}
            className={cn('rounded-lg p-3 ring-1', item.stock === 0 ? 'ring-red-200' : 'ring-slate-200')}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="font-medium text-slate-900">
                  {item.product_name}
                  <RuleBadge item={item} />
                </p>
                <p className="text-xs text-slate-500">{item.category}</p>
              </div>
              <PriceEditor item={item} disabled={busy} />
            </div>
            <div className="mt-2">
              <Stock item={item} inTransit={inTransit[item.product] ?? 0} />
            </div>
            <div className="mt-3 flex items-center justify-between gap-2">
              <span className="text-xs text-slate-500">себест. {formatUnitCost(item.avg_cost)}</span>
              {actions(item)}
            </div>
          </li>
        ))}
      </ul>
    </>
  )
}
