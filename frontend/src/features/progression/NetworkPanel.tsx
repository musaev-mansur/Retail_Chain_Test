import { useState } from 'react'

import { useDemoChain, useOpenStore } from '../../api/queries'
import type { Game, Store } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Dialog } from '../../components/ui/Dialog'
import { Spinner } from '../../components/ui/Spinner'
import { useToast } from '../../components/ui/toast-context'
import { formatKopecks, formatMoney, toKopecks } from '../../lib/money'

type Props = { game: Game; store: Store; busy: boolean; onOpened: (storeId: number) => void }

/** Сеть: открытие новой точки (плата + стартовые деньги с текущей точки) и демо-партия. */
export function NetworkPanel({ game, store, busy, onOpened }: Props) {
  const openStore = useOpenStore()
  const demo = useDemoChain()
  const toast = useToast()
  const [dialog, setDialog] = useState<'open' | 'demo' | null>(null)
  const net = game.network
  const total = toKopecks(net.new_store_fee) + toKopecks(net.working_capital)
  const enoughCash = toKopecks(store.cash_balance) >= total
  const limitReached = net.stores_count >= net.max_stores

  const runOpen = () =>
    openStore.mutate(store.id, {
      onSuccess: (result) => {
        setDialog(null)
        toast.show({ kind: 'success', title: result.message })
        onOpened(result.store.id)
      },
      onError: (error) => {
        setDialog(null)
        toast.error(error)
      },
    })

  const runDemo = () =>
    demo.mutate(undefined, {
      onSuccess: (result) => {
        setDialog(null)
        toast.show({
          kind: 'success',
          title: `Демо-партия: день ${result.current_day}, этап «${result.stage_display}», точек ${result.stores.length}`,
          lines: ['Все действия бота — обычные операции в журнале'],
        })
      },
      onError: (error) => {
        setDialog(null)
        toast.error(error)
      },
    })

  return (
    <Card title="Сеть">
      {net.available ? (
        <div className="space-y-2 text-sm">
          <p className="text-slate-600">
            Точек в сети: {net.stores_count} из {net.max_stores}. Новая точка — магазин с пустыми
            полками. С кассы «{store.name}» списываются плата {formatMoney(net.new_store_fee)}{' '}
            (инвестиция) и стартовые деньги {formatMoney(net.working_capital)} (перевод в кассу новой
            точки).
          </p>
          <Button
            className="w-full"
            onClick={() => setDialog('open')}
            disabled={busy || limitReached || !enoughCash}
            data-testid="open-store-button"
          >
            Открыть новую точку · {formatKopecks(total)}
          </Button>
          {limitReached && <p className="text-xs text-slate-500">Достигнут предел числа точек.</p>}
          {!limitReached && !enoughCash && (
            <p className="text-xs text-slate-500">
              В кассе «{store.name}» не хватает денег — выберите другую точку или подкопите.
            </p>
          )}
        </div>
      ) : (
        <p className="text-sm text-slate-600">Открытие новых точек доступно на этапе «Сеть».</p>
      )}

      <div className="mt-4 border-t border-slate-100 pt-3">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setDialog('demo')}
          disabled={busy || demo.isPending}
          data-testid="demo-chain-button"
        >
          {demo.isPending ? 'Бот играет…' : 'Демо: партия на этапе сети'}
        </Button>
      </div>

      <Dialog
        open={dialog === 'open'}
        title="Открыть новую точку"
        onClose={() => !openStore.isPending && setDialog(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDialog(null)} disabled={openStore.isPending}>
              Отмена
            </Button>
            <Button onClick={runOpen} loading={openStore.isPending}>
              Открыть
            </Button>
          </>
        }
      >
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Плата {formatMoney(net.new_store_fee)} — инвестиция (UPGRADE), в результат за период не
            входит.
          </li>
          <li>
            Стартовые деньги {formatMoney(net.working_capital)} — перевод из «{store.name}» в кассу
            новой точки (CASH_TRANSFER_OUT → CASH_TRANSFER_IN), не доход и не расход.
          </li>
          <li>Товары новой точки добавляются на экране «Магазин» после переключения на неё.</li>
        </ul>
      </Dialog>

      <Dialog
        open={dialog === 'demo'}
        title="Демо: партия на этапе сети"
        onClose={() => !demo.isPending && setDialog(null)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDialog(null)} disabled={demo.isPending}>
              Отмена
            </Button>
            <Button onClick={runDemo} loading={demo.isPending} disabled={demo.isPending}>
              {demo.isPending ? 'Идёт…' : 'Запустить'}
            </Button>
          </>
        }
      >
        {demo.isPending && (
          <p
            className="mb-3 flex items-center gap-2 rounded-lg bg-indigo-50 p-3 font-medium text-indigo-800"
            role="status"
            data-testid="demo-progress"
          >
            <Spinner /> Бот играет ~52 дня, подождите 20–30 секунд…
          </p>
        )}
        <p>
          Текущая партия уйдёт в архив. Бот начнёт новую и проживёт ~50 дней обычными действиями:
          дозакупка, расширение до магазина, автоправило, переход в сеть и открытие второй точки.
          Все операции попадут в журнал, сверка сойдётся. Займёт около 20–30 секунд.
        </p>
      </Dialog>
    </Card>
  )
}
