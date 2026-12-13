import { useIsMutating } from '@tanstack/react-query'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'

import { ApiError } from '../api/client'
import { useGame } from '../api/queries'
import { ErrorState, LoadingState } from '../components/ui/StateViews'
import { BankruptcyScreen, NoGameScreen } from '../features/shop/GameOverScreens'
import { ShopHeader } from '../features/shop/ShopHeader'
import { cn } from '../lib/cn'
import type { LastResult, ShopContext } from './shop-context'

const SECTIONS = [
  { to: '/', label: 'Магазин', end: true },
  { to: '/journal', label: 'Журнал', end: false },
  { to: '/report', label: 'Отчёт', end: false },
  { to: '/automation', label: 'Автоматизация', end: false },
  { to: '/adaptation', label: 'Адаптация', end: false },
]

/** Каркас: загрузка партии, экраны «нет партии» / банкротство, шапка, навигация по разделам. */
export function AppLayout() {
  const game = useGame()
  const busy = useIsMutating() > 0
  const [lastResult, setLastResult] = useState<LastResult | null>(null)
  const [storeId, setStoreId] = useState<number | null>(null)

  if (game.isPending) return <LoadingState label="Загружаем партию…" />
  if (game.isError) {
    if (game.error instanceof ApiError && game.error.code === 'NO_ACTIVE_GAME') return <NoGameScreen />
    return (
      <div className="mx-auto mt-16 max-w-md px-4">
        <ErrorState error={game.error} onRetry={() => game.refetch()} />
      </div>
    )
  }
  if (game.data.status === 'BANKRUPT') return <BankruptcyScreen game={game.data} />
  // Выбранная точка; после сброса или демо её может не быть — тогда первая.
  const store = game.data.stores.find((s) => s.id === storeId) ?? game.data.stores[0]
  if (!store) return <ErrorState error={new Error('В партии нет точек')} />

  const context: ShopContext = {
    game: game.data,
    store,
    busy,
    lastResult,
    setLastResult,
    selectStore: setStoreId,
  }
  const automationLocked = !game.data.features.find((f) => f.code === 'AUTOMATION')?.available

  return (
    <div className="min-h-screen bg-slate-50">
      <ShopHeader game={game.data} store={store} busy={busy} onSelectStore={setStoreId} />
      <nav className="border-b border-slate-200 bg-white" aria-label="Разделы">
        <div className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4">
          {SECTIONS.map((section) => (
            <NavLink
              key={section.to}
              to={section.to}
              end={section.end}
              className={({ isActive }) =>
                cn(
                  'border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap',
                  isActive
                    ? 'border-indigo-600 text-indigo-700'
                    : 'border-transparent text-slate-600 hover:text-slate-900',
                )
              }
            >
              {section.label}
              {section.to === '/automation' && automationLocked && (
                <span className="ml-1" aria-label="закрыто">
                  🔒
                </span>
              )}
            </NavLink>
          ))}
        </div>
      </nav>
      {/* key: при смене точки страницы начинают с чистых фильтров */}
      <Outlet key={store.id} context={context} />
    </div>
  )
}
