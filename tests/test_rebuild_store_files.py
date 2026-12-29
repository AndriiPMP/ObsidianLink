from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from textual.widgets import Button, Input, ListView, ProgressBar, Static

from script import check_store_files as csf
from script import rebuild_store_files as rsf
from script import reload_store_files as relsf
from script.storage import index_note, vector_store
from tui.app import ObsidianAuto
from tui.screens.option_screen import OptionScreen
from tui.screens.progress_screen import ProgressScreen
from tui.screens.store_files_screen import StoreFilesScreen


def test_rebuild_store_files_resets_db_and_indexes_only(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    new_store = vault / "new_notes"
    new_store.mkdir()
    for name in ("alpha", "beta"):
        (new_store / f"{name}.md").write_text(f"content {name}", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    fake_env = tmp_path / ".env"
    fake_env.write_text("STORE_FILES=\n", encoding="utf-8")

    # Seed old DB with stale entry
    vector_store.add_document(
        "old/stale.md",
        str(vault / "old" / "stale.md"),
        "stale",
        [1.0, 0.0],
        db_path=db_path,
    )
    assert vector_store.count_documents(db_path) == 1

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.6, 0.8])

    progress = []
    total = rsf.rebuild_store_files(
        new_store,
        on_progress=lambda done, t: progress.append((done, t)),
        db_path=db_path,
        env_path=fake_env,
        base_dir=vault,
    )

    assert total == 2
    assert progress == [(0, 2), (1, 2), (2, 2)]

    # 1. Old DB was deleted and replaced with only new files
    assert vector_store.count_documents(db_path) == 2
    assert vector_store.get_embedding("old/stale.md", db_path=db_path) is None
    assert vector_store.get_embedding(os.path.join("new_notes", "alpha.md"), db_path=db_path) is not None
    assert vector_store.get_embedding(os.path.join("new_notes", "beta.md"), db_path=db_path) is not None

    # 2. STORE_FILES updated in .env and os.environ
    assert os.environ["STORE_FILES"] == str(new_store.resolve())
    assert dotenv_values(fake_env)["STORE_FILES"] == str(new_store.resolve())

    # 3. No backup created because source notes are read-only
    assert not (vault / "backups").exists()

    # 4. Notes themselves are NOT modified (indexing only, no links added)
    assert (new_store / "alpha.md").read_text(encoding="utf-8") == "content alpha"
    assert (new_store / "beta.md").read_text(encoding="utf-8") == "content beta"


def test_rebuild_store_files_invalid_path_keeps_existing_db(tmp_path):
    db_path = tmp_path / "vectors.db"
    vector_store.add_document("keep.md", str(tmp_path / "keep.md"), "keep", [1.0, 0.0], db_path)

    with pytest.raises(ValueError):
        rsf.rebuild_store_files(tmp_path / "does_not_exist", db_path=db_path)

    assert vector_store.count_documents(db_path) == 1
    assert vector_store.get_embedding("keep.md", db_path=db_path) is not None


def test_settings_new_store_files_tui_flow(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    new_store = vault / "Связи"
    new_store.mkdir()
    (new_store / "one.md").write_text("one", encoding="utf-8")
    (new_store / "two.md").write_text("two", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    fake_env = tmp_path / ".env"
    fake_env.write_text(f"BASE_DIR={vault}\nSTORE_FILES={vault}\n", encoding="utf-8")

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(csf, "ENV_PATH", fake_env)
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [1.0, 0.0])
    monkeypatch.setattr("tui.screens.store_files_screen.is_embedding_model_running", lambda: (True, ""))

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # Open Settings
            await pilot.press("down", "down", "enter")
            await pilot.pause()
            sl = app.screen.query_one("#settings-list", ListView)
            assert [c.id for c in sl.children] == [
                "settings-back",
                "set-base-dir",
                "set-store-files",
                "reload-store-files",
                "set-embedding-model",
                "set-language",
            ]

            # Choose "Новый путь для связей"
            await pilot.press("down", "down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, StoreFilesScreen)

            app.screen.query_one("#store-files", Input).value = str(new_store)
            await pilot.pause()
            await pilot.click("#start")
            await pilot.pause()
            await pilot.click("#yes")
            await pilot.pause()
            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert app.screen.query_one(ProgressBar).percentage == 1
            assert "завершена" in str(app.screen.query_one("#files-left", Static).content)
            assert vector_store.count_documents(db_path) == 2
            assert not (vault / "backups").exists()
            assert (new_store / "one.md").read_text(encoding="utf-8") == "one"
            assert dotenv_values(fake_env)["STORE_FILES"] == str(new_store.resolve())

            btn = app.screen.query_one("#to-option", Button)
            assert str(btn.label) == "Вернуться к настройкам"
            await pilot.click("#to-option")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert app.screen.query_one("#settings-list", ListView).has_focus
            assert "2 заметок" in str(app.screen.query_one("#spec-idx", Static).content)

    asyncio.run(run())


def test_reload_store_files_keeps_env_updates_paths_and_adds_new(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    store = vault / "notes"
    moved_dir = store / "sub"
    moved_dir.mkdir(parents=True)
    (moved_dir / "moved.md").write_text("moved note", encoding="utf-8")
    (store / "added.md").write_text("brand new", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    fake_env = tmp_path / ".env"
    fake_env.write_text(f"BASE_DIR={vault}\nSTORE_FILES={store}\n", encoding="utf-8")

    # Old DB contains obsolete path before move
    vector_store.add_document(
        os.path.join("notes", "moved.md"),
        str(store / "moved.md"),
        "moved note",
        [1.0, 0.0],
        db_path=db_path,
    )

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(store))
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.6, 0.8])

    progress = []
    total = relsf.reload_store_files(
        on_progress=lambda done, t: progress.append((done, t)),
        db_path=db_path,
        base_dir=vault,
    )

    assert total == 2
    assert progress == [(0, 2), (1, 2), (2, 2)]
    assert vector_store.count_documents(db_path) == 2
    assert vector_store.get_embedding(os.path.join("notes", "moved.md"), db_path=db_path) is None
    assert vector_store.get_embedding(os.path.join("notes", "sub", "moved.md"), db_path=db_path) is not None
    assert vector_store.get_embedding(os.path.join("notes", "added.md"), db_path=db_path) is not None
    assert os.environ["STORE_FILES"] == str(store)
    assert dotenv_values(fake_env)["STORE_FILES"] == str(store)
    assert not (vault / "backups").exists()


def test_settings_reload_store_files_returns_to_settings(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    store = vault / "notes"
    store.mkdir(parents=True)
    (store / "a.md").write_text("alpha", encoding="utf-8")
    (store / "b.md").write_text("beta", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(store))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [1.0, 0.0])
    monkeypatch.setattr("tui.screens.settings_screen.is_embedding_model_running", lambda: (True, ""))

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # Open Settings and select "Перезагрузить пути для связей"
            await pilot.press("down", "down", "enter")
            await pilot.pause()
            await pilot.press("down", "down", "down", "enter")
            await pilot.pause()
            await pilot.click("#yes")
            await pilot.pause()
            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()

            btn = app.screen.query_one("#to-option", Button)
            assert str(btn.label) == "Вернуться к настройкам"
            assert vector_store.count_documents(db_path) == 2

            await pilot.click("#to-option")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert app.screen.query_one("#settings-list", ListView).has_focus
            assert "2 заметок" in str(app.screen.query_one("#spec-idx", Static).content)

    asyncio.run(run())
