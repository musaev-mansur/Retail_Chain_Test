import { useUpdateRule } from '../../api/queries'
import type { AutomationRule } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/StateViews'
import { Switch } from '../../components/ui/Switch'
import { useToast } from '../../components/ui/toast-context'
import { cn } from '../../lib/cn'
import { describeRule, moneyPolicy } from './describe'

type Props = {
  rules: readonly AutomationRule[]
  busy: boolean
  onEdit: (rule: AutomationRule) => void
}

/** Список правил: товар, условие, действие, вкл/выкл, сколько раз сработало. */
export function RulesList({ rules, busy, onEdit }: Props) {
  const update = useUpdateRule()
  const toast = useToast()

  if (rules.length === 0) {
    return (
      <EmptyState
        title="Правил пока нет"
        hint="Создайте правило — и магазин будет сам дозаказывать товар по вечерам."
      />
    )
  }

  const toggle = (rule: AutomationRule, active: boolean) =>
    update.mutate(
      { id: rule.id, changes: { is_active: active } },
      {
        onSuccess: () =>
          toast.show({
            kind: 'success',
            title: `Правило #${rule.id} ${active ? 'включено' : 'выключено'}`,
          }),
        onError: toast.error,
      },
    )

  return (
    <ul className="space-y-2">
      {rules.map((rule) => (
        <li
          key={rule.id}
          data-testid={`rule-${rule.id}`}
          className={cn(
            'flex flex-wrap items-center gap-3 rounded-lg p-3 ring-1',
            rule.is_active ? 'ring-slate-200' : 'bg-slate-50 text-slate-500 ring-slate-200',
          )}
        >
          <Switch
            checked={rule.is_active}
            onChange={(active) => toggle(rule, active)}
            label={`Правило #${rule.id} ${rule.is_active ? 'включено' : 'выключено'}`}
            disabled={busy}
          />
          <div className="min-w-0 flex-1 text-sm">
            <p className={cn('font-medium', rule.is_active && 'text-slate-900')}>
              #{rule.id} · {rule.product_name ?? 'Все товары'}
            </p>
            <p>{describeRule(rule)}</p>
            <p className="text-xs text-slate-500">{moneyPolicy(rule)}</p>
          </div>
          <div className="text-right text-xs text-slate-500">
            <p>
              сработало: <span className="font-medium text-slate-800">{rule.fired_count}</span>
            </p>
            {rule.last_fired_day && <p>последний раз — день {rule.last_fired_day}</p>}
          </div>
          <Button size="sm" variant="secondary" onClick={() => onEdit(rule)} disabled={busy}>
            Изменить
          </Button>
        </li>
      ))}
    </ul>
  )
}
