import asyncio
from unittest.mock import Mock

import pytest
from textual.widgets import Input, ProgressBar, Static

from script import task_queue
from script.assembled import assembled_create_links as links
from script.assembled import assembled_sort_files as sorting
from script.mongo import mongo_get_vector, mongo_search
from script.others import file_movement, files_for_movement
from tui.app import ObsidianAuto


@pytest.fixture
def source(tmp_path, monkeypatch):
    folder = tmp_path / "notes"
    folder.mkdir()
    (tmp_path / "folders").mkdir()
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    monkeypatch.setenv("TARGET_DIR", str(folder))
    monkeypatch.setenv("SORT_DIR", str(tmp_path / "folders"))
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
    task_queue.run_tasks("sort", [source], tasks, (other,))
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
    monkeypatch.setattr(links, "create_collection_if_not_exists", Mock())
    monkeypatch.setattr(mongo_get_vector, "generate_embedding", lambda text: [0.5])
    documents = []

    def search(client, collection_name, content, limit):
        assert len(documents) == 2
        return documents

    monkeypatch.setattr(mongo_get_vector, "add_document", lambda **doc: documents.append(doc))
    monkeypatch.setattr(mongo_search, "search_similar", search)
    progress = []
    links.create_links(lambda done, total: progress.append((done, total)))

    assert progress == [(n, 4) for n in range(5)]
    for name, other in (("один", "два"), ("два", "один")):
        note = (source / f"{name}.md").read_text(encoding="utf-8")
        assert note.strip() == f"{name}\n\n - [[notes/{other}]]"
        backup = source.parent / "backups" / "notes_1" / f"{name}.md"
        assert backup.read_text(encoding="utf-8") == name


def test_sort_moves_each_source_file_once(source, monkeypatch):
    folders = source.parent / "folders"
    target = folders / "topic"
    target.mkdir()
    (target / "existing.md").write_text("existing")
    (source / "a.md").write_text("first")
    (source / "b.md").write_text("second")
    fallback = folders / "На переработку"
    monkeypatch.setattr(files_for_movement, "FALLBACK_DIR", str(fallback))
    model = Mock(side_effect=lambda prompt: str(target if prompt.endswith("first") else fallback))
    monkeypatch.setattr(file_movement, "generate_text", model)

    sorting.sort_files()

    assert model.call_count == 2
    assert list(source.iterdir()) == []
    assert (target / "a.md").read_text() == "first"
    assert (folders / "На переработку" / "b.md").read_text() == "second"
    assert (target / "existing.md").read_text() == "existing"


def test_sort_retry_after_conflict(source, monkeypatch):
    target = source.parent / "folders" / "topic"
    target.mkdir()
    (target / "a.md").write_text("existing")
    (source / "a.md").write_text("new")
    monkeypatch.setattr(file_movement, "generate_text", lambda prompt: str(target))
    with pytest.raises(FileExistsError):
        sorting.sort_files()
    assert (target / "a.md").read_text() == "existing"
    (target / "a.md").rename(target / "old.md")
    sorting.sort_files()
    assert (target / "a.md").read_text() == "new"
    assert not list(task_queue.STATE_DIR.iterdir())


def test_empty_queue(source):
    report = Mock()
    sorting.sort_files(report)
    report.assert_called_once_with(0, 0)
    assert not list(task_queue.STATE_DIR.iterdir())


def test_progress_screen(source, monkeypatch):
    monkeypatch.chdir(source.parent)  # Keep the TUI's .env file in the test directory.
    target = source.parent / "folders" / "topic"
    target.mkdir()
    (source / "a.md").write_text("example")
    monkeypatch.setattr(file_movement, "generate_text", lambda prompt: str(target))

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.press("down", "enter")
            app.screen.query_one("#target-dir", Input).value = str(source)
            app.screen.query_one("#sort-dir", Input).value = str(target.parent)
            await pilot.click("#start")
            await pilot.click("#yes")
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert (target / "a.md").read_text() == "example"
            assert app.screen.query_one(ProgressBar).percentage == 1
            assert "завершена" in str(app.screen.query_one(Static).content)
            await pilot.click("#to-option")
            await pilot.pause()
            assert app.screen.query_one("#options-list")

    asyncio.run(run())
