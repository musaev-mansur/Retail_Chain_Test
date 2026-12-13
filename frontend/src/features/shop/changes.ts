import type { Operation } from '../../api/types'
import { formatMoney } from '../../lib/money'

type ChangeSource = { cash_before: string; cash_after: string; operations: readonly Operation[] }

/** Строки «что изменилось» для тоста: остатки по позициям и касса до/после. */
export function changeLines(result: ChangeSource): string[] {
  const lines = result.operations.flatMap((op) =>
    op.lines.map((line) => `${line.product_name}: остаток ${line.stock_before} → ${line.stock_after}`),
  )
  lines.push(`Касса: ${formatMoney(result.cash_before)} → ${formatMoney(result.cash_after)}`)
  return lines
}

export const EVENT_LABELS: Record<string, string> = {
  DELIVERED: 'Доставлено',
  REJECTED: 'Отклонено',
  SOLD_OUT: 'Закончился товар',
  CASH_WARNING: 'Мало денег',
  BANKRUPTCY: 'Банкротство',
  RULE_FIRED: 'Правило сработало',
  RULE_SKIPPED: 'Правило: без заказа',
  ADAPTATION: 'Адаптация',
}

export const EVENT_STYLES: Record<string, string> = {
  DELIVERED: 'bg-emerald-100 text-emerald-800',
  REJECTED: 'bg-red-100 text-red-800',
  SOLD_OUT: 'bg-amber-100 text-amber-800',
  CASH_WARNING: 'bg-amber-100 text-amber-800',
  BANKRUPTCY: 'bg-red-100 text-red-800',
  RULE_FIRED: 'bg-indigo-100 text-indigo-800',
  RULE_SKIPPED: 'bg-slate-100 text-slate-600',
}
