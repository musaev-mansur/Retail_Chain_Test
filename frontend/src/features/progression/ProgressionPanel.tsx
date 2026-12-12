import { useState } from 'react'

import { useUpgrade } from '../../api/queries'
import type { Progression, Requirement } from '../../api/types'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Card'
import { Dialog } from '../../components/ui/Dialog'
import { ProgressBar } from '../../components/ui/ProgressBar'
import { useToast } from '../../components/ui/toast-context'
import { cn } from '../../lib/cn'
import { formatMoney, toKopecks } from '../../lib/money'
import { STAGE_THEME } from '../../lib/stage'

function formatValue(requirement: Requirement, value: string): string {
  return requirement.unit === 'money' ? formatMoney(value) : `${value} дн.`
}

function RequirementRow({ requirement }: { requirement: Requirement }) {
  const isProfit = requirement.code === 'PROFIT_WINDOW'
  return (
    <li data-testid={`requirement-${requirement.code}`}>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="text-slate-700">
          {requirement.met ? '✓ ' : ''}
          {requirement.label}
        </span>
        {!isProfit && (
          <span className="text-slate-500 tabular-nums">
            {formatValue(requirement, requirement.current)} / {formatValue(requirement, requirement.required)}
          </span>
        )}
      </div>
      <ProgressBar
        value={requirement.met ? 100 : requirement.percent}
        max={100}
        label={requirement.label}
        tone="progress"
        className="mt-1"
      />
      <p className={cn('mt-0.5 text-xs', requirement.met ? 'text-emerald-700' : 'text-slate-500')}>
        {requirement.hint}
      </p>
    </li>
  )
}

const UPGRADE_LABEL: Record<string, string> = {
  SHOP: 'Расширить до магазина',
  CHAIN: 'Открыть этап «Сеть»',
}

/** Панель «Развитие»: этап, условия перехода с прогрессом, что откроется, кнопка расширения. */
export function ProgressionPanel({ progression, busy }: { progression: Progression; busy: boolean }) {
  const upgrade = useUpgrade()
  const toast = useToast()
  const [confirming, setConfirming] = useState(false)
  const theme = STAGE_THEME[progression.stage as keyof typeof STAGE_THEME]
  const next = progression.next_stage
  const unmet = progression.requirements.filter((r) => !r.met)
  const hasCost = toKopecks(progression.upgrade_cost) > 0n

  const runUpgrade = () =>
    upgrade.mutate(undefined, {
      onSuccess: (result) => {
        setConfirming(false)
        const lines = [`Новый этап: «${result.game.stage_display}»`]
        if (result.operations.length > 0) {
          lines.push(`Касса: ${formatMoney(result.cash_before)} → ${formatMoney(result.cash_after)}`)
          lines.push('Это инвестиция: результат за период не уменьшился')
        }
        toast.show({ kind: 'success', title: result.message, lines })
      },
      onError: (error) => {
        setConfirming(false)
        toast.error(error)
      },
    })

  return (
    <Card
      title="Развитие"
      actions={
        <span className={cn('rounded-full px-2 py-0.5 text-xs ring-1', theme.badge)}>
          {theme.icon} {progression.stage_label}
        </span>
      }
    >
      {progression.is_max || !next ? (
        <p className="text-sm text-slate-700">
          Достигнут последний этап — «{progression.stage_label}». Открытие новых точек — в следующих
          версиях.
        </p>
      ) : (
        <div className="space-y-4">
          <div>
            <h3 className="mb-2 text-sm font-medium text-slate-900">
              Условия перехода на этап «{progression.next_stage_label}»
            </h3>
            <ul className="space-y-3">
              {progression.requirements.map((r) => (
                <RequirementRow key={r.code} requirement={r} />
              ))}
            </ul>
          </div>

          <div>
            <h3 className="mb-1 text-sm font-medium text-slate-900">Что откроется</h3>
            <ul className="list-disc space-y-0.5 pl-5 text-sm text-slate-600">
              {progression.unlocks.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>

          <div>
            <Button
              className="w-full"
              onClick={() => setConfirming(true)}
              disabled={busy || !progression.all_met}
              data-testid="upgrade-button"
            >
              {UPGRADE_LABEL[next] ?? 'Перейти на следующий этап'}
              {hasCost && ` · ${formatMoney(progression.upgrade_cost)}`}
            </Button>
            {!progression.all_met && (
              <p className="mt-1 text-xs text-slate-500" data-testid="upgrade-hint">
                Не хватает: {unmet.map((r) => `${r.label.toLowerCase()} — ${r.hint}`).join('; ')}
              </p>
            )}
          </div>
        </div>
      )}

      <Dialog
        open={confirming}
        title={UPGRADE_LABEL[next ?? ''] ?? 'Переход на следующий этап'}
        onClose={() => !upgrade.isPending && setConfirming(false)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirming(false)} disabled={upgrade.isPending}>
              Отмена
            </Button>
            <Button onClick={runUpgrade} loading={upgrade.isPending}>
              Подтвердить
            </Button>
          </>
        }
      >
        <div className="space-y-2">
          {hasCost ? (
            <p>
              Из кассы будет списано <strong>{formatMoney(progression.upgrade_cost)}</strong> — это
              инвестиция (операция UPGRADE): в результат за период она не входит.
            </p>
          ) : (
            <p>Переход бесплатный: плата будет при открытии новой точки.</p>
          )}
          <ul className="list-disc space-y-0.5 pl-5 text-slate-600">
            {progression.unlocks.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </Dialog>
    </Card>
  )
}
