"""Check and persist STORE_FILES (source folder for notes used to build links)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import set_key

from script.others.set_base_dir import normalize_dir_path

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


def get_store_files() -> str:
    """Return the normalized STORE_FILES value from environment."""
    return normalize_dir_path(os.getenv("STORE_FILES", ""))


def is_store_files_configured() -> bool:
    """Return True when STORE_FILES is set to a non-empty value."""
    return bool(get_store_files())


def validate_store_files(raw: str) -> tuple[bool, str]:
    text = normalize_dir_path(raw)
    if not text:
        return False, "Введите путь к папке с заметками"
    path = Path(text).expanduser()
    if not path.exists():
        return False, "Указанный путь не найден на диске"
    if not path.is_dir():
        return False, "Путь должен вести к папке, а не к файлу"
    return True, f"Папка найдена: {path.resolve()}"


def set_store_files(
    raw_path: str | os.PathLike[str],
    env_path: str | os.PathLike[str] | None = None,
) -> str:
    """Validate raw_path as an existing directory and save it to STORE_FILES in .env."""
    ok, message = validate_store_files(str(raw_path))
    if not ok:
        raise ValueError(message)

    resolved = str(Path(normalize_dir_path(str(raw_path))).expanduser().resolve())
    target_env = Path(env_path) if env_path is not None else ENV_PATH
    set_key(str(target_env), "STORE_FILES", resolved)
    os.environ["STORE_FILES"] = resolved
    return resolved
