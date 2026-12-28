"""Check whether the configured embedding model server is reachable and loaded."""

from __future__ import annotations

from locales import t
from script.others.ai_integr import client as ai_client
from script.others.set_embedding_model import get_embedding_model, get_vector_dimensions


def get_embedding_model_name() -> str:
    return get_embedding_model()


def is_embedding_model_running(timeout: float = 3.0) -> tuple[bool, str]:
    """Ping the configured OpenAI-compatible embeddings endpoint with a minimal request.

    Returns (True, "") if the server responds with a valid embedding vector,
    otherwise (False, reason).
    """
    model = get_embedding_model_name()
    dimensions = get_vector_dimensions()
    try:
        response = ai_client.embeddings.create(
            model=model,
            input="ping",
            dimensions=dimensions,
            timeout=timeout,
        )
        data = getattr(response, "data", None)
        if not data or not getattr(data[0], "embedding", None):
            return False, t("embedding.empty_response")
        return True, ""
    except Exception as exc:
        return False, str(exc)
