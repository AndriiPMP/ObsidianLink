"""Generate embeddings and upsert notes into the local SQLite + NumPy store."""

from __future__ import annotations

import os

from script.others.ai_integr import generate_embedding
from script.storage.vector_store import add_document


def process_and_add_doc(
    task: dict,
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    file_path = task.get("path")
    formated_path = task.get("formated_path")
    content = task.get("content")

    embedding = generate_embedding(content)
    add_document(
        formated_path=formated_path,
        full_path=file_path,
        content=content,
        vector=embedding,
        db_path=db_path,
    )
