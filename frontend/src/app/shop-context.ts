import { useOutletContext } from 'react-router-dom'

import type { DaySummary, Game, SimulationResult, Store } from '../api/types'

export type LastResult =
  | { kind: 'day'; summary: DaySummary }
  | { kind: 'simulation'; result: SimulationResult }

/** То, что каркас приложения передаёт страницам: партия, точка, «идёт действие», итог дня. */
export type ShopContext = {
  game: Game
  store: Store
  /** Пока идёт любое действие, кнопки заблокированы: нет двойных кликов и гонок. */
  busy: boolean
  lastResult: LastResult | null
  setLastResult: (result: LastResult | null) => void
  /** Переключить выбранную точку сети. */
  selectStore: (storeId: number) => void
}

export function useShopContext(): ShopContext {
  return useOutletContext<ShopContext>()
}
