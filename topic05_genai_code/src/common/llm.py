"""One entry point for every model call, so tasks never touch an SDK directly."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from src.common import config, offline

Message = dict[str, str]


@lru_cache(maxsize=1)
def openai_client() -> Any:
    from openai import OpenAI  # imported lazily so offline mode needs no SDK

    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set")
    return OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.getenv("OPENAI_BASE_URL") or None,
        timeout=60,
        max_retries=3,
    )


def chat(messages: list[Message], *, task: str, temperature: float = 0.3,
         json_mode: bool = True, model: str | None = None) -> str:
    """Return raw text. `task` routes the offline simulator; OpenAI ignores it."""
    if config.provider() == "offline":
        return offline.respond(task, messages)
    kwargs: dict[str, Any] = {
        "model": model or config.chat_model(),
        "temperature": temperature,
        "seed": 7,
        "messages": messages,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    response = openai_client().chat.completions.create(**kwargs)
    return response.choices[0].message.content or ""
