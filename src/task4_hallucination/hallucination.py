"""Task 4: paired hallucination measurement on a held-out set.

Before: single grounded generation. After: the same notes passed through the critic.
The judge fills `judge_label`; you may override any row in `human_label` and re-score.
"""
from __future__ import annotations

import argparse
import csv

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.datavalidation import DataValidation

from src.common import config
from src.common.store import load_requests, save_json
from src.common.tracing import Trace
from src.stretch_critic.critic import claims_of, label, run_agent
from src.task3_grounding.grounding import generate_grounded

COLUMNS = ["stage", "note_id", "field", "claim", "chunk_ids", "evidence",
           "judge_label", "human_label"]
XLSX = config.OUTPUT_DIR / "task4_claims.xlsx"


def score(labels: list[str]) -> dict:
    total = len(labels)
    unsupported, contradicted = labels.count("unsupported"), labels.count("contradicted")
    return {"claims": total, "unsupported": unsupported, "contradicted": contradicted,
            "hallucination_rate": round((unsupported + contradicted) / total, 4) if total else 0.0,
            "severity": round((unsupported + 2 * contradicted) / total, 4) if total else 0.0}


def write_sheet(rows: list[dict]) -> None:
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "claims"
    sheet.append(COLUMNS)
    for row in rows:
        sheet.append([row.get(c, "") for c in COLUMNS])
        for cell in sheet[sheet.max_row]:
            cell.data_type = "s"  # model text is never treated as a formula
    for letter, width in zip("ABCDEFGH", (9, 8, 12, 60, 24, 60, 14, 14)):
        sheet.column_dimensions[letter].width = width
    choices = DataValidation(type="list", formula1='"supported,unsupported,contradicted"',
                             allow_blank=True)
    sheet.add_data_validation(choices)
    choices.add(f"H2:H{sheet.max_row}")
    sheet.freeze_panes = "A2"
    book.save(XLSX)
    with (config.OUTPUT_DIR / "task4_claims.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: ("'" + v if v.startswith(("=", "+", "-", "@")) else v)
                             for c, v in ((c, str(row.get(c, ""))) for c in COLUMNS)})


def summarise(rows: list[dict]) -> dict:
    result: dict = {"provider": config.provider(),
                    "human_reviewed_rows": sum(bool(r.get("human_label")) for r in rows)}
    for stage in ("before", "after"):
        result[stage] = score([r.get("human_label") or r["judge_label"]
                               for r in rows if r["stage"] == stage])
    result["delta"] = round(result["after"]["hallucination_rate"]
                            - result["before"]["hallucination_rate"], 4)
    result["mitigation"] = "critic pass (up to 3 critiques) with targeted rewrite"
    save_json("task4_rates.json", result)
    return result


def run(count: int = 30) -> dict:
    trace = Trace("task4_hallucination")
    rows: list[dict] = []
    skipped = []
    for note_id, query in enumerate(load_requests()["held_out"][:count]):
        try:
            note, retrieved, _ = generate_grounded(query, trace=trace)
        except RuntimeError as err:
            skipped.append({"query": query, "error": str(err)})
            continue
        final = run_agent(query, trace=trace, first=(note, retrieved)).note
        for stage, item in (("before", note), ("after", final)):
            claims = claims_of(item, dict(retrieved))
            labels = label(claims, task="judge", model=config.judge_model())
            rows += [{"stage": stage, "note_id": note_id, **c, "judge_label": l, "human_label": ""}
                     for c, l in zip(claims, labels)]
    write_sheet(rows)
    result = summarise(rows)
    trace.log("rates", skipped=skipped, **result)
    trace.save()
    return result


def rescore() -> dict:
    """Recompute rates after you edit the human_label column."""
    values = load_workbook(XLSX, read_only=True).active.iter_rows(values_only=True)
    header = next(values)
    return summarise([{k: (v or "") for k, v in zip(header, row)} for row in values])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rescore", action="store_true")
    print(rescore() if parser.parse_args().rescore else run())
