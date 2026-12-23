"""Task 5 (option c): code generation validated by executing tests."""
from __future__ import annotations

import ast
import re

from src.common import config, llm
from src.common.store import save_json
from src.common.tracing import Trace
from src.task5_codegen.sandbox import run_tests

SYSTEM = ("Return ONLY Python: the function plus at least three pytest tests named test_*. "
          "Standard library only. Do not import pytest. No prose, no fences.")
ALLOWED_IMPORTS = {"re", "math", "string", "datetime", "unicodedata"}

# Each spec carries reference assertions the model never sees, so it cannot grade itself.
SPECS = [
    {"name": "normalise_phone",
     "spec": "A function normalise_phone(s, region) returning E.164. region is 'UK' or 'US'. "
             "Accept spaces, dots, brackets, hyphens. National numbers are 10 digits (UK has a "
             "leading 0 to drop). Raise ValueError if invalid.",
     "reference": "def test_ref():\n"
                  "    assert normalise_phone('020 7946 0000', 'UK') == '+442079460000'\n"
                  "    assert normalise_phone('+1 212 555 0199', 'US') == '+12125550199'\n"},
    {"name": "slugify",
     "spec": "A function slugify(s): lower-case, runs of non a-z0-9 become one hyphen, "
             "no leading or trailing hyphen.",
     "reference": "def test_ref():\n    assert slugify('  Release Notes: v2.0! ') == 'release-notes-v2-0'\n"},
    {"name": "parse_duration",
     "spec": "A function parse_duration(s) turning strings like '1h30m', '45s' into seconds. "
             "Raise ValueError on invalid or empty input.",
     "reference": "def test_ref():\n    assert parse_duration('1h30m') == 5400\n"
                  "    assert parse_duration('45s') == 45\n"},
]


def strip_fences(text: str) -> str:
    return re.sub(r"^```(?:python)?\s*|\s*```\s*$", "", text.strip()) + "\n"


def static_problems(code: str, function: str) -> list[str]:
    """Cheap checks before execution. These are quality gates, not the security boundary."""
    try:
        tree = ast.parse(code)
    except SyntaxError as err:
        return [f"syntax error on line {err.lineno}: {err.msg}"]
    problems = []
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    if function not in functions:
        problems.append(f"function {function} is missing")
    tests = [n for name, n in functions.items() if name.startswith("test_")]
    if len(tests) < 3:
        problems.append("fewer than 3 test functions")
    if not any(isinstance(x, ast.Assert) for t in tests for x in ast.walk(t)):
        problems.append("tests contain no assert")
    for node in ast.walk(tree):
        names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                 else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
        problems += [f"import '{n}' is not allowed" for n in names
                     if n.split(".")[0] not in ALLOWED_IMPORTS]
    return problems


def generate_checked(item: dict, trace: Trace) -> dict:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": item["spec"]}]
    if config.provider() == "offline":
        messages[1]["content"] = f"{item['name']}: {item['spec']}"
    code, output = "", ""
    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        code = strip_fences(llm.chat(messages, task="code", temperature=0, json_mode=False))
        problems = static_problems(code, item["name"])
        if problems:
            passed, output = False, "; ".join(problems)
        else:
            passed, output = run_tests(code + "\n" + item["reference"])
        trace.log("codegen", name=item["name"], attempt=attempt, passed=passed, output=output)
        if passed or output.startswith("SANDBOX_UNAVAILABLE"):
            return {"name": item["name"], "passed": passed, "attempts": attempt,
                    "code": code, "output": output}
        messages += [{"role": "assistant", "content": code},
                     {"role": "user", "content": f"Validation failed:\n{output}\nReturn the full fixed file."}]
    return {"name": item["name"], "passed": False, "attempts": config.MAX_ATTEMPTS,
            "code": code, "output": output}


def run() -> dict:
    trace = Trace("task5_codegen")
    results = [generate_checked(item, trace) for item in SPECS]
    save_json("task5_codegen.json", results)
    trace.save()
    return {r["name"]: r["passed"] for r in results}


if __name__ == "__main__":
    print(run())
