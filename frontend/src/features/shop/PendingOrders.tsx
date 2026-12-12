import { ApiError } from '../../api/client'
import { useAcceptOrder } from '../../api/queries'
import type { PurchaseOrder } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/StateViews'
import { useToast } from '../../components/ui/toast-context'
import { formatMoney } from '../../lib/money'
import { changeLines } from './changes'

type Props = { orders: readonly PurchaseOrder[]; busy: boolean }

/** Заявки в пути: принять сейчас (оплата сразу) или ждать утренней доставки. */
export function PendingOrders({ orders, busy }: Props) {
  const accept = useAcceptOrder()
  const toast = useToast()

  const onAccept = (order: PurchaseOrder) =>
    accept.mutate(order.id, {
      onSuccess: (result) =>
        toast.show({ kind: 'success', title: result.message, lines: changeLines(result) }),
      onError: (error) => {
        // Отказ при нехватке денег: заявка стала REJECTED (бэкенд вернул её в details.order).
        if (error instanceof ApiError && error.details.order) {
          toast.show({
            kind: 'error',
            title: `Заявка #${order.id} отклонена`,
            lines: [error.message, 'Касса и остатки не изменились'],
            code: error.code,
          })
          return
        }
        toast.error(error)
      },
    })

  if (orders.length === 0) {
    return <EmptyState title="Заявок в пути нет" hint="Нажмите «Заказать» у товара." />
  }

  return (
    <ul className="space-y-2">
      {orders.map((order) => (
        <li
          key={order.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg p-3 ring-1 ring-slate-200"
          data-testid={`pending-order-${order.id}`}
        >
          <div className="min-w-0 text-sm">
            <p className="font-medium text-slate-900">
              Заявка #{order.id}{' '}
              <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-xs font-normal text-indigo-800">
                {order.status_display.toLowerCase()} · придёт утром дня {order.delivery_day}
              </span>
            </p>
            <p className="text-slate-600">
              {order.lines.map((l) => `${l.product_name} × ${l.qty_requested}`).join(', ')}
            </p>
            <p className="text-slate-500 tabular-nums">
              {formatMoney(order.goods_amount)} + доставка {formatMoney(order.delivery_fee)} ={' '}
              <span className="font-medium text-slate-700">{formatMoney(order.total_amount)}</span>
            </p>
          </div>
          <Button
            size="sm"
            onClick={() => onAccept(order)}
            loading={accept.isPending && accept.variables === order.id}
            disabled={busy}
          >
            Принять поставку
          </Button>
        </li>
      ))}
    </ul>
  )
}
