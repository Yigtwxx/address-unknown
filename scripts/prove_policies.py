"""Prove with OpenShell's own prover what each service's sandbox may reach.

    uv run python scripts/prove_policies.py

For every service, the committed sandbox policy and the network rules of its
provider profile are composed the way OpenShell does when the provider is
attached, and `openshell-prover` checks the result against the boundary written
by hand in openshell/boundaries/: create one order, read one order, nothing
else. Two wider copies, one that may list every order and one that may cancel
one, must be found to exceed it, so a check that passes everything would fail.

The prover refuses two things it has no model of, so they are left out: the
guard's middleware block, and the switch that lets OpenShell fill labels into a
request body. This covers where a request may go; the guard's own tests cover
what may be in it. Needs OpenShell 0.1.12; run it inside WSL from the repository root.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
NOT_MODELLED = "request_body_credential_rewrite"
WITHIN, EXCEEDS = "within_boundary", "exceeds_boundary"


def services(root: Path) -> list[str]:
    return sorted(p.stem for p in (root / "openshell" / "boundaries").glob("*.yaml"))


def compose(policy: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """The policy with its provider's network rules, less what the prover refuses."""
    if policy.get("network_policies"):
        raise ValueError("the policy has network rules of its own")
    composed = {
        key: copy.deepcopy(value)
        for key, value in policy.items()
        if key != "network_middlewares"
    }
    endpoints = [
        {
            key: copy.deepcopy(value)
            for key, value in given.items()
            if key != NOT_MODELLED
        }
        for given in profile["endpoints"]
    ]
    composed["network_policies"] = {
        profile["id"]: {
            "name": profile["id"],
            "endpoints": endpoints,
            "binaries": [{"path": path} for path in profile["binaries"]],
        }
    }
    return composed


def widened(composed: dict[str, Any], method: str, path: str) -> dict[str, Any]:
    wider = copy.deepcopy(composed)
    entry = next(iter(wider["network_policies"].values()))
    entry["endpoints"][0]["rules"].append({"allow": {"method": method, "path": path}})
    return wider


def verdict(
    service: str, case: str, result: dict[str, Any], expected: str
) -> tuple[str, bool]:
    got = str(result.get("result", "no result"))
    line = f"{service}, {case}: {got}"
    found = result.get("counterexample")
    if found:
        line += f" ({found.get('method')} {found.get('path')})"
    if result.get("reason"):
        line += f" ({result['reason']})"
    ok = got == expected
    return (line if ok else f"NOT AS EXPECTED: {line}, expected {expected}"), ok


def prove(boundary: Path, candidate: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "candidate.yaml"
        path.write_text(yaml.safe_dump(candidate, sort_keys=False), encoding="utf-8")
        done = subprocess.run(
            [
                "openshell-prover",
                "check",
                "--output",
                "json",
                "--boundary",
                str(boundary),
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"result": "no result", "reason": done.stderr.strip()[:200]}


def main() -> int:
    failed = False
    for service in services(ROOT):
        boundary = ROOT / "openshell" / "boundaries" / f"{service}.yaml"
        policy = yaml.safe_load(
            (ROOT / "policies" / f"{service}.yaml").read_text("utf-8")
        )
        profile = yaml.safe_load(
            (ROOT / "openshell" / "profiles" / f"{service}.yaml").read_text("utf-8")
        )
        composed = compose(policy, profile)
        orders = profile["endpoints"][0]["rules"][0]["allow"]["path"]
        cases = (
            ("policy and provider profile", composed, WITHIN),
            ("may also list orders", widened(composed, "GET", orders), EXCEEDS),
            (
                "may also cancel an order",
                widened(composed, "DELETE", f"{orders}/*"),
                EXCEEDS,
            ),
        )
        for case, candidate, expected in cases:
            line, ok = verdict(service, case, prove(boundary, candidate), expected)
            print(line)
            failed = failed or not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
