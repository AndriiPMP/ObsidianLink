"""Reset SQLite vector store, save STORE_FILES, back up notes, and rebuild embeddings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from script.check_store_files import set_store_files, validate_store_files
from script.others.files_process import get_files_data
from script.storage.index_note import process_and_add_doc
from script.storage.vector_store import reset_db


def rebuild_store_files(
    new_store_files: str | os.PathLike[str],
    on_progress: Callable[[int, int], None] | None = None,
    *,
    db_path: str | os.PathLike[str] | None = None,
    env_path: str | os.PathLike[str] | None = None,
    base_dir: str | os.PathLike[str] | None = None,
) -> int:
    """Replace the SQLite vector store with embeddings from new_store_files.

    Steps:
    1. Validate new_store_files is an existing directory.
    2. Delete the existing SQLite vector store and recreate an empty schema.
    3. Save new_store_files to STORE_FILES in .env and os.environ.
    4. Generate embeddings for all readable files and insert them into SQLite
       (indexing only; no links are added to notes and no files are modified).
    """
    ok, message = validate_store_files(str(new_store_files))
    if not ok:
        raise ValueError(message)

    reset_db(db_path=db_path)
    resolved_store = set_store_files(new_store_files, env_path=env_path)
    resolved_base = str(base_dir) if base_dir is not None else os.getenv("BASE_DIR")

    tasks = get_files_data(target_dir=resolved_store, base_dir=resolved_base or Path(resolved_store))
    total = len(tasks)
    if on_progress:
        on_progress(0, total)

    for index, task in enumerate(tasks, start=1):
        process_and_add_doc(task, db_path=db_path)
        if on_progress:
            on_progress(index, total)

    return total
