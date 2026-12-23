"""Run every task. Usage: python run_all.py [--provider offline|openai]"""
from __future__ import annotations

import argparse
import os
import shutil


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["offline", "openai"], default="offline")
    os.environ["LLM_PROVIDER"] = parser.parse_args().provider

    from src.common import config
    from src.stretch_critic import critic
    from src.task1_schema import schema_gen
    from src.task2_repair import repair
    from src.task3_grounding import grounding
    from src.task4_hallucination import hallucination
    from src.task5_codegen import codegen_selfcheck

    # Clear old results so offline and real runs are never mixed.
    for folder in (config.OUTPUT_DIR, config.TRACE_DIR):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
    for name, step in [("Task 1", schema_gen.run), ("Task 2", repair.run),
                       ("Task 3", grounding.run), ("Task 4", hallucination.run),
                       ("Task 5", codegen_selfcheck.run), ("Critic", critic.run)]:
        print(f"{name}: {step()}")


if __name__ == "__main__":
    main()
