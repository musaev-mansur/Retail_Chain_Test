import { useMemo, useState } from 'react'

import { usePendingOrders, useStoreProducts } from '../api/queries'
import type { StoreProduct } from '../api/types'
import { useShopContext } from '../app/shop-context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState, LoadingState } from '../components/ui/StateViews'
import { LockedFeatures } from '../features/progression/LockedFeatures'
import { NetworkPanel } from '../features/progression/NetworkPanel'
import { ProgressionPanel } from '../features/progression/ProgressionPanel'
import { ActionsPanel } from '../features/shop/ActionsPanel'
import { AddProductDialog } from '../features/shop/AddProductDialog'
import { DaySummaryPanel } from '../features/shop/DaySummaryPanel'
import { StoreScene } from '../features/shop/StoreScene'
import { OrderDialog } from '../features/shop/OrderDialog'
import { PendingOrders } from '../features/shop/PendingOrders'
import { ProductsList } from '../features/shop/ProductsList'
import { SellDialog } from '../features/shop/SellDialog'
import { SimulationPanel } from '../features/shop/SimulationPanel'

export function ShopPage() {
  const { game, store, busy, lastResult, setLastResult, selectStore } = useShopContext()
  const products = useStoreProducts(store.id)
  const orders = usePendingOrders(store.id)

  const [selling, setSelling] = useState<StoreProduct | null>(null)
  const [ordering, setOrdering] = useState<StoreProduct | null>(null)
  const [addingProduct, setAddingProduct] = useState(false)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [lowOnly, setLowOnly] = useState(false)

  // Поиск и фильтр — на клиенте: все товары точки (до 15) уже загружены одним запросом.
  const allItems = products.data?.results ?? []
  const categories = [...new Set(allItems.map((p) => p.category))].sort()
  const visibleItems = allItems.filter(
    (p) =>
      p.product_name.toLowerCase().includes(search.trim().toLowerCase()) &&
      (!category || p.category === category) &&
      (!lowOnly || p.stock * 4 < p.capacity),
  )

  const inTransit = useMemo(() => {
    const totals: Record<number, number> = {}
    for (const order of orders.data?.results ?? []) {
      for (const line of order.lines) totals[line.product] = (totals[line.product] ?? 0) + line.qty_requested
    }
    return totals
  }, [orders.data])

  return (
    <>
      <main className="mx-auto grid max-w-6xl gap-4 px-4 py-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <StoreScene
            stage={game.stage}
            storeName={store.name}
            summary={lastResult?.kind === 'day' ? lastResult.summary : null}
            networkWide={game.stores.length > 1}
          />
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
              <>
                <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Поиск товара"
                    aria-label="Поиск товара"
                    className="min-w-40 flex-1 rounded-lg border border-slate-300 px-2 py-1.5"
                    data-testid="product-search"
                  />
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    aria-label="Категория"
                    className="rounded-lg border border-slate-300 px-2 py-1.5"
                  >
                    <option value="">Все категории</option>
                    {categories.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  <label className="flex items-center gap-1.5">
                    <input
                      type="checkbox"
                      checked={lowOnly}
                      onChange={(e) => setLowOnly(e.target.checked)}
                      data-testid="low-stock-filter"
                    />
                    мало на складе
                  </label>
                </div>
                <ProductsList
                  items={visibleItems}
                  inTransit={inTransit}
                  busy={busy}
                  onSell={setSelling}
                  onOrder={setOrdering}
                />
              </>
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
          <ProgressionPanel progression={game.progression} busy={busy} />
          <NetworkPanel game={game} store={store} busy={busy} onOpened={selectStore} />
          <LockedFeatures features={game.features} />
        </div>
      </main>

      <SellDialog item={selling} onClose={() => setSelling(null)} />
      <AddProductDialog open={addingProduct} storeId={store.id} onClose={() => setAddingProduct(false)} />
      <OrderDialog
        item={ordering}
        inTransit={ordering ? (inTransit[ordering.product] ?? 0) : 0}
        onClose={() => setOrdering(null)}
      />
    </>
  )
}
