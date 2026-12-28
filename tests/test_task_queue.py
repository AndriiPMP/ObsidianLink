import asyncio
from unittest.mock import Mock

import pytest
from textual.widgets import Input, ProgressBar, Static

from script import task_queue
from script.assembled import assembled_create_links as links
from script.storage import index_note, link_note
from tui.app import ObsidianAuto


@pytest.fixture
def source(tmp_path, monkeypatch):
    folder = tmp_path / "notes"
    folder.mkdir()
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    monkeypatch.setenv("TARGET_DIR", str(folder))
    monkeypatch.setenv("STORE_FILES", str(folder))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(task_queue, "STATE_DIR", tmp_path / ".queue")
    return folder


def test_resume_in_second_pass_and_keep_original_order(source):
    tasks = [{"path": "a"}, {"path": "b"}]
    index = Mock()
    link = Mock(side_effect=[None, RuntimeError("interrupted")])
    with pytest.raises(RuntimeError, match="interrupted"):
        task_queue.run_tasks("links", [source], tasks, (index, link))
    assert index.call_count == 2
    assert link.call_count == 2

    other = Mock()
    task_queue.run_tasks("other", [source], tasks, (other,))
    task_queue.run_tasks("links", [source.parent], tasks, (other,))
    assert other.call_count == 4

    retry = Mock()
    progress = []
    task_queue.run_tasks(
        "links", [source], tasks[::-1], (index, retry),
        lambda done, total: progress.append((done, total)),
    )
    assert index.call_count == 2
    retry.assert_called_once_with(tasks[1])
    assert progress == [(3, 4), (4, 4)]
    assert not list(task_queue.STATE_DIR.iterdir())


def test_index_then_link_and_backup(source, monkeypatch):
    for name in ("один", "два"):
        (source / f"{name}.md").write_text(name, encoding="utf-8")
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.5, 0.5])
    monkeypatch.setattr(link_note, "generate_embedding", lambda text: [0.5, 0.5])
    progress = []
    links.create_links(lambda done, total: progress.append((done, total)))

    assert progress == [(n, 4) for n in range(5)]
    for name, other in (("один", "два"), ("два", "один")):
        note = (source / f"{name}.md").read_text(encoding="utf-8")
        assert note.strip() == f"{name}\n\n - [[notes/{other}]]"
        backup = source.parent / "backups" / "notes_1" / f"{name}.md"
        assert backup.read_text(encoding="utf-8") == name


def test_save_retries_on_windows_permission_error(tmp_path, monkeypatch):
    target = tmp_path / "state.done"
    target.write_text("1", encoding="utf-8")
    attempts = 0
    real_replace = type(target).replace

    def flaky_replace(self, dst):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise PermissionError(5, "Access is denied")
        return real_replace(self, dst)

    monkeypatch.setattr(type(target), "replace", flaky_replace)
    monkeypatch.setattr(task_queue.time, "sleep", lambda _s: None)

    task_queue._save(target, 2)

    assert attempts == 3
    assert target.read_text(encoding="utf-8") == "2"
    assert not target.with_suffix(".tmp").exists()


def test_empty_queue(source):
    report = Mock()
    links.create_links(report)
    report.assert_called_once_with(0, 0)
    assert not list(task_queue.STATE_DIR.iterdir())


def test_progress_screen(source, monkeypatch):
    monkeypatch.chdir(source.parent)  # Keep the TUI's .env file in the test directory.
    (source / "a.md").write_text("first", encoding="utf-8")
    (source / "b.md").write_text("second", encoding="utf-8")
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.5, 0.5])
    monkeypatch.setattr(link_note, "generate_embedding", lambda text: [0.5, 0.5])

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.press("enter")
            app.screen.query_one("#target-dir", Input).value = str(source)
            await pilot.click("#start")
            await pilot.click("#yes")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert "[[notes/b]]" in (source / "a.md").read_text(encoding="utf-8")
            assert app.screen.query_one(ProgressBar).percentage == 1
            assert "завершена" in str(app.screen.query_one("#files-left", Static).content)
            await pilot.click("#to-option")
            await pilot.pause()
            assert app.screen.query_one("#options-list")

    asyncio.run(run())
