import { useState, type FormEvent } from 'react'

import { useCreateRule, useUpdateRule } from '../../api/queries'
import type { AutomationRule, RuleWrite, StoreProduct } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Dialog } from '../../components/ui/Dialog'
import { useToast } from '../../components/ui/toast-context'
import { coverTarget, describeRule } from './describe'

type Props = {
  open: boolean
  storeId: number
  products: readonly StoreProduct[]
  /** null — создание нового правила. */
  rule: AutomationRule | null
  onClose: () => void
}

type FormState = {
  product: string // '' — все товары
  threshold: string
  action: 'FIXED_QTY' | 'UP_TO_COVER'
  orderQty: string
  coverDays: string
  policy: 'REJECT' | 'PARTIAL'
  reserveEnabled: boolean
  reserveDays: string
}

function initialState(rule: AutomationRule | null): FormState {
  return {
    product: rule?.product ? String(rule.product) : '',
    threshold: String(rule?.threshold ?? 10),
    action: rule?.action ?? 'UP_TO_COVER',
    orderQty: String(rule?.order_qty ?? 20),
    coverDays: String(rule?.cover_days ?? 3),
    policy: rule?.on_insufficient_funds ?? 'REJECT',
    reserveEnabled: Boolean(rule?.reserve_days),
    reserveDays: String(rule?.reserve_days ?? 2),
  }
}

const positive = (value: string) => {
  const n = Number.parseInt(value, 10)
  return Number.isInteger(n) && n >= 1 ? n : null
}

const inputClass = 'w-24 rounded-lg border border-slate-300 px-3 py-1.5 tabular-nums'

/** Создание и изменение правила с живым примером и предупреждением «цель ниже порога». */
export function RuleFormDialog({ open, storeId, products, rule, onClose }: Props) {
  const [form, setForm] = useState<FormState>(() => initialState(rule))
  const create = useCreateRule()
  const update = useUpdateRule()
  const toast = useToast()
  const pending = create.isPending || update.isPending
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const threshold = positive(form.threshold)
  const orderQty = positive(form.orderQty)
  const coverDays = positive(form.coverDays)
  const reserveDays = positive(form.reserveDays)
  const selected = products.find((p) => String(p.product) === form.product) ?? null
  const valid =
    threshold !== null &&
    (form.action === 'FIXED_QTY' ? orderQty !== null : coverDays !== null) &&
    (!form.reserveEnabled || reserveDays !== null)

  // Живой пример: для одного товара — цель запаса; для «всех» — какие товары правило не закажет.
  const covered = selected ? [selected] : products
  const targets = covered.map((p) => ({
    product: p,
    target: form.action === 'UP_TO_COVER' && coverDays ? coverTarget(p.expected_demand, coverDays) : null,
  }))
  const belowThreshold = targets.filter((t) => t.target !== null && threshold !== null && t.target <= threshold)
  const example =
    threshold === null
      ? ''
      : describeRule({
          product_name: selected?.product_name ?? null,
          threshold,
          action: form.action,
          order_qty: orderQty,
          cover_days: coverDays,
        }) +
        (selected && targets[0]?.target !== null && targets[0]?.target !== undefined
          ? ` (~${targets[0].target} шт.: спрос ~${selected.expected_demand}/день)`
          : '')

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!valid || threshold === null) return
    const fields: Omit<RuleWrite, 'store'> = {
      product: form.product ? Number(form.product) : null,
      threshold,
      action: form.action,
      order_qty: form.action === 'FIXED_QTY' ? orderQty : null,
      cover_days: form.action === 'UP_TO_COVER' ? coverDays : null,
      on_insufficient_funds: form.policy,
      reserve_days: form.reserveEnabled ? reserveDays : null,
    }
    const done = (saved: AutomationRule) => {
      toast.show({
        kind: 'success',
        title: `${rule ? 'Правило изменено' : 'Правило создано'}: #${saved.id}`,
        lines: [describeRule(saved), 'Проверяется каждый вечер; заявка приходит утром'],
      })
      onClose()
    }
    if (rule) {
      update.mutate({ id: rule.id, changes: fields }, { onSuccess: done, onError: toast.error })
    } else {
      create.mutate({ store: storeId, ...fields }, { onSuccess: done, onError: toast.error })
    }
  }

  return (
    <Dialog
      open={open}
      title={rule ? `Правило #${rule.id}` : 'Новое автоправило'}
      onClose={pending ? () => undefined : onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={pending}>
            Отмена
          </Button>
          <Button type="submit" form="rule-form" loading={pending} disabled={!valid}>
            {rule ? 'Сохранить' : 'Создать'}
          </Button>
        </>
      }
    >
      <form id="rule-form" onSubmit={submit} className="space-y-3">
        <label className="block">
          <span className="mb-1 block text-slate-600">Товар</span>
          <select
            value={form.product}
            onChange={(e) => set('product', e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5"
            data-testid="rule-product"
          >
            <option value="">Все товары точки (одна заявка — одна доставка)</option>
            {products.map((p) => (
              <option key={p.id} value={p.product}>
                {p.product_name}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2">
          <span className="text-slate-600">Если остаток (с учётом товара в пути) меньше</span>
          <input
            type="number"
            min={1}
            value={form.threshold}
            onChange={(e) => set('threshold', e.target.value)}
            className={inputClass}
            data-testid="rule-threshold"
          />
          <span className="text-slate-600">шт.</span>
        </label>

        <fieldset className="space-y-2">
          <legend className="mb-1 text-slate-600">то</legend>
          <label className="flex items-center gap-2">
            <input
              type="radio"
              checked={form.action === 'UP_TO_COVER'}
              onChange={() => set('action', 'UP_TO_COVER')}
            />
            довести запас до спроса на
            <input
              type="number"
              min={1}
              value={form.coverDays}
              onChange={(e) => set('coverDays', e.target.value)}
              disabled={form.action !== 'UP_TO_COVER'}
              className={inputClass}
              data-testid="rule-cover-days"
            />
            дн.
          </label>
          <label className="flex items-center gap-2">
            <input
              type="radio"
              checked={form.action === 'FIXED_QTY'}
              onChange={() => set('action', 'FIXED_QTY')}
            />
            заказать
            <input
              type="number"
              min={1}
              value={form.orderQty}
              onChange={(e) => set('orderQty', e.target.value)}
              disabled={form.action !== 'FIXED_QTY'}
              className={inputClass}
            />
            шт.
          </label>
        </fieldset>

        <label className="block">
          <span className="mb-1 block text-slate-600">Если денег не хватает</span>
          <select
            value={form.policy}
            onChange={(e) => set('policy', e.target.value as FormState['policy'])}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5"
          >
            <option value="REJECT">не заказывать</option>
            <option value="PARTIAL">закупить на сколько хватает</option>
          </select>
        </label>

        <label className="flex flex-wrap items-center gap-2">
          <input
            type="checkbox"
            checked={form.reserveEnabled}
            onChange={(e) => set('reserveEnabled', e.target.checked)}
          />
          не тратить резерв на аренду и зарплату на
          <input
            type="number"
            min={1}
            value={form.reserveDays}
            onChange={(e) => set('reserveDays', e.target.value)}
            disabled={!form.reserveEnabled}
            className={inputClass}
          />
          дн.
        </label>

        {example && (
          <p className="rounded-lg bg-indigo-50 p-2 text-indigo-900" data-testid="rule-example">
            {example}
          </p>
        )}
        {belowThreshold.length > 0 && (
          <p className="rounded-lg bg-amber-50 p-2 text-amber-900" data-testid="rule-warning">
            ⚠ Цель ниже порога — правило ничего не закажет:{' '}
            {belowThreshold.map((t) => `${t.product.product_name} (цель ~${t.target} шт.)`).join(', ')}.
            Увеличьте дни запаса или снизьте порог.
          </p>
        )}
        <p className="text-xs text-slate-500">
          Доставка оплачивается за каждую заявку. Правило «все товары» собирает все товары в одну
          заявку — дешевле, чем отдельные правила на каждый товар.
        </p>
      </form>
    </Dialog>
  )
}
