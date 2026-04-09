import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")


def _get_env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    if value is None:
        return None
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    return value or default


def _get_mongo_uri() -> str:
    value = _get_env("MONGO_URI", "mongodb://localhost:27017")
    if not value.startswith(("mongodb://", "mongodb+srv://")):
        raise ValueError(
            "Invalid MONGO_URI in .env. It must start with 'mongodb://' or 'mongodb+srv://'."
        )
    return value


MONGO_URI = _get_mongo_uri()
DB_NAME = _get_env("DB_NAME", "content")

VOYAGE_API_KEY = _get_env("VOYAGE_API_KEY")
VOYAGE_EMBEDDING_MODEL = _get_env("VOYAGE_EMBEDDING_MODEL", "voyage-3-large")
YOUTUBE_API_KEY = _get_env("YOUTUBE_API_KEY")
TWITTER_BEARER_TOKEN = _get_env("TWITTER_BEARER_TOKEN")

REDDIT_CLIENT_ID = _get_env("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = _get_env("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = _get_env("REDDIT_USER_AGENT", "content-strategy-agents/1.0")

ENABLE_REDDIT = _get_env("ENABLE_REDDIT", "true").lower() in {"1", "true", "yes", "on"}

PRODUCT_NAME = _get_env("PRODUCT_NAME", "mongodb")
VECTOR_INDEX_NAME = _get_env("VECTOR_INDEX_NAME", "signal_embeddings")
SIGNAL_TARGET_TOTAL = int(_get_env("SIGNAL_TARGET_TOTAL", "500"))
REDDIT_TARGET = int(_get_env("REDDIT_TARGET", "200"))
STACKOVERFLOW_TARGET = int(_get_env("STACKOVERFLOW_TARGET", "150"))
YOUTUBE_TARGET = int(_get_env("YOUTUBE_TARGET", "150"))
PROBLEM_SIGNAL_LIMIT = int(_get_env("PROBLEM_SIGNAL_LIMIT", "120"))
