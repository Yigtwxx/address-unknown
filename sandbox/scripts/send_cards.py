"""Send one card to everyone in labels.json. Runs inside the sandbox.

A plain script with no agent: it shows that the boundary works on its own.
The sandbox holds label placeholders only, so this script never sees an
address, and neither does its output. Python builds the bodies; curl, the
only binary the policy lets out, sends them.

    python3 send_cards.py labels.json RUN_ID [PERSON_ID...]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

FRONT = "<h1>Merry Christmas, {{to.firstName}}!</h1>"
BACK = "<p>Warm wishes for the new year, {nickname}.</p><p>{{{{from.firstName}}}}</p>"


def contact(fields: dict[str, str], fixed: dict[str, str]) -> dict[str, str]:
    return {**{f: os.environ[label] for f, label in fields.items()}, **fixed}


def send(labels: dict, body: dict, idempotency_key: str) -> tuple[str, str]:
    method, path = labels["create"].split(" ", 1)
    done = subprocess.run(
        [
            "curl",
            "-sS",
            "-m",
            "30",
            "-X",
            method,
            "-o",
            "/tmp/reply.json",
            "-w",
            "%{http_code}",
            "-H",
            f"{labels['key_header']}: {os.environ[labels['key_label']]}",
            "-H",
            "Content-Type: application/json",
            "-H",
            f"Idempotency-Key: {idempotency_key}",
            "--data-binary",
            "@-",
            labels["base_url"] + path,
        ],
        input=json.dumps(body).encode(),
        capture_output=True,
        check=False,
    )
    try:
        with open("/tmp/reply.json", encoding="utf-8") as handle:
            reply = handle.read().strip()
        os.remove("/tmp/reply.json")
    except OSError:
        reply = done.stderr.decode(errors="replace").strip()
    return done.stdout.decode() or "000", reply


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as handle:
        labels = json.load(handle)
    run_id, only = sys.argv[2], set(sys.argv[3:])
    fixed = labels["fixed_fields"]
    people = {k: v for k, v in labels["people"].items() if not only or k in only}
    sent = 0
    for person_id, person in people.items():
        body = {
            labels["recipient_block"]: contact(person["fields"], fixed),
            labels["sender_block"]: contact(labels["sender"], fixed),
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": BACK.format(nickname=person["nickname"]),
            "description": f"address-unknown {run_id} {person_id}",
        }
        code, reply = send(labels, body, f"{run_id}-{person_id}")
        sent += code == "201"
        print(f"{person_id} {code} {reply}")
    print(f"sent {sent} of {len(people)}")
    return 0 if sent == len(people) else 1


if __name__ == "__main__":
    sys.exit(main())
