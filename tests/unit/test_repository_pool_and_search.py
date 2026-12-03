"""Tests for bounded SQLite pool, EXISTS non-human demotion, schema indexes, and lifecycle."""

from __future__ import annotations

import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from mondo_link.constants import NON_HUMAN_ANIMAL_ROOT
from mondo_link.data.repository import MondoRepository
from mondo_link.exceptions import DataUnavailableError
from mondo_link.ingest.schema import load_schema_sql
from mondo_link.mcp.service_adapters import reset_mondo_service, set_mondo_service
from mondo_link.services.mondo_service import MondoService

HUMAN_TERM = "MONDO:0007947"
VET_TERM = "MONDO:1011155"


def _build_demotion_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript(load_schema_sql())
        terms = [
            (NON_HUMAN_ANIMAL_ROOT, "non-human animal disease", None),
            (VET_TERM, "marfanoid dysplasia in pig", "A veterinary connective tissue disorder."),
            (HUMAN_TERM, "marfanoid dysplasia", "A human connective tissue disorder."),
        ]
        conn.executemany(
            "INSERT INTO term (mondo_id, name, name_upper, definition, is_obsolete, "
            "replaced_by, consider, synonyms, subsets) VALUES (?, ?, ?, ?, 0, NULL, '[]', '[]', '[]')",
            [(mid, name, name.upper(), defn) for mid, name, defn in terms],
        )
        conn.executemany(
            "INSERT INTO term_lookup (lookup_label, mondo_id, label_type, matched_label) "
            "VALUES (?, ?, 'primary', ?)",
            [(name.upper(), mid, name) for mid, name, _ in terms],
        )
        conn.executemany(
            "INSERT INTO term_fts (mondo_id, name, synonyms, definition) VALUES (?, ?, '', ?)",
            [(mid, name, defn or "") for mid, name, defn in terms],
        )
        conn.executemany(
            "INSERT INTO synonym_trigram (mondo_id, lookup_label, label_type, matched_label) "
            "VALUES (?, ?, 'primary', ?)",
            [(mid, name, name) for mid, name, _ in terms],
        )
        conn.executemany(
            "INSERT INTO mondo_closure (mondo_id, ancestor_id) VALUES (?, ?)",
            [
                (NON_HUMAN_ANIMAL_ROOT, NON_HUMAN_ANIMAL_ROOT),
                (VET_TERM, VET_TERM),
                (VET_TERM, NON_HUMAN_ANIMAL_ROOT),
                (HUMAN_TERM, HUMAN_TERM),
            ],
        )
        conn.execute(
            "INSERT INTO meta (id, schema_version, mondo_version, term_count, obsolete_count, "
            "closure_count, xref_count, mapping_count, build_utc) "
            "VALUES (1, 4, '2026-06-01', 3, 0, 4, 0, 0, '2026-06-01T00:00:00Z')"
        )
        conn.execute("ANALYZE")
        conn.commit()
    finally:
        conn.close()


def test_pool_pragmas_and_concurrent_reads(tmp_path: Path) -> None:
    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    repo = MondoRepository(db)
    try:
        with repo._connection() as conn:
            assert conn.execute("PRAGMA query_only").fetchone()[0] == 1
            assert conn.execute("PRAGMA temp_store").fetchone()[0] == 2
            assert conn.execute("PRAGMA cache_size").fetchone()[0] == -2000

        def worker(idx: int) -> str:
            term = repo.get_term(HUMAN_TERM if idx % 2 == 0 else VET_TERM)
            assert term is not None
            hits, total = repo.search("marfanoid", limit=10, include_obsolete=False)
            assert total == 2
            assert hits[0]["mondo_id"] == HUMAN_TERM
            return term["mondo_id"]

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(worker, range(48)))
        assert len(results) == 48
        assert repo._pool._created <= 4
    finally:
        repo.close()


def test_exists_non_human_demotion_all_search_paths(tmp_path: Path) -> None:
    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    repo = MondoRepository(db)
    try:
        fts_hits, fts_total = repo.search("marfanoid", limit=10, include_obsolete=False)
        assert fts_total == 2
        assert [h["mondo_id"] for h in fts_hits] == [HUMAN_TERM, VET_TERM]

        tri_hits, tri_total = repo._search_trigram("marfanoid", limit=10, include_obsolete=False)
        assert tri_total == 2
        assert [h["mondo_id"] for h in tri_hits] == [HUMAN_TERM, VET_TERM]

        like_hits, like_total = repo._search_like("marfanoid", limit=10, include_obsolete=False)
        assert like_total == 2
        assert [h["mondo_id"] for h in like_hits] == [HUMAN_TERM, VET_TERM]
    finally:
        repo.close()


def test_pool_close_drains_and_closes_inflight_connection(tmp_path: Path) -> None:
    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    repo = MondoRepository(db)

    entered = threading.Event()
    release = threading.Event()
    held_conn: list[sqlite3.Connection] = []

    def holder() -> None:
        with repo._connection() as conn:
            held_conn.append(conn)
            entered.set()
            release.wait(timeout=5.0)

    t = threading.Thread(target=holder)
    t.start()
    assert entered.wait(timeout=5.0)

    repo.close()
    release.set()
    t.join(timeout=5.0)
    assert not t.is_alive()

    # The in-flight connection must be closed upon checkin after close().
    with pytest.raises(sqlite3.ProgrammingError):
        held_conn[0].execute("SELECT 1")

    # Subsequent reads fail closed and double-close is idempotent.
    with pytest.raises(DataUnavailableError):
        repo.get_term(HUMAN_TERM)
    repo.close()


def test_reset_mondo_service_closes_repository(tmp_path: Path) -> None:
    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    repo = MondoRepository(db)
    set_mondo_service(MondoService(repo))
    try:
        reset_mondo_service()
        with pytest.raises(DataUnavailableError):
            repo.get_term(HUMAN_TERM)
    finally:
        reset_mondo_service()


def test_reset_mondo_service_close_false_keeps_inflight_repo_open(tmp_path: Path) -> None:
    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    repo = MondoRepository(db)
    set_mondo_service(MondoService(repo))
    try:
        reset_mondo_service(close=False)
        assert repo.get_term(HUMAN_TERM) is not None
    finally:
        repo.close()
        reset_mondo_service()


def test_pool_open_connection_closes_conn_on_pragma_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mondo_link.data import pool as pool_mod

    db = tmp_path / "mondo.sqlite"
    _build_demotion_db(db)
    closed = False

    class _FailingConn:
        row_factory: object = None

        def execute(self, _sql: str) -> None:
            raise sqlite3.OperationalError("boom")

        def close(self) -> None:
            nonlocal closed
            closed = True

    monkeypatch.setattr(pool_mod.sqlite3, "connect", lambda *_a, **_kw: _FailingConn())
    with pytest.raises(DataUnavailableError):
        pool_mod.ReadOnlySqlitePool(db)
    assert closed is True


def test_schema_composite_indexes_and_builder_analyze(built_db: Path) -> None:
    conn = sqlite3.connect(built_db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        indexes = dict(
            conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"
            ).fetchall()
        )
        assert "(mondo_id, ancestor_id)" in indexes["idx_mondo_closure"]
        assert "(ancestor_id, mondo_id)" in indexes["idx_mondo_closure_anc"]
        assert "(object_id_upper, prefix)" in indexes["idx_xref_obj"]
        stat_tables = {
            r[0] for r in conn.execute("SELECT DISTINCT tbl FROM sqlite_stat1").fetchall()
        }
        assert "mondo_closure" in stat_tables
    finally:
        conn.close()


def test_npm_compose_declares_allowed_origins() -> None:
    text = Path("docker/docker-compose.npm.yml").read_text(encoding="utf-8")
    assert 'MONDO_LINK_ALLOWED_ORIGINS=["https://mondo-link.genefoundry.org"]' in text
    # Verify JSON list value parses cleanly.
    assert json.loads('["https://mondo-link.genefoundry.org"]') == [
        "https://mondo-link.genefoundry.org"
    ]
