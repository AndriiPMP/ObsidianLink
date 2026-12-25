import os

from script.mongo.mongo_get_vector import process_and_add_doc
from script.mongo.mongo_integr import create_collection_if_not_exists
from script.mongo.mongo_search import process_link
from script.others.create_backUp import create_backup
from script.others.files_process import get_files_data
from script.task_queue import run_tasks


def create_links(on_progress=None):
    create_backup()
    create_collection_if_not_exists()
    run_tasks(
        "links",
        (os.environ["TARGET_DIR"], os.environ["BASE_DIR"]),
        get_files_data(),
        (process_and_add_doc, process_link),
        on_progress,
    )
