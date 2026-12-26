"""Local SQLite + NumPy vector storage for ObsidianLinks."""

from script.storage.index_note import process_and_add_doc
from script.storage.link_note import (
    add_similar_links_to_file,
    get_formated_paths_from_search,
    process_link,
)
from script.storage.vector_store import (
    add_document,
    count_documents,
    get_embedding,
    init_db,
    reset_db,
    search_similar,
)

__all__ = [
    "add_document",
    "add_similar_links_to_file",
    "count_documents",
    "get_embedding",
    "get_formated_paths_from_search",
    "init_db",
    "process_and_add_doc",
    "process_link",
    "reset_db",
    "search_similar",
]
