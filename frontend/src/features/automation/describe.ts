import type { AutomationRule } from '../../api/types'

/** Цель запаса для «Довести запас»: ceil(ожидаемый спрос × дней) — как на бэкенде. */
export function coverTarget(expectedDemand: string | null | undefined, days: number): number | null {
  if (!expectedDemand) return null
  return Math.ceil(Number(expectedDemand) * days)
}

/** Правило словами: «Если «Вода» < 10 шт. → довести запас до спроса на 3 дн.». */
export function describeRule(rule: Pick<
  AutomationRule,
  'product_name' | 'threshold' | 'action' | 'order_qty' | 'cover_days'
>): string {
  const subject = rule.product_name ? `«${rule.product_name}»` : 'любого товара'
  const action =
    rule.action === 'FIXED_QTY'
      ? `заказать ${rule.order_qty} шт.`
      : `довести запас до спроса на ${rule.cover_days} дн.`
  return `Если остаток ${subject} < ${rule.threshold} шт. → ${action}`
}

export function moneyPolicy(rule: Pick<AutomationRule, 'on_insufficient_funds' | 'reserve_days'>): string {
  const policy =
    rule.on_insufficient_funds === 'PARTIAL' ? 'не хватает денег — на сколько хватит' : 'не хватает денег — не заказывать'
  return rule.reserve_days ? `${policy}; резерв на ${rule.reserve_days} дн. расходов` : policy
}
