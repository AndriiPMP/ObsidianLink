from __future__ import annotations

import asyncio
import os
from unittest.mock import Mock

import pytest
from dotenv import dotenv_values
from textual.widgets import Button, Input, ListView, Static

import configuration
from script import check_store_files as csf
from script.others import ai_integr
from script.others import set_base_dir as sbd
from script.others import set_embedding_model as sem
from script.storage import index_note, vector_store
from tui.app import ObsidianAuto
from tui.screens.embedding_model_screen import EmbeddingModelScreen
from tui.screens.option_screen import OptionScreen
from tui.screens.progress_screen import ProgressScreen
from tui.screens.warnings.base_dir_warning import BaseDirWarningScreen
from tui.screens.warnings.embedding_model_warning import EmbeddingModelWarningScreen
from tui.screens.warnings.store_files_warning import StoreFilesWarningScreen


def test_validate_and_set_embedding_settings(tmp_path, monkeypatch):
    fake_env = tmp_path / ".env"
    fake_env.write_text(
        "EMBEDDING_MODEL=old-model\nVECTOR_DIMENSIONS=4096\n",
        encoding="utf-8",
    )

    assert sem.validate_embedding_settings("", "2048")[0] is False
    assert sem.validate_embedding_settings("m", "")[0] is False
    assert sem.validate_embedding_settings("m", "abc")[0] is False
    assert sem.validate_embedding_settings("m", "0")[0] is False
    assert sem.validate_embedding_settings("m", "-128")[0] is False
    assert sem.validate_embedding_settings("new-model", "2048")[0] is True

    monkeypatch.setattr(configuration, "EMBEDDING_MODEL", configuration.EMBEDDING_MODEL)
    monkeypatch.setattr(configuration, "VECTOR_DIMENSIONS", configuration.VECTOR_DIMENSIONS)
    monkeypatch.setenv("EMBEDDING_MODEL", "old-model")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "4096")

    with pytest.raises(ValueError):
        sem.set_embedding_settings("m", "not-a-number", env_path=fake_env)

    model, dims = sem.set_embedding_settings("  qwen-embed-new  ", " 2048 ", env_path=fake_env)
    assert model == "qwen-embed-new"
    assert dims == 2048
    assert os.environ["EMBEDDING_MODEL"] == "qwen-embed-new"
    assert os.environ["VECTOR_DIMENSIONS"] == "2048"
    assert configuration.EMBEDDING_MODEL == "qwen-embed-new"
    assert configuration.VECTOR_DIMENSIONS == 2048

    parsed = dotenv_values(fake_env)
    assert parsed["EMBEDDING_MODEL"] == "qwen-embed-new"
    assert parsed["VECTOR_DIMENSIONS"] == "2048"


def test_generate_embedding_reads_model_and_dimensions_from_env(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "custom-4b-model")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")

    fake_resp = Mock()
    fake_resp.data = [Mock(embedding=[0.25] * 4)]
    create_mock = Mock(return_value=fake_resp)
    monkeypatch.setattr(ai_integr.client.embeddings, "create", create_mock)

    vec = ai_integr.generate_embedding("hello world")
    assert vec == [0.25] * 4
    create_mock.assert_called_once_with(
        model="custom-4b-model",
        input="hello world",
        dimensions=2048,
    )


def test_settings_embedding_model_tui_flow(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    fake_env = tmp_path / ".env"
    fake_env.write_text(
        "EMBEDDING_MODEL=text-embedding-qwen3-embedding-4b\nVECTOR_DIMENSIONS=2048\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-qwen3-embedding-4b")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")
    monkeypatch.setattr(configuration, "EMBEDDING_MODEL", "text-embedding-qwen3-embedding-4b")
    monkeypatch.setattr(configuration, "VECTOR_DIMENSIONS", 2048)
    monkeypatch.setattr(sem, "ENV_PATH", fake_env)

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

            # Open "Выбор модели для связей"
            await pilot.press("down", "down", "down", "down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, EmbeddingModelScreen)

            model_inp = app.screen.query_one("#embedding-model-input", Input)
            dims_inp = app.screen.query_one("#vector-dimensions-input", Input)
            btn = app.screen.query_one("#confirm-model-settings", Button)
            assert btn.disabled is True

            # Only model filled -> still disabled
            model_inp.value = "new-embed-model"
            await pilot.pause()
            assert btn.disabled is True

            # Only dims filled -> still disabled
            model_inp.value = "   "
            dims_inp.value = "1024"
            await pilot.pause()
            assert btn.disabled is True

            # Both filled, invalid dimensions -> enabled, shows error on click
            model_inp.value = "new-embed-model"
            dims_inp.value = "abc"
            await pilot.pause()
            assert btn.disabled is False
            await pilot.click("#confirm-model-settings")
            await pilot.pause(0.25)
            assert isinstance(app.screen, EmbeddingModelScreen)
            assert str(app.screen.query_one("#error-text", Static).content)

            # Both filled, valid -> saves to .env and returns to Settings with refreshed UI
            dims_inp.value = "1536"
            await pilot.pause()
            await pilot.click("#confirm-model-settings")
            await pilot.pause()

            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert app.screen.query_one("#settings-list", ListView).has_focus
            assert dotenv_values(fake_env)["EMBEDDING_MODEL"] == "new-embed-model"
            assert dotenv_values(fake_env)["VECTOR_DIMENSIONS"] == "1536"
            assert "1536d" in str(app.screen.query_one("#brand-badges", Static).content)
            assert "new-embed-model" in str(app.screen.query_one("#spec-model", Static).content)
            assert "1536d" in str(app.screen.query_one("#spec-vector", Static).content)
            assert "new-embed-model" in str(app.screen.query_one("#cfg-model", Static).content)
            assert "1536" in str(app.screen.query_one("#cfg-dimensions", Static).content)

    asyncio.run(run())


def test_is_embedding_model_configured(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", '""')
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", "model-x")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "   ")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", "model-x")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "abc")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", "model-x")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "0")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", "model-x")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "-16")
    assert sem.is_embedding_model_configured() is False

    monkeypatch.setenv("EMBEDDING_MODEL", "model-x")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")
    assert sem.is_embedding_model_configured() is True


def test_startup_embedding_warning_appears_between_base_dir_and_store_files(tmp_path, monkeypatch):
    vault = tmp_path / "Vault"
    vault.mkdir()
    notes = vault / "Notes"
    notes.mkdir()
    (notes / "a.md").write_text("alpha", encoding="utf-8")
    fake_env = tmp_path / ".env"
    fake_env.write_text(
        "BASE_DIR=\nEMBEDDING_MODEL=\nVECTOR_DIMENSIONS=\nSTORE_FILES=\n",
        encoding="utf-8",
    )
    db_path = tmp_path / "vectors.db"

    monkeypatch.setenv("BASE_DIR", "")
    monkeypatch.setenv("EMBEDDING_MODEL", "")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "")
    monkeypatch.setenv("STORE_FILES", "")
    monkeypatch.setenv("VECTOR_DB_PATH", str(db_path))
    monkeypatch.setattr(configuration, "EMBEDDING_MODEL", configuration.EMBEDDING_MODEL)
    monkeypatch.setattr(configuration, "VECTOR_DIMENSIONS", configuration.VECTOR_DIMENSIONS)
    monkeypatch.setattr(sbd, "ENV_PATH", fake_env)
    monkeypatch.setattr(sem, "ENV_PATH", fake_env)
    monkeypatch.setattr(csf, "ENV_PATH", fake_env)
    monkeypatch.setattr(index_note, "generate_embedding", lambda text: [0.6, 0.8])

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # 1. BASE_DIR warning first
            assert isinstance(app.screen, BaseDirWarningScreen)
            assert not any(
                isinstance(s, (EmbeddingModelWarningScreen, StoreFilesWarningScreen))
                for s in app.screen_stack
            )
            app.screen.query_one("#base-dir-input", Input).value = str(vault)
            await pilot.pause()
            await pilot.click("#confirm-base-dir")
            await pilot.pause()

            # 2. Embedding model warning immediately after BASE_DIR, before STORE_FILES
            assert isinstance(app.screen, EmbeddingModelWarningScreen)
            assert not any(
                isinstance(s, (BaseDirWarningScreen, StoreFilesWarningScreen))
                for s in app.screen_stack
            )
            banner = str(app.screen.query_one("#warning-banner", Static).content)
            assert "⚠" in banner

            model_inp = app.screen.query_one("#embedding-model-input", Input)
            dims_inp = app.screen.query_one("#vector-dimensions-input", Input)
            btn = app.screen.query_one("#confirm-embedding-model", Button)
            assert btn.disabled is True

            # Both required; invalid dims stays on screen with error
            model_inp.value = "startup-embed-model"
            await pilot.pause()
            assert btn.disabled is True

            dims_inp.value = "not-int"
            await pilot.pause()
            assert btn.disabled is False
            await pilot.click("#confirm-embedding-model")
            await pilot.pause(0.25)
            assert isinstance(app.screen, EmbeddingModelWarningScreen)
            assert str(app.screen.query_one("#error-text", Static).content)

            dims_inp.value = "1024"
            await pilot.pause()
            await pilot.click("#confirm-embedding-model")
            await pilot.pause()

            # 3. STORE_FILES warning after embedding model is configured
            assert isinstance(app.screen, StoreFilesWarningScreen)
            assert not any(
                isinstance(s, (BaseDirWarningScreen, EmbeddingModelWarningScreen))
                for s in app.screen_stack
            )
            app.screen.query_one("#store-files-input", Input).value = str(notes)
            await pilot.pause()
            await pilot.click("#confirm-store-files")
            await pilot.pause()

            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert vector_store.count_documents(db_path) == 1

            await pilot.click("#to-option")
            await pilot.pause()

            # 4. OptionScreen with all saved settings reflected
            assert isinstance(app.screen, OptionScreen)
            parsed = dotenv_values(fake_env)
            assert parsed["BASE_DIR"] == str(vault.resolve())
            assert parsed["EMBEDDING_MODEL"] == "startup-embed-model"
            assert parsed["VECTOR_DIMENSIONS"] == "1024"
            assert parsed["STORE_FILES"] == str(notes.resolve())
            assert "1024d" in str(app.screen.query_one("#brand-badges", Static).content)
            assert "startup-embed-model" in str(app.screen.query_one("#spec-model", Static).content)
            assert "1024d" in str(app.screen.query_one("#spec-vector", Static).content)
            assert "startup-embed-model" in str(app.screen.query_one("#cfg-model", Static).content)
            assert "1024" in str(app.screen.query_one("#cfg-dimensions", Static).content)

    asyncio.run(run())


def test_startup_embedding_warning_prefills_existing_model_when_only_dims_missing(tmp_path, monkeypatch):
    vault = tmp_path / "Vault"
    vault.mkdir()
    fake_env = tmp_path / ".env"
    fake_env.write_text(
        f"BASE_DIR={vault}\nEMBEDDING_MODEL=kept-model\nVECTOR_DIMENSIONS=\nSTORE_FILES={vault}\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("EMBEDDING_MODEL", "kept-model")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "")
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setattr(configuration, "EMBEDDING_MODEL", configuration.EMBEDDING_MODEL)
    monkeypatch.setattr(configuration, "VECTOR_DIMENSIONS", configuration.VECTOR_DIMENSIONS)
    monkeypatch.setattr(sem, "ENV_PATH", fake_env)

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, EmbeddingModelWarningScreen)
            model_inp = app.screen.query_one("#embedding-model-input", Input)
            dims_inp = app.screen.query_one("#vector-dimensions-input", Input)
            btn = app.screen.query_one("#confirm-embedding-model", Button)
            assert model_inp.value == "kept-model"
            assert dims_inp.value == ""
            assert dims_inp.has_focus
            assert btn.disabled is True
            assert "VECTOR_DIMENSIONS" in str(app.screen.query_one("#warning-banner", Static).content)

            dims_inp.value = "2048"
            await pilot.pause()
            assert btn.disabled is False
            await pilot.click("#confirm-embedding-model")
            await pilot.pause()

            assert isinstance(app.screen, OptionScreen)
            assert dotenv_values(fake_env)["EMBEDDING_MODEL"] == "kept-model"
            assert dotenv_values(fake_env)["VECTOR_DIMENSIONS"] == "2048"

    asyncio.run(run())
