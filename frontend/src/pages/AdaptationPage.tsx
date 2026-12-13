import { useState } from 'react'

import { useAdaptationLogs, useForecasts, useResetAdaptation } from '../api/queries'
import { useShopContext } from '../app/shop-context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Dialog } from '../components/ui/Dialog'
import { EmptyState, ErrorState, LoadingState } from '../components/ui/StateViews'
import { useToast } from '../components/ui/toast-context'
import { cn } from '../lib/cn'

/** «12.3400» → «12,34» (прогноз — штуки в день, не деньги). */
function qty(value: string | null | undefined): string {
  return value === null || value === undefined ? '—' : Number(value).toFixed(2).replace('.', ',')
}

/** Экран «Адаптация»: базовый спрос → прогноз по прошлым продажам, лог изменений, сброс. */
export function AdaptationPage() {
  const { store, busy } = useShopContext()
  const forecasts = useForecasts(store.id)
  const [page, setPage] = useState(1)
  const logs = useAdaptationLogs(page, store.id)
  const reset = useResetAdaptation()
  const toast = useToast()
  const [confirming, setConfirming] = useState(false)

  const runReset = () =>
    reset.mutate(undefined, {
      onSuccess: (result) => {
        setConfirming(false)
        toast.show({
          kind: 'success',
          title: result.message,
          lines: ['Прогнозы = спрос по модели игры; проведённые операции не изменились'],
        })
      },
      onError: (error) => {
        setConfirming(false)
        toast.error(error)
      },
    })

  return (
    <main className="mx-auto grid max-w-6xl gap-4 px-4 py-4 lg:grid-cols-2">
      <Card
        title="Прогноз спроса"
        actions={
          <Button size="sm" variant="secondary" onClick={() => setConfirming(true)} disabled={busy}>
            Сбросить адаптацию
          </Button>
        }
      >
        <p className="mb-3 text-xs text-slate-500">
          Каждый вечер: прогноз = 0,3 × (продано + упущено за день) + 0,7 × прежний прогноз. По прогнозу
          автоправила «довести запас» считают, сколько заказать. Проведённые операции не меняются.
        </p>
        {forecasts.isPending ? (
          <LoadingState />
        ) : forecasts.isError ? (
          <ErrorState error={forecasts.error} onRetry={() => forecasts.refetch()} />
        ) : forecasts.data.results.length === 0 ? (
          <EmptyState title="Данных пока нет" hint="Прогнозы появятся после первого «Следующего дня»." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" data-testid="forecasts">
              <thead className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
                <tr>
                  <th className="py-2 pr-3 font-medium">Товар</th>
                  <th className="py-2 pr-3 font-medium">Базовый спрос</th>
                  <th className="py-2 pr-3 font-medium">Прогноз, шт./день</th>
                  <th className="py-2 font-medium">Наблюдений</th>
                </tr>
              </thead>
              <tbody>
                {forecasts.data.results.map((f) => {
                  const diff = Number(f.forecast) - Number(f.base_demand)
                  return (
                    <tr key={f.id} className="border-b border-slate-100 last:border-0">
                      <td className="py-2 pr-3">{f.product_name}</td>
                      <td className="py-2 pr-3 tabular-nums text-slate-500">{qty(f.base_demand)}</td>
                      <td className="py-2 pr-3 font-medium tabular-nums">
                        {qty(f.forecast)}{' '}
                        <span className={cn('text-xs', diff >= 0 ? 'text-emerald-700' : 'text-red-700')}>
                          ({diff >= 0 ? '+' : '−'}
                          {qty(String(Math.abs(diff)))})
                        </span>
                      </td>
                      <td className="py-2 tabular-nums">{f.observations_count}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Почему прогноз изменился">
        {logs.isPending ? (
          <LoadingState />
        ) : logs.isError ? (
          <ErrorState error={logs.error} onRetry={() => logs.refetch()} />
        ) : logs.data.results.length === 0 ? (
          <EmptyState title="Изменений пока нет" />
        ) : (
          <>
            <ul className="space-y-1.5 text-sm" data-testid="adaptation-log">
              {logs.data.results.map((log) => (
                <li key={log.id} className="rounded-lg p-2 ring-1 ring-slate-200">
                  <span className="text-xs text-slate-500">день {log.game_day} · </span>
                  <span className="font-medium">{log.product_name}</span>:{' '}
                  {qty(log.old_forecast)} → {qty(log.new_forecast)}
                  <span className="text-slate-500">
                    {log.kind === 'RESET'
                      ? ' — сброс к спросу по модели игры'
                      : ` — продано ${log.sold}, упущено ${log.lost}: 0,3 × ${log.observed} + 0,7 × ${qty(log.old_forecast)}`}
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex items-center justify-between text-sm text-slate-600">
              <span>Записей: {logs.data.count}</span>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" disabled={!logs.data.previous} onClick={() => setPage((p) => p - 1)}>
                  ← Назад
                </Button>
                <Button size="sm" variant="secondary" disabled={!logs.data.next} onClick={() => setPage((p) => p + 1)}>
                  Дальше →
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>

      <Dialog
        open={confirming}
        title="Сбросить адаптацию?"
        onClose={() => !reset.isPending && setConfirming(false)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirming(false)} disabled={reset.isPending}>
              Отмена
            </Button>
            <Button onClick={runReset} loading={reset.isPending}>
              Сбросить
            </Button>
          </>
        }
      >
        Прогнозы вернутся к спросу по модели игры (базовый спрос × цена × поток покупателей
        этапа), счётчики наблюдений обнулятся. Журнал операций и
        история продаж не меняются; в лог адаптации добавится запись о сбросе.
      </Dialog>
    </main>
  )
}
