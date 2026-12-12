// Генерация TS-типов API из OpenAPI-схемы бэкенда (drf-spectacular).
// Запуск: npm run gen:api — бэкенд должен быть запущен.
//   с хоста:              http://localhost:8000/api/schema/ (по умолчанию)
//   в контейнере frontend: API_SCHEMA_URL=http://backend:8000/api/schema/ (задано в docker-compose)
// Результат src/api/schema.d.ts коммитится: сборка не зависит от запущенного бэкенда,
// а расхождение контракта ловит tsc.
import { mkdirSync, writeFileSync } from 'node:fs'
import openapiTS, { astToString } from 'openapi-typescript'

const url = process.env.API_SCHEMA_URL ?? 'http://localhost:8000/api/schema/'
const output = new URL('../src/api/schema.d.ts', import.meta.url)

try {
  // defaultNonNullable: false — поле с default в запросе остаётся необязательным (как в схеме).
  const ast = await openapiTS(new URL(url), { defaultNonNullable: false })
  const banner =
    '/**\n * СГЕНЕРИРОВАНО `npm run gen:api` из OpenAPI-схемы бэкенда. Не редактировать вручную.\n */\n\n'
  mkdirSync(new URL('.', output), { recursive: true })
  writeFileSync(output, banner + astToString(ast))
  console.log(`Типы API обновлены из ${url} → src/api/schema.d.ts`)
} catch (error) {
  console.error(`Не удалось получить схему ${url}. Запущен ли бэкенд? (docker compose up -d)`)
  console.error(error instanceof Error ? error.message : error)
  process.exit(1)
}
