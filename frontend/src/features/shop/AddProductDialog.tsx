import { useAddProduct, useAssortmentOptions } from '../../api/queries'
import type { AssortmentOption } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'
import { ErrorState, LoadingState } from '../../components/ui/StateViews'
import { useToast } from '../../components/ui/toast-context'
import { cn } from '../../lib/cn'
import { formatMoney } from '../../lib/money'

type Props = { open: boolean; storeId: number; onClose: () => void }

const STATUS_ORDER = { AVAILABLE: 0, IN_ASSORTMENT: 1, LOCKED: 2 } as const

/** Добавить товар в ассортимент: доступные, сколько слотов свободно, закрытые — серым. */
export function AddProductDialog({ open, storeId, onClose }: Props) {
  const options = useAssortmentOptions(storeId, open)
  const add = useAddProduct()
  const toast = useToast()
  const data = options.data
  const sorted = [...(data?.options ?? [])].sort(
    (a, b) => STATUS_ORDER[a.status] - STATUS_ORDER[b.status],
  )

  const onAdd = (option: AssortmentOption) =>
    add.mutate(
      { store: storeId, product: option.product.id },
      {
        onSuccess: (sp) =>
          toast.show({
            kind: 'success',
            title: `«${sp.product_name}» добавлен в ассортимент`,
            lines: [
              `Цена продажи ${formatMoney(sp.sale_price)}, полка ${sp.capacity} шт.`,
              'Остаток 0 — закажите товар у поставщика',
            ],
          }),
        onError: toast.error,
      },
    )

  return (
    <Dialog open={open} title="Добавить товар в ассортимент" onClose={onClose}>
      {options.isPending ? (
        <LoadingState />
      ) : options.isError ? (
        <ErrorState error={options.error} onRetry={() => options.refetch()} />
      ) : (
        <div className="space-y-3">
          <p data-testid="slots">
            Слотов занято {data!.slots_used} из {data!.slots_limit}
            {data!.slots_free === 0 && (
              <span className="text-amber-800">
                {' '}
                — свободных нет: выведите товар с нулевым остатком или расширьтесь
              </span>
            )}
          </p>
          <ul className="max-h-96 space-y-1 overflow-y-auto pr-1">
            {sorted.map((option) => {
              const locked = option.status === 'LOCKED'
              return (
                <li
                  key={option.product.id}
                  data-testid={`option-${option.product.code}`}
                  className={cn(
                    'flex items-center justify-between gap-2 rounded-lg px-2 py-1.5',
                    locked ? 'bg-slate-50 text-slate-400' : 'ring-1 ring-slate-200',
                  )}
                >
                  <div className="min-w-0">
                    <p className={cn('truncate', !locked && 'font-medium text-slate-900')}>
                      {locked && '🔒 '}
                      {option.product.name}
                    </p>
                    <p className="text-xs">
                      {locked
                        ? `откроется на этапе «${option.available_from_label}»`
                        : `закупка ${formatMoney(option.product.purchase_price)} · продажа ${formatMoney(option.product.base_sale_price)} · спрос ~${option.product.base_demand} шт./день`}
                    </p>
                  </div>
                  {option.status === 'IN_ASSORTMENT' && (
                    <span className="shrink-0 text-xs text-emerald-700">✓ в ассортименте</span>
                  )}
                  {option.status === 'AVAILABLE' && (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => onAdd(option)}
                      loading={add.isPending && add.variables?.product === option.product.id}
                      disabled={add.isPending || data!.slots_free === 0}
                    >
                      Добавить
                    </Button>
                  )}
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </Dialog>
  )
}
