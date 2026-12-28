"""Validate and persist BASE_DIR (Obsidian vault root) in .env."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import set_key

from locales import t

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def normalize_dir_path(raw: str) -> str:
    """Trim whitespace and matching surrounding quotes pasted from a shell/Explorer."""
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()
    return text


def get_base_dir() -> str:
    """Return the normalized BASE_DIR value from environment."""
    return normalize_dir_path(os.getenv("BASE_DIR", ""))


def is_base_dir_configured() -> bool:
    """Return True when BASE_DIR is set to a non-empty value."""
    return bool(get_base_dir())


def validate_base_dir(raw: str) -> tuple[bool, str]:
    text = normalize_dir_path(raw)
    if not text:
        return False, t("base_dir.enter_path")
    path = Path(text).expanduser()
    if not path.exists():
        return False, t("base_dir.not_found")
    if not path.is_dir():
        return False, t("base_dir.not_dir")
    return True, t("base_dir.valid", path=path.resolve())


def set_base_dir(
    raw_path: str | os.PathLike[str],
    env_path: str | os.PathLike[str] | None = None,
) -> str:
    """Validate raw_path as an existing directory and save it to BASE_DIR in .env."""
    ok, message = validate_base_dir(str(raw_path))
    if not ok:
        raise ValueError(message)

    resolved = str(Path(normalize_dir_path(str(raw_path))).expanduser().resolve())
    target_env = Path(env_path) if env_path is not None else ENV_PATH
    set_key(str(target_env), "BASE_DIR", resolved)
    os.environ["BASE_DIR"] = resolved
    return resolved
