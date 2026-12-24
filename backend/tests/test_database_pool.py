"""Connection limit behaviour against a simulated slow database. No network."""
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import psycopg2
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.app.core import database
from backend.app.core.config import Settings
from backend.app.services.state import AppState, get_state


class FakeServer:
    def __init__(self, query_seconds=0.03):
        self.query_seconds = query_seconds
        self.opened = 0
        self.busy = 0
        self.most_busy = 0
        self.connections = []
        self.lock = threading.Lock()

    def connect(self, *_args, **_kwargs):
        with self.lock:
            self.opened += 1
        connection = FakeConnection(self)
        self.connections.append(connection)
        return connection


class FakeConnection:
    class info:
        transaction_status = 0

    def __init__(self, server):
        self.server, self.closed, self.autocommit, self.dropped = server, 0, False, False

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def execute(self, _sql):
        if self.dropped:
            self.closed = 2
            raise psycopg2.OperationalError("server closed the connection unexpectedly")

    def rollback(self):
        pass

    def close(self):
        self.closed = 1


@pytest.fixture
def api(monkeypatch):
    server = FakeServer()
    monkeypatch.setattr(psycopg2, "connect", server.connect)
    monkeypatch.setattr(database, "_pools", {})
    app = FastAPI()
    app.dependency_overrides[get_state] = lambda: AppState(Settings(db_url="fake", frontend_dist=None))

    @app.get("/read")
    def read(connection=Depends(database.get_db_connection)):
        with server.lock:
            server.busy += 1
            server.most_busy = max(server.most_busy, server.busy)
        try:
            time.sleep(server.query_seconds)
            connection.execute("SELECT 1")
        finally:
            with server.lock:
                server.busy -= 1
        return "ok"

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client, server


def burst(client, count):
    with ThreadPoolExecutor(count) as executor:
        return Counter(executor.map(lambda _: client.get("/read").status_code, range(count)))


def test_a_large_burst_waits_instead_of_failing_and_reuses_connections(api):
    client, server = api
    assert burst(client, 80) == {200: 80}
    assert server.most_busy <= database.MAX_CONNECTIONS
    assert burst(client, 80) == {200: 80}
    assert server.opened <= database.MAX_CONNECTIONS


def test_waiting_too_long_reports_busy_and_then_recovers(api, monkeypatch):
    client, server = api
    monkeypatch.setattr(database, "MAX_WAIT_SECONDS", 0.05)
    server.query_seconds = 0.4
    result = burst(client, database.MAX_CONNECTIONS + 4)
    assert result == {200: database.MAX_CONNECTIONS, 503: 4}
    server.query_seconds = 0
    assert burst(client, database.MAX_CONNECTIONS) == {200: database.MAX_CONNECTIONS}


def test_a_connection_dropped_while_idle_is_replaced(api, monkeypatch):
    client, server = api
    assert client.get("/read").status_code == 200
    server.connections[0].dropped = True
    monkeypatch.setattr(database, "CHECK_AFTER_IDLE_SECONDS", 0)
    assert client.get("/read").status_code == 200
    assert server.opened == 2 and server.connections[0].closed


def test_a_connection_lost_during_a_request_is_not_reused(api):
    client, server = api
    assert client.get("/read").status_code == 200
    server.connections[0].dropped = True
    assert client.get("/read").status_code == 500
    assert client.get("/read").status_code == 200
    assert server.opened == 2
