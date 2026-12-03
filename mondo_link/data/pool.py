"""Bounded read-only SQLite connection pool for MondoRepository."""

from __future__ import annotations

import queue
import sqlite3
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from mondo_link.exceptions import DataUnavailableError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

_DEFAULT_POOL_SIZE = 4
_CLOSE_WAIT_S = 0.05


class ReadOnlySqlitePool:
    """Small bounded pool of read-only SQLite connections.

    Lazily opens connections up to ``maxsize``, applies read-only/memory
    PRAGMAs, and guarantees every checked-out connection is closed once
    :meth:`close` is called.
    """

    def __init__(self, db_path: Path, *, maxsize: int = _DEFAULT_POOL_SIZE) -> None:
        self._uri = db_path.resolve().as_uri() + "?mode=ro"
        self._maxsize = max(1, maxsize)
        self._pool: queue.LifoQueue[sqlite3.Connection] = queue.LifoQueue(maxsize=self._maxsize)
        self._lock = threading.Lock()
        self._created = 0
        self._closed = False
        # Eagerly open one connection so invalid/unopenable DBs fail at construction.
        first = self._open_connection()
        self._created = 1
        self._pool.put_nowait(first)

    def _open_connection(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(self._uri, uri=True, check_same_thread=False)
        except sqlite3.Error as exc:  # pragma: no cover - rare OS-level failure
            raise DataUnavailableError("The Mondo database could not be opened.") from exc
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only = ON")
            conn.execute("PRAGMA temp_store = MEMORY")
            conn.execute("PRAGMA cache_size = -2000")
        except sqlite3.Error as exc:
            conn.close()
            raise DataUnavailableError("The Mondo database could not be opened.") from exc
        return conn

    def _is_closed(self) -> bool:
        return self._closed

    def _acquire(self) -> sqlite3.Connection:
        create = False
        with self._lock:
            if self._is_closed():
                raise DataUnavailableError("The Mondo database connection pool is closed.")
            try:
                return self._pool.get_nowait()
            except queue.Empty:
                if self._created < self._maxsize:
                    self._created += 1
                    create = True
        if create:
            try:
                conn = self._open_connection()
            except BaseException:
                with self._lock:
                    self._created -= 1
                raise
            with self._lock:
                if self._is_closed():
                    conn.close()
                    raise DataUnavailableError("The Mondo database connection pool is closed.")
            return conn
        while True:
            try:
                conn = self._pool.get(timeout=_CLOSE_WAIT_S)
                break
            except queue.Empty:
                with self._lock:
                    if self._is_closed():
                        raise DataUnavailableError(
                            "The Mondo database connection pool is closed."
                        ) from None
        with self._lock:
            if self._is_closed():
                conn.close()
                raise DataUnavailableError("The Mondo database connection pool is closed.")
        return conn

    def _release(self, conn: sqlite3.Connection) -> None:
        with self._lock:
            if self._closed:
                conn.close()
                return
            try:
                self._pool.put_nowait(conn)
            except queue.Full:  # pragma: no cover - defensive
                conn.close()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Check out a pooled read-only connection and return it on exit."""
        conn = self._acquire()
        try:
            yield conn
        finally:
            self._release(conn)

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        """Execute a read query on a pooled connection and return one row."""
        with self.connection() as conn:
            row: sqlite3.Row | None = conn.execute(sql, params).fetchone()
            return row

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        """Execute a read query on a pooled connection and return all rows."""
        with self.connection() as conn:
            rows: list[sqlite3.Row] = conn.execute(sql, params).fetchall()
            return rows

    def close(self) -> None:
        """Mark the pool closed and close all idle pooled connections."""
        with self._lock:
            self._closed = True
            conns: list[sqlite3.Connection] = []
            while True:
                try:
                    conns.append(self._pool.get_nowait())
                except queue.Empty:
                    break
        for conn in conns:
            conn.close()
