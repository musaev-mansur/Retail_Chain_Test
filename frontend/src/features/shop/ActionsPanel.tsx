import { useState } from 'react'

import { useNextDay, useSimulate } from '../../api/queries'
import type { DaySummary, SimulationResult, Store } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { useToast } from '../../components/ui/toast-context'
import { formatMoney } from '../../lib/money'
import { WithdrawDialog } from './WithdrawDialog'

const MAX_SIMULATE_DAYS = 90 // как MAX_SIMULATE_DAYS на бэкенде (проверяется и там)

type Props = {
  store: Store
  busy: boolean
  onDay: (summary: DaySummary) => void
  onSimulation: (result: SimulationResult) => void
}

export function ActionsPanel({ store, busy, onDay, onSimulation }: Props) {
  const nextDay = useNextDay()
  const simulate = useSimulate()
  const toast = useToast()
  const [days, setDays] = useState('30')
  const [withdrawOpen, setWithdrawOpen] = useState(false)
  const daysNumber = Number.parseInt(days, 10)
  const daysValid = Number.isInteger(daysNumber) && daysNumber >= 1 && daysNumber <= MAX_SIMULATE_DAYS

  const runNextDay = () =>
    nextDay.mutate(undefined, {
      onSuccess: (summary) => {
        onDay(summary)
        toast.show(
          summary.bankrupt
            ? { kind: 'error', title: `День ${summary.day}: банкротство`, lines: [summary.bankruptcy_reason] }
            : {
                kind: 'success',
                title: `День ${summary.day} завершён: результат ${formatMoney(summary.result, { signed: true })}`,
                lines: [
                  `Покупателей ${summary.customers.total}, продано ${summary.customers.units_sold} шт.`,
                  `Касса: ${formatMoney(summary.cash_before)} → ${formatMoney(summary.cash_after)}`,
                ],
              },
        )
      },
      onError: toast.error,
    })

  const runSimulate = () =>
    simulate.mutate(daysNumber, {
      onSuccess: (result) => {
        onSimulation(result)
        toast.show({
          kind: result.bankrupt ? 'error' : result.reconcile.ok ? 'success' : 'warning',
          title: result.message,
        })
      },
      onError: toast.error,
    })

  return (
    <Card title="Действия">
      <div className="space-y-3">
        <Button size="lg" className="w-full" onClick={runNextDay} loading={nextDay.isPending} disabled={busy}>
          Следующий день →
        </Button>

        <div className="flex items-end gap-2">
          <label className="text-sm">
            <span className="mb-1 block text-slate-600">Симулировать дней</span>
            <input
              type="number"
              min={1}
              max={MAX_SIMULATE_DAYS}
              value={days}
              onChange={(e) => setDays(e.target.value)}
              aria-invalid={!daysValid}
              className="w-24 rounded-lg border border-slate-300 px-3 py-2 tabular-nums aria-[invalid=true]:border-red-400"
            />
          </label>
          <Button
            variant="secondary"
            onClick={runSimulate}
            loading={simulate.isPending}
            disabled={busy || !daysValid}
            className="flex-1"
          >
            Симулировать
          </Button>
        </div>
        {!daysValid && <p className="text-xs text-red-700">От 1 до {MAX_SIMULATE_DAYS} дней за раз.</p>}

        <Button variant="secondary" className="w-full" onClick={() => setWithdrawOpen(true)} disabled={busy}>
          Забрать деньги владельцу
        </Button>
      </div>

      <WithdrawDialog
        open={withdrawOpen}
        storeId={store.id}
        cash={store.cash_balance}
        onClose={() => setWithdrawOpen(false)}
      />
    </Card>
  )
}
