"""Validate and persist EMBEDDING_MODEL and VECTOR_DIMENSIONS in .env."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import set_key

import configuration

ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


def _clean_env_value(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()
    return text


def is_embedding_model_configured() -> bool:
    """Return True when EMBEDDING_MODEL and a valid positive VECTOR_DIMENSIONS are set in env."""
    model = _clean_env_value(os.getenv("EMBEDDING_MODEL", ""))
    dims = _clean_env_value(os.getenv("VECTOR_DIMENSIONS", ""))
    return bool(model) and dims.isdigit() and int(dims) > 0


def get_embedding_model() -> str:
    """Return the active embedding model name from environment or config."""
    return os.getenv("EMBEDDING_MODEL", "").strip() or configuration.EMBEDDING_MODEL


def get_vector_dimensions() -> int:
    """Return the active vector dimensions count from environment or config."""
    raw = os.getenv("VECTOR_DIMENSIONS", "").strip()
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except ValueError:
            pass
    return int(configuration.VECTOR_DIMENSIONS)


def validate_embedding_settings(model: str, dimensions: str) -> tuple[bool, str]:
    """Validate model name (non-empty) and dimensions (positive integer)."""
    model_clean = model.strip()
    dims_clean = dimensions.strip()

    if not model_clean:
        return False, "Введите название модели"
    if not dims_clean:
        return False, "Введите количество векторов (размерность)"
    if not dims_clean.isdigit() or int(dims_clean) <= 0:
        return False, "Количество векторов должно быть положительным целым числом"

    return True, f"Модель: {model_clean} • {int(dims_clean)}d"


def set_embedding_settings(
    model: str,
    dimensions: str | int,
    env_path: str | os.PathLike[str] | None = None,
) -> tuple[str, int]:
    """Validate and save EMBEDDING_MODEL and VECTOR_DIMENSIONS to .env and runtime config."""
    ok, message = validate_embedding_settings(str(model), str(dimensions))
    if not ok:
        raise ValueError(message)

    model_clean = str(model).strip()
    dims_int = int(str(dimensions).strip())

    target_env = Path(env_path) if env_path is not None else ENV_PATH
    set_key(str(target_env), "EMBEDDING_MODEL", model_clean, quote_mode="never")
    set_key(str(target_env), "VECTOR_DIMENSIONS", str(dims_int), quote_mode="never")

    os.environ["EMBEDDING_MODEL"] = model_clean
    os.environ["VECTOR_DIMENSIONS"] = str(dims_int)
    configuration.EMBEDDING_MODEL = model_clean
    configuration.VECTOR_DIMENSIONS = dims_int

    return model_clean, dims_int
