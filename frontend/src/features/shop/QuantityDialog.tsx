import { useState, type FormEvent, type ReactNode } from 'react'

import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'

type Props = {
  open: boolean
  title: string
  submitLabel: string
  max: number
  /** Пояснение над полем (цена, остаток, вместимость). */
  description: ReactNode
  /** Итог по введённому количеству (сумма) — пересчитывается на лету. */
  summary: (qty: number) => ReactNode
  /** Подсказка, почему больше нельзя («влезет максимум N шт.»). */
  maxHint: string
  loading: boolean
  onSubmit: (qty: number) => void
  onClose: () => void
}

/** Общий диалог «сколько штук» для продажи и заказа. */
export function QuantityDialog(props: Props) {
  const { open, title, submitLabel, max, description, summary, maxHint, loading, onSubmit, onClose } =
    props
  const [raw, setRaw] = useState('1')
  const qty = Number.parseInt(raw, 10)
  const valid = Number.isInteger(qty) && qty >= 1 && qty <= max

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (valid) onSubmit(qty)
  }

  return (
    <Dialog
      open={open}
      title={title}
      onClose={loading ? () => undefined : onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={loading}>
            Отмена
          </Button>
          <Button type="submit" form="quantity-form" loading={loading} disabled={!valid}>
            {submitLabel}
          </Button>
        </>
      }
    >
      <form id="quantity-form" onSubmit={submit} className="space-y-3">
        <div>{description}</div>
        {max < 1 ? (
          <p className="rounded bg-amber-50 p-2 text-amber-900">{maxHint}</p>
        ) : (
          <label className="block">
            <span className="mb-1 block text-slate-600">Количество, шт. (1–{max})</span>
            <input
              type="number"
              min={1}
              max={max}
              value={raw}
              onChange={(e) => setRaw(e.target.value)}
              className="w-32 rounded-lg border border-slate-300 px-3 py-2 tabular-nums"
            />
          </label>
        )}
        {valid && <div className="font-medium text-slate-900">{summary(qty)}</div>}
        {!valid && max >= 1 && raw !== '' && <p className="text-red-700">{maxHint}</p>}
      </form>
    </Dialog>
  )
}
