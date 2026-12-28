from __future__ import annotations

import asyncio
import os
from pathlib import Path

from dotenv import dotenv_values
from textual.widgets import Button, Input, Static

from script import check_store_files as csf
from script.others import set_base_dir as sbd
from script.storage import index_note, vector_store
from tui.app import ObsidianAuto
from tui.screens.option_screen import OptionScreen
from tui.screens.progress_screen import ProgressScreen
from tui.screens.warnings.base_dir_warning import BaseDirWarningScreen
from tui.screens.warnings.store_files_warning import StoreFilesWarningScreen


def test_store_files_helpers(tmp_path, monkeypatch):
    folder = tmp_path / "Заметки"
    folder.mkdir()
    note = folder / "a.md"
    note.write_text("hi", encoding="utf-8")
    env_file = tmp_path / ".env"
    env_file.write_text("STORE_FILES=\n", encoding="utf-8")

    monkeypatch.setenv("STORE_FILES", "")
    assert csf.is_store_files_configured() is False

    monkeypatch.setenv("STORE_FILES", "   ")
    assert csf.is_store_files_configured() is False

    monkeypatch.setenv("STORE_FILES", '""')
    assert csf.is_store_files_configured() is False

    assert csf.validate_store_files("")[0] is False
    assert csf.validate_store_files(str(folder / "missing"))[0] is False
    assert csf.validate_store_files(str(note))[0] is False
    assert csf.validate_store_files(f'"{folder}"')[0] is True

    saved = csf.set_store_files(f'"{folder}"', env_path=env_file)
    assert saved == str(folder.resolve())
    assert os.environ["STORE_FILES"] == saved
    assert dotenv_values(env_file)["STORE_FILES"] == saved
    assert csf.is_store_files_configured() is True


def test_startup_warning_screen_flow(tmp_path, monkeypatch):
    folder = tmp_path / "Notes Vault"
    folder.mkdir()
    note = folder / "doc.md"
    note.write_text("text", encoding="utf-8")
    fake_env = tmp_path / ".env"
    fake_env.write_text("STORE_FILES=\n", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    monkeypatch.setenv("STORE_FILES", "")
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(csf, "ENV_PATH", fake_env)
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [1.0, 0.0])

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # Warning opens automatically on startup when STORE_FILES is empty
            assert isinstance(app.screen, StoreFilesWarningScreen)
            banner = str(app.screen.query_one("#warning-banner", Static).content)
            assert "⚠" in banner

            btn = app.screen.query_one("#confirm-store-files", Button)
            inp = app.screen.query_one("#store-files-input", Input)
            assert btn.disabled is True

            # Whitespace keeps button disabled
            inp.value = "   "
            await pilot.pause()
            assert btn.disabled is True

            # Non-empty text enables button
            inp.value = str(note)
            await pilot.pause()
            assert btn.disabled is False

            # File path fails validation and stays on warning screen
            await pilot.click("#confirm-store-files")
            await pilot.pause(0.25)
            assert isinstance(app.screen, StoreFilesWarningScreen)
            assert str(app.screen.query_one("#error-text", Static).content)

            # Valid directory launches ProgressScreen, builds embeddings, saves STORE_FILES
            inp.value = f'"{folder}"'
            await pilot.pause()
            await pilot.click("#confirm-store-files")
            await pilot.pause()

            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert os.environ["STORE_FILES"] == str(folder.resolve())
            assert dotenv_values(fake_env)["STORE_FILES"] == str(folder.resolve())
            assert vector_store.count_documents(db_path) == 1
            to_menu = app.screen.query_one("#to-option", Button)
            assert str(to_menu.label) == "Вернуться в меню"

            await pilot.click("#to-option")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert "1 заметок" in str(app.screen.query_one("#spec-idx", Static).content)

    asyncio.run(run())


def test_startup_skips_warning_when_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("STORE_FILES", str(tmp_path))
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

    asyncio.run(run())


def test_startup_warnings_run_sequentially_without_overlap(tmp_path, monkeypatch):
    vault = tmp_path / "Obsidian Vault"
    vault.mkdir()
    notes = vault / "Notes"
    notes.mkdir()
    (notes / "a.md").write_text("alpha", encoding="utf-8")
    fake_env = tmp_path / ".env"
    fake_env.write_text("BASE_DIR=\nSTORE_FILES=\n", encoding="utf-8")
    db_path = tmp_path / "vectors.db"

    monkeypatch.setenv("BASE_DIR", "")
    monkeypatch.setenv("STORE_FILES", "")
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(sbd, "ENV_PATH", fake_env)
    monkeypatch.setattr(csf, "ENV_PATH", fake_env)
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.6, 0.8])

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # Step 1: ONLY BaseDirWarningScreen is on the stack (no overlap)
            assert isinstance(app.screen, BaseDirWarningScreen)
            assert not any(isinstance(s, StoreFilesWarningScreen) for s in app.screen_stack)
            base_btn = app.screen.query_one("#confirm-base-dir", Button)
            base_inp = app.screen.query_one("#base-dir-input", Input)
            assert base_btn.disabled is True

            base_inp.value = str(vault)
            await pilot.pause()
            assert base_btn.disabled is False
            await pilot.click("#confirm-base-dir")
            await pilot.pause()

            # Step 2: BaseDirWarningScreen popped, now ONLY StoreFilesWarningScreen is shown
            assert isinstance(app.screen, StoreFilesWarningScreen)
            assert not any(isinstance(s, BaseDirWarningScreen) for s in app.screen_stack)
            store_btn = app.screen.query_one("#confirm-store-files", Button)
            store_inp = app.screen.query_one("#store-files-input", Input)
            assert store_btn.disabled is True

            store_inp.value = str(notes)
            await pilot.pause()
            assert store_btn.disabled is False
            await pilot.click("#confirm-store-files")
            await pilot.pause()

            # Step 3: ProgressScreen runs embeddings and finishes with "Вернуться в меню"
            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert vector_store.count_documents(db_path) == 1
            to_menu = app.screen.query_one("#to-option", Button)
            assert str(to_menu.label) == "Вернуться в меню"

            await pilot.click("#to-option")
            await pilot.pause()

            # Step 4: Both checks passed -> normal OptionScreen
            assert isinstance(app.screen, OptionScreen)
            assert not any(
                isinstance(s, (BaseDirWarningScreen, StoreFilesWarningScreen, ProgressScreen))
                for s in app.screen_stack
            )
            assert dotenv_values(fake_env)["BASE_DIR"] == str(vault.resolve())
            assert dotenv_values(fake_env)["STORE_FILES"] == str(notes.resolve())
            assert "Obsidian Vault" in str(app.screen.query_one("#brand-badges", Static).content)
            assert "1 заметок" in str(app.screen.query_one("#spec-idx", Static).content)

    asyncio.run(run())


def test_startup_only_base_dir_missing(tmp_path, monkeypatch):
    vault = tmp_path / "VaultOnly"
    vault.mkdir()
    fake_env = tmp_path / ".env"
    fake_env.write_text(f"BASE_DIR=\nSTORE_FILES={vault}\n", encoding="utf-8")

    monkeypatch.setenv("BASE_DIR", "")
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setattr(sbd, "ENV_PATH", fake_env)

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, BaseDirWarningScreen)
            app.screen.query_one("#base-dir-input", Input).value = str(vault)
            await pilot.pause()
            await pilot.click("#confirm-base-dir")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

    asyncio.run(run())
