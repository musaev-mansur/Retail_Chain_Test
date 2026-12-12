import createClient from 'openapi-fetch'

import type { paths } from './schema'

/** Типизированный клиент: пути, параметры и ответы берутся из schema.d.ts (npm run gen:api). */
export const api = createClient<paths>({ baseUrl: '' })

/** Ошибка API в едином формате бэкенда: {code, message, details}. status 0 — нет связи. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }

  get isNetwork(): boolean {
    return this.status === 0
  }
}

type FetchResult<T> = { data?: T; error?: unknown; response: Response }

/** Выполнить запрос openapi-fetch и вернуть data, либо бросить ApiError. */
export async function request<T>(call: Promise<FetchResult<T>>): Promise<T> {
  let result: FetchResult<T>
  try {
    result = await call
  } catch {
    throw new ApiError(
      0,
      'NETWORK_ERROR',
      'Нет связи с сервером. Проверьте, что backend запущен (docker compose up -d).',
    )
  }
  if (result.error !== undefined || !result.response.ok) {
    throw toApiError(result.response.status, result.error)
  }
  return result.data as T
}

function toApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === 'object' && 'code' in body && 'message' in body) {
    const { code, message, details } = body as { code: unknown; message: unknown; details?: unknown }
    return new ApiError(
      status,
      String(code),
      String(message),
      details && typeof details === 'object' ? (details as Record<string, unknown>) : {},
    )
  }
  if (status >= 500) {
    return new ApiError(status, 'SERVER_ERROR', 'Ошибка сервера. Попробуйте ещё раз.')
  }
  return new ApiError(status, 'UNKNOWN_ERROR', `Запрос завершился с ошибкой ${status}`)
}

/** Текст для тоста: сообщение бэкенда + первые подробности валидации. */
export function describeError(error: unknown): { title: string; details: string[]; code?: string } {
  if (!(error instanceof ApiError)) {
    return { title: 'Неожиданная ошибка', details: [String(error)] }
  }
  const details: string[] = []
  if (error.code === 'VALIDATION_ERROR') {
    for (const [field, value] of Object.entries(error.details)) {
      const text = Array.isArray(value) ? value.map(String).join(' ') : JSON.stringify(value)
      details.push(`${field}: ${text}`)
    }
  }
  return { title: error.message, details: details.slice(0, 3), code: error.code }
}
