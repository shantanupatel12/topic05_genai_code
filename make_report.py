"""Build docs/Topic5_Project_Report.pdf. Results are read from outputs/ and never typed in."""
from __future__ import annotations

import json
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from src.common import config

ST = getSampleStyleSheet()
NAVY = colors.HexColor("#1F3A5F")
for name in ("Title", "Heading1", "Heading2"):
    ST[name].textColor = NAVY
ST["BodyText"].leading = 14
S: list = []


def h(text, level=1):
    S.append(Paragraph(text, ST[f"Heading{level}"]))


def p(text):
    S.append(Paragraph(text, ST["BodyText"]))


def table(rows, widths):
    data = [[Paragraph(escape(str(c)), ST["BodyText"]) for c in row] for row in rows]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F2")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    t.spaceBefore, t.spaceAfter = 6, 8
    S.append(t)


def load(name):
    path = config.OUTPUT_DIR / name
    return json.loads(path.read_text()) if path.exists() else None


def results():
    h("7. Results")
    rates = load("task4_rates.json")
    if not rates:
        p("<b>No run results are present yet.</b> Run <font face='Courier'>python run_all.py "
          "--provider openai</font> and then <font face='Courier'>python make_report.py</font>. "
          "This section is then filled from the files in outputs/.")
        h("Build-time verification", 2)
        p("The control flow was smoke-tested while the project was built, using temporary "
          "stand-ins for pydantic and pytest and the offline simulator, because those packages "
          "and model access were not available. All six stages completed and 13 unit tests "
          "passed. This is not evidence of behaviour with the pinned libraries, a real model or "
          "Docker, none of which have been run.")
        return
    if rates["provider"] == "offline":
        p("<font color='red'><b>SIMULATED RESULTS.</b> Produced by the offline simulator with "
          "injected faults. They demonstrate control flow and are not model measurements.</font>")
    else:
        p(f"Provider: OpenAI-compatible API, chat model {config.chat_model()}.")
    rows = [["Measure", "Value"]]
    t1, t2, critic = load("task1_summary.json"), load("task2_histogram.json"), load("stretch_critic.json")
    if t1:
        rows.append(["Task 1: valid / requested", f"{t1['valid']} / {t1['requested']}"])
        rows.append(["Task 1: rejected on first try", t1["rejected_first_try"]])
    if t2:
        rows.append(["Task 2: attempts 1 / 2 / 3 / failed",
                     " / ".join(str(t2[k]) for k in ("1", "2", "3", "failed"))])
    t3 = load("task3_grounded.json")
    if t3:
        rows.append(["Task 3: queries with valid cited notes", f"{sum('note' in r for r in t3)} / {len(t3)}"])
    t5 = load("task5_codegen.json")
    if t5:
        rows += [[f"Task 5: {r['name']}", f"{'pass' if r['passed'] else 'FAIL'} "
                  f"({r['attempts']} attempt(s))"] for r in t5]
    if critic:
        rows.append(["Critic: notes improved / passed", f"{critic['improved']} / {critic['passed']} of {critic['notes']}"])
    table(rows, [9, 7])
    h("Hallucination rate (paired, held-out)", 2)
    table([["Stage", "Claims", "Unsupported", "Contradicted", "Rate", "Severity"]] +
          [[s, rates[s]["claims"], rates[s]["unsupported"], rates[s]["contradicted"],
            f"{rates[s]['hallucination_rate']:.1%}", f"{rates[s]['severity']:.1%}"]
           for s in ("before", "after")], [2.5, 2, 2.8, 2.8, 2.5, 2.5])
    p(f"Change in rate: {rates['delta'] * 100:+.1f} percentage points. Rows reviewed by a person: "
      f"{rates['human_reviewed_rows']}.")
    chart = config.OUTPUT_DIR / "task2_histogram.png"
    if chart.exists():
        S.append(Image(str(chart), width=12 * cm, height=7.2 * cm))


def footer(canvas, doc):
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2 * cm, 1.2 * cm, "Topic 5: Generative AI in Code")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")


def build():
    S.clear()
    S.extend([Spacer(1, 5 * cm), Paragraph("Generative AI in Code", ST["Title"]),
              Paragraph("Validated, grounded and self-repairing generation", ST["Heading2"]),
              Spacer(1, 1 * cm)])
    p(f"Detailed project report. Topic 5 hands-on assessment. Generated {date.today():%d %B %Y}.")
    S.append(PageBreak())

    h("1. Overview")
    p("The project builds a release-note generation pipeline in which each artefact is checked "
      "against a schema, grounded in retrieved text and regenerated when a check fails. The "
      "generator is a tool inside a loop; validators and a critic decide when the loop stops.")
    h("2. Requirements and coverage")
    table([["Criterion", "Marks", "Implementation"],
           ["Schema-valid generation", 20, "Strict pydantic model; invalid output never accepted"],
           ["Repair loop", 20, "Error text fed back; 3 attempts; histogram"],
           ["Grounding and citations", 20, "Chunk ids required per change; existence and retrieval checks"],
           ["Hallucination measurement", 20, "30 held-out notes, claim labels, paired before/after"],
           ["Extra generation mode", 10, "Code generation with sandboxed tests"],
           ["Code quality", 10, "Typed modules, unit tests, temperature control, fixed seed"],
           ["Stretch (bonus)", 5, "Critic loop, up to 3 critiques"]], [4.5, 1.5, 10])
    h("3. Architecture")
    S.append(Preformatted(
        "request\n   |\nretrieve top-4 chunks (embeddings + cosine)\n   |\n"
        "generate JSON  <---------------------------+\n   |                                       |\n"
        "validate schema and citation ids -- fail --+  (max 3 attempts)\n   |                                       |\n"
        "critic checks each claim ---------- fail --+  (max 3 critiques)\n   |\n"
        "note + pass/fail state + JSON trace", ST["Code"]))
    h("Agent elements", 2)
    table([["Element", "In this project"],
           ["Goal", "A note that is valid and supported by its cited chunks"],
           ["Actions / tools", "retrieve, generate, validate, critique, run tests"],
           ["Observation", "Validation errors, critic labels, test output"],
           ["Memory / state", "AgentState (note, chunks, critique history, pass flag) and messages"],
           ["Termination", "Pass, attempt cap, critique cap or repair failure"],
           ["Autonomy", "Runs without a person; labels can be overridden afterwards"]], [4, 12])

    h("4. Project structure")
    table([["Folder", "Main file", "Role"],
           ["src/common", "llm.py, offline.py, tracing.py", "Model access, simulator, traces"],
           ["src/task1_schema", "schema_gen.py", "Schema and first-pass generation"],
           ["src/task2_repair", "repair.py", "Bounded targeted repair"],
           ["src/task3_grounding", "grounding.py", "Chunking, retrieval, citation gate"],
           ["src/task4_hallucination", "hallucination.py", "Claim labelling and rates"],
           ["src/task5_codegen", "codegen_selfcheck.py, sandbox.py", "Code generation and execution"],
           ["src/stretch_critic", "critic.py", "Critic loop and state"]], [4.5, 5, 6.5])

    h("5. Task design")
    for title, text in [
        ("Task 1: structured output", "ReleaseNote limits title and summary length, restricts audience "
         "to three values and requires 2 to 8 changes. Strict mode blocks type coercion and extra keys. "
         "Twenty notes are generated; rejected raw outputs are logged before repair. A note that still "
         "fails after three attempts is reported, so 100% validity applies to accepted output and is "
         "checked per run."),
        ("Task 2: repair loop", "On failure the invalid reply is kept in the conversation and the "
         "validator's field paths and messages are sent back with an instruction to fix only those "
         "fields. Thirty generations record attempts needed."),
        ("Task 3: grounding", "The corpus has 22 short documents about a fictional product. Paragraphs "
         "are packed into chunks of up to about 600 characters with ids such as audit-logs#0. The note "
         "uses a second schema where each change carries its own citations. Unknown or unretrieved "
         "ids fail validation. A planted id demonstrates the rejection."),
        ("Task 4: hallucination", "Claims are the change entries and summary sentences. A judge labels "
         "each against the cited text. Rate = (unsupported + contradicted) / claims. Severity counts "
         "contradictions twice. Development queries are kept apart from the 30 held-out requests. The "
         "mitigation is a critic pass, measured on the same notes so the comparison is paired. A "
         "human_label column overrides the judge, and --rescore recomputes."),
        ("Task 5: code generation", "Three specifications. Code is parsed, imports are restricted and "
         "at least three tests are required. It then runs with hidden reference assertions. Failures "
         "are fed back, up to three attempts.")]:
        h(title, 2)
        p(text)

    h("6. Guardrails and security")
    table([["Risk", "Control"],
           ["Endless retries", "3 attempts and 3 critiques"],
           ["Invented or unseen citation", "Hard failure in validation"],
           ["Instructions hidden in documents", "Prompt marks chunks as data; schema and citation gates limit effect"],
           ["Hostile generated code", "Docker: no network, read-only, non-root, resource limits, timeout"],
           ["Key leakage", "Environment variables; trace redaction; .env ignored"],
           ["Formula injection in sheets", "Cells stored as text; CSV values neutralised"],
           ["API hangs", "60 s timeout, 3 SDK retries"]], [6, 10])
    results()
    h("8. Testing and evidence")
    p("tests/test_pipeline.py covers schema rejection, error feedback, the retry cap, corpus size, "
      "citation rejection, claim labels, severity, the import gate, sandbox flags, refusal of local "
      "execution for a real model and secret redaction. Each stage writes a JSON trace to traces/ "
      "and its artefacts to outputs/.")
    h("9. Limitations")
    p("A valid citation id does not prove support. A judge using the same model as the generator may "
      "miss shared errors. Summary sentences are split simply. Retrieval is a flat in-memory search. "
      "Docker shares the host kernel. The offline simulator says nothing about model quality, and "
      "offline lexical judging is circular with the offline critic.")
    h("10. Reflection")
    for para in (config.ROOT / "docs" / "reflection.md").read_text().split("\n\n"):
        p(escape(para))
    h("11. Future work")
    p("Use an independent judge model, add semantic chunking and reranking, report confidence "
      "intervals on the hallucination rate, and record token cost per accepted note.")

    out = config.ROOT / "docs" / "Topic5_Project_Report.pdf"
    SimpleDocTemplate(str(out), pagesize=A4, title="Topic 5 Project Report",
                      leftMargin=2 * cm, rightMargin=2 * cm).build(S, onFirstPage=footer, onLaterPages=footer)
    print(out)


if __name__ == "__main__":
    build()
