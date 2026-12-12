import { useIsMutating } from '@tanstack/react-query'
import { useMemo, useState } from 'react'

import { ApiError } from '../api/client'
import { useGame, usePendingOrders, useStoreProducts } from '../api/queries'
import type { DaySummary, SimulationResult, StoreProduct } from '../api/types'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState, LoadingState } from '../components/ui/StateViews'
import { LockedFeatures } from '../features/progression/LockedFeatures'
import { ProgressionPanel } from '../features/progression/ProgressionPanel'
import { ActionsPanel } from '../features/shop/ActionsPanel'
import { AddProductDialog } from '../features/shop/AddProductDialog'
import { DaySummaryPanel } from '../features/shop/DaySummaryPanel'
import { BankruptcyScreen, NoGameScreen } from '../features/shop/GameOverScreens'
import { OrderDialog } from '../features/shop/OrderDialog'
import { PendingOrders } from '../features/shop/PendingOrders'
import { ProductsList } from '../features/shop/ProductsList'
import { SellDialog } from '../features/shop/SellDialog'
import { ShopHeader } from '../features/shop/ShopHeader'
import { SimulationPanel } from '../features/shop/SimulationPanel'

type LastResult = { kind: 'day'; summary: DaySummary } | { kind: 'simulation'; result: SimulationResult }

export function ShopPage() {
  const game = useGame()
  const store = game.data?.stores[0]
  const products = useStoreProducts(store?.id)
  const orders = usePendingOrders(store?.id)
  // Пока идёт любое действие, остальные кнопки заблокированы: нет двойных кликов и гонок.
  const busy = useIsMutating() > 0

  const [selling, setSelling] = useState<StoreProduct | null>(null)
  const [ordering, setOrdering] = useState<StoreProduct | null>(null)
  const [lastResult, setLastResult] = useState<LastResult | null>(null)
  const [addingProduct, setAddingProduct] = useState(false)

  const inTransit = useMemo(() => {
    const totals: Record<number, number> = {}
    for (const order of orders.data?.results ?? []) {
      for (const line of order.lines) totals[line.product] = (totals[line.product] ?? 0) + line.qty_requested
    }
    return totals
  }, [orders.data])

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
  if (!store) return <ErrorState error={new Error('В партии нет точек')} />

  return (
    <div className="min-h-screen bg-slate-50">
      <ShopHeader game={game.data} busy={busy} />

      <main className="mx-auto grid max-w-6xl gap-4 px-4 py-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card
            title="Товары и остатки"
            actions={
              <Button size="sm" variant="secondary" onClick={() => setAddingProduct(true)} disabled={busy}>
                + Добавить товар
              </Button>
            }
          >
            {products.isPending ? (
              <LoadingState />
            ) : products.isError ? (
              <ErrorState error={products.error} onRetry={() => products.refetch()} />
            ) : (
              <ProductsList
                items={products.data.results}
                inTransit={inTransit}
                busy={busy}
                onSell={setSelling}
                onOrder={setOrdering}
              />
            )}
          </Card>

          <Card title="Заявки в пути">
            {orders.isPending ? (
              <LoadingState />
            ) : orders.isError ? (
              <ErrorState error={orders.error} onRetry={() => orders.refetch()} />
            ) : (
              <PendingOrders orders={orders.data.results} busy={busy} />
            )}
          </Card>
        </div>

        {/* На узком экране действия и итоги — первыми: «Следующий день» под рукой без прокрутки. */}
        <div className="order-first space-y-4 lg:order-none">
          <ActionsPanel
            store={store}
            busy={busy}
            onDay={(summary) => setLastResult({ kind: 'day', summary })}
            onSimulation={(result) => setLastResult({ kind: 'simulation', result })}
          />
          {lastResult?.kind === 'day' && <DaySummaryPanel summary={lastResult.summary} />}
          {lastResult?.kind === 'simulation' && <SimulationPanel result={lastResult.result} />}
          <ProgressionPanel progression={game.data.progression} busy={busy} />
          <LockedFeatures features={game.data.features} />
        </div>
      </main>

      <SellDialog item={selling} onClose={() => setSelling(null)} />
      <AddProductDialog open={addingProduct} storeId={store.id} onClose={() => setAddingProduct(false)} />
      <OrderDialog
        item={ordering}
        inTransit={ordering ? (inTransit[ordering.product] ?? 0) : 0}
        onClose={() => setOrdering(null)}
      />
    </div>
  )
}
