import { useState } from 'react'

import { useReconcile } from '../../api/queries'
import type { Game, ReconcileReport, Store } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'
import { useToast } from '../../components/ui/toast-context'
import { cn } from '../../lib/cn'
import { formatMoney } from '../../lib/money'
import { STAGE_THEME } from '../../lib/stage'

type Props = { game: Game; store: Store; busy: boolean; onSelectStore: (storeId: number) => void }

/** Шапка: точка (в сети — переключатель), день, этап, касса точки и (отдельно!) деньги владельца. */
export function ShopHeader({ game, store, busy, onSelectStore }: Props) {
  const reconcile = useReconcile()
  const toast = useToast()
  const [report, setReport] = useState<ReconcileReport | null>(null)
  const theme = STAGE_THEME[game.stage]

  const runReconcile = () =>
    reconcile.mutate(undefined, {
      onSuccess: (result) => {
        setReport(result)
        toast.show(
          result.ok
            ? { kind: 'success', title: `Сверка: расхождений 0 (операций ${result.operations_count})` }
            : { kind: 'error', title: `Сверка: расхождений ${result.discrepancies_count}` },
        )
      },
      onError: toast.error,
    })

  return (
    <header className={cn('border-t-4 border-b border-b-slate-200 bg-white', theme.accent)}>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3">
        <div className="mr-auto flex items-center gap-3">
          <span className="text-3xl" aria-hidden="true" data-testid="store-icon">
            {theme.icon}
          </span>
          <div>
            {game.stores.length > 1 ? (
              <select
                aria-label="Точка сети"
                value={store.id}
                onChange={(e) => onSelectStore(Number(e.target.value))}
                disabled={busy}
                className="rounded-lg border border-slate-300 bg-white py-0.5 pr-8 pl-2 text-lg font-semibold text-slate-900"
                data-testid="store-select"
              >
                {game.stores.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            ) : (
              <h1 className="text-lg font-semibold text-slate-900" data-testid="store-title">
                {store.name}
              </h1>
            )}
            <p className="flex flex-wrap items-center gap-x-2 text-sm text-slate-500">
              <span className="font-medium text-slate-700">День {game.current_day}</span>
              <span className={cn('rounded-full px-2 py-0.5 text-xs ring-1', theme.badge)}>
                {theme.kind}
              </span>
              <span className="hidden sm:inline">От ларька до торговой сети</span>
            </p>
          </div>
        </div>

        <dl className="flex flex-wrap gap-3">
          <div className="rounded-lg bg-emerald-50 px-3 py-2 ring-1 ring-emerald-200">
            <dt className="text-xs text-emerald-700">Касса точки</dt>
            <dd className="text-lg font-semibold text-emerald-900 tabular-nums" data-testid="store-cash">
              {formatMoney(store.cash_balance)}
            </dd>
          </div>
          <div className="rounded-lg bg-violet-50 px-3 py-2 ring-1 ring-violet-200">
            <dt className="text-xs text-violet-700">У владельца (не касса)</dt>
            <dd className="text-lg font-semibold text-violet-900 tabular-nums" data-testid="owner-balance">
              {formatMoney(game.owner_balance)}
            </dd>
          </div>
        </dl>

        <Button variant="secondary" onClick={runReconcile} loading={reconcile.isPending} disabled={busy}>
          Сверить
        </Button>
      </div>

      <Dialog
        open={report !== null}
        title="Сверка с журналом операций"
        onClose={() => setReport(null)}
        footer={<Button onClick={() => setReport(null)}>Закрыть</Button>}
      >
        {report && (
          <div className="space-y-2">
            <p className={report.ok ? 'font-medium text-emerald-700' : 'font-medium text-red-700'}>
              {report.ok ? '✓ Расхождений нет' : `✕ Расхождений: ${report.discrepancies_count}`}
            </p>
            <p>
              Проверено операций: {report.operations_count}, точек: {report.stores_checked}, товаров:{' '}
              {report.store_products_checked}.
            </p>
            <p className="text-slate-500">
              Касса, остатки, средняя себестоимость и сумма у владельца пересчитаны из журнала и
              сравнены с текущими значениями.
            </p>
            {report.discrepancies.length > 0 && (
              <ul className="list-disc space-y-1 pl-5 text-red-800">
                {report.discrepancies.map((d) => (
                  <li key={`${d.kind}-${d.object_id}-${d.message}`}>
                    <span className="font-mono text-xs">{d.kind}</span> {d.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Dialog>
    </header>
  )
}
