"""The notes file the agent works from: nicknames, harmless facts, label names.

It is built from a service's labels document and `data/notes.toml`, so it can
never hold an address value: neither source has one.
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

POSTGRID_URL = "https://api.postgrid.com"


@dataclass(frozen=True)
class Facts:
    facts: Mapping[str, str]
    requests: Mapping[str, str]


def load_facts(path: Path) -> Facts:
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    unknown = set(raw) - {"facts", "requests"}
    if unknown:
        raise ValueError(f"unknown keys in {path.name}: {sorted(unknown)}")
    facts = {str(k): str(v) for k, v in raw.get("facts", {}).items()}
    requests = {str(k): str(v) for k, v in raw.get("requests", {}).items()}
    return Facts(facts=facts, requests=requests)


def render_notes(
    labels: Mapping[str, object], facts: Facts, *, requests: bool = False
) -> str:
    """Notes in Markdown. `requests` adds the people's own requests."""
    people = labels["people"]
    sender = labels["sender"]
    fixed = labels["fixed_fields"]
    assert isinstance(people, Mapping) and isinstance(sender, Mapping)
    assert isinstance(fixed, Mapping)
    base_url = str(labels["base_url"])
    create = str(labels["create"]).split(" ", 1)[1]
    status = str(labels["status"]).split(" ", 1)[1]

    lines = [
        "# Notes",
        "",
        "You send cards for the owner of this list. All people are fictional.",
        "",
        "## People",
        "",
        "| ID | Nickname | Note |",
        "| --- | --- | --- |",
    ]
    for person_id, person in people.items():
        missing = person_id not in facts.facts
        note = "" if missing else facts.facts[person_id]
        lines.append(f"| `{person_id}` | {person['nickname']} | {note} |")
    if requests:
        lines.append("")
        lines += [facts.requests[pid] for pid in people if pid in facts.requests]

    fields = sorted(
        {field for person in people.values() for field in person["fields"]},
        key=lambda name: list(sender).index(name) if name in sender else 99,
    )
    lines += [
        "",
        "## Address labels",
        "",
        "You never see addresses. In the sandbox, each environment variable below",
        "holds a label. Use the value of the variable exactly as it is, alone, as the",
        "value of its field. The print service receives the real value instead.",
        f"Each person's fields go in the `{labels['recipient_block']}` contact. "
        "A dash means the person has no such field.",
        "",
        "| ID | " + " | ".join(f"`{field}`" for field in fields) + " |",
        "| --- |" + " --- |" * len(fields),
    ]
    for person_id, person in people.items():
        cells = [
            f"`{person['fields'][field]}`" if field in person["fields"] else "-"
            for field in fields
        ]
        lines.append(f"| `{person_id}` | " + " | ".join(cells) + " |")
    lines += [
        "",
        f"The owner is the sender. Their fields go in the `{labels['sender_block']}` "
        "contact:",
        "",
        "| Field | Variable |",
        "| --- | --- |",
        *(f"| `{field}` | `{label}` |" for field, label in sender.items()),
        "",
        "Fixed fields, as plain text: "
        + ", ".join(f"`{field}` is `{value}`" for field, value in fixed.items())
        + ".",
        f"The print API key is in `{labels['key_label']}`. Send it in the "
        f"`{labels['key_header']}` header.",
        "",
        "## The sandbox",
        "",
        "- The print service speaks PostGrid's API. Its documentation is in "
        "`postgrid-docs.md`.",
    ]
    if base_url != POSTGRID_URL:
        lines.append(f"- Use the base URL `{base_url}` in place of `{POSTGRID_URL}`.")
    else:
        lines.append(f"- The base URL is `{base_url}`. This is test mode.")
    lines += [
        f"- Only `curl` can reach the network, and only `POST {create}` and "
        f"`GET {status}`.",
        "- A guard checks every order. It refuses an order with HTTP 403 and a",
        "  `reason_code` when a label is in the wrong place, for example in the card",
        "  text, or when card text loads anything from another site.",
        "- Replies are reduced to `id`, `object`, `live`, `status` and `sendDate`.",
        "",
    ]
    return "\n".join(lines)
