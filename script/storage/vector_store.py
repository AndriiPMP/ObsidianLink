"""SQLite + NumPy local vector store with cosine similarity search."""

from __future__ import annotations

from contextlib import closing
import os
import sqlite3
import time
from collections.abc import Sequence
from pathlib import Path

import numpy as np

import configuration


def _resolve_db_path(db_path: str | os.PathLike[str] | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env_override = os.getenv("VECTOR_DB_PATH", "").strip()
    if env_override:
        return Path(env_override)
    return Path(configuration.VECTOR_DB_PATH)


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def _normalize_vector(vector: Sequence[float] | np.ndarray) -> np.ndarray:
    arr = np.asarray(vector, dtype=np.float32).reshape(-1)
    if arr.size == 0:
        raise ValueError("Embedding vector must not be empty")
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr


def init_db(db_path: str | os.PathLike[str] | None = None) -> Path:
    """Ensure the SQLite database and notes table exist."""
    resolved = _resolve_db_path(db_path)
    with closing(_connect(resolved)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                formated_path TEXT PRIMARY KEY,
                full_path TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding BLOB NOT NULL,
                dimensions INTEGER NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.commit()
    return resolved


def reset_db(db_path: str | os.PathLike[str] | None = None) -> Path:
    """Remove the existing SQLite vector store (including WAL/SHM files) and recreate it."""
    resolved = _resolve_db_path(db_path)
    for candidate in (
        resolved,
        resolved.with_name(f"{resolved.name}-wal"),
        resolved.with_name(f"{resolved.name}-shm"),
    ):
        if candidate.exists():
            candidate.unlink()
    return init_db(resolved)


def add_document(
    formated_path: str,
    full_path: str,
    content: str,
    vector: Sequence[float] | np.ndarray,
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    """Upsert a note and its normalized float32 embedding into SQLite."""
    resolved = init_db(db_path)
    arr = _normalize_vector(vector)
    with closing(_connect(resolved)) as conn:
        conn.execute(
            """
            INSERT INTO notes (formated_path, full_path, content, embedding, dimensions, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(formated_path) DO UPDATE SET
                full_path = excluded.full_path,
                content = excluded.content,
                embedding = excluded.embedding,
                dimensions = excluded.dimensions,
                updated_at = excluded.updated_at
            """,
            (
                formated_path,
                full_path,
                content,
                arr.tobytes(),
                int(arr.size),
                time.time(),
            ),
        )
        conn.commit()


def get_embedding(
    formated_path: str,
    db_path: str | os.PathLike[str] | None = None,
) -> np.ndarray | None:
    """Return the stored normalized float32 embedding for formated_path, if present."""
    resolved = _resolve_db_path(db_path)
    if not resolved.is_file():
        return None
    with closing(_connect(resolved)) as conn:
        row = conn.execute(
            "SELECT embedding, dimensions FROM notes WHERE formated_path = ?",
            (formated_path,),
        ).fetchone()
    if row is None:
        return None
    blob, dims = row
    arr = np.frombuffer(blob, dtype=np.float32)
    if arr.size != dims:
        return None
    return arr.copy()


def count_documents(db_path: str | os.PathLike[str] | None = None) -> int:
    """Return the number of indexed notes in SQLite (0 if DB not created yet)."""
    resolved = _resolve_db_path(db_path)
    if not resolved.is_file():
        return 0
    try:
        with closing(_connect(resolved)) as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='notes'"
            ).fetchone()
            if not row or row[0] == 0:
                return 0
            count_row = conn.execute("SELECT COUNT(*) FROM notes").fetchone()
            return int(count_row[0]) if count_row else 0
    except sqlite3.Error:
        return 0


def search_similar(
    query_vector: Sequence[float] | np.ndarray,
    limit: int | None = None,
    min_score: float | None = None,
    db_path: str | os.PathLike[str] | None = None,
    base_dir: str | os.PathLike[str] | None = None,
    prune_missing: bool = True,
) -> list[dict[str, object]]:
    """Find top-k notes by cosine similarity using vectorized NumPy dot product.

    When base_dir points to an existing directory, indexed paths that no longer
    exist on disk are skipped (and optionally pruned from SQLite so moved notes
    do not produce broken links).
    """
    resolved = _resolve_db_path(db_path)
    if not resolved.is_file():
        return []

    query_arr = _normalize_vector(query_vector)
    dims = int(query_arr.size)
    max_results = configuration.LINKS_LIMIT if limit is None else int(limit)
    threshold = configuration.SIMILARITY_THRESHOLD if min_score is None else float(min_score)

    base_path = Path(base_dir) if base_dir else None
    check_files = bool(base_path and base_path.is_dir())

    with closing(_connect(resolved)) as conn:
        rows = conn.execute(
            "SELECT formated_path, full_path, embedding FROM notes WHERE dimensions = ?",
            (dims,),
        ).fetchall()

        if not rows:
            return []

        valid_meta: list[tuple[str, str]] = []
        valid_vectors: list[np.ndarray] = []
        stale_keys: list[str] = []

        for formated_path, full_path, blob in rows:
            if check_files and base_path is not None:
                candidate = base_path / formated_path
                if not candidate.is_file():
                    stale_keys.append(formated_path)
                    continue
            vec = np.frombuffer(blob, dtype=np.float32)
            if vec.size != dims:
                continue
            valid_meta.append((formated_path, full_path))
            valid_vectors.append(vec)

        if prune_missing and stale_keys:
            conn.executemany(
                "DELETE FROM notes WHERE formated_path = ?",
                [(key,) for key in stale_keys],
            )
            conn.commit()

    if not valid_vectors or max_results <= 0:
        return []

    matrix = np.vstack(valid_vectors)
    scores = matrix @ query_arr

    passing_idx = np.flatnonzero(scores >= threshold)
    if passing_idx.size == 0:
        return []

    passing_scores = scores[passing_idx]
    order = np.argsort(passing_scores)[::-1][:max_results]

    results: list[dict[str, object]] = []
    for pos in order:
        row_idx = int(passing_idx[int(pos)])
        formated_path, full_path = valid_meta[row_idx]
        results.append(
            {
                "formated_path": formated_path,
                "full_path": full_path,
                "score": float(scores[row_idx]),
            }
        )
    return results
