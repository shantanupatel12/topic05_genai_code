"""Run generated tests in a locked-down Docker container."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import uuid

from src.common import config

IMAGE = "topic5-sandbox:1"
TIMEOUT = 60


def docker_command(folder: str, name: str) -> list[str]:
    return ["docker", "run", "--rm", "--name", name,
            "--network", "none", "--read-only", "--tmpfs", "/tmp:size=16m",
            "--memory", "256m", "--cpus", "1", "--pids-limit", "64",
            "--user", "65534:65534", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "-v", f"{folder}:/work:ro", "-w", "/work", IMAGE,
            "python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "generated_test.py"]


def run_tests(code: str) -> tuple[bool, str]:
    """Model-written code only ever runs in Docker.

    The one exception is the offline simulator, whose code is the fixed text in this
    repository; set SANDBOX=local to run that without Docker.
    """
    local = os.getenv("SANDBOX") == "local"
    if local and config.provider() != "offline":
        raise RuntimeError("SANDBOX=local is refused for model-generated code")
    with tempfile.TemporaryDirectory() as folder:
        os.chmod(folder, 0o755)
        target = pathlib.Path(folder) / "generated_test.py"
        target.write_text(code, encoding="utf-8")
        target.chmod(0o644)
        name = f"sbx-{uuid.uuid4().hex[:10]}"
        command = ([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "generated_test.py"] if local else docker_command(folder, name))
        try:
            proc = subprocess.run(command, cwd=folder, capture_output=True, text=True,
                                  timeout=TIMEOUT)
        except FileNotFoundError:
            return False, "SANDBOX_UNAVAILABLE: docker not found"
        except subprocess.TimeoutExpired:
            if not local:
                subprocess.run(["docker", "kill", name], capture_output=True)
            return False, f"timeout after {TIMEOUT}s"
        if not local and proc.returncode == 125:
            return False, "SANDBOX_UNAVAILABLE: " + proc.stderr[-400:]
        return proc.returncode == 0, (proc.stdout + proc.stderr)[-1200:]
