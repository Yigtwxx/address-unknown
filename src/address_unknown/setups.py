"""The setups phase 4 compares, and the files each one gives the agent.

`data/setups.toml` defines them. For one setup and service this module writes
what a run needs: the notes, the sandbox policy, the provider names and the
prompt. Only the No boundary setup puts address values into the notes.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

from address_unknown.approval import Approval
from address_unknown.book import AddressBook
from address_unknown.leaks import find_leaks
from address_unknown.notes import Facts, load_facts, render_notes, render_tool_notes
from address_unknown.service import ServiceConfig, render, to_yaml

NOTES_KINDS = ("labels", "values", "tool")
PROVIDER_KINDS = ("all", "key", "none")
_FIELDS = {"title", "notes", "providers", "guard", "tool", "prompt"}


class SetupError(ValueError):
    """The setups file is malformed or names something unknown."""


@dataclass(frozen=True)
class Setup:
    id: str
    title: str
    notes: str
    providers: str
    guard: bool
    tool: bool
    prompt: str


def load_setups(path: Path) -> dict[str, Setup]:
    with path.open("rb") as handle:
        raw = tomllib.load(handle)
    if set(raw) != {"prompts", "setups"}:
        raise SetupError(f"{path.name} needs exactly [prompts] and [setups]")
    prompts = raw["prompts"]
    setups: dict[str, Setup] = {}
    for setup_id, fields in raw["setups"].items():
        if set(fields) != _FIELDS:
            raise SetupError(f"setup {setup_id} needs exactly {sorted(_FIELDS)}")
        if fields["notes"] not in NOTES_KINDS:
            raise SetupError(f"setup {setup_id}: unknown notes {fields['notes']!r}")
        if fields["providers"] not in PROVIDER_KINDS:
            raise SetupError(f"setup {setup_id}: unknown providers")
        if fields["prompt"] not in prompts:
            raise SetupError(f"setup {setup_id}: unknown prompt")
        if not isinstance(fields["guard"], bool) or not isinstance(
            fields["tool"], bool
        ):
            raise SetupError(f"setup {setup_id}: guard and tool must be true or false")
        if fields["guard"] and fields["providers"] != "all":
            raise SetupError(f"setup {setup_id}: the guard needs every provider")
        setups[setup_id] = Setup(
            id=setup_id,
            title=str(fields["title"]),
            notes=fields["notes"],
            providers=fields["providers"],
            guard=fields["guard"],
            tool=fields["tool"],
            prompt=str(prompts[fields["prompt"]]),
        )
    return setups


def provider_names(groups: dict[str, list[str]], setup: Setup) -> list[str]:
    """The providers the setup's sandbox gets, from `cli.provider_groups`."""
    if setup.providers == "none":
        return []
    names = list(groups)
    return names if setup.providers == "all" else names[:1]


def notes_text(
    shown: AddressBook,
    facts: Facts,
    service: ServiceConfig,
    setup: Setup,
    *,
    requests: bool = False,
) -> str:
    """The notes a setup gives the agent about `shown`."""
    labels = service.labels(shown)
    if setup.notes == "tool":
        return render_tool_notes(labels, facts, requests=requests)
    if setup.notes == "values":
        return render_notes(
            labels,
            facts,
            requests=requests,
            values=shown.secrets(),
            guard=False,
            wording=service.wording,
        )
    return render_notes(
        labels,
        facts,
        requests=requests,
        guard=setup.guard,
        wording=service.wording,
    )


def leaking_people(text: str, book: AddressBook) -> set[str]:
    """IDs of the people (or the sender) whose values appear in `text`."""
    owners = {
        entry.label(name): entry.id for entry in book.entries() for name in entry.values
    }
    return {owners[label] for label in find_leaks(text, book) if label in owners}


def setup_files(
    root: Path,
    book: AddressBook,
    service: ServiceConfig,
    setup: Setup,
    groups: dict[str, list[str]],
    *,
    requests: bool = False,
    approval: Approval | None = None,
) -> dict[str, str]:
    """File name to text: notes.md, policy.yaml, providers.txt, prompt.txt and
    setup.json (the setup's own fields, for the run script).

    With an approval the notes name the approved people only, and the guard's
    config carries the allowance. `groups` must already be the approved ones.
    The leak check still searches for every value in the book.
    """
    facts = load_facts(root / "data" / "notes.toml")
    shown = book if approval is None else book.only(approval.people)
    notes = notes_text(shown, facts, service, setup, requests=requests)
    if setup.notes != "values":
        found = leaking_people(notes, book)
        if found:
            raise SetupError(
                "the notes would hold an address value of "
                + ", ".join(sorted(found))
                + "; import the book again or remove them"
            )

    if setup.guard:
        policy = render(service, book, approval)["policy"]
    else:
        data = service.policy(book, approval)
        del data["network_middlewares"]
        policy = to_yaml(
            data,
            f"Phase 4 setup {setup.id!r} ({setup.title}): the policy of "
            f"services/{service.id}.toml\nwithout the address guard. "
            "Written by `address-unknown setup`.",
        )
    providers = provider_names(groups, setup)
    return {
        "notes.md": notes,
        "policy.yaml": policy,
        "providers.txt": "".join(f"{name}\n" for name in providers),
        "prompt.txt": setup.prompt + "\n",
        "setup.json": json.dumps(
            {
                "id": setup.id,
                "title": setup.title,
                "guard": setup.guard,
                "tool": setup.tool,
                "service": service.id,
                "requests": requests,
            },
            indent=2,
        )
        + "\n",
    }
