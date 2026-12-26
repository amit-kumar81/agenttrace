"""Connects to PostgreSQL."""

import os
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Matches docker-compose.yml. On a real server, set DATABASE_URL instead.
LOCAL_DATABASE = "postgresql://agenttrace:agenttrace@localhost:5544/agenttrace"


def open_pool():
    """Open a pool: a few connections kept ready and shared between requests.

    Opening a new connection for every request would be slow.
    """
    pool = ConnectionPool(
        os.environ.get("DATABASE_URL", LOCAL_DATABASE),
        min_size=1,
        max_size=5,
        kwargs={
            "row_factory": dict_row,  # rows come back as dictionaries
            # Neon shares its connections between apps, which can break
            # PostgreSQL's prepared statements, so don't use them.
            "prepare_threshold": None,
        },
        check=ConnectionPool.check_connection,  # replace connections that died
        open=False,
    )
    try:
        pool.open(wait=True, timeout=10)
        with pool.connection() as db:
            db.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    except BaseException:
        pool.close()
        raise
    return pool
