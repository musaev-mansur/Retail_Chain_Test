import type { FeatureState } from '../../api/types'
import { Card } from '../../components/ui/Card'
import { cn } from '../../lib/cn'

/** Функции по этапам: закрытые — с замком и пояснением, на каком этапе откроются. */
export function LockedFeatures({ features }: { features: readonly FeatureState[] }) {
  return (
    <Card title="Возможности">
      <ul className="space-y-2">
        {features.map((feature) => (
          <li
            key={feature.code}
            data-testid={`feature-${feature.code}`}
            className={cn(
              'flex items-start gap-2 rounded-lg p-2 text-sm ring-1',
              feature.available ? 'ring-emerald-200' : 'bg-slate-50 text-slate-500 ring-slate-200',
            )}
          >
            <span aria-hidden="true">{feature.available ? '✓' : '🔒'}</span>
            <div>
              <p className={feature.available ? 'font-medium text-slate-900' : 'font-medium'}>
                {feature.label}
              </p>
              <p className="text-xs">
                {feature.available
                  ? 'Открыто — раздел появится в следующей версии игры'
                  : `Откроется на этапе «${feature.available_from_label}»`}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
