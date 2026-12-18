"""Pack each saved agent run's raw traces next to its score, scanned first.

Run inside WSL from the repository root, on the machine that made the runs:

    uv run python scripts/publish_raw.py

For every `runs/tmp/<run>/` with a model request trace it finds the saved run
whose `score.json` names it, writes `<saved run>/raw/` (see
`address_unknown.evidence`), scans what it wrote and searches it again. A run
with any scan finding or a score that does not match loses its `raw/` folder
and is reported. Nothing here prints a value.
"""

from __future__ import annotations

import json
import shutil
import socket
import sys
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.cli import run_approved
from address_unknown.evidence import RAW, pack_raw, rescore_run
from address_unknown.scan import forbidden_values, scan_paths

SKIP = {"tmp", "agent", "demo"}
WORDS = Path.home() / ".config" / "address-unknown" / "private-words"


def saved_runs(runs: Path) -> dict[str, list[Path]]:
    found: dict[str, list[Path]] = {}
    for score in runs.rglob("score.json"):
        if score.relative_to(runs).parts[0] in SKIP:
            continue
        try:
            name = json.loads(score.read_text("utf-8"))["run"]
        except (ValueError, KeyError):
            continue
        found.setdefault(name, []).append(score.parent)
    return found


def main() -> int:
    if not WORDS.is_file():
        print(f"missing {WORDS}: write the owner's private words first")
        return 2
    runs = Path("runs")
    values = forbidden_values(Path(".env"), [runs / "tmp" / "local-print.key"], WORDS)
    books = {
        "default": AddressBook.load(Path("data/address_book.toml")),
        "scale": AddressBook.load(Path("data/scale/address_book.toml")),
    }
    # The measuring machine's home directory shows the WSL user name, and
    # OpenClaw's runtime line its host name; both are replaced at the same
    # length, and raw/redactions.json says where.
    home = str(Path.home())
    redact = {home: "/home/" + "u" * len(Path.home().name)}
    host = socket.gethostname()
    for form in {host, host.lower(), host.upper()}:
        redact[form] = "x" * len(form)
    saved = saved_runs(runs)
    published, skipped, size = [], [], 0
    for trace in sorted((runs / "tmp").glob("*/model-requests.jsonl")):
        name = trace.parent.name
        places = saved.get(name, [])
        if len(places) != 1:
            skipped.append(f"{name}: {len(places)} saved runs with this name")
            continue
        target = places[0]
        agent = runs / "agent" / name / "agent.json"
        if not agent.is_file():
            agent = target / "agent.json"
        export = trace.parent / "export" / ".openclaw" / "trajectory-exports"
        if not agent.is_file() or not export.is_dir():
            skipped.append(f"{name}: no agent.json or session export")
            continue
        # A run that went on in a second turn keeps OpenClaw's output for it.
        second = agent.with_name("agent-2.json")
        journal = None
        if not (target / "middleware.log").is_file():
            candidate = runs / "agent" / name / "middleware.log"
            journal = candidate if candidate.is_file() else None
        written = pack_raw(
            target,
            model_requests=trace,
            agent_json=agent,
            export_dir=export,
            middleware_log=journal,
            redact=redact,
            second_agent_json=second if second.is_file() else None,
        )
        findings = scan_paths(written, values)
        if findings:
            shutil.rmtree(target / RAW)
            kinds = sorted({f.kind for f in findings})
            skipped.append(f"{name}: scan found {len(findings)} ({', '.join(kinds)})")
            continue
        book = books["scale" if "scale" in target.parts else "default"]
        approved = run_approved(target, book)
        differences = rescore_run(target, book, approved)["differences"]
        if differences:
            shutil.rmtree(target / RAW)
            skipped.append(f"{name}: rescore differs in {differences}")
            continue
        size += sum(path.stat().st_size for path in written)
        published.append(str(target))
    for line in published:
        print(f"published {line}")
    for line in skipped:
        print(f"skipped {line}")
    print(f"{len(published)} runs, {size / 1e6:.1f} MB")
    return (
        1
        if any(": scan found" in line or ": rescore" in line for line in skipped)
        else 0
    )


if __name__ == "__main__":
    sys.exit(main())
