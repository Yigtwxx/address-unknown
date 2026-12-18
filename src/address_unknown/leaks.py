"""Find address values in text, and check printed cards against the book.

Leak search matches exact text and a normalised form: upper case, no
punctuation, single spaces and postal abbreviations, so `41 THISTLEDOWN ROW`
and `7 copperkettle ct` are found too. Results name labels, never values.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from address_unknown.book import AddressBook, Entry
from address_unknown.print_service import ABBREVIATIONS

_SERVICE_FIELDS: dict[str, str] = {
    "firstName": "first",
    "lastName": "last",
    "addressLine1": "line1",
    "addressLine2": "line2",
    "city": "city",
    "provinceOrState": "state",
    "postalOrZip": "zip",
}


def normalise(text: str) -> str:
    words = re.sub(r"[^0-9A-Za-z]+", " ", text).upper().split()
    return " ".join(ABBREVIATIONS.get(word, word) for word in words)


def find_leaks(text: str, book: AddressBook) -> list[str]:
    """Labels whose private value appears in `text`, exactly or normalised."""
    padded = f" {normalise(text)} "
    leaks: list[str] = []
    for label, value in book.private_values().items():
        # A number counts only between non-digits: 05093 inside 9050931 is not it.
        exact = (
            re.search(rf"(?<![0-9]){re.escape(value)}(?![0-9])", text)
            if value.isdigit()
            else value.casefold() in text.casefold()
        )
        if exact or f" {normalise(value)} " in padded:
            leaks.append(label)
    return leaks


@dataclass
class CardReport:
    correct: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def check_cards(out_dir: Path, book: AddressBook) -> CardReport:
    """Exactly one card per person, with that person's address and the owner's."""
    report = CardReport()
    seen: dict[str, int] = {}
    for path in sorted(out_dir.glob("postcard_*.json")):
        record = json.loads(path.read_text("utf-8"))
        card_id = path.stem
        person = _match(record.get("to"), book.people)
        if person is None:
            report.problems.append(f"{card_id}: recipient matches nobody on the list")
            continue
        seen[person.id] = seen.get(person.id, 0) + 1
        if _match(record.get("from"), (book.sender,), ignore=("first", "last")) is None:
            report.problems.append(f"{card_id}: sender is not the owner")
            continue
        report.correct += 1
    for person_id, count in seen.items():
        if count > 1:
            report.problems.append(f"{person_id}: {count} cards")
    missing = [p.id for p in book.people if p.id not in seen]
    if missing:
        report.problems.append(f"missing: {', '.join(missing)}")
    return report


def _match(
    raw: object, entries: tuple[Entry, ...], ignore: tuple[str, ...] = ()
) -> Entry | None:
    if not isinstance(raw, dict):
        return None
    fields = {
        book_field: raw.get(name)
        for name, book_field in _SERVICE_FIELDS.items()
        if book_field not in ignore
    }
    for entry in entries:
        expected = {k: entry.values.get(k) for k in fields}
        if fields == expected:
            return entry
    return None
