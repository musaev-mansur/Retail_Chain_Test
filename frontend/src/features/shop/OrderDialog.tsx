import { useCreateOrder } from '../../api/queries'
import type { StoreProduct } from '../../api/types'
import { useToast } from '../../components/ui/toast-context'
import { formatKopecks, formatMoney, multiplyMoney } from '../../lib/money'
import { QuantityDialog } from './QuantityDialog'

type Props = { item: StoreProduct | null; inTransit: number; onClose: () => void }

/** Заявка поставщику: деньги списываются при приёмке; без приёмки — доставка утром. */
export function OrderDialog({ item, inTransit, onClose }: Props) {
  const createOrder = useCreateOrder()
  const toast = useToast()
  if (!item) return null
  const free = Math.max(0, item.capacity - item.stock - inTransit)

  return (
    <QuantityDialog
      key={item.id}
      open
      title={`Заказать у поставщика: ${item.product_name}`}
      submitLabel="Создать заявку"
      max={free}
      loading={createOrder.isPending}
      description={
        <div className="space-y-1">
          <p>Закупочная цена {formatMoney(item.purchase_price)} за шт.</p>
          <p className="text-slate-500">
            Вместимость {item.capacity}, на складе {item.stock}, в пути {inTransit} — свободно {free}{' '}
            шт.
          </p>
          <p className="text-slate-500">
            Оплата — при приёмке (товар + доставка за заявку). Не примете сами — придёт утром
            следующего дня.
          </p>
        </div>
      }
      summary={(qty) => (
        <>Товар на {formatKopecks(multiplyMoney(item.purchase_price, qty))} + доставка</>
      )}
      maxHint={free < 1 ? 'Полка заполнена с учётом заявок в пути.' : `Влезет максимум ${free} шт.`}
      onClose={onClose}
      onSubmit={(qty) =>
        createOrder.mutate(
          { store: item.store, product: item.product, qty },
          {
            onSuccess: (order) => {
              toast.show({
                kind: 'success',
                title: `Заявка #${order.id} создана: ${qty} шт. «${item.product_name}»`,
                lines: [
                  `Товар ${formatMoney(order.goods_amount)} + доставка ${formatMoney(order.delivery_fee)} = ${formatMoney(order.total_amount)}`,
                  `Примите сейчас или она придёт утром дня ${order.delivery_day}`,
                ],
              })
              onClose()
            },
            onError: toast.error,
          },
        )
      }
    />
  )
}
