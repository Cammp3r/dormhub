"""Послідовне застосування SQL-міграцій із каталогу migrations/.

Кожен файл виконується один раз і реєструється в schema_migrations.
Усі нові міграції застосовуються однією транзакцією: якщо будь-яка впаде,
база залишиться в попередньому стані.
"""
from pathlib import Path

import psycopg2

from backend import database

MIGRATIONS_DIR = Path(__file__).with_name("migrations")


def run(verbose: bool = True) -> list[str]:
    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not migration_files:
        raise RuntimeError(f"У каталозі {MIGRATIONS_DIR} немає міграцій")

    applied_now = []
    with database.transaction() as conn, conn.cursor() as cur:
        # Не даємо двом процесам API мігрувати одночасно.
        cur.execute("SELECT pg_advisory_xact_lock(424242)")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cur.execute("SELECT version FROM schema_migrations")
        applied = {row[0] for row in cur.fetchall()}

        for migration_file in migration_files:
            version = migration_file.name
            if version in applied:
                continue
            if verbose:
                print(f"Застосування {version}")
            cur.execute(migration_file.read_text(encoding="utf-8"))
            cur.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
            applied_now.append(version)
    return applied_now


if __name__ == "__main__":
    try:
        run()
    except psycopg2.Error as error:
        raise SystemExit(f"Помилка міграції PostgreSQL: {error}") from error
