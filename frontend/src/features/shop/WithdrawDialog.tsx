import { useState, type FormEvent } from 'react'

import { useWithdraw } from '../../api/queries'
import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'
import { useToast } from '../../components/ui/toast-context'
import { formatMoney, parseMoneyInput, toKopecks } from '../../lib/money'

type Props = { open: boolean; storeId: number; cash: string; onClose: () => void }

/** Забрать деньги владельцу: касса ↓, «у владельца» ↑; на прибыль не влияет. */
export function WithdrawDialog({ open, storeId, cash, onClose }: Props) {
  const [raw, setRaw] = useState('')
  const withdraw = useWithdraw()
  const toast = useToast()
  const amount = parseMoneyInput(raw)
  const tooMuch = amount !== null && toKopecks(amount) > toKopecks(cash)

  const close = () => {
    setRaw('')
    onClose()
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!amount) return
    withdraw.mutate(
      { store: storeId, amount },
      {
        onSuccess: (result) => {
          toast.show({
            kind: 'success',
            title: result.message,
            lines: [
              `Касса: ${formatMoney(result.cash_before)} → ${formatMoney(result.cash_after)}`,
              `У владельца: ${formatMoney(result.owner_balance)}`,
              'Это не расход: результат за период не меняется',
            ],
          })
          close()
        },
        onError: toast.error,
      },
    )
  }

  return (
    <Dialog
      open={open}
      title="Забрать деньги из кассы"
      onClose={withdraw.isPending ? () => undefined : close}
      footer={
        <>
          <Button variant="ghost" onClick={close} disabled={withdraw.isPending}>
            Отмена
          </Button>
          <Button type="submit" form="withdraw-form" loading={withdraw.isPending} disabled={!amount}>
            Забрать
          </Button>
        </>
      }
    >
      <form id="withdraw-form" onSubmit={submit} className="space-y-3">
        <p>В кассе {formatMoney(cash)}. Деньги перейдут владельцу и не будут участвовать в закупках.</p>
        <label className="block">
          <span className="mb-1 block text-slate-600">Сумма, ₽</span>
          <input
            value={raw}
            onChange={(e) => setRaw(e.target.value)}
            inputMode="decimal"
            placeholder="например, 1000"
            className="w-40 rounded-lg border border-slate-300 px-3 py-2 tabular-nums"
          />
        </label>
        {raw !== '' && !amount && <p className="text-red-700">Введите сумму больше нуля, до копеек.</p>}
        {tooMuch && (
          <p className="text-amber-800">
            Больше, чем в кассе: сервер откажет (касса не может стать отрицательной).
          </p>
        )}
      </form>
    </Dialog>
  )
}
