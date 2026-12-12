import { useSell } from '../../api/queries'
import type { StoreProduct } from '../../api/types'
import { useToast } from '../../components/ui/toast-context'
import { formatKopecks, formatMoney, multiplyMoney } from '../../lib/money'
import { changeLines } from './changes'
import { QuantityDialog } from './QuantityDialog'

type Props = { item: StoreProduct | null; onClose: () => void }

/** «Обслужить покупателя у прилавка»: ручная продажа по текущей цене. */
export function SellDialog({ item, onClose }: Props) {
  const sell = useSell()
  const toast = useToast()
  if (!item) return null

  return (
    <QuantityDialog
      key={item.id}
      open
      title={`Обслужить покупателя: ${item.product_name}`}
      submitLabel="Продать"
      max={item.stock}
      loading={sell.isPending}
      description={
        <p>
          Цена {formatMoney(item.sale_price)} за шт., на складе {item.stock} шт.
        </p>
      }
      summary={(qty) => <>Покупатель заплатит {formatKopecks(multiplyMoney(item.sale_price, qty))}</>}
      maxHint={item.stock < 1 ? 'Товара нет на складе.' : `На складе только ${item.stock} шт.`}
      onClose={onClose}
      onSubmit={(qty) =>
        sell.mutate(
          { store: item.store, product: item.product, qty },
          {
            onSuccess: (result) => {
              toast.show({ kind: 'success', title: result.message, lines: changeLines(result) })
              onClose()
            },
            onError: toast.error,
          },
        )
      }
    />
  )
}
