import { useState } from 'react'

import { useResetGame } from '../../api/queries'
import type { Game } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { useToast } from '../../components/ui/toast-context'
import { formatMoney } from '../../lib/money'

function NewGameButton({ confirmText }: { confirmText?: string }) {
  const reset = useResetGame()
  const toast = useToast()
  const [confirming, setConfirming] = useState(false)

  const start = () =>
    reset.mutate(undefined, {
      onSuccess: (game) =>
        toast.show({
          kind: 'success',
          title: `Новая партия #${game.id}`,
          lines: [`Касса ларька: ${formatMoney(game.stores[0]?.cash_balance ?? '0')}`],
        }),
      onError: toast.error,
    })

  if (confirmText && !confirming) {
    return (
      <Button size="lg" onClick={() => setConfirming(true)}>
        Новая игра
      </Button>
    )
  }
  return (
    <div className="space-y-2">
      {confirmText && <p className="text-sm text-slate-600">{confirmText}</p>}
      <div className="flex justify-center gap-2">
        {confirmText && (
          <Button variant="ghost" onClick={() => setConfirming(false)} disabled={reset.isPending}>
            Отмена
          </Button>
        )}
        <Button size="lg" onClick={start} loading={reset.isPending}>
          {confirmText ? 'Да, начать заново' : 'Начать игру'}
        </Button>
      </div>
    </div>
  )
}

export function NoGameScreen() {
  return (
    <div className="mx-auto mt-16 max-w-md rounded-xl bg-white p-8 text-center shadow-sm ring-1 ring-slate-200">
      <h1 className="text-xl font-semibold text-slate-900">От ларька до торговой сети</h1>
      <p className="mt-2 text-sm text-slate-600">
        Активной партии нет. Начните с ларька, стартового капитала и стартового товара.
      </p>
      <div className="mt-6">
        <NewGameButton />
      </div>
    </div>
  )
}

export function BankruptcyScreen({ game }: { game: Game }) {
  return (
    <div
      role="alert"
      className="mx-auto mt-16 max-w-lg rounded-xl bg-white p-8 text-center shadow-sm ring-2 ring-red-300"
    >
      <p className="text-4xl" aria-hidden="true">
        📉
      </p>
      <h1 className="mt-2 text-xl font-semibold text-red-800">
        Банкротство на дне {game.bankrupt_on_day}
      </h1>
      <p className="mt-3 text-sm text-slate-700">{game.bankruptcy_reason}</p>
      {game.bankruptcy_required && game.bankruptcy_available && (
        <dl className="mx-auto mt-4 grid max-w-xs grid-cols-2 gap-2 text-sm">
          <dt className="text-slate-500">Нужно было</dt>
          <dd className="font-semibold tabular-nums">{formatMoney(game.bankruptcy_required)}</dd>
          <dt className="text-slate-500">Было в кассе</dt>
          <dd className="font-semibold tabular-nums">{formatMoney(game.bankruptcy_available)}</dd>
          <dt className="text-slate-500">У владельца</dt>
          <dd className="font-semibold tabular-nums">{formatMoney(game.owner_balance)}</dd>
        </dl>
      )}
      <p className="mt-4 text-xs text-slate-500">
        Все операции до банкротства сохранены в журнале, касса не уходила в минус.
      </p>
      <div className="mt-6">
        <NewGameButton confirmText="Текущая партия уйдёт в архив (данные не удаляются)." />
      </div>
    </div>
  )
}
