from contextlib import contextmanager

from peewee import PostgresqlDatabase

from db import get_database_settings


database = PostgresqlDatabase(None)
_initialized = False


def initialize_database(settings=None):
    global _initialized
    if settings is not None or not _initialized:
        if not database.is_closed():
            database.close()
        config = dict(settings or get_database_settings())
        name = config.pop("database")
        database.init(name, **config)
        _initialized = True
    return database


@contextmanager
def connection():
    initialize_database()
    with database.connection_context():
        yield


@contextmanager
def transaction():
    with connection(), database.atomic():
        yield
