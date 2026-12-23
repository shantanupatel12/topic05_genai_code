"""Stretch task and Task 4 mitigation: a critic decides when the loop stops."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from src.common import config, llm
from src.common.store import load_requests, save_json
from src.common.tracing import Trace
from src.task2_repair.repair import repair_loop
from src.task3_grounding.grounding import (GroundedNote, build_messages, citation_check,
                                           generate_grounded)

CHECKLIST = ("Check each claim against its evidence only. Label 'unsupported' if any detail "
             "is absent, 'contradicted' if it conflicts, otherwise 'supported'. "
             'Return JSON {"labels": [...]} in the same order.')


def claims_of(note: GroundedNote, chunks: dict[str, str]) -> list[dict[str, str]]:
    """Every change and every summary sentence is one claim."""
    cited_all = " ".join(chunks.get(c, "") for c in note.citations)
    claims = [{"field": f"changes[{i}]", "claim": ch.text,
               "chunk_ids": ",".join(ch.citations),
               "evidence": " ".join(chunks.get(c, "") for c in ch.citations)}
              for i, ch in enumerate(note.changes)]
    for sentence in [s.strip() for s in note.summary.split(". ") if len(s.strip()) > 25]:
        claims.append({"field": "summary", "claim": sentence,
                       "chunk_ids": ",".join(note.citations), "evidence": cited_all})
    return claims


def label(claims: list[dict[str, str]], *, task: str, model: str | None = None) -> list[str]:
    payload = {"claims": [{"claim": c["claim"], "evidence": c["evidence"]} for c in claims]}
    messages = [{"role": "system", "content": CHECKLIST},
                {"role": "user", "content": json.dumps(payload)}]
    allowed = {"supported", "unsupported", "contradicted"}
    for _ in range(config.MAX_ATTEMPTS):
        raw = llm.chat(messages, task=task, temperature=0, model=model)
        try:
            labels = json.loads(raw)["labels"]
            if len(labels) == len(claims) and set(labels) <= allowed:
                return labels
        except (ValueError, KeyError, TypeError):
            pass
        messages += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": f"Return exactly {len(claims)} valid labels."}]
    raise ValueError("judge returned malformed labels")


@dataclass
class AgentState:
    """Memory carried across loop iterations for one request."""

    query: str
    note: GroundedNote | None = None
    chunks: dict[str, str] = field(default_factory=dict)
    critiques: list[list[str]] = field(default_factory=list)
    passed: bool = False


def run_agent(query: str, *, trace: Trace | None = None,
              first: tuple[GroundedNote, list[tuple[str, str]]] | None = None) -> AgentState:
    """retrieve -> generate -> validate -> critique -> revise, at most MAX_CRITIQUES times."""
    state = AgentState(query)
    if first is None:
        note, retrieved, _ = generate_grounded(query, trace=trace)
    else:
        note, retrieved = first
    state.note, state.chunks = note, dict(retrieved)
    for turn in range(1, config.MAX_CRITIQUES + 1):
        claims = claims_of(state.note, state.chunks)
        labels = label(claims, task="critic")
        issues = [f"{c['field']}: {l} -> {c['claim']}"
                  for c, l in zip(claims, labels) if l != "supported"]
        state.critiques.append(issues)
        if trace:
            trace.log("critique", query=query, turn=turn, passed=not issues, issues=issues)
        if not issues:
            state.passed = True
            break
        if turn == config.MAX_CRITIQUES:
            break
        messages = build_messages(query, retrieved) + [
            {"role": "assistant", "content": state.note.model_dump_json()},
            {"role": "user", "content": "Critic failed these claims: " + "; ".join(issues)
             + ". Rewrite or replace them using only the chunks."}]
        try:
            state.note, _ = repair_loop(messages, GroundedNote, task="grounded",
                                        check=citation_check(set(state.chunks)), trace=trace)
        except RuntimeError:
            break
    return state


def run(count: int = 10) -> dict:
    trace = Trace("stretch_critic")
    rows = []
    for query in load_requests()["held_out"][:count]:
        state = run_agent(query, trace=trace)
        before, after = len(state.critiques[0]), len(state.critiques[-1])
        rows.append({"query": query, "issues_before": before, "issues_after": after,
                     "passed": state.passed, "improved": after < before})
    summary = {"notes": len(rows), "improved": sum(r["improved"] for r in rows),
               "passed": sum(r["passed"] for r in rows), "rows": rows}
    save_json("stretch_critic.json", summary)
    trace.save()
    return {k: v for k, v in summary.items() if k != "rows"}


if __name__ == "__main__":
    print(run())
