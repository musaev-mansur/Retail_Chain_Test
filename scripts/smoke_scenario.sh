#!/usr/bin/env bash
# Быстрая проверка учёта через REST API (сценарий ручной проверки, шаги 1–19).
#
# ВНИМАНИЕ: шаги 1, 14 и 16 начинают НОВУЮ ПАРТИЮ (POST /api/game/reset/). Текущая партия уходит в архив
# (is_active=false) — её данные не удаляются, но играть в ней дальше будет нельзя.
#
# Запуск (backend должен быть запущен: docker compose up -d):
#   bash scripts/smoke_scenario.sh                  # Linux / macOS / WSL / Git Bash на Windows
#   API_URL=http://host:8000/api bash scripts/smoke_scenario.sh
#
# Нужны: bash, curl, python 3 (только для разбора JSON, без сторонних пакетов).
# Код выхода: 0 — все шаги дали ожидаемый результат, 1 — нет.

set -u -o pipefail
export PYTHONIOENCODING=utf-8

A="${API_URL:-http://localhost:8000/api}"

# --- окружение ------------------------------------------------------------------------------

die() { printf '\n✗ %s\n' "$1" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || die "Не найден curl."

PY=""
for candidate in python3 python; do
  # На Windows «python3» может быть заглушкой Microsoft Store — проверяем, что он реально работает.
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import json" >/dev/null 2>&1; then
    PY="$candidate"; break
  fi
done
[ -n "$PY" ] || die "Не найден Python 3 (нужен для разбора JSON-ответов)."

OUT="$(mktemp)"
trap 'rm -f "$OUT" "$OUT.err"' EXIT
# Git Bash: Python для Windows не понимает пути вида /tmp/... — переводим в C:\...
PY_OUT="$OUT"
command -v cygpath >/dev/null 2>&1 && PY_OUT="$(cygpath -w "$OUT")"

if ! curl -s -f --max-time 5 "$A/health/" >/dev/null 2>&1; then
  die "Backend недоступен: $A/health/ не отвечает.
  Запустите его:   docker compose up -d
  и подождите, пока backend станет healthy:   docker compose ps
  Другой адрес API можно задать так:   API_URL=http://host:8000/api bash $0"
fi

# --- помощники ------------------------------------------------------------------------------

STEP_FAILURES=0

step() { printf '\n━━ Шаг %s. %s\n' "$1" "$2"; }

# request METHOD PATH [JSON] — HTTP-код в $CODE, тело в $OUT. Сбой соединения (curl не получил
# ответа) — понятная ошибка вместо разбора старого/пустого тела.
request() {
  local method=$1 path=$2 body=${3:-} err
  : >"$OUT"
  local args=(-sS -o "$OUT" -w '%{http_code}' --max-time 30 -X "$method" "$A$path")
  [ -n "$body" ] && args+=(-H 'Content-Type: application/json' -d "$body")
  if ! CODE=$(curl "${args[@]}" 2>"$OUT.err"); then
    err=$(cat "$OUT.err"); rm -f "$OUT.err"
    die "Нет ответа от backend на $method $path: ${err:-соединение не установлено}.
  Проверьте, что контейнер работает:   docker compose ps   и   docker compose logs backend"
  fi
  rm -f "$OUT.err"
}

# call METHOD PATH [JSON] — запрос с печатью запроса и HTTP-кода.
call() {
  printf '  → %s %s %s\n' "$1" "$2" "${3:-}"
  request "$@"
  printf '  ← HTTP %s\n' "$CODE"
}

# quiet METHOD PATH — промежуточный запрос без печати; ожидается 200.
quiet() {
  request "$1" "$2"
  [ "$CODE" = "200" ] || { printf '  ✗ %s %s → HTTP %s\n' "$1" "$2" "$CODE"; head -c 800 "$OUT"; echo
    die "Сценарий прерван."; }
}

# expect CODE — сверяет HTTP-код; при несовпадении показывает тело и прерывает сценарий
# (следующие шаги зависят от id из предыдущих).
expect() {
  if [ "$CODE" = "$1" ]; then
    return 0
  fi
  printf '  ✗ ожидался HTTP %s, получен %s. Ответ:\n' "$1" "$CODE"
  head -c 800 "$OUT"; echo
  die "Сценарий прерван на этом шаге."
}

# py 'код' — выполнить Python над JSON-ответом (переменная d).
py() { "$PY" -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); $1" "$PY_OUT"; }

# check 'условие' 'описание' — проверка без прерывания сценария, итог учитывается в коде выхода.
check() {
  if [ "$1" = "true" ]; then
    printf '  ✓ %s\n' "$2"
  else
    printf '  ✗ %s\n' "$2"
    STEP_FAILURES=$((STEP_FAILURES + 1))
  fi
}
eq() { [ "$1" = "$2" ] && echo true || echo false; }

# --- сценарий -------------------------------------------------------------------------------

echo "Быстрая проверка учёта: $A"
echo "Внимание: начинается новая партия, текущая уходит в архив."

step 1 "Новая партия"
call POST /game/reset/ '{"confirm": true}'
expect 201
py "s=d['stores'][0]; print(f\"  партия #{d['id']}, этап {d['stage']}, статус {d['status']}, точка #{s['id']} «{s['name']}», касса {s['cash_balance']}\")"
STORE=$(py "print(d['stores'][0]['id'])")

step 2 "Сверка сразу после создания"
call GET /reconcile/
expect 200
py "print(f\"  ok={d['ok']}, операций {d['operations_count']}, расхождений {d['discrepancies_count']}\")"
check "$(py "print(str(d['ok']).lower())")" "сверка сходится с первого дня"

step 3 "Товары точки"
call GET "/store-products/?store=$STORE"
expect 200
py "[print(f\"  {r['product_code']:<14} product={r['product']:<3} остаток {r['stock']:>3}/{r['capacity']}, цена {r['sale_price']}, avg_cost {r['avg_cost']}\") for r in d['results']]"
WATER=$(py "print(next(r['product'] for r in d['results'] if r['product_code']=='water'))")
SODA=$(py "print(next(r['product'] for r in d['results'] if r['product_code']=='soda'))")

step 4 "Продажа 3 шт. воды у прилавка"
call POST /sales/ "{\"store\": $STORE, \"items\": [{\"product\": $WATER, \"qty\": 3}]}"
expect 201
py "o=d['operations'][0]; l=o['lines'][0]; print(f\"  «{d['message']}»\"); print(f\"  операция #{o['id']} {o['type']} {o['amount']} | касса {d['cash_before']} → {d['cash_after']} | остаток {l['stock_before']} → {l['stock_after']} | unit_cost {l['unit_cost']}\")"

step 5 "Продажа 500 шт. воды — больше остатка"
quiet GET /reconcile/; OPS_BEFORE=$(py "print(d['operations_count'])")
call POST /sales/ "{\"store\": $STORE, \"items\": [{\"product\": $WATER, \"qty\": 500}]}"
expect 409
py "print(f\"  {d['code']}: {d['message']}\")"
quiet GET /reconcile/; OPS_AFTER=$(py "print(d['operations_count'])")
check "$(eq "$OPS_BEFORE" "$OPS_AFTER")" "журнал не изменился (операций до/после: $OPS_BEFORE / $OPS_AFTER)"

step 6 "Заявка поставщику: 20 шт. воды"
call POST /purchase-orders/ "{\"store\": $STORE, \"items\": [{\"product\": $WATER, \"qty\": 20}]}"
expect 201
py "print(f\"  заявка #{d['id']} {d['status']}: товар {d['goods_amount']} + доставка {d['delivery_fee']} = {d['total_amount']}, доставка в день {d['delivery_day']}\")"
ORDER=$(py "print(d['id'])")
quiet GET /game/; CASH_NOW=$(py "print(d['stores'][0]['cash_balance'])")
echo "  касса после создания заявки: $CASH_NOW (оплата — только при приёмке)"

step 7 "Ещё 20 шт. воды — проверка вместимости с учётом заявок в пути"
call POST /purchase-orders/ "{\"store\": $STORE, \"items\": [{\"product\": $WATER, \"qty\": 20}]}"
expect 409
py "print(f\"  {d['code']}: {d['message']}\")"

step 8 "Принять поставку по заявке #$ORDER"
call POST "/purchase-orders/$ORDER/accept/"
expect 200
py "l=d['operations'][0]['lines'][0]; print(f\"  «{d['message']}»\"); print(f\"  заявка {d['order']['status']} | касса {d['cash_before']} → {d['cash_after']} | остаток воды {l['stock_before']} → {l['stock_after']}\"); [print(f\"  операция #{o['id']} {o['type']} {o['expense_kind']} {o['amount']}\") for o in d['operations']]"

step 9 "Забрать владельцу 10 000 ₽"
call POST /withdrawals/ "{\"store\": $STORE, \"amount\": \"10000.00\"}"
expect 201
py "print(f\"  «{d['message']}» | касса {d['cash_before']} → {d['cash_after']} | у владельца {d['owner_balance']}\")"

step 10 "Заявка на 40 шт. газировки и приёмка — денег не хватает"
call POST /purchase-orders/ "{\"store\": $STORE, \"items\": [{\"product\": $SODA, \"qty\": 40}]}"
expect 201
ORDER2=$(py "print(d['id'])")
py "print(f\"  заявка #{d['id']} {d['status']}, итого {d['total_amount']}\")"
quiet GET /game/; CASH_BEFORE=$(py "print(d['stores'][0]['cash_balance'])")
call POST "/purchase-orders/$ORDER2/accept/"
expect 409
py "o=d['details']['order']; print(f\"  {d['code']}: {d['message']}\"); print(f\"  details.order: #{o['id']} {o['status']}, reject_code={o['reject_code']}\")"
quiet GET /game/; CASH_AFTER=$(py "print(d['stores'][0]['cash_balance'])")
check "$(eq "$CASH_BEFORE" "$CASH_AFTER")" "касса не изменилась ($CASH_BEFORE / $CASH_AFTER)"
call GET "/purchase-orders/?status=REJECTED"
expect 200
py "print(f\"  отклонённые заявки: {[(o['id'], o['reject_code']) for o in d['results']]}\")"
check "$(py "print(str(any(o['id']==$ORDER2 for o in d['results'])).lower())")" "отклонение видно в списке заявок"

step 11 "Итоги за период"
call GET /reports/summary/
expect 200
py "print(f\"  выручка {d['revenue']} | себестоимость {d['cogs']} | расходы {d['expenses_total']} {d['expenses']} | результат {d['result']}\"); print(f\"  инвестиции {d['investments']} | изъятия {d['withdrawals']} | закупки {d['purchases']} | касса на конец {d['cash_end']} | у владельца {d['owner_balance']}\"); print(f\"  {d['formula']}\")"

step 12 "Сверка в конце"
call GET /reconcile/
expect 200
py "print(f\"  ok={d['ok']}, операций {d['operations_count']}, точек {d['stores_checked']}, товаров {d['store_products_checked']}, расхождений {d['discrepancies_count']}\"); [print(f\"  ✗ {x['kind']}: {x['message']}\") for x in d['discrepancies']]"
check "$(py "print(str(d['ok']).lower())")" "расхождений 0"

step 13 "Следующий день (покупатели → расходы → утренние доставки)"
GUM=$(curl -s "$A/products/?search=gum" | "$PY" -c "import json,sys; print(json.load(sys.stdin)['results'][0]['id'])")
call POST /purchase-orders/ "{\"store\": $STORE, \"items\": [{\"product\": $GUM, \"qty\": 5}]}"
expect 201
ORDER3=$(py "print(d['id'])")
py "print(f\"  заявка #{d['id']} на 5 шт. жвачки создана и НЕ принята — должна прийти утром следующего дня\")"
call POST /game/next-day/
expect 200
py "c=d['customers']; print(f\"  обработан день {d['day']}, теперь день {d['current_day']}\"); print(f\"  покупателей {c['total']}: купили всё {c['served_full']}, часть {c['served_partial']}, ушли ни с чем {c['left_empty']} | продано {c['units_sold']} шт., упущено {c['units_lost']} шт.\"); print(f\"  выручка {d['revenue']} | себестоимость {d['cogs']} | расходы {d['expenses_total']} {d['expenses']} | результат дня {d['result']}\"); print(f\"  касса {d['cash_before']} → {d['cash_after']} | операций {d['operations_count']} | банкротство: {d['bankrupt']}\"); [print(f\"  упущено: «{x['product_name']}» {x['qty']} шт.\") for x in d['lost_sales']]; [print(f\"  событие {e['kind']}: {e['message']}\") for e in d['events']]; m=d['morning']; print(f\"  утро дня {m['day']}: доставлено {m['delivered_count']}, отклонено {m['rejected_count']}, оплачено {m['paid']} | касса на конец дня {d['cash_end_of_day']} → после доставок {d['cash_after']}\") if m else print('  утро не наступило (банкротство)'); [print(f\"  {e['kind']}: {e['message']}\") for e in (m['events'] if m else [])]"
check "$(py "print(str(d['current_day'] == d['day'] + 1 or d['bankrupt']).lower())")" "день сдвинулся (или зафиксировано банкротство)"
check "$(py "m=d['morning'] or {}; print(str(any(x['order_id']==$ORDER3 and x['status']=='DELIVERED' for x in m.get('deliveries', []))).lower())")" "непринятая заявка #$ORDER3 доставлена утром дня $(py "print(d['current_day'])")"

step 14 "Симуляция 30 дней в новой партии"
call POST /game/reset/ '{"confirm": true, "seed": 42}'
expect 201
py "print(f\"  новая партия #{d['id']}, касса {d['stores'][0]['cash_balance']}\")"
call POST /game/simulate/ '{"days": 30, "seed": 42}'
expect 200
py "print(f\"  {d['message']}\"); print(f\"  дней {d['days_simulated']}/{d['days_requested']} (дни {d['start_day']}–{d['end_day']}), покупателей {d['customers_total']}, продано {d['units_sold']} шт., упущено {d['units_lost']} шт.\"); print(f\"  выручка {d['revenue']}, результат {d['result']}, касса на конец {d['days'][-1]['cash_after']}\")"
check "$(py "print(str(d['reconcile']['ok']).lower())")" "сверка после симуляции: расхождений 0"

step 15 "Итоговая сверка"
call GET /reconcile/
expect 200
py "print(f\"  ok={d['ok']}, операций {d['operations_count']}, расхождений {d['discrepancies_count']}\")"
check "$(py "print(str(d['ok']).lower())")" "расхождений 0"

step 16 "Автоправила в ларьке закрыты; 7 дней и расширение до магазина"
call POST /game/reset/ '{"confirm": true, "seed": 42, "starting_capital": "60000.00"}'
expect 201
STORE=$(py "print(d['stores'][0]['id'])")
WATER=$(curl -s "$A/products/?search=water" | "$PY" -c "import json,sys; print(json.load(sys.stdin)['results'][0]['id'])")
RULE_BODY="{\"store\": $STORE, \"product\": $WATER, \"threshold\": 50, \"action\": \"UP_TO_COVER\", \"cover_days\": 3, \"on_insufficient_funds\": \"PARTIAL\", \"reserve_days\": 2}"
call POST /rules/ "$RULE_BODY"
expect 409
py "print(f\"  {d['code']}: {d['message']}\")"
for _ in 1 2 3 4 5 6 7; do request POST /game/next-day/; [ "$CODE" = "200" ] || die "next-day → HTTP $CODE"; done
echo "  прожито 7 дней"
call POST /game/upgrade/
expect 200
py "print(f\"  {d['message']} | этап {d['to_stage']} | касса {d['cash_before']} → {d['cash_after']}\")"

step 17 "Автоправило: вода < 50 → довести запас до спроса на 3 дня"
call POST /rules/ "$RULE_BODY"
expect 201
RULE=$(py "print(d['id'])")
py "print(f\"  правило #{d['id']}: {d['product_name']} < {d['threshold']} → {d['action_display']} ({d['cover_days']} дн.), при нехватке денег — {d['on_insufficient_funds_display']}, резерв {d['reserve_days']} дн.\")"
call POST /rules/ "$RULE_BODY"
expect 409
py "print(f\"  второе такое же правило: {d['code']}: {d['message']}\")"

step 18 "Следующий день: правило срабатывает вечером, заявка приходит утром"
call POST /game/next-day/
expect 200
py "[print(f\"  {e['kind']}: {e['message']}\") for e in d['events'] if e['kind'].startswith('RULE')]; m=d['morning']; [print(f\"  утро: {e['message']}\") for e in m['events']]"
check "$(py "print(str(any(x['rule_id']==$RULE and x['status']=='DELIVERED' for x in d['morning']['deliveries'])).lower())")" "утренняя доставка создана правилом #$RULE"
call GET "/rule-logs/?rule=$RULE"
expect 200
py "[print(f\"  лог: день {x['game_day']}, {x['result_display']}, {x['message']} → заявка {x['purchase_order']} ({x['order_status']})\") for x in d['results']]"

step 19 "Сверка после автозакупки"
call GET /reconcile/
expect 200
py "print(f\"  ok={d['ok']}, операций {d['operations_count']}, расхождений {d['discrepancies_count']}\")"
check "$(py "print(str(d['ok']).lower())")" "расхождений 0"

echo
if [ "$STEP_FAILURES" -eq 0 ]; then
  echo "✓ Все шаги дали ожидаемый результат."
else
  echo "✗ Не прошло проверок: $STEP_FAILURES"
  exit 1
fi
