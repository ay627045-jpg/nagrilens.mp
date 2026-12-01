"""Central configuration and guardrail constants for Nagrilens MP."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"


@dataclass(frozen=True)
class Settings:
    """Application settings with safe defaults for local shadow-mode execution."""

    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(DATA_DIR / 'nagrilens.db').as_posix()}",
    )
    model_version: str = os.getenv("MODEL_VERSION", "nagrilens-v0.1.0")
    embedding_model_name: str = os.getenv(
        "EMBEDDING_MODEL_NAME",
        "intfloat/multilingual-e5-small",
    )
    use_fast_embeddings: bool = os.getenv("USE_FAST_EMBEDDINGS", "0") == "1"
    shadow_mode: bool = True  # Strictly enforced: system only recommends and logs.
    duplicate_similarity_threshold: float = 0.82
    duplicate_time_window_days: int = 14
    repeat_window_days: int = 14
    random_seed: int = 42
    synthetic_grievance_count: int = 20000
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))


def get_settings() -> Settings:
    """Return immutable application settings and ensure data directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
