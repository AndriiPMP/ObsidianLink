"""JSON-based internationalization (i18n) helpers for ObsidianLinks."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import set_key

import configuration

LANGUAGES_DIR = Path(__file__).resolve().parent / "languages"
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_LANGUAGE = configuration.DEFAULT_LANGUAGE

SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "ru": "Русский",
    "uk": "Українська",
    "de": "Deutsch",
    "fr": "Français",
    "es": "Español",
    "pt": "Português",
    "ko": "한국어",
    "zh": "中文",
    "ja": "日本語",
}

_cache: dict[str, dict[str, str]] = {}


def _normalize_lang(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()
    text = text.lower().replace("_", "-")
    if "-" in text:
        text = text.split("-", 1)[0]
    return text


def clear_cache() -> None:
    """Clear cached translation dictionaries."""
    _cache.clear()


def _lang_file(code: str) -> Path:
    return LANGUAGES_DIR / f"{code}.json"


def available_languages() -> dict[str, str]:
    """Return mapping of language code to native name for installed JSON files."""
    langs: dict[str, str] = {}
    for code, fallback_name in SUPPORTED_LANGUAGES.items():
        path = _lang_file(code)
        if not path.is_file():
            continue
        data = load_translations(code)
        langs[code] = data.get("meta.name", fallback_name)
    return langs


def is_language_configured() -> bool:
    """Return True when APP_LANG is set in env to a supported installed language."""
    code = _normalize_lang(os.getenv("APP_LANG", ""))
    return code in SUPPORTED_LANGUAGES and _lang_file(code).is_file()


def get_language() -> str:
    """Return active language code from env, falling back to DEFAULT_LANGUAGE ('en')."""
    code = _normalize_lang(os.getenv("APP_LANG", ""))
    if code in SUPPORTED_LANGUAGES and _lang_file(code).is_file():
        return code
    return DEFAULT_LANGUAGE


def get_language_name(lang: str | None = None) -> str:
    """Return the native display name for the given (or active) language code."""
    code = _normalize_lang(lang) if lang is not None else get_language()
    installed = available_languages()
    if code in installed:
        return installed[code]
    return SUPPORTED_LANGUAGES.get(code, SUPPORTED_LANGUAGES[DEFAULT_LANGUAGE])


def load_translations(lang: str | None = None) -> dict[str, str]:
    """Load and cache flat key-value translations for the specified language code."""
    code = _normalize_lang(lang) if lang is not None else get_language()
    if code in _cache:
        return _cache[code]

    path = _lang_file(code)
    if not path.is_file():
        return {}

    with path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)

    if not isinstance(raw, dict):
        return {}

    data = {str(k): str(v) for k, v in raw.items()}
    _cache[code] = data
    return data


def set_language(
    lang: str,
    env_path: str | os.PathLike[str] | None = None,
) -> str:
    """Validate language code and persist APP_LANG in .env and runtime config."""
    code = _normalize_lang(lang)
    installed = available_languages()
    if code not in installed:
        supported = ", ".join(installed.keys()) or ", ".join(SUPPORTED_LANGUAGES.keys())
        raise ValueError(f"Unsupported language '{lang}'. Available: {supported}")

    target_env = Path(env_path) if env_path is not None else ENV_PATH
    set_key(str(target_env), "APP_LANG", code, quote_mode="never")
    os.environ["APP_LANG"] = code
    configuration.APP_LANG = code
    return code


def t(key: str, /, *, lang: str | None = None, **kwargs: Any) -> str:
    """Translate key using active language, falling back to DEFAULT_LANGUAGE, then key."""
    active = _normalize_lang(lang) if lang is not None else get_language()

    value = load_translations(active).get(key)
    if value is None and active != DEFAULT_LANGUAGE:
        value = load_translations(DEFAULT_LANGUAGE).get(key)
    if value is None:
        return key

    if kwargs:
        try:
            return value.format(**kwargs)
        except (KeyError, ValueError):
            return value
    return value
