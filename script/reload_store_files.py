"""Reload the SQLite vector store from the existing STORE_FILES directory."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from script.check_store_files import get_store_files, validate_store_files
from script.others.files_process import get_files_data
from script.storage.index_note import process_and_add_doc
from script.storage.vector_store import reset_db


def reload_store_files(
    on_progress: Callable[[int, int], None] | None = None,
    *,
    db_path: str | os.PathLike[str] | None = None,
    base_dir: str | os.PathLike[str] | None = None,
) -> int:
    """Reindex the SQLite vector store from current STORE_FILES without changing it.

    Steps:
    1. Read the current STORE_FILES path (leaving .env and os.environ untouched).
    2. Validate that it exists and is a directory.
    3. Delete the existing SQLite vector store and recreate an empty schema.
    4. Generate embeddings for all readable files (picking up moved and new files)
       and insert them into SQLite (no backups, no modifications to source notes).
    """
    current_store = get_store_files()
    ok, message = validate_store_files(current_store)
    if not ok:
        raise ValueError(message)

    resolved_store = str(Path(current_store).expanduser().resolve())
    resolved_base = str(base_dir) if base_dir is not None else os.getenv("BASE_DIR")

    reset_db(db_path=db_path)

    tasks = get_files_data(target_dir=resolved_store, base_dir=resolved_base or Path(resolved_store))
    total = len(tasks)
    if on_progress:
        on_progress(0, total)

    for index, task in enumerate(tasks, start=1):
        process_and_add_doc(task, db_path=db_path)
        if on_progress:
            on_progress(index, total)

    return total
