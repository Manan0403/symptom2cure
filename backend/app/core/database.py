"""Small process-local PostgreSQL connection pool for request-scoped repositories."""
from __future__ import annotations

import logging
from threading import Lock
from typing import Dict

from fastapi import Depends, HTTPException

from ..services.state import AppState, get_state

log = logging.getLogger(__name__)
_pools: Dict[str, object] = {}
_pool_lock = Lock()


def _pool_for(url: str):
    with _pool_lock:
        pool = _pools.get(url)
        if pool is None:
            from psycopg2.pool import ThreadedConnectionPool

            pool = ThreadedConnectionPool(1, 10, dsn=url, connect_timeout=5)
            _pools[url] = pool
        return pool


def warm_database_pool(url: str) -> None:
    """Open and validate the first pooled connection during app startup, not page load."""
    if not url:
        return
    pool = None
    connection = None
    try:
        pool = _pool_for(url)
        connection = pool.getconn()
        connection.autocommit = True
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        pool.putconn(connection)
        connection = None
        log.info("PostgreSQL connection pool is ready.")
    except Exception as exc:  # noqa: BLE001 - startup should still serve a clear DB error
        log.warning("Could not warm PostgreSQL connection pool at startup: %s", exc)
        if pool is not None and connection is not None:
            try:
                pool.putconn(connection, close=True)
            except Exception:
                pass


def get_db_connection(state: AppState = Depends(get_state)):
    """Borrow a pooled connection and always return it in a clean transaction state."""
    url = state.settings.db_url
    if not url:
        raise HTTPException(status_code=503, detail="The PostgreSQL database is not configured.")
    try:
        pool = _pool_for(url)
        connection = pool.getconn()
        # Runtime repositories only read. Autocommit avoids a BEGIN/ROLLBACK round trip for
        # every short API request and keeps pooled connections transaction-clean.
        connection.autocommit = True
    except Exception as exc:  # noqa: BLE001
        log.warning("PostgreSQL connection pool is unavailable: %s", exc)
        raise HTTPException(status_code=503, detail="The PostgreSQL database is unavailable.")
    reusable = True
    try:
        yield connection
    finally:
        try:
            if not connection.closed and not connection.autocommit:
                connection.rollback()
            elif connection.closed:
                reusable = False
        except Exception:
            reusable = False
            log.warning("Discarding an unhealthy PostgreSQL connection.")
        pool.putconn(connection, close=not reusable)


def close_database_pools() -> None:
    """Close process-local pools on application shutdown."""
    with _pool_lock:
        for pool in _pools.values():
            pool.closeall()
        _pools.clear()
