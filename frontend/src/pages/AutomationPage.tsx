import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useRules, useStoreProducts } from '../api/queries'
import type { AutomationRule } from '../api/types'
import { useShopContext } from '../app/shop-context'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState, LoadingState } from '../components/ui/StateViews'
import { RuleFormDialog } from '../features/automation/RuleFormDialog'
import { RuleLog } from '../features/automation/RuleLog'
import { RulesList } from '../features/automation/RulesList'

/** Раздел «Автоматизация»: правила, форма, лог. В ларьке — под замком с пояснением. */
export function AutomationPage() {
  const { game, store, busy } = useShopContext()
  const feature = game.features.find((f) => f.code === 'AUTOMATION')
  const unlocked = Boolean(feature?.available)
  const rules = useRules(store.id, unlocked)
  const products = useStoreProducts(store.id)
  // null — диалог закрыт; 'new' — создание; правило — редактирование.
  const [editing, setEditing] = useState<AutomationRule | 'new' | null>(null)

  if (!unlocked) {
    return (
      <main className="mx-auto max-w-2xl px-4 py-10">
        <div className="rounded-xl bg-white p-8 text-center shadow-sm ring-1 ring-slate-200" data-testid="automation-locked">
          <p className="text-4xl" aria-hidden="true">
            🔒
          </p>
          <h1 className="mt-2 text-lg font-semibold text-slate-900">Автоматизация закрыта</h1>
          <p className="mt-2 text-sm text-slate-600">
            Автоправила закупки откроются на этапе «{feature?.available_from_label ?? 'Магазин'}». В
            ларьке товар заказывается вручную.
          </p>
          <p className="mt-1 text-sm text-slate-600">
            Правило вида «если воды меньше 10 шт. — довести запас до спроса на 3 дня» будет само
            создавать заявки по вечерам.
          </p>
          <Link to="/" className="mt-4 inline-block text-sm font-medium text-indigo-700 hover:underline">
            ← Условия расширения — в панели «Развитие» на экране магазина
          </Link>
        </div>
      </main>
    )
  }

  const productList = products.data?.results ?? []
  return (
    <main className="mx-auto grid max-w-6xl gap-4 px-4 py-4 lg:grid-cols-2">
      <Card
        title="Автоправила"
        actions={
          <Button size="sm" onClick={() => setEditing('new')} disabled={busy || products.isPending}>
            + Новое правило
          </Button>
        }
      >
        <p className="mb-3 text-xs text-slate-500">
          Проверяются каждый вечер после расходов, заявки приходят утром. Правило на товар
          перекрывает правило «все товары».
        </p>
        {rules.isPending ? (
          <LoadingState />
        ) : rules.isError ? (
          <ErrorState error={rules.error} onRetry={() => rules.refetch()} />
        ) : (
          <RulesList rules={rules.data.results} busy={busy} onEdit={setEditing} />
        )}
      </Card>

      <Card title="Лог срабатываний">
        <RuleLog storeId={store.id} rules={rules.data?.results ?? []} products={productList} />
      </Card>

      {editing !== null && (
        <RuleFormDialog
          open
          storeId={store.id}
          products={productList}
          rule={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </main>
  )
}
