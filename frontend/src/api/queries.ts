import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, ApiError, request } from './client'

/** Ключи кэша. Любое действие с деньгами/остатками инвалидирует всё «игровое» состояние. */
export const queryKeys = {
  game: ['game'] as const,
  storeProducts: (storeId: number) => ['store-products', storeId] as const,
  pendingOrders: (storeId: number) => ['purchase-orders', 'CREATED', storeId] as const,
  assortmentOptions: (storeId: number) => ['assortment-options', storeId] as const,
}
const GAME_STATE_PREFIXES = [
  ['game'],
  ['store-products'],
  ['purchase-orders'],
  ['assortment-options'],
]

function retryOnlyNetwork(failureCount: number, error: unknown): boolean {
  return error instanceof ApiError && error.isNetwork && failureCount < 2
}

// --- Запросы --------------------------------------------------------------------------------

export function useGame() {
  return useQuery({
    queryKey: queryKeys.game,
    queryFn: () => request(api.GET('/api/game/')),
    retry: retryOnlyNetwork,
  })
}

export function useStoreProducts(storeId: number | undefined) {
  return useQuery({
    queryKey: queryKeys.storeProducts(storeId ?? 0),
    queryFn: () =>
      request(
        api.GET('/api/store-products/', {
          params: { query: { store: storeId, is_active: true, page_size: 200 } },
        }),
      ),
    enabled: storeId !== undefined,
    retry: retryOnlyNetwork,
  })
}

export function usePendingOrders(storeId: number | undefined) {
  return useQuery({
    queryKey: queryKeys.pendingOrders(storeId ?? 0),
    queryFn: () =>
      request(
        api.GET('/api/purchase-orders/', {
          params: { query: { store: storeId, status: 'CREATED', page_size: 100 } },
        }),
      ),
    enabled: storeId !== undefined,
    retry: retryOnlyNetwork,
  })
}

export function useAssortmentOptions(storeId: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.assortmentOptions(storeId),
    queryFn: () =>
      request(
        api.GET('/api/stores/{id}/assortment-options/', { params: { path: { id: storeId } } }),
      ),
    enabled,
    retry: retryOnlyNetwork,
  })
}

// --- Действия -------------------------------------------------------------------------------

/** Мутация, после которой (успех или отказ — например, REJECTED) перечитывается состояние игры. */
function useGameMutation<TVariables, TData>(fn: (variables: TVariables) => Promise<TData>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all(
        GAME_STATE_PREFIXES.map((queryKey) => queryClient.invalidateQueries({ queryKey })),
      ),
  })
}

export type SaleVariables = { store: number; product: number; qty: number }
export function useSell() {
  return useGameMutation(({ store, product, qty }: SaleVariables) =>
    request(api.POST('/api/sales/', { body: { store, items: [{ product, qty }] } })),
  )
}

export type OrderVariables = { store: number; product: number; qty: number }
export function useCreateOrder() {
  return useGameMutation(({ store, product, qty }: OrderVariables) =>
    request(api.POST('/api/purchase-orders/', { body: { store, items: [{ product, qty }] } })),
  )
}

export function useAcceptOrder() {
  return useGameMutation((orderId: number) =>
    request(api.POST('/api/purchase-orders/{id}/accept/', { params: { path: { id: orderId } } })),
  )
}

export type WithdrawVariables = { store: number; amount: string }
export function useWithdraw() {
  return useGameMutation(({ store, amount }: WithdrawVariables) =>
    request(api.POST('/api/withdrawals/', { body: { store, amount } })),
  )
}

export type PriceVariables = { id: number; salePrice: string }
export function useUpdatePrice() {
  return useGameMutation(({ id, salePrice }: PriceVariables) =>
    request(
      api.PATCH('/api/store-products/{id}/', {
        params: { path: { id } },
        body: { sale_price: salePrice },
      }),
    ),
  )
}

export function useNextDay() {
  return useGameMutation(() => request(api.POST('/api/game/next-day/')))
}

export function useSimulate() {
  return useGameMutation((days: number) =>
    request(api.POST('/api/game/simulate/', { body: { days } })),
  )
}

export function useResetGame() {
  return useGameMutation(() => request(api.POST('/api/game/reset/', { body: { confirm: true } })))
}

/** Сверка — GET, но запускается кнопкой, поэтому оформлена как мутация (без кэша). */
export function useReconcile() {
  return useMutation({ mutationFn: () => request(api.GET('/api/reconcile/')) })
}

export type AddProductVariables = { store: number; product: number }
export function useAddProduct() {
  return useGameMutation(({ store, product }: AddProductVariables) =>
    request(api.POST('/api/store-products/', { body: { store, product } })),
  )
}

export function useUpgrade() {
  return useGameMutation(() => request(api.POST('/api/game/upgrade/')))
}
