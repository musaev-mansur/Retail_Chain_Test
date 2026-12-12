import { createContext, useContext } from 'react'

export type ToastKind = 'success' | 'error' | 'info' | 'warning'

export type ToastInput = {
  kind: ToastKind
  title: string
  /** Что изменилось: «Вода: остаток 30 → 27», «Касса 11 825 → 11 945». */
  lines?: string[]
  /** Машинный код ошибки — показывается мелко. */
  code?: string
}

export type ToastApi = {
  show: (toast: ToastInput) => void
  /** Ошибка API → тост с сообщением бэкенда (code + message). */
  error: (error: unknown) => void
}

export const ToastContext = createContext<ToastApi | null>(null)

export function useToast(): ToastApi {
  const api = useContext(ToastContext)
  if (!api) throw new Error('useToast вне ToastProvider')
  return api
}
