from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg

from src.utils.config import settings


def _dsn() -> str:
    if settings.pg_dsn:
        return settings.pg_dsn
    return (
        f"host={settings.pg_host} "
        f"port={settings.pg_port} "
        f"dbname={settings.pg_database} "
        f"user={settings.pg_user} "
        f"password={settings.pg_password} "
        f"sslmode={settings.pg_sslmode}"
    )


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    with psycopg.connect(_dsn()) as conn:
        yield conn
