from __future__ import annotations

import asyncio
from unittest.mock import Mock

from dotenv import dotenv_values
from textual.widgets import Button, Input, ListView, Static

from script import check_embedding_model as cem
from script import check_store_files as csf
from script.storage import vector_store
from tui.app import ObsidianAuto
from tui.screens.option_screen import OptionScreen
from tui.screens.store_files_screen import StoreFilesScreen
from tui.screens.warnings.embedding_warning import EmbeddingWarningScreen


def test_is_embedding_model_running(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "my-embed-model")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")

    fake_ok = Mock()
    fake_ok.data = [Mock(embedding=[0.1, 0.2])]
    create_mock = Mock(return_value=fake_ok)
    monkeypatch.setattr(cem.ai_client.embeddings, "create", create_mock)
    ok, reason = cem.is_embedding_model_running(timeout=2.0)
    assert ok is True
    assert reason == ""
    create_mock.assert_called_once_with(
        model="my-embed-model",
        input="ping",
        dimensions=2048,
        timeout=2.0,
    )

    # Empty response
    fake_empty = Mock()
    fake_empty.data = []
    monkeypatch.setattr(cem.ai_client.embeddings, "create", Mock(return_value=fake_empty))
    ok, reason = cem.is_embedding_model_running()
    assert ok is False
    assert reason

    # Connection error
    monkeypatch.setattr(
        cem.ai_client.embeddings,
        "create",
        Mock(side_effect=ConnectionError("Connection refused")),
    )
    ok, reason = cem.is_embedding_model_running()
    assert ok is False
    assert "Connection refused" in reason


def test_new_store_files_warns_when_model_offline_and_returns_to_settings(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    new_store = vault / "new_store"
    new_store.mkdir()
    (new_store / "a.md").write_text("alpha", encoding="utf-8")

    db_path = tmp_path / "vectors.db"
    vector_store.add_document("keep.md", str(vault / "keep.md"), "keep", [1.0, 0.0], db_path)

    fake_env = tmp_path / ".env"
    fake_env.write_text(f"BASE_DIR={vault}\nSTORE_FILES={vault}\n", encoding="utf-8")

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(csf, "ENV_PATH", fake_env)
    monkeypatch.setattr(
        "tui.screens.store_files_screen.is_embedding_model_running",
        lambda: (False, "Connection refused"),
    )

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("down", "down", "enter")  # Settings
            await pilot.pause()
            await pilot.press("down", "down", "enter")  # Новый путь для связей
            await pilot.pause()
            assert isinstance(app.screen, StoreFilesScreen)

            app.screen.query_one("#store-files", Input).value = str(new_store)
            await pilot.pause()
            await pilot.click("#start")
            await pilot.pause()
            await pilot.click("#yes")
            await pilot.pause()

            assert isinstance(app.screen, EmbeddingWarningScreen)
            assert "⚠" in str(app.screen.query_one("#warning-banner", Static).content)
            assert "Connection refused" in str(
                app.screen.query_one("#embedding-error-detail", Static).content
            )
            btn = app.screen.query_one("#ok-embedding-warning", Button)
            assert str(btn.label) == "Окей"

            # Existing DB and STORE_FILES were NOT touched
            assert vector_store.count_documents(db_path) == 1
            assert dotenv_values(fake_env)["STORE_FILES"] == str(vault)

            await pilot.click("#ok-embedding-warning")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert app.screen.query_one("#settings-list", ListView).has_focus

    asyncio.run(run())


def test_reload_store_files_warns_when_model_offline_and_returns_to_settings(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    db_path = tmp_path / "vectors.db"
    vector_store.add_document("keep.md", str(vault / "keep.md"), "keep", [1.0, 0.0], db_path)

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setattr(
        "tui.screens.settings_screen.is_embedding_model_running",
        lambda: (False, "Model not loaded"),
    )

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("down", "down", "enter")  # Settings
            await pilot.pause()
            await pilot.press("down", "down", "down", "enter")  # Перезагрузить пути для связей
            await pilot.pause()
            await pilot.click("#yes")
            await pilot.pause()

            assert isinstance(app.screen, EmbeddingWarningScreen)
            assert "Model not loaded" in str(
                app.screen.query_one("#embedding-error-detail", Static).content
            )
            # Existing DB was NOT wiped
            assert vector_store.count_documents(db_path) == 1

            await pilot.click("#ok-embedding-warning")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert app.screen.query_one("#settings-list", ListView).has_focus

    asyncio.run(run())
