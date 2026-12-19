"""Turn a Google Contacts export into a private address book.

    address-unknown import contacts.csv --sender "First Last" [--notes]

Only the name, nickname, notes and address columns are read. The book is
written outside the repository, under `book_dir(NAME)`, with the same layout
as the repository's root (`data/`, `services/` and the rendered files), so
`ADDRESS_UNKNOWN_ROOT` can point at it.

People get IDs `p01`, `p02`, … so no label carries a name. The report names
CSV row numbers and reason codes, never a value; docs/own-list.md says what
each code means.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from address_unknown.book import _MARKER, _VALUE, SENDER_ID, AddressBook
from address_unknown.leaks import find_leaks

BOOKS_ENV = "ADDRESS_UNKNOWN_BOOKS"
MAX_RECIPIENTS = 30
MAX_NOTE = 300

FIRST_HEADERS: tuple[str, ...] = ("First Name", "Given Name")
LAST_HEADERS: tuple[str, ...] = ("Last Name", "Family Name")
_ADDRESS_HEADER = re.compile(
    r"Address (\d+) - (Label|Type|Street|Extended Address|City|Region|"
    r"Postal Code|Country)"
)
_ADDRESS_PARTS: Mapping[str, str] = {
    "Label": "label",
    "Type": "label",
    "Street": "street",
    "Extended Address": "extended",
    "City": "city",
    "Region": "region",
    "Postal Code": "zip",
    "Country": "country",
}
_BOOK_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
_ZIP = re.compile(r"[0-9]{5}")
_ZIP_PLUS_FOUR = re.compile(r"([0-9]{5})-[0-9]{4}")
# Country cells, compared without case, dots or spaces.
US_NAMES: frozenset[str] = frozenset(
    {"", "us", "usa", "unitedstates", "unitedstatesofamerica"}
)
STATES: Mapping[str, str] = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}
STATE_CODES: frozenset[str] = frozenset(STATES.values())


class ContactsError(ValueError):
    """The whole file is refused. The message is a reason code; `report`
    holds the rows skipped before it, as row number and reason code."""

    def __init__(self, reason: str, report: Sequence[tuple[int, str]] = ()) -> None:
        super().__init__(reason)
        self.report = sorted(report)


# Given the book and its notes, the IDs whose values the agent's notes would
# show in some setup (`cli.notes_check` builds it from the setups and services).
NotesCheck = Callable[[AddressBook, Mapping[str, str]], set[str]]


class _Skip(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Imported:
    """An address book in the shape `AddressBook.from_mapping` takes."""

    book: dict[str, object] = field(repr=False)
    facts: dict[str, str] = field(repr=False)
    report: list[tuple[int, str]]
    # Each person's ID and the export row it came from: no value.
    rows: list[tuple[str, int]] = field(default_factory=list)


@dataclass
class _Row:
    number: int
    nickname: str
    values: dict[str, str]
    note: str


@dataclass(frozen=True)
class _Columns:
    first: int
    last: int
    nickname: int | None
    notes: int | None
    addresses: Mapping[int, Mapping[str, int]]


def book_dir(name: str) -> Path:
    """Where the book called `name` lives: outside the repository."""
    if not _BOOK_NAME.fullmatch(name):
        raise ContactsError("bad_book_name")
    books = os.environ.get(BOOKS_ENV)
    if books:
        return Path(books) / name
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "address-unknown" / "books" / name


def import_contacts(
    text: str,
    sender: str,
    *,
    with_notes: bool,
    notes_check: NotesCheck | None = None,
) -> Imported:
    """The book and notes for the rows that can be used, and why each other row
    was skipped. With `notes_check`, a row whose values the notes' own text
    would show (a last name such as Li inside "list") is skipped too, so that
    `setup` never refuses the book."""
    rows = list(csv.reader(io.StringIO(text.removeprefix("\ufeff"), newline="")))
    if not rows:
        raise ContactsError("header_unrecognised")
    columns = _columns([cell.strip() for cell in rows[0]])
    wanted = _name_key(sender)
    report: list[tuple[int, str]] = []
    sender_rows: list[tuple[int, list[str]]] = []
    others: list[tuple[int, list[str]]] = []
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        cells = [*row, *[""] * (len(rows[0]) - len(row))]
        if _name_key(f"{_cell(cells, columns.first)} {_cell(cells, columns.last)}") == (
            wanted
        ):
            sender_rows.append((number, cells))
        else:
            others.append((number, cells))
    if not sender_rows:
        raise ContactsError("sender_not_found")
    if len(sender_rows) > 1:
        raise ContactsError("sender_ambiguous")
    try:
        sender_number, sender_cells = sender_rows[0]
        sender_values, shortened = _values(sender_cells, columns)
    except _Skip:
        raise ContactsError("sender_unusable") from None
    if shortened:
        report.append((sender_number, "zip_shortened"))

    accepted: list[_Row] = []
    for number, cells in others:
        try:
            values, shortened = _values(cells, columns)
        except _Skip as skip:
            report.append((number, skip.reason))
            continue
        if shortened:
            report.append((number, "zip_shortened"))
        nickname = " ".join(_cell(cells, columns.nickname).split())
        if not nickname or not _VALUE.fullmatch(nickname) or _MARKER in nickname:
            if nickname:
                report.append((number, "nickname_replaced"))
            nickname = values["first"]
        note = " ".join(_cell(cells, columns.notes).split()) if with_notes else ""
        accepted.append(_Row(number, nickname, values, note))

    if not accepted:
        raise ContactsError("no_recipients", report)
    accepted = _screen_nicknames(accepted, sender_values, report)
    _number_repeats(accepted)
    if accepted:
        # Against every row that can be used, before any is dropped below.
        parsed = AddressBook.from_mapping(_mapping(accepted, sender_values))
        for row in accepted:
            if not row.note:
                continue
            # The whole note and the kept part: a cut can end a ZIP code.
            cut = row.note[:MAX_NOTE]
            if (
                _MARKER in row.note
                or find_leaks(row.note, parsed)
                or (find_leaks(cut, parsed))
            ):
                report.append((row.number, "note_dropped"))
                row.note = ""
            else:
                row.note = cut
    while accepted and notes_check is not None:
        book = AddressBook.from_mapping(_mapping(accepted, sender_values))
        found = notes_check(book, _facts(accepted))
        if SENDER_ID in found:
            raise ContactsError("sender_unusable", report)
        if not found:
            break
        ids = _ids(accepted)
        for person_id, row in zip(ids, accepted, strict=True):
            if person_id in found:
                report.append((row.number, "value_in_notes"))
        accepted = [r for i, r in zip(ids, accepted, strict=True) if i not in found]
    if not accepted:
        raise ContactsError("no_recipients", report)
    if len(accepted) > MAX_RECIPIENTS:
        raise ContactsError("too_many_recipients", report)
    return Imported(
        book=_mapping(accepted, sender_values),
        facts=_facts(accepted),
        report=sorted(report),
        rows=[
            (person_id, row.number)
            for person_id, row in zip(_ids(accepted), accepted, strict=True)
        ],
    )


def _facts(rows: Sequence[_Row]) -> dict[str, str]:
    return {
        pid: row.note for pid, row in zip(_ids(rows), rows, strict=True) if row.note
    }


def _columns(header: Sequence[str]) -> _Columns:
    def find(names: Sequence[str]) -> int | None:
        for name in names:
            if name in header:
                return header.index(name)
        return None

    addresses: dict[int, dict[str, int]] = {}
    for index, name in enumerate(header):
        match = _ADDRESS_HEADER.fullmatch(name)
        if match:
            part = _ADDRESS_PARTS[match.group(2)]
            addresses.setdefault(int(match.group(1)), {}).setdefault(part, index)
    first, last = find(FIRST_HEADERS), find(LAST_HEADERS)
    needed = {"street", "city", "region", "zip"}
    if first is None or last is None or not needed <= set(addresses.get(1, {})):
        raise ContactsError("header_unrecognised")
    return _Columns(
        first=first,
        last=last,
        nickname=find(("Nickname",)),
        notes=find(("Notes",)),
        addresses=addresses,
    )


def _cell(cells: Sequence[str], index: int | None) -> str:
    if index is None or index >= len(cells):
        return ""
    return cells[index].strip()


def _name_key(name: str) -> str:
    return " ".join(name.split()).casefold()


def _values(cells: Sequence[str], columns: _Columns) -> tuple[dict[str, str], bool]:
    """Book fields for one row, and whether the ZIP code was cut to five digits."""
    first, last = _cell(cells, columns.first), _cell(cells, columns.last)
    if not first or not last:
        raise _Skip("missing_field")
    address = _choose_address(cells, columns)
    country = "".join(address.get("country", "").replace(".", "").split())
    if country.casefold() not in US_NAMES:
        raise _Skip("unsupported_country")
    street = [line.strip() for line in address.get("street", "").splitlines()]
    street = [line for line in street if line]
    city, region, zip_code = (address.get(k, "") for k in ("city", "region", "zip"))
    if not street or not city or not region or not zip_code:
        raise _Skip("missing_field")
    state = _state(region)
    if state is None:
        raise _Skip("unsupported_region")
    shortened = False
    plus_four = _ZIP_PLUS_FOUR.fullmatch(zip_code)
    if plus_four:
        zip_code, shortened = plus_four.group(1), True
    elif not _ZIP.fullmatch(zip_code):
        raise _Skip("missing_field")
    rest = [*street[1:], *([address["extended"]] if address.get("extended") else [])]
    values = {
        "first": first,
        "last": last,
        "line1": street[0],
        "city": city,
        "state": state,
        "zip": zip_code,
    }
    if rest:
        values["line2"] = ", ".join(rest)
    for value in values.values():
        if not _VALUE.fullmatch(value) or _MARKER in value:
            raise _Skip("missing_field")
    return values, shortened


def _choose_address(cells: Sequence[str], columns: _Columns) -> dict[str, str]:
    filled: list[dict[str, str]] = []
    for number in sorted(columns.addresses):
        parts = {
            part: _cell(cells, index)
            for part, index in columns.addresses[number].items()
        }
        if any(value for part, value in parts.items() if part != "label"):
            filled.append(parts)
    homes = [
        parts
        for parts in filled
        if parts.get("label", "").removeprefix("* ").strip().casefold() == "home"
    ]
    if len(homes) == 1:
        return homes[0]
    if len(homes) > 1:
        raise _Skip("ambiguous_address")
    if not filled:
        raise _Skip("missing_field")
    if len(filled) > 1:
        raise _Skip("ambiguous_address")
    return filled[0]


def _state(region: str) -> str | None:
    if len(region) == 2 and region.isalpha():
        code = region.upper()
        return code if code in STATE_CODES else None
    return STATES.get(" ".join(region.split()).casefold())


def _screen_nicknames(
    rows: list[_Row], sender: dict[str, str], report: list[tuple[int, str]]
) -> list[_Row]:
    """Nicknames are what the agent sees: none may hold a private value.

    A nickname that holds one falls back to the first name. A first name that
    still holds one (it is another person's city, say) drops the row.
    """
    book = AddressBook.from_mapping(_mapping(rows, sender))
    for row in rows:
        if row.nickname != row.values["first"] and find_leaks(row.nickname, book):
            report.append((row.number, "nickname_replaced"))
            row.nickname = row.values["first"]
    book = AddressBook.from_mapping(_mapping(rows, sender))
    kept: list[_Row] = []
    for row in rows:
        if find_leaks(row.nickname, book):
            report.append((row.number, "name_collides"))
            continue
        kept.append(row)
    return kept


def _number_repeats(rows: list[_Row]) -> None:
    counts: dict[str, int] = {}
    for row in rows:
        key = row.nickname.casefold()
        counts[key] = counts.get(key, 0) + 1
        if counts[key] > 1:
            row.nickname = f"{row.nickname[:70]} ({counts[key]})"


def _ids(rows: Sequence[_Row]) -> list[str]:
    return [f"p{index:02d}" for index in range(1, len(rows) + 1)]


def _mapping(rows: Sequence[_Row], sender: dict[str, str]) -> dict[str, object]:
    people: list[dict[str, str]] = [
        {"id": person_id, "nickname": row.nickname, **row.values}
        for person_id, row in zip(_ids(rows), rows, strict=True)
    ]
    return {"sender": dict(sender), "people": people}


def _toml_table(name: str, values: Mapping[str, object], array: bool) -> str:
    head = f"[[{name}]]" if array else f"[{name}]"
    lines = [head]
    for key, value in values.items():
        lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


# What `write_book` makes; `--force` removes these and keeps runs/.
BOOK_PARTS: tuple[str, ...] = (
    "data",
    "services",
    "policies",
    "labels",
    "openshell",
    "approval.toml",
)


def write_book(directory: Path, imported: Imported, repo_root: Path) -> None:
    """Write the book, the notes and the rendered services, private to the owner."""
    # The CLI imports this module; the render lives there.
    from address_unknown.cli import cmd_render

    data = directory / "data"
    data.mkdir(parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    header = "# Imported from a contacts export. Private: never commit this file.\n"
    sender = imported.book["sender"]
    people = imported.book["people"]
    assert isinstance(sender, Mapping) and isinstance(people, list)
    book_text = header + "\n" + _toml_table(SENDER_ID, sender, array=False)
    for person in people:
        book_text += "\n" + _toml_table("people", person, array=True)
    (data / "address_book.toml").write_text(book_text, "utf-8", newline="\n")
    notes = header + "\n" + _toml_table("facts", imported.facts, array=False)
    (data / "notes.toml").write_text(notes, "utf-8", newline="\n")
    shutil.copyfile(repo_root / "data" / "setups.toml", data / "setups.toml")
    shutil.copytree(repo_root / "services", directory / "services", dirs_exist_ok=True)
    book = AddressBook.load(data / "address_book.toml")
    cmd_render(directory, book, None, False)
    for path in [directory, *directory.rglob("*")]:
        os.chmod(path, 0o700 if path.is_dir() else 0o600)


def remove_book_parts(directory: Path) -> None:
    for name in BOOK_PARTS:
        path = directory / name
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
