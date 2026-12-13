import { Link } from 'react-router-dom'

import type { FeatureState } from '../../api/types'
import { Card } from '../../components/ui/Card'
import { cn } from '../../lib/cn'

/** Разделы, которые уже есть в игре; остальные открытые функции появятся в следующих версиях. */
const FEATURE_ROUTES: Record<string, string> = { AUTOMATION: '/automation' }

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
                {!feature.available ? (
                  `Откроется на этапе «${feature.available_from_label}»`
                ) : FEATURE_ROUTES[feature.code] ? (
                  <Link to={FEATURE_ROUTES[feature.code]} className="text-indigo-700 hover:underline">
                    Открыто — перейти в раздел →
                  </Link>
                ) : (
                  'Открыто — кнопка «Открыть новую точку» в блоке «Сеть»'
                )}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
