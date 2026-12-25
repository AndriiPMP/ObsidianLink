import os
from threading import Event

from script.others.file_movement import move_file_by_model
from script.others.files_for_movement import build_payloads
from script.task_queue import run_tasks

task_done = Event()


def sort_files(on_progress=None):
    try:
        run_tasks(
            "sort",
            (os.environ["TARGET_DIR"], os.environ["SORT_DIR"]),
            build_payloads(),
            (move_file_by_model,),
            on_progress,
        )
    finally:
        task_done.set()
