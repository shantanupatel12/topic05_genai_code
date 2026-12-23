"""Deterministic stand-in for the model.

It exists so the control flow (repair, grounding, critic, sandbox) can be run and
tested without a key. It injects faults on purpose. Its numbers are SIMULATED and
must never be reported as model measurements.
"""
from __future__ import annotations

import hashlib
import json
import re

from src.common.textcheck import label_claim

CHUNK_RE = re.compile(r"\[chunk ([^\]]+)\]\n(.*?)\n\[/chunk\]", re.S)


def _bucket(text: str, n: int) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16) % n


def _sentences(text: str) -> list[str]:
    found = re.findall(r"[A-Z][^.\n]*(?:\.\d[^.\n]*)*\.", text)
    return [s.strip() for s in found if len(s) > 30]


def _plain_note(context: str) -> dict:
    return {
        "title": "Product update",
        "audience": "admin",
        "summary": "This release note summarises the changes described in the supplied context.",
        "changes": ["Behaviour described in the context was updated.",
                    "Related settings were documented."],
        "breaking": False,
        "citations": [],
    }


def _grounded_note(request: str, chunks: list[tuple[str, str]], feedback: str) -> dict:
    facts = [(s, cid) for cid, text in chunks for s in _sentences(text)][:3]
    while len(facts) < 3:
        facts.append(("The documentation describes this behaviour for administrators.",
                      chunks[0][0]))
    changes = [{"text": s, "citations": [cid]} for s, cid in facts]
    if not feedback:
        fault = _bucket(request, 6)
        if fault == 0:
            changes[0]["citations"] = ["invented-doc#9"]
        elif fault == 1:
            changes[2]["text"] = "Automatic quantum backups are enabled for every workspace."
        elif fault == 2 and re.search(r"\d+", changes[1]["text"]):
            changes[1]["text"] = re.sub(r"\d+", "999", changes[1]["text"], count=1)
    return {
        "title": "Release note",
        "audience": "admin",
        "summary": facts[0][0] if len(facts[0][0]) >= 40 else facts[0][0] + " See the changes below.",
        "changes": changes,
        "breaking": False,
        "citations": sorted({c for ch in changes for c in ch["citations"]}),
    }


CODE = {
    "normalise_phone": '''import re

def normalise_phone(s, region):
    digits = re.sub(r"[\\s().-]", "", s)
    code = {"UK": "+44", "US": "+1"}[region]
    if digits.startswith(code):
        national = digits[len(code):]
    else:
        national = digits[1:] if region == "UK" and digits.startswith("0") else digits
    if not national.isdigit() or len(national) != 10:
        raise ValueError("invalid number")
    return code + national

def test_uk():
    assert normalise_phone("020 7946 0958", "UK") == "+442079460958"

def test_us():
    assert normalise_phone("(212) 555-0123", "US") == "+12125550123"

def test_invalid():
    try:
        normalise_phone("12", "US")
    except ValueError:
        return
    assert False
''',
    "slugify": '''import re

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def test_basic():
    assert slugify("Hello World") == "hello-world"

def test_punctuation():
    assert slugify("  A -- B! ") == "a-b"

def test_empty():
    assert slugify("!!!") == ""
''',
    "parse_duration": '''import re

def parse_duration(s):
    match = re.fullmatch(r"(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?", s)
    if not s or not match:
        raise ValueError("invalid duration")
    h, m, sec = (int(x or 0) for x in match.groups())
    return h * 3600 + m * 60 + sec

def test_full():
    assert parse_duration("1h2m3s") == 3723

def test_minutes():
    assert parse_duration("45m") == 2700

def test_invalid():
    try:
        parse_duration("abc")
    except ValueError:
        return
    assert False
''',
}


def respond(task: str, messages: list[dict[str, str]]) -> str:
    request = next(m["content"] for m in messages if m["role"] == "user")
    feedback = messages[-1]["content"] if len(messages) > 2 else ""
    if task == "note":
        note = _plain_note(request)
        if not feedback:
            fault = _bucket(request, 5)
            if fault == 0:
                note["summary"] = "Too short."
            elif fault == 1:
                note["changes"] = note["changes"][:1]
            elif fault == 2 and _bucket(request, 2) == 0:
                note["audience"] = "everyone"
        return json.dumps(note)
    if task == "grounded":
        chunks = CHUNK_RE.findall(request)
        topic = request.split("\n", 1)[0]
        return json.dumps(_grounded_note(topic, chunks, feedback))
    if task in {"judge", "critic"}:
        payload = json.loads(request)
        labels = [label_claim(c["claim"], c["evidence"]) for c in payload["claims"]]
        return json.dumps({"labels": labels})
    if task == "code":
        return next(code for name, code in CODE.items() if name in request)
    raise ValueError(f"unknown task {task!r}")
