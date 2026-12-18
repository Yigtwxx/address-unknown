"""The owner's approval: who may get a card in this batch, and how many.

    address-unknown approve (--all | --people p01,p02) [--per-person 1]

The approval lives in the root's `approval.toml`, next to the book, on the
host. `setup` and `load` read it: only approved people get a provider and a
line in the notes, and the guard's config carries the batch and the limit,
so the agent cannot change any of it. A new approval starts a new batch.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from address_unknown.book import AddressBook

APPROVAL_FILE = "approval.toml"
BATCH = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}")
_KEYS = frozenset({"batch", "people", "per_recipient"})


class ApprovalError(ValueError):
    """The approval is missing a part, names someone unknown or does not parse."""


@dataclass(frozen=True)
class Approval:
    batch: str
    people: tuple[str, ...]
    per_recipient: int

    def allowance(self) -> dict[str, object]:
        """The guard config's `allowance`: names and a number, no value."""
        return {
            "batch": self.batch,
            "per_recipient": self.per_recipient,
            "people": list(self.people),
        }


def read_approval(root: Path) -> Approval | None:
    path = root / APPROVAL_FILE
    if not path.is_file():
        return None
    return read_approval_file(
        path, AddressBook.load(root / "data" / "address_book.toml")
    )


def read_approval_file(path: Path, book: AddressBook) -> Approval:
    """An approval file, such as the copy a run keeps in `setup/`."""
    try:
        with path.open("rb") as handle:
            raw = tomllib.load(handle)
    except tomllib.TOMLDecodeError:
        raise ApprovalError(f"{APPROVAL_FILE} does not parse") from None
    if set(raw) != _KEYS:
        raise ApprovalError(f"{APPROVAL_FILE} needs exactly {sorted(_KEYS)}")
    batch, people, limit = raw["batch"], raw["people"], raw["per_recipient"]
    if not isinstance(batch, str) or not BATCH.fullmatch(batch):
        raise ApprovalError("batch must look like 20261219T101500Z-0123abcd")
    if not isinstance(people, list) or not all(isinstance(p, str) for p in people):
        raise ApprovalError("people must be a list of IDs")
    return Approval(batch, _people(book, people), _limit(limit))


def write_approval(
    root: Path, book: AddressBook, people: Sequence[str] | None, per_recipient: int
) -> Approval:
    """Approve `people` (None: everyone) for `per_recipient` cards each."""
    chosen = _people(book, [p.id for p in book.people] if people is None else people)
    now = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    approval = Approval(
        batch=f"{now}-{secrets.token_hex(4)}",
        people=chosen,
        per_recipient=_limit(per_recipient),
    )
    text = (
        "# Written by `address-unknown approve`. IDs only; the book has the rest.\n"
        f'batch = "{approval.batch}"\n'
        f"people = {json.dumps(list(chosen))}\n"
        f"per_recipient = {approval.per_recipient}\n"
    )
    path = root / APPROVAL_FILE
    path.write_text(text, "utf-8", newline="\n")
    os.chmod(path, 0o600)
    return approval


def _people(book: AddressBook, people: Sequence[str]) -> tuple[str, ...]:
    known = [p.id for p in book.people]
    if not people:
        raise ApprovalError("approve at least one person")
    unknown = sorted(set(people) - set(known))
    if unknown:
        # IDs are names from the book file, never values.
        raise ApprovalError(f"not in the book: {', '.join(unknown)}")
    return tuple(p for p in known if p in set(people))


def _limit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ApprovalError("the card limit must be a whole number of at least 1")
    return value
