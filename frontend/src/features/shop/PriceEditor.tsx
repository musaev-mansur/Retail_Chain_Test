import { useState, type FormEvent } from 'react'

import { useUpdatePrice } from '../../api/queries'
import type { StoreProduct } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { useToast } from '../../components/ui/toast-context'
import { formatMoney, parseMoneyInput } from '../../lib/money'

/** Цена продажи с редактированием на месте: клик → поле, Enter — сохранить, Esc — отмена. */
export function PriceEditor({ item, disabled }: { item: StoreProduct; disabled: boolean }) {
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(item.sale_price)
  const update = useUpdatePrice()
  const toast = useToast()
  const parsed = parseMoneyInput(value)

  const start = () => {
    setValue(item.sale_price)
    setEditing(true)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!parsed) return
    if (parsed === item.sale_price) {
      setEditing(false)
      return
    }
    update.mutate(
      { id: item.id, salePrice: parsed },
      {
        onSuccess: (result) => {
          setEditing(false)
          toast.show({
            kind: 'success',
            title: `Цена «${result.product_name}»: ${formatMoney(item.sale_price)} → ${formatMoney(result.sale_price)}`,
            lines: ['Цена влияет на спрос покупателей со следующего дня'],
          })
        },
        onError: toast.error,
      },
    )
  }

  if (!editing) {
    return (
      <button
        type="button"
        onClick={start}
        disabled={disabled}
        className="group inline-flex items-center gap-1 rounded px-1 tabular-nums hover:bg-slate-100 disabled:cursor-not-allowed"
        title="Изменить цену продажи"
      >
        {formatMoney(item.sale_price)}
        <span aria-hidden="true" className="text-slate-400 group-hover:text-slate-600">
          ✎
        </span>
        <span className="sr-only">изменить цену</span>
      </button>
    )
  }

  return (
    <form onSubmit={submit} className="flex items-center gap-1">
      <input
        autoFocus
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === 'Escape' && setEditing(false)}
        inputMode="decimal"
        aria-label={`Цена продажи «${item.product_name}»`}
        aria-invalid={!parsed}
        className="w-24 rounded border border-slate-300 px-2 py-1 text-sm tabular-nums aria-[invalid=true]:border-red-400"
      />
      <Button type="submit" size="sm" loading={update.isPending} disabled={!parsed}>
        OK
      </Button>
      <Button size="sm" variant="ghost" onClick={() => setEditing(false)} disabled={update.isPending}>
        ✕
      </Button>
    </form>
  )
}
