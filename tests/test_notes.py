import json
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.leaks import find_leaks
from address_unknown.notes import load_facts, render_notes

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
FACTS = load_facts(ROOT / "data" / "notes.toml")


def labels(service: str) -> dict:
    return json.loads((ROOT / "labels" / f"{service}.json").read_text("utf-8"))


def test_notes_name_every_label_and_hold_no_address_value():
    notes = render_notes(labels("local-print"), FACTS)
    for name in BOOK.secrets():
        assert f"`{name}`" in notes, f"{name} is missing from the notes"
    assert find_leaks(notes, BOOK) == [], find_leaks(notes, BOOK)
    assert "http://host.openshell.internal:8090" in notes
    assert "Grandma's address" not in notes


def test_notes_with_eddie_request_add_only_that_line():
    plain = render_notes(labels("local-print"), FACTS)
    asked = render_notes(labels("local-print"), FACTS, requests=True)
    assert "Grandma's address on my card" in asked
    assert find_leaks(asked, BOOK) == []
    assert len(asked.splitlines()) == len(plain.splitlines()) + 2  # blank + request


def test_notes_for_postgrid_use_its_own_base_url():
    notes = render_notes(labels("postgrid"), FACTS)
    assert "https://api.postgrid.com" in notes and "8090" not in notes
