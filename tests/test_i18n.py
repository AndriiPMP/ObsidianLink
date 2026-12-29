from __future__ import annotations

import asyncio
import json
import os

import pytest
from dotenv import dotenv_values
from textual.widgets import Label, ListView, Static

import configuration
import locales
from locales import i18n
from tui.app import ObsidianAuto
from tui.screens.language_screen import LanguageScreen
from tui.screens.option_screen import OptionScreen

EXPECTED_CODES = {"en", "ru", "uk", "de", "fr", "es", "pt", "ko", "zh", "ja"}


def test_default_language_is_english():
    assert configuration.DEFAULT_LANGUAGE == "en"
    assert locales.DEFAULT_LANGUAGE == "en"


def test_all_ten_language_files_have_identical_keys():
    i18n.clear_cache()
    langs = locales.available_languages()
    assert set(langs.keys()) == EXPECTED_CODES

    en_keys = set(locales.load_translations("en").keys())
    assert len(en_keys) > 0

    for code in EXPECTED_CODES:
        path = locales.LANGUAGES_DIR / f"{code}.json"
        assert path.is_file()
        raw = json.loads(path.read_text(encoding="utf-8"))
        assert raw["meta.code"] == code
        assert set(raw.keys()) == en_keys, f"Key mismatch in {code}.json"


def test_get_language_and_fallback(monkeypatch):
    monkeypatch.setenv("APP_LANG", "")
    assert locales.is_language_configured() is False
    assert locales.get_language() == "en"

    monkeypatch.setenv("APP_LANG", "xx")
    assert locales.is_language_configured() is False
    assert locales.get_language() == "en"

    monkeypatch.setenv("APP_LANG", "ru_RU")
    assert locales.is_language_configured() is True
    assert locales.get_language() == "ru"

    monkeypatch.setenv("APP_LANG", "'zh-CN'")
    assert locales.is_language_configured() is True
    assert locales.get_language() == "zh"

    monkeypatch.setenv("APP_LANG", "ja")
    assert locales.get_language() == "ja"


def test_translate_formatting_and_fallback(tmp_path, monkeypatch):
    fake_dir = tmp_path / "languages"
    fake_dir.mkdir()
    (fake_dir / "en.json").write_text(
        json.dumps({"only_en": "English text", "greet": "Hello, {name}!"}),
        encoding="utf-8",
    )
    (fake_dir / "ru.json").write_text(
        json.dumps({"greet": "Привет, {name}!"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(i18n, "LANGUAGES_DIR", fake_dir)
    i18n.clear_cache()
    monkeypatch.setenv("APP_LANG", "ru")

    assert locales.t("greet", name="Мир") == "Привет, Мир!"
    # Falls back to English when missing in active language
    assert locales.t("only_en") == "English text"
    # Falls back to key when missing everywhere
    assert locales.t("missing.key") == "missing.key"
    # Missing placeholder does not raise
    assert locales.t("greet") == "Привет, {name}!"

    i18n.clear_cache()


def test_set_language_persists_to_env(tmp_path, monkeypatch):
    fake_env = tmp_path / ".env"
    fake_env.write_text("APP_LANG=en\n", encoding="utf-8")

    monkeypatch.setattr(configuration, "APP_LANG", configuration.APP_LANG)
    monkeypatch.setenv("APP_LANG", "en")

    with pytest.raises(ValueError):
        locales.set_language("invalid-lang", env_path=fake_env)

    saved = locales.set_language("uk_UA", env_path=fake_env)
    assert saved == "uk"
    assert os.environ["APP_LANG"] == "uk"
    assert configuration.APP_LANG == "uk"
    assert dotenv_values(fake_env)["APP_LANG"] == "uk"


def test_settings_language_picker_tui_flow(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    vault.mkdir()
    fake_env = tmp_path / ".env"
    fake_env.write_text("APP_LANG=ru\n", encoding="utf-8")

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setenv("APP_LANG", "ru")
    monkeypatch.setattr(configuration, "APP_LANG", "ru")
    monkeypatch.setattr(i18n, "ENV_PATH", fake_env)

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            options = app.screen.query_one("#options-list", ListView)
            assert [c.id for c in options.children] == [
                "create-links",
                "fix-paths",
                "settings",
            ]
            assert "Исправление путей" in str(app.screen.query_one("#fix-paths-label", Label).content)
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

            # Open "Выбор языка"
            await pilot.press("down", "down", "down", "down", "down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, LanguageScreen)

            lang_list = app.screen.query_one("#language-list", ListView)
            codes = [item.id.removeprefix("lang-") for item in lang_list.children]
            assert set(codes) == EXPECTED_CODES
            # Current language ('ru') is highlighted and marked
            assert lang_list.highlighted_child is not None
            assert lang_list.highlighted_child.id == "lang-ru"
            current_line = str(app.screen.query_one("#current-language-line", Static).content)
            assert "Русский" in current_line

            # Escape closes without changing language
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert os.environ["APP_LANG"] == "ru"

            # Re-open and pick Japanese ('ja')
            await pilot.press("down", "down", "down", "down", "down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, LanguageScreen)
            lang_list = app.screen.query_one("#language-list", ListView)
            ja_index = [item.id for item in lang_list.children].index("lang-ja")
            lang_list.index = ja_index
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()

            # Language changed and LanguageScreen closed back to Settings — full UI retranslated live
            assert isinstance(app.screen, OptionScreen)
            assert not app.screen.query_one("#settings-view").has_class("hidden")
            assert os.environ["APP_LANG"] == "ja"
            assert configuration.APP_LANG == "ja"
            assert dotenv_values(fake_env)["APP_LANG"] == "ja"
            assert "日本語 (ja)" in str(app.screen.query_one("#set-language-label", Label).content)
            assert "設定" in str(app.screen.query_one("#settings-label", Label).content)
            assert "リンク作成" in str(app.screen.query_one("#create-links-label", Label).content)
            assert "パス修正" in str(app.screen.query_one("#fix-paths-label", Label).content)
            assert "ルートディレクトリ" in str(app.screen.query_one("#set-base-dir-label", Label).content)
            assert "モデル" in str(app.screen.query_one("#spec-model", Static).content)
            assert "設定" in str(app.screen.query_one("#graph-card").border_title)
            assert "言語" in str(app.screen.query_one("#set-language-label", Label).content)
            assert "終了" in str(app.screen.query_one("#keybar-left", Static).content)

            # Re-opening highlights 'ja' now
            await pilot.press("down", "down", "down", "down", "down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, LanguageScreen)
            assert app.screen.query_one("#language-list", ListView).highlighted_child.id == "lang-ja"

    asyncio.run(run())
