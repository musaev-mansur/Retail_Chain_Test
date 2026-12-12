import type { ReactNode } from 'react'

import { describeError } from '../../api/client'
import { Button } from './Button'
import { Spinner } from './Spinner'

export function LoadingState({ label = 'Загрузка…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
      <Spinner /> {label}
    </div>
  )
}

export function EmptyState({ title, hint }: { title: string; hint?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 px-4 py-6 text-center text-sm">
      <p className="font-medium text-slate-700">{title}</p>
      {hint && <p className="mt-1 text-slate-500">{hint}</p>}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { title, code } = describeError(error)
  return (
    <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-6 text-center">
      <p className="font-medium text-red-900">{title}</p>
      {code && <p className="mt-1 font-mono text-xs text-red-700">{code}</p>}
      {onRetry && (
        <Button variant="secondary" size="sm" className="mt-3" onClick={onRetry}>
          Повторить
        </Button>
      )}
    </div>
  )
}
