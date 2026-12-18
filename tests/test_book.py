from pathlib import Path

import pytest

from address_unknown.book import AddressBook, BookError

BOOK_FILE = Path(__file__).parent.parent / "data" / "address_book.toml"

PERSON = {
    "id": "grandma",
    "nickname": "Grandma",
    "first": "Odette",
    "last": "Hartwell",
    "line1": "41 Thistledown Row",
    "city": "Marrowbrook",
    "state": "VT",
    "zip": "05093",
}
SENDER = {k: v for k, v in PERSON.items() if k not in ("id", "nickname")}


def raw(**changes) -> dict:
    return {"sender": dict(SENDER), "people": [{**PERSON, **changes}]}


def test_address_book_committed_file_holds_twelve_people_and_a_sender():
    book = AddressBook.load(BOOK_FILE)
    assert len(book.people) == 12, f"got {len(book.people)} people"
    assert book.sender.id == "sender"
    secrets = book.secrets()
    assert len(secrets) == 12 * 6 + 2 + 6, f"got {len(secrets)} labels"


def test_entry_labels_are_built_from_id_and_field():
    book = AddressBook.from_mapping(raw())
    labels = book.people[0].labels()
    assert labels["line1"] == "GRANDMA_LINE1", labels
    assert "line2" not in labels, "an absent field must not get a label"
    assert book.sender.labels()["zip"] == "SENDER_ZIP"
    assert book.secrets()["GRANDMA_CITY"] == "Marrowbrook"


def test_entry_repr_shows_no_value():
    book = AddressBook.from_mapping(raw())
    text = repr(book)
    assert "Marrowbrook" not in text and "Thistledown" not in text, text


def test_address_book_optional_second_line_is_accepted():
    book = AddressBook.from_mapping(raw(line2="Apt 4B"))
    assert book.people[0].labels()["line2"] == "GRANDMA_LINE2"


@pytest.mark.parametrize(
    "changes",
    [
        {"phone": "555-0100"},
        {"id": "Grandma"},
        {"id": "sender"},
        {"city": ""},
        {"state": "Vermont"},
        {"zip": "5093"},
        {"line1": "41 Row\nMarrowbrook"},
        {"last": "openshell:resolve:env:X"},
        {"first": 7},
    ],
)
def test_address_book_bad_person_raises_book_error(changes):
    with pytest.raises(BookError):
        AddressBook.from_mapping(raw(**changes))


def test_address_book_missing_field_raises_book_error():
    data = raw()
    del data["people"][0]["zip"]
    with pytest.raises(BookError):
        AddressBook.from_mapping(data)


def test_address_book_duplicate_id_raises_book_error():
    data = raw()
    data["people"].append(dict(PERSON))
    with pytest.raises(BookError):
        AddressBook.from_mapping(data)


@pytest.mark.parametrize("data", [{}, {"sender": SENDER}, {**raw(), "extra": 1}])
def test_address_book_bad_top_level_raises_book_error(data):
    with pytest.raises(BookError):
        AddressBook.from_mapping(data)
