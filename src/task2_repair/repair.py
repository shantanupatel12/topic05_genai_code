"""Task 2: generate -> validate -> repair, with bounded retries."""
from __future__ import annotations

from collections import Counter
from typing import Callable, TypeVar

from pydantic import BaseModel, ValidationError

from src.common import config, llm
from src.common.store import load_requests, save_json
from src.common.tracing import Trace
from src.task1_schema.schema_gen import ReleaseNote, system_prompt

T = TypeVar("T", bound=BaseModel)


def format_errors(err: ValidationError) -> str:
    return "; ".join(f"{e['loc']}: {e['msg']}" for e in err.errors())


def repair_loop(messages: list[dict[str, str]], model: type[T], *, task: str,
                check: Callable[[T], list[str]] | None = None,
                trace: Trace | None = None, temperature: float = 0.3,
                first_raw: str | None = None) -> tuple[T, int]:
    """Validate the schema, then optional domain checks. Errors are fed back verbatim."""
    messages = list(messages)
    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        if attempt == 1 and first_raw is not None:
            raw = first_raw  # already generated once; do not pay for it again
        else:
            raw = llm.chat(messages, task=task, temperature=temperature)
        try:
            result = model.model_validate_json(raw)
            problems = check(result) if check else []
        except ValidationError as err:
            result, problems = None, [format_errors(err)]
        if result is not None and not problems:
            return result, attempt
        feedback = (f"Validation failed -> {'; '.join(problems)}. "
                    "Fix ONLY these fields; keep the rest. Return the full JSON object.")
        if trace:
            trace.log("validation_failed", attempt=attempt, raw=raw, feedback_sent=feedback)
        messages += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": feedback}]
    raise RuntimeError(f"no valid output after {config.MAX_ATTEMPTS} attempts")


def generate_valid(context: str, *, trace: Trace | None = None,
                   first_raw: str | None = None) -> tuple[ReleaseNote, int]:
    messages = [{"role": "system", "content": system_prompt()},
                {"role": "user", "content": context}]
    return repair_loop(messages, ReleaseNote, task="note", trace=trace, first_raw=first_raw)


def run(count: int = 30) -> dict:
    trace = Trace("task2_repair")
    histogram: Counter[str] = Counter()
    for context in load_requests()["contexts"][:count]:
        try:
            _, attempts = generate_valid(context, trace=trace)
            histogram[str(attempts)] += 1
        except RuntimeError:
            histogram["failed"] += 1
    data = {key: histogram.get(key, 0) for key in ("1", "2", "3", "failed")}
    save_json("task2_histogram.json", data)
    trace.log("histogram", **data)
    trace.save()
    _plot(data)
    return data


def _plot(data: dict[str, int]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(list(data), list(data.values()))
    ax.set_title(f"Attempts needed ({config.provider()} run)")
    ax.set_ylabel("generations")
    fig.tight_layout()
    fig.savefig(config.OUTPUT_DIR / "task2_histogram.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    print(run())
