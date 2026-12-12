# От ларька до торговой сети

Экономическая игра-симулятор розничной сети. Тестовое задание (Full-stack, упор на backend).

> README дополняется по мере реализации фаз. Полная версия — в финальной фазе.

## Стек

- Backend: Python 3.12, Django 5.2, DRF, django-filter, drf-spectacular
- БД: PostgreSQL 16
- Frontend: React 18 + Vite + TypeScript + Tailwind CSS
- Тесты: pytest + pytest-django; линтеры: ruff, eslint

## Запуск

Нужен Docker с Compose v2.

```bash
cp .env.example .env
docker compose up --build
```

| Сервис   | Адрес                            |
|----------|----------------------------------|
| Frontend | http://localhost:5173            |
| API      | http://localhost:8000/api/       |
| Swagger  | http://localhost:8000/api/docs/  |
| Health   | http://localhost:8000/api/health/|

Миграции применяются автоматически при старте backend. Данные PostgreSQL хранятся
в volume `pgdata` и переживают перезапуск контейнеров (`docker compose down -v` удалит их).

## Проверки

```bash
docker compose exec backend pytest
docker compose exec backend ruff check .
docker compose exec backend ruff format --check .
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```
