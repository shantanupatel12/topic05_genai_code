"""Structured JSON traces: one file per run, with secrets redacted."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from src.common import config

SECRET = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|gsk_[A-Za-z0-9]{8,}|AIza[0-9A-Za-z_\-]{20,})")


def redact(text: str) -> str:
    return SECRET.sub("[REDACTED]", text)


@dataclass
class Trace:
    name: str
    events: list[dict[str, Any]] = field(default_factory=list)

    def log(self, event: str, **data: Any) -> None:
        self.events.append({"t": round(time.time(), 3), "event": event, **data})

    def save(self) -> None:
        config.TRACE_DIR.mkdir(exist_ok=True)
        body = {"trace": self.name, "provider": config.provider(),
                "model": config.chat_model() if config.provider() == "openai" else "offline-simulator",
                "events": self.events}
        path = config.TRACE_DIR / f"{self.name}.json"
        path.write_text(redact(json.dumps(body, indent=2)), encoding="utf-8")
