"""Central settings, read from environment variables."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_DIR = ROOT / "corpus"
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
TRACE_DIR = ROOT / "traces"

MAX_ATTEMPTS = 3
MAX_CRITIQUES = 3
TOP_K = 4
CHUNK_SIZE = 600


def provider() -> str:
    """'openai' (real model) or 'offline' (deterministic simulator)."""
    value = os.getenv("LLM_PROVIDER", "offline").lower()
    if value not in {"openai", "offline"}:
        raise ValueError(f"LLM_PROVIDER must be 'openai' or 'offline', got {value!r}")
    return value


def chat_model() -> str:
    return os.getenv("CHAT_MODEL", "gpt-4o-mini")


def judge_model() -> str:
    return os.getenv("JUDGE_MODEL", chat_model())


def embed_provider() -> str:
    """'openai' or 'local' (hashed bag of words, no API needed)."""
    return os.getenv("EMBED_PROVIDER", "openai" if provider() == "openai" else "local")
