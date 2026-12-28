import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
VECTOR_DB_PATH = Path(os.getenv("VECTOR_DB_PATH", str(PROJECT_ROOT / "data" / "vectors.db")))
VECTOR_DIMENSIONS = int(
    os.getenv("VECTOR_DIMENSIONS", os.getenv("MONGODB_VECTOR_DIMENSIONS", "2048"))
)
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.775"))
LINKS_LIMIT = int(os.getenv("LINKS_LIMIT", "4"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-qwen3-embedding-4b").strip()
DEFAULT_LANGUAGE = "en"
APP_LANG = os.getenv("APP_LANG", DEFAULT_LANGUAGE).strip().lower() or DEFAULT_LANGUAGE
