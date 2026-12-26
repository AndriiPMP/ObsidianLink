import os

from script.others.create_backUp import create_backup
from script.others.files_process import get_files_data
from script.storage.index_note import process_and_add_doc
from script.storage.link_note import process_link
from script.storage.vector_store import init_db
from script.task_queue import run_tasks


def create_links(on_progress=None):
    create_backup()
    init_db()
    run_tasks(
        "links",
        (os.environ["TARGET_DIR"], os.environ["BASE_DIR"]),
        get_files_data(),
        (process_and_add_doc, process_link),
        on_progress,
    )
