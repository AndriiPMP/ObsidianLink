"""Process files in order and resume an interrupted run from disk."""

import json
from hashlib import sha256
from pathlib import Path


STATE_DIR = Path(__file__).resolve().parents[1] / ".queue"


def _save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def run_tasks(name, directories, tasks, steps, on_progress=None):
    """Run each step over the same ordered list of files, one step at a time."""
    scope = [str(Path(directory).resolve()) for directory in directories]
    key = sha256(json.dumps(scope).encode()).hexdigest()[:16]
    STATE_DIR.mkdir(exist_ok=True)
    manifest = STATE_DIR / f"{name}-{key}.json"
    cursor = manifest.with_suffix(".done")

    # Keep paths stable across restarts, without persisting note contents.
    by_path = {str(Path(task["path"]).absolute()): task for task in tasks}
    if manifest.exists():
        paths = json.loads(manifest.read_text(encoding="utf-8"))
        done = int(cursor.read_text(encoding="utf-8"))
    else:
        paths = list(by_path)
        done = 0
        _save(cursor, done)
        _save(manifest, paths)

    total = len(paths) * len(steps)
    if on_progress:
        on_progress(done, total)

    for index in range(done, total):
        step, position = divmod(index, len(paths))
        task = by_path.get(paths[position])
        # A file may have been moved just before the previous run stopped.
        if task is not None:
            steps[step](task)
        _save(cursor, index + 1)
        if on_progress:
            on_progress(index + 1, total)

    manifest.unlink()
    cursor.unlink()
