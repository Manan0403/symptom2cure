"""Small process-local PostgreSQL connection pool for request-scoped repositories."""
from __future__ import annotations

import asyncio
import logging
import time
from threading import Lock
from typing import Dict
from weakref import WeakKeyDictionary

import anyio
from fastapi import Depends, HTTPException
from fastapi.concurrency import run_in_threadpool

from ..services.state import AppState, get_state

log = logging.getLogger(__name__)
# Keep this below "Pool Size" in Supabase's database settings (often 15), with room for the data
# loaders. Requests above this number wait their turn instead of failing.
MAX_CONNECTIONS = 8
MAX_WAIT_SECONDS = 10
# A connection unused for this long is tested first, because the server may have closed it.
CHECK_AFTER_IDLE_SECONDS = 30

_pools: Dict[str, object] = {}
_pool_lock = Lock()
_last_used: WeakKeyDictionary = WeakKeyDictionary()
_slots_by_loop: WeakKeyDictionary = WeakKeyDictionary()


def _slots() -> anyio.Semaphore:
    loop = asyncio.get_running_loop()
    if loop not in _slots_by_loop:
        _slots_by_loop[loop] = anyio.Semaphore(MAX_CONNECTIONS)
    return _slots_by_loop[loop]


def _pool_for(url: str):
    with _pool_lock:
        pool = _pools.get(url)
        if pool is None:
            from psycopg2.pool import ThreadedConnectionPool

            pool = ThreadedConnectionPool(1, MAX_CONNECTIONS, dsn=url, connect_timeout=5)
            # Open one connection now, but keep every later one for reuse. psycopg2 closes returned
            # connections above `minconn`, and opening a new one is slower than most queries.
            pool.minconn = MAX_CONNECTIONS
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


def _is_alive(connection) -> bool:
    if time.monotonic() - _last_used.get(connection, 0) < CHECK_AFTER_IDLE_SECONDS:
        return True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001 - any failure means the connection cannot be used
        return False


def _borrow(url: str):
    pool = _pool_for(url)
    while True:
        connection = pool.getconn()
        try:
            # Runtime repositories only read. Autocommit avoids a BEGIN/ROLLBACK round trip for
            # every short API request and keeps pooled connections transaction-clean.
            connection.autocommit = True
            is_new = connection not in _last_used
            if is_new or _is_alive(connection):
                return pool, connection
        except Exception:
            pool.putconn(connection, close=True)
            raise
        log.info("Replacing a PostgreSQL connection that the server had closed.")
        pool.putconn(connection, close=True)


def _give_back(pool, connection) -> None:
    reusable = True
    try:
        if connection.closed:
            reusable = False
        elif not connection.autocommit:
            connection.rollback()
    except Exception:  # noqa: BLE001
        reusable = False
        log.warning("Discarding an unhealthy PostgreSQL connection.")
    _last_used[connection] = time.monotonic()
    pool.putconn(connection, close=not reusable)


async def get_db_connection(state: AppState = Depends(get_state)):
    """Lend a pooled connection for one request, waiting for a free one when all are in use.

    The wait is async on purpose: waiting inside a worker thread could use up the threads that the
    requests already holding a connection need in order to finish.
    """
    url = state.settings.db_url
    if not url:
        raise HTTPException(status_code=503, detail="The PostgreSQL database is not configured.")
    slots = _slots()
    try:
        with anyio.fail_after(MAX_WAIT_SECONDS):
            await slots.acquire()
    except TimeoutError:
        log.warning("No PostgreSQL connection became free within %s seconds.", MAX_WAIT_SECONDS)
        raise HTTPException(status_code=503, detail="The server is busy. Please try again.",
                            headers={"Retry-After": "2"})
    try:
        try:
            pool, connection = await run_in_threadpool(_borrow, url)
        except Exception as exc:  # noqa: BLE001
            log.warning("PostgreSQL connection pool is unavailable: %s", exc)
            raise HTTPException(status_code=503, detail="The PostgreSQL database is unavailable.")
        try:
            yield connection
        finally:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(_give_back, pool, connection)
    finally:
        slots.release()


def close_database_pools() -> None:
    """Close process-local pools on application shutdown."""
    with _pool_lock:
        for pool in _pools.values():
            pool.closeall()
        _pools.clear()
