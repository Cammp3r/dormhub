"""Доступ до PostgreSQL: пул з'єднань, транзакції та короткі SQL-хелпери.

Усі запити параметризовані (`%s`), рядки повертаються як dict.
`transaction()` можна вкладати: внутрішні блоки використовують з'єднання
зовнішнього, а фіксація чи відкат відбувається один раз на виході з
зовнішнього блоку.
"""
from contextlib import contextmanager
from contextvars import ContextVar

import psycopg2
import psycopg2.extras
from psycopg2.pool import ThreadedConnectionPool

from backend.config import settings

_pool: ThreadedConnectionPool | None = None
_pool_dsn: dict | None = None
_current = ContextVar("db_connection", default=None)


def connection_settings(database: str | None = None) -> dict:
    return {
        "host": settings.db_host,
        "port": settings.db_port,
        "dbname": database or settings.db_name,
        "user": settings.db_user,
        "password": settings.db_password,
    }


def init_pool(dsn: dict | None = None) -> None:
    """Створює (або перестворює для іншої бази) пул з'єднань."""
    global _pool, _pool_dsn
    dsn = dsn or connection_settings()
    if _pool is not None and _pool_dsn == dsn:
        return
    close_pool()
    _pool = ThreadedConnectionPool(
        1,
        settings.db_pool_max,
        options=f"-c timezone={settings.timezone}",
        **dsn,
    )
    _pool_dsn = dsn


def close_pool() -> None:
    global _pool, _pool_dsn
    if _pool is not None:
        _pool.closeall()
    _pool = None
    _pool_dsn = None


@contextmanager
def transaction():
    existing = _current.get()
    if existing is not None:
        yield existing
        return
    if _pool is None:
        init_pool()
    conn = _pool.getconn()
    token = _current.set(conn)
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        _current.reset(token)
        _pool.putconn(conn)


def _cursor(conn):
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


def fetch_all(sql: str, params=()) -> list[dict]:
    with transaction() as conn, _cursor(conn) as cur:
        cur.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]


def fetch_one(sql: str, params=()) -> dict | None:
    with transaction() as conn, _cursor(conn) as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None


def fetch_val(sql: str, params=()):
    with transaction() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row is not None else None


def execute(sql: str, params=()) -> int:
    """Виконує запит і повертає кількість змінених рядків."""
    with transaction() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def check_connection() -> bool:
    return fetch_val("SELECT 1") == 1
