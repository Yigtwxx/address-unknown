# Address Unknown

OpenClaw agent that mails cards without learning any address. OpenShell holds the addresses and custom middleware guards both directions. Contest entry, deadline 24 December 2026, 10:59 Istanbul time.

Read `docs/plan/README.md` first, then only the file of the current phase.

## Stack
- Python 3.13, `uv`, `grpcio` for the OpenShell middleware
- OpenShell pinned to 0.1.12, running in WSL 2
- OpenClaw with its OpenShell plugin

## Rules
- Fictional people only. Never put real personal data in code, data, logs, screenshots or the video.
- Keys live in `.env`, which is never committed or printed.
- Never log bodies, replies or address book values, not even at debug level.
- Fail closed: an unknown field, person or content type is refused.
- Do not claim what has not been measured. Update the README table only from saved runs.
- Do not add a ready-made card tool for the agent. The comparison tool stays in the evaluation code.
- Run OpenShell from a clone on the Linux file system, not from `/mnt/c`.

## Checks
- `ruff check` and `ruff format --check`
- `pytest`
