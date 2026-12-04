from pathlib import Path

from peewee import DatabaseError

from backend.database import database, initialize_database


MIGRATIONS_DIR = Path(__file__).with_name("migrations")


def ensure_migration_table():
    database.execute_sql(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version VARCHAR(255) PRIMARY KEY,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def has_existing_schema():
    return database.execute_sql(
        "SELECT to_regclass('public.users') IS NOT NULL "
        "AND to_regclass('public.dorms') IS NOT NULL"
    ).fetchone()[0]


def applied_versions():
    rows = database.execute_sql("SELECT version FROM schema_migrations").fetchall()
    return {row[0] for row in rows}


def run():
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        raise RuntimeError(f"У каталозі {MIGRATIONS_DIR} немає міграцій")

    initialize_database()
    with database.connection_context():
        with database.atomic():
            ensure_migration_table()
            applied = applied_versions()

            if not applied and has_existing_schema():
                baseline = migration_files[0].name
                database.execute_sql(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (baseline,),
                )
                applied.add(baseline)
                print(f"Базову схему вже існує, пропущено {baseline}")

            for migration_file in migration_files:
                version = migration_file.name
                if version in applied:
                    continue
                print(f"Застосування {version}")
                with database.cursor() as cursor:
                    cursor.execute(migration_file.read_text(encoding="utf-8"))
                database.execute_sql(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (version,),
                )


if __name__ == "__main__":
    try:
        run()
    except DatabaseError as error:
        raise SystemExit(f"Помилка міграції PostgreSQL: {error}") from error
