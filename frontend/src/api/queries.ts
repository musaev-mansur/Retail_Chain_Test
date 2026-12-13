import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, ApiError, request } from './client'
import type { RuleWrite } from './types'

export type RuleLogFilters = {
  store?: number
  rule?: number
  product?: number
  result?: 'ORDER_CREATED' | 'SKIPPED'
  day_from?: number
  day_to?: number
  page?: number
}

/** Ключи кэша. Любое действие с деньгами/остатками инвалидирует всё «игровое» состояние. */
export const queryKeys = {
  game: ['game'] as const,
  storeProducts: (storeId: number) => ['store-products', storeId] as const,
  pendingOrders: (storeId: number) => ['purchase-orders', 'CREATED', storeId] as const,
  assortmentOptions: (storeId: number) => ['assortment-options', storeId] as const,
  rules: ['rules'] as const,
  ruleLogs: (filters: RuleLogFilters) => ['rule-logs', filters] as const,
}
const GAME_STATE_PREFIXES = [
  ['game'],
  ['store-products'],
  ['purchase-orders'],
  ['assortment-options'],
  ['rules'],
  ['rule-logs'],
  ['forecasts'],
  ['adaptation-logs'],
  ['operations'],
  ['summary'],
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

export function useOpenStore() {
  return useGameMutation((sourceStore: number) =>
    request(api.POST('/api/stores/open/', { body: { source_store: sourceStore } })),
  )
}

export function useDemoChain() {
  return useGameMutation(() => request(api.POST('/api/game/demo-chain/')))
}

export function useUpgrade() {
  return useGameMutation(() => request(api.POST('/api/game/upgrade/')))
}

// --- Автоматизация ---------------------------------------------------------------------------

export function useRules(storeId: number, enabled: boolean) {
  return useQuery({
    queryKey: [...queryKeys.rules, storeId],
    queryFn: () =>
      request(api.GET('/api/rules/', { params: { query: { store: storeId, page_size: 100 } } })),
    enabled,
    retry: retryOnlyNetwork,
  })
}

export function useRuleLogs(filters: RuleLogFilters, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.ruleLogs(filters),
    queryFn: () =>
      request(api.GET('/api/rule-logs/', { params: { query: { ...filters, page_size: 20 } } })),
    enabled,
    placeholderData: (previous) => previous,
    retry: retryOnlyNetwork,
  })
}

export function useCreateRule() {
  return useGameMutation((body: RuleWrite) => request(api.POST('/api/rules/', { body })))
}

export type RuleUpdateVariables = { id: number; changes: Partial<RuleWrite> }
export function useUpdateRule() {
  return useGameMutation(({ id, changes }: RuleUpdateVariables) =>
    request(api.PATCH('/api/rules/{id}/', { params: { path: { id } }, body: changes })),
  )
}

// --- Адаптация -------------------------------------------------------------------------------

export function useForecasts(storeId: number) {
  return useQuery({
    queryKey: ['forecasts', storeId],
    queryFn: () =>
      request(api.GET('/api/forecasts/', { params: { query: { store: storeId, page_size: 200 } } })),
    retry: retryOnlyNetwork,
  })
}

export function useAdaptationLogs(page: number, storeId: number) {
  return useQuery({
    queryKey: ['adaptation-logs', storeId, page],
    queryFn: () =>
      request(
        api.GET('/api/adaptation-logs/', {
          params: { query: { page, forecast__store: storeId, page_size: 20 } },
        }),
      ),
    placeholderData: (previous) => previous,
    retry: retryOnlyNetwork,
  })
}

export function useResetAdaptation() {
  return useGameMutation(() => request(api.POST('/api/adaptation/reset/')))
}

// --- Журнал и отчёт ---------------------------------------------------------------------------

export type OperationFilters = {
  page: number
  search?: string
  type?: OperationType
  store?: number
  product?: number
  day_from?: number
  day_to?: number
}
export type OperationType =
  | 'CAPITAL_INIT'
  | 'SALE'
  | 'PURCHASE'
  | 'EXPENSE'
  | 'UPGRADE'
  | 'OWNER_WITHDRAWAL'
  | 'CASH_TRANSFER_OUT'
  | 'CASH_TRANSFER_IN'

export function useOperations(filters: OperationFilters) {
  const { type, ...rest } = filters
  return useQuery({
    queryKey: ['operations', filters],
    queryFn: () =>
      request(
        api.GET('/api/operations/', {
          params: { query: { ...rest, type: type ? [type] : undefined, page_size: 25 } },
        }),
      ),
    placeholderData: (previous) => previous,
    retry: retryOnlyNetwork,
  })
}

export type SummaryPeriod = { from_day?: number; to_day?: number; store?: number }
export function useSummary(period: SummaryPeriod) {
  return useQuery({
    queryKey: ['summary', period],
    queryFn: () => request(api.GET('/api/reports/summary/', { params: { query: period } })),
    retry: retryOnlyNetwork,
  })
}
