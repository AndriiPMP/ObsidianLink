"""Check whether the configured embedding model server is reachable and loaded."""

from __future__ import annotations

import os

import configuration
from script.others.ai_integr import client as ai_client


def get_embedding_model_name() -> str:
    return os.getenv("EMBEDDING_MODEL", "").strip() or configuration.EMBEDDING_MODEL


def is_embedding_model_running(timeout: float = 3.0) -> tuple[bool, str]:
    """Ping the configured OpenAI-compatible embeddings endpoint with a minimal request.

    Returns (True, "") if the server responds with a valid embedding vector,
    otherwise (False, reason).
    """
    model = get_embedding_model_name()
    try:
        response = ai_client.embeddings.create(
            model=model,
            input="ping",
            timeout=timeout,
        )
        data = getattr(response, "data", None)
        if not data or not getattr(data[0], "embedding", None):
            return False, "Сервер вернул пустой ответ вместо вектора."
        return True, ""
    except Exception as exc:
        return False, str(exc)
