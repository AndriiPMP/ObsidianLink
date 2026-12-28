from __future__ import annotations

import json
import os

import pytest
from dotenv import dotenv_values

import configuration
import locales
from locales import i18n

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
