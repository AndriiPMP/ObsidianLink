"""Search similar notes in local SQLite + NumPy store and append Obsidian links."""

from __future__ import annotations

import os
from pathlib import Path

import configuration
from script.others.ai_integr import generate_embedding
from script.storage.vector_store import get_embedding, search_similar


def _normalize_wikilink_path(raw_path: str) -> str:
    cleaned = raw_path.replace("\\", "/")
    if cleaned.endswith(".md"):
        cleaned = cleaned[:-3]
    return cleaned


def get_formated_paths_from_search(
    content: str,
    current_formated_path: str,
    limit: int | None = None,
    min_score: float | None = None,
    db_path: str | os.PathLike[str] | None = None,
    base_dir: str | os.PathLike[str] | None = None,
) -> list[str]:
    query_vector = get_embedding(current_formated_path, db_path=db_path)
    if query_vector is None:
        query_vector = generate_embedding(content)

    max_results = configuration.LINKS_LIMIT if limit is None else int(limit)
    results = search_similar(
        query_vector=query_vector,
        limit=max_results,
        min_score=min_score,
        db_path=db_path,
        base_dir=base_dir,
    )

    current_norm = _normalize_wikilink_path(current_formated_path)
    paths: list[str] = []
    seen: set[str] = set()

    for result in results:
        formated_path = result.get("formated_path")
        if not formated_path:
            continue
        link_path = _normalize_wikilink_path(str(formated_path))
        if link_path == current_norm or link_path in seen:
            continue
        seen.add(link_path)
        paths.append(link_path)

    return paths


def add_similar_links_to_file(task: dict, paths: list[str]) -> None:
    file_path = task.get("path")
    if not file_path or not paths:
        return

    existing = Path(file_path).read_text(encoding="utf-8") if Path(file_path).is_file() else ""
    new_paths = [p for p in paths if f"[[{p}]]" not in existing]
    if not new_paths:
        return

    links = "\n\n" + "".join(f" - [[{path}]]\n" for path in new_paths)
    with open(file_path, "a", encoding="utf-8") as f:
        f.write(links)


def process_link(
    task: dict,
    db_path: str | os.PathLike[str] | None = None,
) -> None:
    base_dir = os.getenv("BASE_DIR")
    paths = get_formated_paths_from_search(
        content=task["content"],
        current_formated_path=task["formated_path"],
        limit=configuration.LINKS_LIMIT,
        min_score=configuration.SIMILARITY_THRESHOLD,
        db_path=db_path,
        base_dir=base_dir,
    )
    if paths:
        add_similar_links_to_file(task, paths)
