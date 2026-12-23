"""Unit tests. They run offline and need no API key."""
import json
import os

import pytest

os.environ["LLM_PROVIDER"] = "offline"

from pydantic import ValidationError  # noqa: E402

from src.common.textcheck import label_claim  # noqa: E402
from src.common.tracing import redact  # noqa: E402
from src.task1_schema.schema_gen import ReleaseNote  # noqa: E402
from src.task2_repair import repair  # noqa: E402
from src.task3_grounding import grounding  # noqa: E402
from src.task4_hallucination.hallucination import score  # noqa: E402
from src.task5_codegen import codegen_selfcheck, sandbox  # noqa: E402

GOOD = {"title": "T", "audience": "admin", "summary": "x" * 40,
        "changes": ["a", "b"], "breaking": False, "citations": []}


def test_valid_note_parses():
    assert ReleaseNote.model_validate_json(json.dumps(GOOD)).audience == "admin"


def test_schema_rejects_bad_values():
    for bad in ({"summary": "short"}, {"breaking": "yes"}, {"extra": 1}, {"changes": ["a"]}):
        with pytest.raises(ValidationError):
            ReleaseNote.model_validate_json(json.dumps({**GOOD, **bad}))


def test_repair_feeds_error_back(monkeypatch):
    replies = [json.dumps({**GOOD, "summary": "short"}), json.dumps(GOOD)]
    seen = []

    def fake(messages, **kwargs):
        seen.append(messages[-1]["content"])
        return replies[len(seen) - 1]

    monkeypatch.setattr(repair.llm, "chat", fake)
    _, attempts = repair.generate_valid("ctx")
    assert attempts == 2
    assert "summary" in seen[1] and "Validation failed" in seen[1]


def test_repair_is_bounded(monkeypatch):
    calls = []
    monkeypatch.setattr(repair.llm, "chat", lambda *a, **k: calls.append(1) or "{")
    with pytest.raises(RuntimeError):
        repair.generate_valid("ctx")
    assert len(calls) == 3


def test_corpus_has_twenty_documents():
    assert len({c.split("#")[0] for c in grounding.corpus()}) >= 20


def test_invented_citation_is_caught():
    assert grounding.verify_citations(["nope#0"]) == ["nope#0"]


def test_real_but_unretrieved_citation_is_rejected():
    first = next(iter(grounding.corpus()))
    assert grounding.verify_citations([first], allowed=set()) == [first]


def test_labels():
    evidence = "Audit logs are kept for 90 days."
    assert label_claim("Audit logs are kept for 90 days.", evidence) == "supported"
    assert label_claim("Audit logs are kept for 30 days.", evidence) == "contradicted"
    assert label_claim("Exports support parquet files.", evidence) == "unsupported"


def test_severity_counts_contradictions_twice():
    result = score(["supported", "unsupported", "contradicted", "supported"])
    assert result["hallucination_rate"] == 0.5 and result["severity"] == 0.75


def test_static_gate_blocks_os_import():
    assert any("os" in p for p in codegen_selfcheck.static_problems("import os\n", "f"))


def test_sandbox_is_locked_down():
    command = " ".join(sandbox.docker_command("/x", "n"))
    for flag in ("--network none", "--read-only", "--cap-drop ALL", "--memory"):
        assert flag in command


def test_local_execution_refused_for_real_model(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("SANDBOX", "local")
    with pytest.raises(RuntimeError):
        sandbox.run_tests("")


def test_secrets_are_redacted():
    assert "sk-" not in redact("key sk-abcdefgh12345678")
