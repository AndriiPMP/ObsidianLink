"""Localization package for ObsidianLinks."""

from locales.i18n import (
    DEFAULT_LANGUAGE,
    ENV_PATH,
    LANGUAGES_DIR,
    SUPPORTED_LANGUAGES,
    available_languages,
    clear_cache,
    get_language,
    is_language_configured,
    load_translations,
    set_language,
    t,
)

__all__ = [
    "DEFAULT_LANGUAGE",
    "ENV_PATH",
    "LANGUAGES_DIR",
    "SUPPORTED_LANGUAGES",
    "available_languages",
    "clear_cache",
    "get_language",
    "is_language_configured",
    "load_translations",
    "set_language",
    "t",
]
