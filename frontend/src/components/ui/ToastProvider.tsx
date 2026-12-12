import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react'

import { describeError } from '../../api/client'
import { cn } from '../../lib/cn'
import { ToastContext, type ToastApi, type ToastInput, type ToastKind } from './toast-context'

type Toast = ToastInput & { id: number }

const STYLES: Record<ToastKind, string> = {
  success: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  error: 'border-red-300 bg-red-50 text-red-900',
  info: 'border-slate-300 bg-white text-slate-900',
  warning: 'border-amber-300 bg-amber-50 text-amber-900',
}
const ICONS: Record<ToastKind, string> = { success: '✓', error: '✕', info: 'ℹ', warning: '!' }
const DURATION_MS: Record<ToastKind, number> = {
  success: 6000,
  info: 6000,
  warning: 9000,
  error: 10000,
}
const MAX_TOASTS = 5

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(1)

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((t) => t.id !== id))
  }, [])

  const show = useCallback(
    (toast: ToastInput) => {
      const id = nextId.current++
      setToasts((current) => [...current.slice(-(MAX_TOASTS - 1)), { ...toast, id }])
      window.setTimeout(() => dismiss(id), DURATION_MS[toast.kind])
    },
    [dismiss],
  )

  const api = useMemo<ToastApi>(
    () => ({
      show,
      error: (error: unknown) => {
        const { title, details, code } = describeError(error)
        show({ kind: 'error', title, lines: details, code })
      },
    }),
    [show],
  )

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-0 z-50 flex flex-col items-center gap-2 p-4 sm:items-end"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role={toast.kind === 'error' ? 'alert' : 'status'}
            className={cn(
              'pointer-events-auto w-full max-w-sm rounded-lg border p-3 text-sm shadow-lg',
              STYLES[toast.kind],
            )}
          >
            <div className="flex items-start gap-2">
              <span aria-hidden="true" className="mt-0.5 font-bold">
                {ICONS[toast.kind]}
              </span>
              <div className="min-w-0 flex-1">
                <p className="font-medium">{toast.title}</p>
                {toast.lines?.map((line) => (
                  <p key={line} className="mt-0.5 opacity-80">
                    {line}
                  </p>
                ))}
                {toast.code && <p className="mt-1 font-mono text-xs opacity-60">{toast.code}</p>}
              </div>
              <button
                type="button"
                onClick={() => dismiss(toast.id)}
                className="opacity-60 hover:opacity-100"
                aria-label="Закрыть уведомление"
              >
                ×
              </button>
            </div>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}
