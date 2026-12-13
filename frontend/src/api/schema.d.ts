/**
 * СГЕНЕРИРОВАНО `npm run gen:api` из OpenAPI-схемы бэкенда. Не редактировать вручную.
 */

export interface paths {
    "/api/adaptation-logs/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description История изменений прогноза: было → стало, на каких данных; сбросы. */
        get: operations["adaptation_logs_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adaptation-logs/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description История изменений прогноза: было → стало, на каких данных; сбросы. */
        get: operations["adaptation_logs_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adaptation/reset/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Сбросить адаптацию
         * @description Прогноз каждого товара = спрос по модели игры (база × цена × поток этапа), alpha = по умолчанию, счётчик наблюдений = 0; в лог — запись RESET. Журнал операций не меняется.
         */
        post: operations["adaptation_reset_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/forecasts/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Прогнозы спроса (параметры адаптации) активной партии. */
        get: operations["forecasts_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/forecasts/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Прогнозы спроса (параметры адаптации) активной партии. */
        get: operations["forecasts_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Текущая партия */
        get: operations["game_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/demo-chain/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Демо: партия на этапе «Сеть»
         * @description Новая партия (текущая — в архив), которую бот доводит до этапа «Сеть» обычными действиями: дозакупка, расширение, автоправило, открытие второй точки. Все операции в журнале, сверка сходится. Занимает ~20–30 секунд.
         */
        post: operations["game_demo_chain_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/next-day/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Следующий день
         * @description Обрабатывает текущий день в одной транзакции: доставка заявок → покупатели → ежедневные расходы (при нехватке денег — банкротство, день не сдвигается) → автоправила → адаптация → переход на следующий день. Возвращает сводку дня.
         */
        post: operations["game_next_day_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/reset/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Сбросить игру (новая партия)
         * @description Создаёт новую партию: стартовый капитал (CAPITAL_INIT) и стартовая заявка обычным PURCHASE. Текущая партия получает is_active=false — её данные не удаляются.
         */
        post: operations["game_reset_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/simulate/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Симулировать N дней
         * @description Повторяет «Следующий день» N раз (каждый день — отдельная транзакция, все операции с одним batch_id). Останавливается при банкротстве. В конце — сверка с журналом. N ≤ MAX_SIMULATE_DAYS (90).
         */
        post: operations["game_simulate_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/game/upgrade/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Перейти на следующий этап
         * @description Ларёк → магазин: плата проводится операцией UPGRADE (инвестиция — в результат периода не входит), точка получает параметры магазина. Магазин → сеть: открывается этап (плата за новую точку — при её открытии). Без выполненных условий — 409 STAGE_REQUIREMENTS_NOT_MET со списком невыполненных в details.unmet.
         */
        post: operations["game_upgrade_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/health/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Проверка состояния сервиса
         * @description Проверка живости сервиса и соединения с БД.
         */
        get: operations["health_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/operations/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Журнал операций активной партии. Только чтение: операции создаются действиями. */
        get: operations["operations_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/operations/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Журнал операций активной партии. Только чтение: операции создаются действиями. */
        get: operations["operations_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/products/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Справочник товаров (общий для всех партий). */
        get: operations["products_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/products/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Справочник товаров (общий для всех партий). */
        get: operations["products_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/purchase-orders/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["purchase_orders_list"];
        put?: never;
        /**
         * Создать заявку поставщику
         * @description Заявка создаётся со статусом CREATED; деньги не списываются. Её можно принять сразу (accept) или она будет доставлена в начале следующего дня. Проверяются: доступность товара на этапе, лимит ассортимента, вместимость с учётом заявок в пути.
         */
        post: operations["purchase_orders_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/purchase-orders/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["purchase_orders_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/purchase-orders/{id}/accept/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Принять поставку
         * @description Оплата товара и доставки в одной транзакции (PURCHASE + EXPENSE/DELIVERY). Если денег не хватает — заявка получает статус REJECTED с причиной, касса и остатки не меняются, ответ 409 INSUFFICIENT_FUNDS с заявкой в details.order.
         */
        post: operations["purchase_orders_accept_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reconcile/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Сверка с журналом
         * @description Пересчитывает из журнала операций кассы, остатки, сумму у владельца и среднюю себестоимость, проверяет непрерывность цепочек «до/после». Ожидается 0 расхождений.
         */
        get: operations["reconcile_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reports/summary/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Итоги за период
         * @description Результат = Выручка − Себестоимость проданного (средняя) − Операционные расходы (аренда, зарплата, доставка). Инвестиции (UPGRADE) и изъятия владельца показаны отдельно и в результат не входят. По умолчанию — вся партия по всем точкам.
         */
        get: operations["reports_summary_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rule-logs/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Каждая вечерняя проверка правила по товару: срабатывание (заявка) или пропуск с причиной. */
        get: operations["rule_logs_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rule-logs/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Каждая вечерняя проверка правила по товару: срабатывание (заявка) или пропуск с причиной. */
        get: operations["rule_logs_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rules/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Автоправила активной партии. Удаления нет — правило выключают (is_active=false). */
        get: operations["rules_list"];
        put?: never;
        /**
         * Создать автоправило
         * @description Доступно с этапа «Магазин» (иначе 409 FEATURE_LOCKED). Правило на товар перекрывает правило «все товары»; два активных правила одного уровня — 409 RULE_CONFLICT. FIXED_QTY требует order_qty, UP_TO_COVER — cover_days.
         */
        post: operations["rules_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rules/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** @description Автоправила активной партии. Удаления нет — правило выключают (is_active=false). */
        get: operations["rules_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Изменить / включить / выключить автоправило
         * @description Автоправила активной партии. Удаления нет — правило выключают (is_active=false).
         */
        patch: operations["rules_partial_update"];
        trace?: never;
    };
    "/api/sales/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Обслужить покупателя у прилавка (ручная продажа)
         * @description Продажа по текущей цене точки. Несколько позиций — одна операция; если хотя бы одной не хватает, продажа отклоняется целиком (INSUFFICIENT_STOCK), ничего не меняется.
         */
        post: operations["sales_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/store-products/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["store_products_list"];
        put?: never;
        /**
         * Добавить товар в ассортимент
         * @description Товар появляется с остатком 0 и базовой ценой; на полку — заявкой поставщику. Проверяется доступность товара на этапе (409 PRODUCT_NOT_AVAILABLE) и свободный слот лимита этапа (409 PRODUCT_LIMIT_REACHED).
         */
        post: operations["store_products_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/store-products/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["store_products_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Изменить цену продажи / участие в ассортименте
         * @description Остаток и себестоимость через API не меняются. Вывести из ассортимента (is_active=false) можно только товар с нулевым остатком — это освобождает слот в лимите ассортимента этапа.
         */
        patch: operations["store_products_partial_update"];
        trace?: never;
    };
    "/api/stores/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["stores_list"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/stores/{id}/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["stores_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/stores/{id}/assortment-options/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Варианты ассортимента точки
         * @description Весь справочник со статусом для точки: IN_ASSORTMENT, AVAILABLE (можно добавить), LOCKED (откроется на этапе available_from_stage); свободные слоты лимита этапа.
         */
        get: operations["stores_assortment_options_retrieve"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/stores/open/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Открыть новую точку сети
         * @description Только на этапе «Сеть» (иначе 409 FEATURE_LOCKED). С исходной точки списываются плата (UPGRADE, инвестиция) и стартовые деньги новой точки (CASH_TRANSFER_OUT → CASH_TRANSFER_IN). Новая точка — магазин с пустыми полками.
         */
        post: operations["stores_open_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/withdrawals/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Забрать деньги владельцу
         * @description Уменьшает кассу точки и увеличивает сумму у владельца. Не расход: на результат за период не влияет. Касса не может стать отрицательной (INSUFFICIENT_FUNDS).
         */
        post: operations["withdrawals_create"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** @description Итог действия для тоста: что изменилось. */
        AcceptResult: {
            message: string;
            /** Format: decimal */
            cash_before: string;
            /** Format: decimal */
            cash_after: string;
            operations: components["schemas"]["Operation"][];
            order: components["schemas"]["PurchaseOrder"];
        };
        /**
         * @description * `FIXED_QTY` - Заказать N шт.
         *     * `UP_TO_COVER` - Довести запас до спроса × N дней
         * @enum {string}
         */
        ActionEnum: "FIXED_QTY" | "UP_TO_COVER";
        /** @description Итог действия для тоста: что изменилось. */
        ActionResult: {
            message: string;
            /** Format: decimal */
            cash_before: string;
            /** Format: decimal */
            cash_after: string;
            operations: components["schemas"]["Operation"][];
        };
        AdaptationLog: {
            readonly id: number;
            readonly product: number;
            readonly product_name: string;
            /** Игровой день */
            readonly game_day: number;
            /** Событие */
            readonly kind: components["schemas"]["AdaptationLogKindEnum"];
            readonly kind_display: string;
            /**
             * Было
             * Format: decimal
             */
            readonly old_forecast: string;
            /**
             * Стало
             * Format: decimal
             */
            readonly new_forecast: string;
            /** Format: decimal */
            readonly alpha: string;
            /** Продано */
            readonly sold: number | null;
            /** Упущено */
            readonly lost: number | null;
            /** Наблюдаемый спрос */
            readonly observed: number | null;
        };
        /**
         * @description * `UPDATE` - Обновление
         *     * `RESET` - Сброс
         * @enum {string}
         */
        AdaptationLogKindEnum: "UPDATE" | "RESET";
        AdaptationReset: {
            /** @description Сколько прогнозов сброшено */
            reset: number;
            message: string;
        };
        AssortmentOption: {
            product: components["schemas"]["Product"];
            /**
             * @description В ассортименте / можно добавить / откроется на более позднем этапе
             *
             *     * `IN_ASSORTMENT` - IN_ASSORTMENT
             *     * `AVAILABLE` - AVAILABLE
             *     * `LOCKED` - LOCKED
             */
            status: components["schemas"]["AssortmentOptionStatusEnum"];
            available_from_stage: string;
            readonly available_from_label: string;
            store_product_id: number | null;
        };
        /**
         * @description * `IN_ASSORTMENT` - IN_ASSORTMENT
         *     * `AVAILABLE` - AVAILABLE
         *     * `LOCKED` - LOCKED
         * @enum {string}
         */
        AssortmentOptionStatusEnum: "IN_ASSORTMENT" | "AVAILABLE" | "LOCKED";
        AssortmentOptions: {
            store_id: number;
            stage: string;
            slots_limit: number;
            slots_used: number;
            slots_free: number;
            options: components["schemas"]["AssortmentOption"][];
        };
        AutomationRule: {
            readonly id: number;
            /** Точка */
            readonly store: number;
            /**
             * Товар
             * @description Пусто — правило для всех товаров точки
             */
            readonly product: number | null;
            readonly product_name: string | null;
            /** Порог: остаток меньше, шт. */
            readonly threshold: number;
            /** Действие */
            readonly action: components["schemas"]["ActionEnum"];
            readonly action_display: string;
            /** Заказать, шт. */
            readonly order_qty: number | null;
            /** Покрыть дней спроса */
            readonly cover_days: number | null;
            /** При нехватке денег */
            readonly on_insufficient_funds: components["schemas"]["OnInsufficientFundsEnum"];
            readonly on_insufficient_funds_display: string;
            /**
             * Резерв: расходы на N дней
             * @description Не заказывать, если после оплаты в кассе останется меньше аренды и зарплаты на N дней. Пусто — без резерва.
             */
            readonly reserve_days: number | null;
            /**
             * Активно
             * @default true
             */
            readonly is_active: boolean;
            /**
             * Создано
             * Format: date-time
             */
            readonly created_at: string;
            /**
             * @description Сколько заявок создало правило
             * @default 0
             */
            readonly fired_count: number;
            /** @description День последнего срабатывания */
            readonly last_fired_day: number | null;
        };
        CustomerStats: {
            /** @description Пришло покупателей */
            total: number;
            /** @description Купили всё, что хотели */
            served_full: number;
            /** @description Купили часть — остального не было */
            served_partial: number;
            /** @description Ушли без покупки */
            left_empty: number;
            units_sold: number;
            /** @description Упущенный спрос, шт. */
            units_lost: number;
        };
        DayEvent: {
            /** @description DELIVERED, REJECTED, SOLD_OUT, BANKRUPTCY, CASH_WARNING, RULE_FIRED, RULE_SKIPPED */
            kind: string;
            message: string;
        };
        DaySummary: {
            /** @description Обработанный день */
            day: number;
            /** @description День партии после обработки */
            current_day: number;
            /** Format: uuid */
            batch_id: string;
            customers: components["schemas"]["CustomerStats"];
            /** @description Чеков (операций SALE) за обработку дня */
            sales_count: number;
            /** Format: decimal */
            revenue: string;
            /** Format: decimal */
            cogs: string;
            expenses: {
                [key: string]: string;
            };
            /** Format: decimal */
            expenses_total: string;
            /**
             * Format: decimal
             * @description Результат дня
             */
            result: string;
            /**
             * Format: decimal
             * @description Касса до обработки дня
             */
            cash_before: string;
            /**
             * Format: decimal
             * @description Касса на конец дня D (до утренних доставок)
             */
            cash_end_of_day: string;
            /**
             * Format: decimal
             * @description Касса после утренних доставок — начало дня D+1
             */
            cash_after: string;
            /** @description Операций за обработку (D и утро D+1) */
            operations_count: number;
            /** @description Утренние доставки следующего дня (null при банкротстве) */
            morning: components["schemas"]["MorningDeliveries"] | null;
            lost_sales: components["schemas"]["LostSaleInfo"][];
            events: components["schemas"]["DayEvent"][];
            bankrupt: boolean;
            bankruptcy_reason: string;
            cash_warning: boolean;
        };
        DeliveryInfo: {
            order_id: number;
            store_id: number;
            /** @description Автоправило, создавшее заявку */
            rule_id: number | null;
            status: string;
            /** @description Заказано, шт. */
            items_qty: number;
            /** @description Принято, шт. */
            items_delivered: number;
            /** @description Принято не всё (правило с PARTIAL) */
            partial: boolean;
            /** Format: decimal */
            goods_amount: string;
            /** Format: decimal */
            delivery_fee: string;
            reject_code: string;
            reject_reason: string;
        };
        DemandForecast: {
            readonly id: number;
            /** Точка */
            readonly store: number;
            /** Товар */
            readonly product: number;
            readonly product_name: string;
            /** Format: decimal */
            readonly base_demand: string;
            /**
             * Прогноз, шт./день
             * Format: decimal
             */
            readonly forecast: string;
            /** Format: decimal */
            readonly alpha: string;
            /** Наблюдений */
            readonly observations_count: number;
            /** Обновлён в день */
            readonly updated_on_day: number | null;
        };
        Discrepancy: {
            kind: string;
            object_type: string;
            object_id: number;
            /** @description Значение по журналу */
            expected: string;
            /** @description Значение в кэше */
            actual: string;
            message: string;
        };
        Error: {
            /** @description Машинный код: INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK… */
            code: string;
            /** @description Понятное сообщение на русском */
            message: string;
            /** @description Подробности (суммы, товары, объект) */
            details: {
                [key: string]: unknown;
            };
        };
        /**
         * @description * `RENT` - Аренда
         *     * `SALARY` - Зарплата
         *     * `DELIVERY` - Доставка
         * @enum {string}
         */
        ExpenseKindEnum: "RENT" | "SALARY" | "DELIVERY";
        FeatureState: {
            /** @description AUTOMATION | MULTI_STORE */
            code: string;
            label: string;
            available: boolean;
            available_from_stage: string;
            available_from_label: string;
        };
        GameResetRequest: {
            /** @description Подтверждение: текущая партия уйдёт в архив */
            confirm: boolean;
            seed?: number;
            /** Format: decimal */
            starting_capital?: string;
        };
        /** @description Партия + прогресс развития и доступность функций (для экрана «Развитие» и замков в UI). */
        GameState: {
            readonly id: number;
            /** Seed генератора */
            readonly seed: number;
            /** Текущий игровой день */
            readonly current_day: number;
            /** Этап */
            readonly stage: components["schemas"]["StageEnum"];
            readonly stage_display: string;
            /** Статус */
            readonly status: components["schemas"]["GameStateStatusEnum"];
            readonly status_display: string;
            /**
             * Стартовый капитал
             * Format: decimal
             */
            readonly starting_capital: string;
            /** Активная партия */
            readonly is_active: boolean;
            /** Format: decimal */
            readonly owner_balance: string;
            /** День банкротства */
            readonly bankrupt_on_day: number | null;
            /** Точка банкротства */
            readonly bankrupt_store: number | null;
            /**
             * Нужно было
             * Format: decimal
             */
            readonly bankruptcy_required: string | null;
            /**
             * Было в наличии
             * Format: decimal
             */
            readonly bankruptcy_available: string | null;
            /** Причина банкротства */
            readonly bankruptcy_reason: string;
            /**
             * Создана
             * Format: date-time
             */
            readonly created_at: string;
            readonly stores: components["schemas"]["Store"][];
            readonly progression: components["schemas"]["Progression"];
            readonly features: components["schemas"]["FeatureState"][];
            readonly network: components["schemas"]["Network"];
        };
        /**
         * @description * `ACTIVE` - Идёт
         *     * `BANKRUPT` - Банкротство
         * @enum {string}
         */
        GameStateStatusEnum: "ACTIVE" | "BANKRUPT";
        Health: {
            status: string;
            db: string;
        };
        LostSaleInfo: {
            store_id: number;
            product_id: number;
            product_name: string;
            qty: number;
        };
        MorningDeliveries: {
            /** @description День, к которому относятся доставки (D+1) */
            day: number;
            deliveries: components["schemas"]["DeliveryInfo"][];
            events: components["schemas"]["DayEvent"][];
            delivered_count: number;
            rejected_count: number;
            /**
             * Format: decimal
             * @description Оплачено за доставленные заявки
             */
            paid: string;
        };
        Network: {
            /** @description Этап «Сеть» открыт — можно открывать точки */
            available: boolean;
            stores_count: number;
            max_stores: number;
            /** Format: decimal */
            new_store_fee: string;
            /** Format: decimal */
            working_capital: string;
        };
        /**
         * @description * `REJECT` - Не заказывать
         *     * `PARTIAL` - Закупить на сколько хватает
         * @enum {string}
         */
        OnInsufficientFundsEnum: "REJECT" | "PARTIAL";
        OpenStoreRequest: {
            /** @description Точка, с которой списываются плата и стартовые деньги */
            source_store: number;
        };
        OpenStoreResult: {
            message: string;
            store: components["schemas"]["Store"];
        };
        Operation: {
            readonly id: number;
            /** Игровой день */
            readonly game_day: number;
            /**
             * Создана
             * Format: date-time
             */
            readonly created_at: string;
            /** Точка */
            readonly store: number;
            readonly store_name: string;
            /** Тип */
            readonly type: components["schemas"]["TypeEnum"];
            readonly type_display: string;
            /** Вид расхода */
            readonly expense_kind: components["schemas"]["ExpenseKindEnum"];
            readonly expense_kind_display: string;
            /**
             * Сумма
             * Format: decimal
             * @description Знак по типу: + приход, − расход
             */
            readonly amount: string;
            /**
             * Касса до
             * Format: decimal
             */
            readonly cash_before: string;
            /**
             * Касса после
             * Format: decimal
             */
            readonly cash_after: string;
            /** Инициатор */
            readonly triggered_by: components["schemas"]["TriggeredByEnum"];
            readonly triggered_by_display: string;
            /** Правило */
            readonly rule: number | null;
            /** Заявка */
            readonly purchase_order: number | null;
            /**
             * Группа перевода
             * Format: uuid
             * @description Общий идентификатор пары CASH_TRANSFER_OUT / CASH_TRANSFER_IN
             */
            readonly transfer_group: string | null;
            /**
             * Пакет генерации
             * Format: uuid
             */
            readonly batch_id: string | null;
            /** Комментарий */
            readonly comment: string;
            readonly lines: components["schemas"]["OperationLine"][];
        };
        OperationLine: {
            readonly id: number;
            /** Товар */
            product: number;
            readonly product_name: string;
            /** Количество (±) */
            qty: number;
            /**
             * Цена за единицу
             * Format: decimal
             * @description Цена продажи / закупки
             */
            unit_price: string;
            /**
             * Себестоимость единицы
             * Format: decimal
             * @description avg_cost на момент операции; по нему считается себестоимость проданного
             */
            unit_cost: string;
            /**
             * Сумма строки
             * Format: decimal
             * @description |qty| × unit_price
             */
            line_amount: string;
            /** Остаток до */
            stock_before: number;
            /** Остаток после */
            stock_after: number;
        };
        OrderCreateRequest: {
            store: number;
            items: components["schemas"]["OrderItemRequest"][];
        };
        OrderItemRequest: {
            product: number;
            qty: number;
        };
        PaginatedAdaptationLogList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["AdaptationLog"][];
        };
        PaginatedAutomationRuleList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["AutomationRule"][];
        };
        PaginatedDemandForecastList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["DemandForecast"][];
        };
        PaginatedOperationList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["Operation"][];
        };
        PaginatedProductList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["Product"][];
        };
        PaginatedPurchaseOrderList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["PurchaseOrder"][];
        };
        PaginatedRuleTriggerLogList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["RuleTriggerLog"][];
        };
        PaginatedStoreList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["Store"][];
        };
        PaginatedStoreProductList: {
            /** @example 123 */
            count: number;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=4
             */
            next?: string | null;
            /**
             * Format: uri
             * @example http://api.example.org/accounts/?page=2
             */
            previous?: string | null;
            results: components["schemas"]["StoreProduct"][];
        };
        /** @description Создание и изменение (PATCH — частично). Бизнес-проверки — в сервисе. */
        PatchedRuleWriteRequest: {
            store?: number;
            /** @description id товара; null — правило на все товары точки */
            product?: number | null;
            /** @description Срабатывает, если остаток ниже */
            threshold?: number;
            action?: components["schemas"]["ActionEnum"];
            order_qty?: number | null;
            cover_days?: number | null;
            on_insufficient_funds?: components["schemas"]["OnInsufficientFundsEnum"];
            /** @description Не заказывать, если после оплаты останется меньше расходов на N дней */
            reserve_days?: number | null;
            is_active?: boolean;
        };
        /** @description Меняются только цена и участие в ассортименте; остаток — только через журнал. */
        PatchedStoreProductUpdateRequest: {
            /** Format: decimal */
            sale_price?: string;
            is_active?: boolean | null;
        };
        PeriodSummary: {
            game_id: number;
            store_id: number | null;
            from_day: number;
            to_day: number;
            /**
             * Format: decimal
             * @description Выручка (Σ SALE)
             */
            revenue: string;
            /**
             * Format: decimal
             * @description Себестоимость проданного (по средней)
             */
            cogs: string;
            /**
             * Format: decimal
             * @description Выручка − себестоимость
             */
            gross_profit: string;
            /** @description Расходы по видам: RENT, SALARY, DELIVERY */
            expenses: {
                [key: string]: string;
            };
            /** Format: decimal */
            expenses_total: string;
            /**
             * Format: decimal
             * @description Выручка − себестоимость − расходы
             */
            result: string;
            /**
             * Format: decimal
             * @description UPGRADE — не расход периода
             */
            investments: string;
            /**
             * Format: decimal
             * @description Изъятия владельца — не расход
             */
            withdrawals: string;
            /**
             * Format: decimal
             * @description Закупки товара (движение денег)
             */
            purchases: string;
            /** Format: decimal */
            capital_injections: string;
            /**
             * Format: decimal
             * @description Касса на конец to_day
             */
            cash_end: string;
            /**
             * Format: decimal
             * @description У владельца на конец to_day
             */
            owner_balance: string;
            lost_sales_qty: number;
            operations_count: number;
            formula: string;
        };
        Product: {
            readonly id: number;
            /** Код */
            readonly code: string;
            /** Название */
            readonly name: string;
            /** Категория */
            readonly category: string;
            /**
             * Закупочная цена у поставщика
             * Format: decimal
             */
            readonly purchase_price: string;
            /**
             * Базовая цена продажи
             * Format: decimal
             * @description Опорная цена: при ней модификатор спроса = 1. Начальная цена в точке.
             */
            readonly base_sale_price: string;
            /**
             * Базовый спрос, шт./день
             * Format: decimal
             */
            readonly base_demand: string;
            /** Доступен с этапа */
            readonly available_from_stage: components["schemas"]["StageEnum"];
        };
        Progression: {
            stage: string;
            stage_label: string;
            next_stage: string | null;
            next_stage_label: string | null;
            requirements: components["schemas"]["Requirement"][];
            all_met: boolean;
            is_max: boolean;
            /**
             * Format: decimal
             * @description Плата за переход (UPGRADE, инвестиция)
             */
            upgrade_cost: string;
            /** @description Что откроется */
            unlocks: string[];
        };
        PurchaseOrder: {
            readonly id: number;
            /** Точка */
            readonly store: number;
            readonly store_name: string;
            /** Статус */
            readonly status: components["schemas"]["PurchaseOrderStatusEnum"];
            readonly status_display: string;
            /** Инициатор */
            readonly triggered_by: components["schemas"]["TriggeredByEnum"];
            readonly triggered_by_display: string;
            /** Правило */
            readonly rule: number | null;
            /** Создана в день */
            readonly created_day: number;
            /** Плановый день доставки */
            readonly delivery_day: number;
            /** Обработана в день */
            readonly processed_day: number | null;
            /**
             * Сумма товаров (по заявке)
             * Format: decimal
             */
            readonly goods_amount: string;
            /**
             * Стоимость доставки
             * Format: decimal
             */
            readonly delivery_fee: string;
            readonly total_amount: string;
            /** Код отказа */
            readonly reject_code: string;
            /** Причина отказа */
            readonly reject_reason: string;
            /**
             * Создана
             * Format: date-time
             */
            readonly created_at: string;
            readonly lines: components["schemas"]["PurchaseOrderLine"][];
        };
        PurchaseOrderLine: {
            readonly id: number;
            /** Товар */
            product: number;
            readonly product_name: string;
            /** Заказано, шт. */
            qty_requested: number;
            /** Доставлено, шт. */
            qty_delivered?: number;
            /**
             * Закупочная цена
             * Format: decimal
             */
            unit_price: string;
        };
        /**
         * @description * `CREATED` - Создана
         *     * `DELIVERED` - Доставлена
         *     * `REJECTED` - Отклонена
         * @enum {string}
         */
        PurchaseOrderStatusEnum: "CREATED" | "DELIVERED" | "REJECTED";
        ReconcileReport: {
            game_id: number;
            ok: boolean;
            operations_count: number;
            stores_checked: number;
            store_products_checked: number;
            readonly discrepancies_count: number;
            discrepancies: components["schemas"]["Discrepancy"][];
        };
        Requirement: {
            /** @description MIN_CASH | MIN_DAYS | PROFIT_WINDOW */
            code: string;
            label: string;
            /** @description money | days */
            unit: string;
            /** @description Текущее значение (деньги — строкой Decimal) */
            current: string;
            required: string;
            met: boolean;
            /** @description Прогресс 0–100 для полоски */
            percent: number;
            /** @description Чего не хватает */
            hint: string;
        };
        /**
         * @description * `ORDER_CREATED` - Создана заявка
         *     * `SKIPPED` - Пропущено
         * @enum {string}
         */
        ResultEnum: "ORDER_CREATED" | "SKIPPED";
        RuleTriggerLog: {
            readonly id: number;
            /** Правило */
            readonly rule: number;
            /** Товар */
            readonly product: number;
            readonly product_name: string;
            /** Игровой день */
            readonly game_day: number;
            /** Остаток при проверке */
            readonly stock_checked: number;
            /** В пути */
            readonly in_transit: number;
            /** Порог */
            readonly threshold: number;
            /**
             * Ожидаемый спрос, шт./день
             * Format: decimal
             */
            readonly forecast_used: string | null;
            /** Нужно было, шт. */
            readonly qty_wanted: number;
            /** Заказано, шт. */
            readonly qty_calculated: number;
            /** Результат */
            readonly result: components["schemas"]["ResultEnum"];
            readonly result_display: string;
            /** Причина пропуска */
            readonly skip_reason: components["schemas"]["SkipReasonEnum"];
            readonly skip_reason_display: string;
            /** Заявка */
            readonly purchase_order: number | null;
            readonly order_status: string | null;
            readonly order_reject_reason: string | null;
            /** Сообщение */
            readonly message: string;
            /**
             * Создано
             * Format: date-time
             */
            readonly created_at: string;
        };
        /** @description Создание и изменение (PATCH — частично). Бизнес-проверки — в сервисе. */
        RuleWriteRequest: {
            store: number;
            /** @description id товара; null — правило на все товары точки */
            product: number | null;
            /** @description Срабатывает, если остаток ниже */
            threshold: number;
            action: components["schemas"]["ActionEnum"];
            order_qty?: number | null;
            cover_days?: number | null;
            on_insufficient_funds?: components["schemas"]["OnInsufficientFundsEnum"];
            /** @description Не заказывать, если после оплаты останется меньше расходов на N дней */
            reserve_days?: number | null;
            is_active?: boolean;
        };
        SaleItemRequest: {
            /** @description id товара (Product) */
            product: number;
            qty: number;
        };
        SaleRequestRequest: {
            store: number;
            items: components["schemas"]["SaleItemRequest"][];
            /** @default  */
            comment?: string;
        };
        SimulateRequestRequest: {
            days: number;
            /** @description Подменяет seed партии на этот прогон (по умолчанию — seed партии) */
            seed?: number | null;
        };
        SimulatedDay: {
            day: number;
            customers: number;
            units_sold: number;
            units_lost: number;
            /** Format: decimal */
            revenue: string;
            /** Format: decimal */
            result: string;
            /** Format: decimal */
            cash_after: string;
            bankrupt: boolean;
        };
        SimulationResult: {
            /** Format: uuid */
            batch_id: string;
            days_requested: number;
            days_simulated: number;
            start_day: number;
            end_day: number;
            current_day: number;
            bankrupt: boolean;
            bankrupt_day: number | null;
            stopped_reason: string;
            operations_count: number;
            customers_total: number;
            units_sold: number;
            units_lost: number;
            /** Format: decimal */
            revenue: string;
            /** Format: decimal */
            result: string;
            days: components["schemas"]["SimulatedDay"][];
            reconcile: components["schemas"]["ReconcileReport"];
            message: string;
        };
        /**
         * @description * `ABOVE_THRESHOLD` - Остаток не ниже порога
         *     * `IN_TRANSIT` - С учётом товара в пути запаса хватает
         *     * `TARGET_BELOW_THRESHOLD` - Цель запаса не выше порога
         *     * `NO_CAPACITY` - Нет места на полке
         *     * `RESERVE` - Резерв денег на расходы
         *     * `NO_FUNDS` - Не хватает денег
         *     * `OVERRIDDEN` - Перекрыто правилом на товар
         *     * `NOT_IN_ASSORTMENT` - Товара нет в ассортименте
         * @enum {string}
         */
        SkipReasonEnum: "ABOVE_THRESHOLD" | "IN_TRANSIT" | "TARGET_BELOW_THRESHOLD" | "NO_CAPACITY" | "RESERVE" | "NO_FUNDS" | "OVERRIDDEN" | "NOT_IN_ASSORTMENT";
        /**
         * @description * `KIOSK` - Ларёк
         *     * `SHOP` - Магазин
         *     * `CHAIN` - Сеть
         * @enum {string}
         */
        StageEnum: "KIOSK" | "SHOP" | "CHAIN";
        Store: {
            readonly id: number;
            /** Название */
            readonly name: string;
            /** Формат */
            readonly kind: components["schemas"]["StoreKindEnum"];
            readonly kind_display: string;
            /**
             * Касса
             * Format: decimal
             */
            readonly cash_balance: string;
            /** Открыта в день */
            readonly opened_on_day: number;
            /**
             * Аренда в день
             * Format: decimal
             */
            readonly daily_rent: string;
            /**
             * Зарплата в день
             * Format: decimal
             */
            readonly daily_salary: string;
        };
        /**
         * @description * `KIOSK` - Ларёк
         *     * `SHOP` - Магазин
         * @enum {string}
         */
        StoreKindEnum: "KIOSK" | "SHOP";
        StoreProduct: {
            readonly id: number;
            /** Точка */
            readonly store: number;
            /** Товар */
            readonly product: number;
            readonly product_code: string;
            readonly product_name: string;
            readonly category: string;
            /** Остаток, шт. */
            readonly stock: number;
            /** Вместимость, шт. */
            readonly capacity: number;
            /**
             * Цена продажи
             * Format: decimal
             */
            readonly sale_price: string;
            /** Format: decimal */
            readonly purchase_price: string;
            /**
             * Средняя себестоимость единицы
             * Format: decimal
             */
            readonly avg_cost: string;
            /** В ассортименте */
            readonly is_active: boolean;
            /**
             * Format: decimal
             * @description Ожидаемый спрос, шт./день (то же, что использует автоправило)
             */
            readonly expected_demand: string | null;
            /** @description Действующее на товар активное правило (с учётом перекрытия) */
            readonly automation_rule: number | null;
        };
        StoreProductCreateRequest: {
            store: number;
            /** @description id товара справочника */
            product: number;
        };
        /**
         * @description * `MANUAL` - Вручную
         *     * `RULE` - Автоправило
         *     * `SIMULATION` - Симуляция
         *     * `SYSTEM` - Система
         * @enum {string}
         */
        TriggeredByEnum: "MANUAL" | "RULE" | "SIMULATION" | "SYSTEM";
        /**
         * @description * `CAPITAL_INIT` - Стартовый капитал
         *     * `SALE` - Продажа
         *     * `PURCHASE` - Поставка
         *     * `EXPENSE` - Расход
         *     * `UPGRADE` - Инвестиция (развитие)
         *     * `CASH_TRANSFER_OUT` - Перевод денег: списание
         *     * `CASH_TRANSFER_IN` - Перевод денег: зачисление
         *     * `OWNER_WITHDRAWAL` - Изъятие владельцем
         * @enum {string}
         */
        TypeEnum: "CAPITAL_INIT" | "SALE" | "PURCHASE" | "EXPENSE" | "UPGRADE" | "CASH_TRANSFER_OUT" | "CASH_TRANSFER_IN" | "OWNER_WITHDRAWAL";
        UpgradeResult: {
            message: string;
            from_stage: string;
            to_stage: string;
            /** Format: decimal */
            cash_before: string;
            /** Format: decimal */
            cash_after: string;
            operations: components["schemas"]["Operation"][];
            game: components["schemas"]["GameState"];
        };
        WithdrawalRequestRequest: {
            store: number;
            /** Format: decimal */
            amount: string;
            /** @default  */
            comment?: string;
        };
        /** @description Итог действия для тоста: что изменилось. */
        WithdrawalResult: {
            message: string;
            /** Format: decimal */
            cash_before: string;
            /** Format: decimal */
            cash_after: string;
            operations: components["schemas"]["Operation"][];
            /** Format: decimal */
            owner_balance: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    adaptation_logs_list: {
        parameters: {
            query?: {
                forecast__product?: number;
                forecast__store?: number;
                game_day?: number;
                /**
                 * @description * `UPDATE` - Обновление
                 *     * `RESET` - Сброс
                 */
                kind?: "RESET" | "UPDATE";
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                /** @description A search term. */
                search?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedAdaptationLogList"];
                };
            };
        };
    };
    adaptation_logs_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this изменение прогноза. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdaptationLog"];
                };
            };
        };
    };
    adaptation_reset_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdaptationReset"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    forecasts_list: {
        parameters: {
            query?: {
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                product?: number;
                /** @description A search term. */
                search?: string;
                store?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedDemandForecastList"];
                };
            };
        };
    };
    forecasts_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this прогноз спроса. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DemandForecast"];
                };
            };
        };
    };
    game_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GameState"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    game_demo_chain_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GameState"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    game_next_day_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DaySummary"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    game_reset_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GameResetRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["GameResetRequest"];
                "multipart/form-data": components["schemas"]["GameResetRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GameState"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    game_simulate_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SimulateRequestRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["SimulateRequestRequest"];
                "multipart/form-data": components["schemas"]["SimulateRequestRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SimulationResult"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    game_upgrade_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpgradeResult"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    health_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
        };
    };
    operations_list: {
        parameters: {
            query?: {
                day_from?: number;
                day_to?: number;
                /**
                 * @description * `RENT` - Аренда
                 *     * `SALARY` - Зарплата
                 *     * `DELIVERY` - Доставка
                 */
                expense_kind?: "DELIVERY" | "RENT" | "SALARY";
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                product?: number;
                purchase_order?: number;
                rule?: number;
                /** @description A search term. */
                search?: string;
                store?: number;
                /**
                 * @description * `MANUAL` - Вручную
                 *     * `RULE` - Автоправило
                 *     * `SIMULATION` - Симуляция
                 *     * `SYSTEM` - Система
                 */
                triggered_by?: ("MANUAL" | "RULE" | "SIMULATION" | "SYSTEM")[];
                /**
                 * @description * `CAPITAL_INIT` - Стартовый капитал
                 *     * `SALE` - Продажа
                 *     * `PURCHASE` - Поставка
                 *     * `EXPENSE` - Расход
                 *     * `UPGRADE` - Инвестиция (развитие)
                 *     * `CASH_TRANSFER_OUT` - Перевод денег: списание
                 *     * `CASH_TRANSFER_IN` - Перевод денег: зачисление
                 *     * `OWNER_WITHDRAWAL` - Изъятие владельцем
                 */
                type?: ("CAPITAL_INIT" | "CASH_TRANSFER_IN" | "CASH_TRANSFER_OUT" | "EXPENSE" | "OWNER_WITHDRAWAL" | "PURCHASE" | "SALE" | "UPGRADE")[];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedOperationList"];
                };
            };
        };
    };
    operations_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this операция. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Operation"];
                };
            };
        };
    };
    products_list: {
        parameters: {
            query?: {
                /**
                 * @description * `KIOSK` - Ларёк
                 *     * `SHOP` - Магазин
                 *     * `CHAIN` - Сеть
                 */
                available_from_stage?: "CHAIN" | "KIOSK" | "SHOP";
                category?: string;
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                /** @description A search term. */
                search?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedProductList"];
                };
            };
        };
    };
    products_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this товар. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Product"];
                };
            };
        };
    };
    purchase_orders_list: {
        parameters: {
            query?: {
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                /** @description A search term. */
                search?: string;
                /**
                 * @description * `CREATED` - Создана
                 *     * `DELIVERED` - Доставлена
                 *     * `REJECTED` - Отклонена
                 */
                status?: "CREATED" | "DELIVERED" | "REJECTED";
                store?: number;
                /**
                 * @description * `MANUAL` - Вручную
                 *     * `RULE` - Автоправило
                 *     * `SIMULATION` - Симуляция
                 *     * `SYSTEM` - Система
                 */
                triggered_by?: "MANUAL" | "RULE" | "SIMULATION" | "SYSTEM";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedPurchaseOrderList"];
                };
            };
        };
    };
    purchase_orders_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OrderCreateRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["OrderCreateRequest"];
                "multipart/form-data": components["schemas"]["OrderCreateRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PurchaseOrder"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    purchase_orders_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this заявка поставщику. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PurchaseOrder"];
                };
            };
        };
    };
    purchase_orders_accept_create: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this заявка поставщику. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptResult"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Отклонено (INSUFFICIENT_FUNDS / CAPACITY_EXCEEDED, заявка в details.order) или уже обработана (ORDER_NOT_PENDING) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    reconcile_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReconcileReport"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    reports_summary_retrieve: {
        parameters: {
            query?: {
                from_day?: number;
                store?: number;
                to_day?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PeriodSummary"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    rule_logs_list: {
        parameters: {
            query?: {
                day_from?: number;
                day_to?: number;
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                product?: number;
                /**
                 * @description * `ORDER_CREATED` - Создана заявка
                 *     * `SKIPPED` - Пропущено
                 */
                result?: "ORDER_CREATED" | "SKIPPED";
                rule?: number;
                /** @description A search term. */
                search?: string;
                /**
                 * @description * `ABOVE_THRESHOLD` - Остаток не ниже порога
                 *     * `IN_TRANSIT` - С учётом товара в пути запаса хватает
                 *     * `TARGET_BELOW_THRESHOLD` - Цель запаса не выше порога
                 *     * `NO_CAPACITY` - Нет места на полке
                 *     * `RESERVE` - Резерв денег на расходы
                 *     * `NO_FUNDS` - Не хватает денег
                 *     * `OVERRIDDEN` - Перекрыто правилом на товар
                 *     * `NOT_IN_ASSORTMENT` - Товара нет в ассортименте
                 */
                skip_reason?: "ABOVE_THRESHOLD" | "IN_TRANSIT" | "NOT_IN_ASSORTMENT" | "NO_CAPACITY" | "NO_FUNDS" | "OVERRIDDEN" | "RESERVE" | "TARGET_BELOW_THRESHOLD";
                store?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedRuleTriggerLogList"];
                };
            };
        };
    };
    rule_logs_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this срабатывание правила. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuleTriggerLog"];
                };
            };
        };
    };
    rules_list: {
        parameters: {
            query?: {
                /**
                 * @description * `FIXED_QTY` - Заказать N шт.
                 *     * `UP_TO_COVER` - Довести запас до спроса × N дней
                 */
                action?: "FIXED_QTY" | "UP_TO_COVER";
                is_active?: boolean;
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                product?: number;
                /** @description A search term. */
                search?: string;
                store?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedAutomationRuleList"];
                };
            };
        };
    };
    rules_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RuleWriteRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["RuleWriteRequest"];
                "multipart/form-data": components["schemas"]["RuleWriteRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutomationRule"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    rules_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this автоправило. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutomationRule"];
                };
            };
        };
    };
    rules_partial_update: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this автоправило. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["PatchedRuleWriteRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["PatchedRuleWriteRequest"];
                "multipart/form-data": components["schemas"]["PatchedRuleWriteRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AutomationRule"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    sales_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaleRequestRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["SaleRequestRequest"];
                "multipart/form-data": components["schemas"]["SaleRequestRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionResult"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    store_products_list: {
        parameters: {
            query?: {
                is_active?: boolean;
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                product__category?: string;
                /** @description A search term. */
                search?: string;
                store?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedStoreProductList"];
                };
            };
        };
    };
    store_products_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StoreProductCreateRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["StoreProductCreateRequest"];
                "multipart/form-data": components["schemas"]["StoreProductCreateRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StoreProduct"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    store_products_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this товар в точке. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StoreProduct"];
                };
            };
        };
    };
    store_products_partial_update: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this товар в точке. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["PatchedStoreProductUpdateRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["PatchedStoreProductUpdateRequest"];
                "multipart/form-data": components["schemas"]["PatchedStoreProductUpdateRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StoreProduct"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    stores_list: {
        parameters: {
            query?: {
                /** @description Which field to use when ordering the results. */
                ordering?: string;
                /** @description A page number within the paginated result set. */
                page?: number;
                /** @description Number of results to return per page. */
                page_size?: number;
                /** @description A search term. */
                search?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaginatedStoreList"];
                };
            };
        };
    };
    stores_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this точка. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Store"];
                };
            };
        };
    };
    stores_assortment_options_retrieve: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                /** @description A unique integer value identifying this точка. */
                id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssortmentOptions"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    stores_open_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OpenStoreRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["OpenStoreRequest"];
                "multipart/form-data": components["schemas"]["OpenStoreRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpenStoreResult"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
    withdrawals_create: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["WithdrawalRequestRequest"];
                "application/x-www-form-urlencoded": components["schemas"]["WithdrawalRequestRequest"];
                "multipart/form-data": components["schemas"]["WithdrawalRequestRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WithdrawalResult"];
                };
            };
            /** @description Некорректные данные (VALIDATION_ERROR, INVALID_INPUT) */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Не найдено (NOT_FOUND, NO_ACTIVE_GAME) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
            /** @description Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Error"];
                };
            };
        };
    };
}
