"""The owner's address book: real values on the host, label names for everyone else.

Each value gets a label such as `GRANDMA_LINE1`. The values go into an
OpenShell provider; the agent, its plugins and the model provider see labels
only. Nothing here prints or logs a value, and `repr` leaves them out.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_FIELDS: tuple[str, ...] = ("first", "last", "line1", "city", "state", "zip")
OPTIONAL_FIELDS: tuple[str, ...] = ("line2",)
FIELDS: tuple[str, ...] = (*REQUIRED_FIELDS, *OPTIONAL_FIELDS)
SENDER_ID = "sender"
# What counts as a leak. First names are left out because a nickname may be the
# first name, and state codes because two letters match almost any text.
PRIVATE_FIELDS: tuple[str, ...] = ("last", "line1", "line2", "city", "zip")

_ID = re.compile(r"[a-z][a-z0-9_]*")
_SHAPES: Mapping[str, re.Pattern[str]] = {
    "state": re.compile(r"[A-Z]{2}"),
    "zip": re.compile(r"[0-9]{5}"),
}
# Printable text only: no line breaks, and nothing that looks like a placeholder.
_VALUE = re.compile(r"[^\x00-\x1f\x7f]{1,80}")
_MARKER = "openshell:resolve:"


class BookError(ValueError):
    """The address book file is not acceptable."""


@dataclass(frozen=True)
class Entry:
    """One person, or the owner as the sender."""

    id: str
    nickname: str
    values: Mapping[str, str] = field(repr=False)

    def label(self, name: str) -> str:
        return f"{self.id}_{name}".upper()

    def labels(self) -> dict[str, str]:
        """Field name to label name, for the fields this entry has."""
        return {name: self.label(name) for name in FIELDS if name in self.values}


@dataclass(frozen=True)
class AddressBook:
    sender: Entry
    people: tuple[Entry, ...]

    @classmethod
    def load(cls, path: Path) -> AddressBook:
        with path.open("rb") as handle:
            return cls.from_mapping(tomllib.load(handle))

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> AddressBook:
        unknown = set(raw) - {"sender", "people"}
        if unknown:
            raise BookError(f"unknown keys: {sorted(unknown)}")
        sender_raw = raw.get("sender")
        people_raw = raw.get("people")
        if not isinstance(sender_raw, Mapping):
            raise BookError("sender is missing")
        if not isinstance(people_raw, list) or not people_raw:
            raise BookError("people must be a non-empty list")
        sender = _entry(SENDER_ID, "Sender", sender_raw, "sender")
        people: list[Entry] = []
        seen: set[str] = set()
        for index, item in enumerate(people_raw):
            where = f"people[{index}]"
            if not isinstance(item, Mapping):
                raise BookError(f"{where} must be a table")
            rest = {k: v for k, v in item.items() if k not in ("id", "nickname")}
            entry_id, nickname = item.get("id"), item.get("nickname")
            if not isinstance(entry_id, str) or not _ID.fullmatch(entry_id):
                raise BookError(f"{where}.id must match {_ID.pattern}")
            if entry_id == SENDER_ID or entry_id in seen:
                raise BookError(f"{where}.id is already taken")
            if not isinstance(nickname, str) or not _VALUE.fullmatch(nickname):
                raise BookError(f"{where}.nickname must be a short line of text")
            seen.add(entry_id)
            people.append(_entry(entry_id, nickname, rest, where))
        return cls(sender=sender, people=tuple(people))

    def entries(self) -> tuple[Entry, ...]:
        return (*self.people, self.sender)

    def only(self, ids: Iterable[str]) -> AddressBook:
        """The same sender and the people named, in book order."""
        wanted = set(ids)
        return AddressBook(
            sender=self.sender,
            people=tuple(p for p in self.people if p.id in wanted),
        )

    def secrets(self) -> dict[str, str]:
        """Label name to real value. Hand this to OpenShell and nothing else."""
        return {
            entry.label(name): value
            for entry in self.entries()
            for name, value in entry.values.items()
        }

    def private_values(self) -> dict[str, str]:
        """Label name to real value, for the fields that must never leak."""
        return {
            entry.label(name): entry.values[name]
            for entry in self.entries()
            for name in PRIVATE_FIELDS
            if name in entry.values
        }


def _entry(
    entry_id: str, nickname: str, raw: Mapping[str, object], where: str
) -> Entry:
    # Error messages name the field, never the value.
    unknown = set(raw) - set(FIELDS)
    if unknown:
        raise BookError(f"{where} has unknown fields: {sorted(unknown)}")
    values: dict[str, str] = {}
    for name in FIELDS:
        value = raw.get(name)
        if value is None and name in OPTIONAL_FIELDS:
            continue
        if not isinstance(value, str) or not _VALUE.fullmatch(value):
            raise BookError(f"{where}.{name} must be a short line of text")
        if _MARKER in value:
            raise BookError(f"{where}.{name} must not hold a placeholder")
        shape = _SHAPES.get(name)
        if shape is not None and not shape.fullmatch(value):
            raise BookError(f"{where}.{name} must match {shape.pattern}")
        values[name] = value
    return Entry(id=entry_id, nickname=nickname, values=values)
