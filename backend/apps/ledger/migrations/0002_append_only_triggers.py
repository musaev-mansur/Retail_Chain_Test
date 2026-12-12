"""Триггеры PostgreSQL: денежный журнал только для добавления.

Вторая линия защиты после AppendOnlyModel/AppendOnlyQuerySet: ловит UPDATE/DELETE сырым SQL,
через _base_manager и любые обходы ORM. SQLSTATE 23001 (restrict_violation) → IntegrityError.

TRUNCATE намеренно не запрещён: им пользуется тестовый раннер Django (flush) для
TransactionTestCase. Ограничение описано в README.
"""

from django.db import migrations

APPEND_ONLY_TABLES = ("ledger_operation", "ledger_operationline", "ledger_ownerwithdrawal")

CREATE_FUNCTION = """
CREATE OR REPLACE FUNCTION ledger_forbid_modification() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Таблица % только для добавления: % запрещён', TG_TABLE_NAME, TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$ LANGUAGE plpgsql;
"""

DROP_FUNCTION = "DROP FUNCTION IF EXISTS ledger_forbid_modification();"


def _create_trigger(table: str) -> str:
    return (
        f"CREATE TRIGGER {table}_append_only "
        f"BEFORE UPDATE OR DELETE ON {table} "
        f"FOR EACH ROW EXECUTE FUNCTION ledger_forbid_modification();"
    )


def _drop_trigger(table: str) -> str:
    return f"DROP TRIGGER IF EXISTS {table}_append_only ON {table};"


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=CREATE_FUNCTION, reverse_sql=DROP_FUNCTION),
        *(
            migrations.RunSQL(sql=_create_trigger(t), reverse_sql=_drop_trigger(t))
            for t in APPEND_ONLY_TABLES
        ),
    ]
