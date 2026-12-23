# Sandbox

Generated code runs only in Docker (`src/task5_codegen/sandbox.py`).

| Control | What it prevents |
|---|---|
| `--network none` | Data exfiltration, downloading payloads |
| `--read-only`, read-only `/work`, 16 MB `/tmp` | Changing the image or host files, filling the disk |
| `--user 65534`, `--cap-drop ALL`, `no-new-privileges` | Privilege escalation |
| `--memory 256m`, `--cpus 1`, `--pids-limit 64` | Memory exhaustion, fork bombs |
| 60 s timeout then `docker kill` | Infinite loops |

Limits: containers share the host kernel, so this is weaker than a virtual machine. The AST import
allow-list is a quality gate, not a security boundary. The passed/failed result comes from the
process exit code, which hostile code could influence.

`SANDBOX=local` runs only the simulator's fixed code and is refused with a real model.
