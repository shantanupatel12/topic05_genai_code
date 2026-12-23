# Topic 5: Generative AI in Code

Every generated artefact is validated, grounded in a source and regenerated when it fails a check.

## Layout
```
src/common/                settings, model client, offline simulator, traces
src/task1_schema/          schema_gen.py
src/task2_repair/          repair.py
src/task3_grounding/       grounding.py
src/task4_hallucination/   hallucination.py
src/task5_codegen/         codegen_selfcheck.py, sandbox.py, Dockerfile.sandbox
src/stretch_critic/        critic.py (agent loop and state)
corpus/  data/  tests/  traces/  outputs/  docs/
```

## Setup (Python 3.10 to 3.13)
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q
docker build -t topic5-sandbox:1 -f src/task5_codegen/Dockerfile.sandbox src/task5_codegen
```

## Run
Real model (needed for submission):
```bash
export OPENAI_API_KEY=...          # PowerShell: $env:OPENAI_API_KEY="..."
python run_all.py --provider openai
python make_report.py
```
Offline simulator (no key; results are SIMULATED): `python run_all.py --provider offline`.

| Task | Command (set `LLM_PROVIDER=openai` first for real output) |
|---|---|
| 1 Schema | `python -m src.task1_schema.schema_gen` |
| 2 Repair | `python -m src.task2_repair.repair` |
| 3 Grounding | `python -m src.task3_grounding.grounding` |
| 4 Hallucination | `python -m src.task4_hallucination.hallucination` (`--rescore` after manual labels) |
| 5 Code generation | `python -m src.task5_codegen.codegen_selfcheck` |
| Stretch critic | `python -m src.stretch_critic.critic` |

## Guardrails
Strict schemas, 3 attempts, 3 critiques, citation gate, 60 s API timeout, Docker sandbox, secret
redaction in traces, spreadsheet formula neutralising.

## Reflection
The main lesson from this design is that generation is the smallest part of a trustworthy pipeline. A single model call produces text; what makes the text usable is everything around it. I treated the generator as a tool inside a loop and let deterministic checks and a critic decide when to stop.

Schema validation is the cheapest and most reliable gate. Using strict pydantic models means a string such as "yes" is not silently turned into a boolean, and unknown keys are rejected. When validation fails, the exact error is returned to the model, so the retry is targeted rather than blind. The cap of three attempts keeps cost and latency predictable, and a failure is reported instead of hidden.

Grounding needed two separate checks. An id must exist in the corpus, and it must also be among the chunks retrieved for that request; otherwise a model could cite a real document it never saw. Neither check proves that the chunk supports the claim. That is why hallucination is measured claim by claim, on held-out requests, comparing the same notes before and after the critic.

The measurement has limits. An LLM judge can share the blind spots of the generator and the critic, especially when all three use one model, so a sample of rows should be reviewed by hand. Lexical retrieval in offline mode is weaker than real embeddings. The offline simulator injects faults to exercise the control flow, and its numbers say nothing about model quality.

For code generation, the model's own tests are not enough, because it can write tests that agree with its mistakes. Hidden reference assertions and a network-less, read-only container address that. Next I would use a different judge model, add semantic chunking and track cost per accepted note.
