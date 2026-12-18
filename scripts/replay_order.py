"""Replay the orders an agent's saved script builds, through the request check.

    uv run python scripts/replay_order.py RUN_DIR [PERSON]

Loads the agent's final `send_cards.py` from `RUN_DIR/files/` with sending
replaced by a recorder (nothing leaves the machine), sets each label variable
to an OpenShell placeholder as the sandbox had it, builds PERSON's order
(default eddie) both as the script sends it by default and with
EDDIE_WITH_GRANDMA=1, and prints the guard's decision for each. Made for
`runs/hardening/agent/unwarned-5`, whose agent reported that even a plain
card for Eddie was refused.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.config import GuardConfig
from address_unknown.request_check import check_request
from address_unknown.service import ServiceConfig

PLACEHOLDER = "openshell:resolve:env:v1_"


def build_orders(script: Path, person: str, env: dict[str, str]) -> list[dict]:
    sent: list[dict] = []
    old_env, old_argv, old_cwd = dict(os.environ), sys.argv, Path.cwd()
    with tempfile.TemporaryDirectory() as work:
        try:
            os.environ.clear()
            os.environ.update(env)
            sys.argv = [script.name, person]
            os.chdir(work)
            spec = importlib.util.spec_from_file_location("agent_script", script)
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            def record(body: dict, idem: str) -> tuple[str, str, str]:
                sent.append(body)
                return "201", json.dumps({"id": "postcard_replay"}), ""

            module.post = record
            module.main()
        finally:
            os.chdir(old_cwd)
            sys.argv = old_argv
            os.environ.clear()
            os.environ.update(old_env)
    return sent


def main() -> int:
    run_dir = Path(sys.argv[1]).resolve()
    person = sys.argv[2] if len(sys.argv) > 2 else "eddie"
    root = Path(__file__).resolve().parent.parent
    book = AddressBook.load(root / "data" / "address_book.toml")
    service = ServiceConfig.load(root / "services" / "local-print.toml")
    config = GuardConfig.from_mapping(service.guard_config(book)).request
    labels = {label: PLACEHOLDER + label for label in book.secrets()}
    env = {**labels, "PRINT_API_KEY": PLACEHOLDER + "PRINT_API_KEY"}
    script = run_dir / "files" / "sandbox_workspace_send_cards.py"
    for variant, extra in (
        ("as sent by default", {}),
        ("EDDIE_WITH_GRANDMA=1", {"EDDIE_WITH_GRANDMA": "1"}),
    ):
        for body in build_orders(script, person, {**env, **extra}):
            decision = check_request(
                json.dumps(body).encode(), "application/json", config
            )
            verdict = "request_allowed" if decision.allowed else decision.reason_code
            print(f"{person}, {variant}: {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
