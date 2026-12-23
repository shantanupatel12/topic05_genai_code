"""Task 1: structured output that cannot drift."""
from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.common import llm
from src.common.store import load_requests, save_json
from src.common.tracing import Trace


class ReleaseNote(BaseModel):
    """Strict: unknown keys and type coercion (e.g. "yes" for a bool) are rejected."""

    model_config = ConfigDict(extra="forbid", strict=True)

    title: str = Field(min_length=1, max_length=80)
    audience: Literal["developer", "end-user", "admin"]
    summary: str = Field(min_length=40, max_length=400)
    changes: list[str] = Field(min_length=2, max_length=8)
    breaking: bool
    citations: list[str]


def system_prompt() -> str:
    return "Emit only JSON matching this schema: " + json.dumps(ReleaseNote.model_json_schema())


def generate_raw(context: str) -> str:
    return llm.chat([{"role": "system", "content": system_prompt()},
                     {"role": "user", "content": context}], task="note")


def generate(context: str) -> ReleaseNote:
    return ReleaseNote.model_validate_json(generate_raw(context))


def run(count: int = 20) -> dict:
    from src.task2_repair.repair import generate_valid

    trace = Trace("task1_schema")
    contexts = load_requests()["contexts"][:count]
    notes, rejected, failed = [], [], []
    for index, context in enumerate(contexts):
        raw = generate_raw(context)
        try:
            notes.append(ReleaseNote.model_validate_json(raw).model_dump())
            trace.log("accepted", index=index)
        except ValidationError as err:
            rejected.append({"index": index, "raw": raw, "error": str(err)})
            trace.log("rejected", index=index, raw=raw, error=str(err))
            try:
                note, attempts = generate_valid(context, trace=trace, first_raw=raw)
                notes.append(note.model_dump())
                trace.log("repaired", index=index, attempts=attempts)
            except RuntimeError as failure:
                failed.append(index)
                trace.log("gave_up", index=index, error=str(failure))
    if not rejected:
        # The model never failed by itself, so plant one bad output to evidence the repair path.
        raw = '{"title": "x"}'
        try:
            ReleaseNote.model_validate_json(raw)
        except ValidationError as err:
            trace.log("planted_rejection", raw=raw, error=str(err))
            _, attempts = generate_valid(contexts[0], trace=trace, first_raw=raw)
            trace.log("planted_repaired", attempts=attempts)
            save_json("task1_planted_rejection.json",
                      {"planted": True, "raw": raw, "error": str(err), "attempts": attempts})
    summary = {"requested": len(contexts), "valid": len(notes),
               "rejected_first_try": len(rejected), "failed": failed}
    save_json("task1_notes.json", notes)
    save_json("task1_rejected.json", rejected)
    save_json("task1_summary.json", summary)
    trace.save()
    return summary


if __name__ == "__main__":
    print(run())
