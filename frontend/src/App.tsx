import { useEffect, useState } from 'react'

type Health =
  | { state: 'loading' }
  | { state: 'ok'; db: string }
  | { state: 'error'; message: string }

// Заглушка фазы 0: проверяем, что фронтенд видит API через прокси.
export default function App() {
  const [health, setHealth] = useState<Health>({ state: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health/', { signal: controller.signal })
      .then(async (res) => {
        // Пустое/не-JSON тело бывает, когда прокси не достучался до backend (ещё стартует).
        const body = (await res.json().catch(() => null)) as { status: string; db: string } | null
        if (!res.ok || body === null) {
          throw new Error(`HTTP ${res.status}${body ? `, БД: ${body.db}` : ' — backend не отвечает'}`)
        }
        setHealth({ state: 'ok', db: body.db })
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        setHealth({ state: 'error', message: err instanceof Error ? err.message : String(err) })
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow">
        <h1 className="text-xl font-semibold text-slate-800">От ларька до торговой сети</h1>
        <p className="mt-1 text-sm text-slate-500">Каркас приложения (фаза 0)</p>
        <div className="mt-4 text-sm">
          {health.state === 'loading' && <span className="text-slate-500">Проверяем API…</span>}
          {health.state === 'ok' && (
            <span className="text-emerald-700">API: ok, база данных: {health.db}</span>
          )}
          {health.state === 'error' && (
            <span className="text-red-700">API недоступно: {health.message}</span>
          )}
        </div>
      </div>
    </main>
  )
}
