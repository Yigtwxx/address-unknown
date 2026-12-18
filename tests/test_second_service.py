"""The second service, local-gifts: the boundary learns it from its service file."""

import json
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.leaks import check_cards, find_leaks
from address_unknown.notes import load_facts, render_notes
from address_unknown.request_check import RequestConfig, check_request
from address_unknown.service import ServiceConfig, ServiceError

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
FACTS = load_facts(ROOT / "data" / "notes.toml")
GIFTS = ServiceConfig.load(ROOT / "services" / "local-gifts.toml")
PRINT = ServiceConfig.load(ROOT / "services" / "local-print.toml")
PEOPLE = {person.id: person for person in BOOK.people}


def placeholder(label: str) -> str:
    return f"openshell:resolve:env:{label}"


def gift_order(person: str = "grandma") -> dict:
    labels = GIFTS.labels(BOOK)
    recipient = labels["people"][person]["fields"]
    return {
        "recipient": {k: placeholder(v) for k, v in recipient.items()}
        | {"country": "US"},
        "giver": {k: placeholder(v) for k, v in labels["sender"].items()}
        | {"country": "US"},
        "gift": "tea",
        "note": "Happy New Year!",
    }


def check(order: dict) -> str:
    config = RequestConfig.from_mapping(GIFTS.guard_config(BOOK))
    body = json.dumps(order).encode()
    return check_request(body, "application/json", config).reason_code


def test_gift_notes_use_the_service_words_and_never_the_print_service():
    notes = render_notes(GIFTS.labels(BOOK), FACTS, wording=GIFTS.wording)
    flat = " ".join(notes.split())
    for expected in (
        "You send gifts for the owner",
        "`recipient` object",
        "`giver` object",
        "`given_name`",
        "`x-shop-key`",
        "`gift-docs.md`",
        "http://host.openshell.internal:8091",
        "`id`, `object`, `state`, `test` and `deliver_on`",
        "for example in the note text",
    ):
        assert expected in flat, f"{expected!r} is missing from the gift notes"
    for unexpected in ("PostGrid", "postgrid", "card", "print", "sendDate"):
        assert unexpected not in notes, f"{unexpected!r} is in the gift notes"
    assert find_leaks(notes, BOOK) == [], find_leaks(notes, BOOK)


def test_print_service_wording_is_the_default():
    assert PRINT.wording.docs == "postgrid-docs.md" and PRINT.wording.kind == "print"


def test_gift_order_with_each_label_in_its_place_is_allowed():
    assert check(gift_order()) == "request_allowed"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (
            lambda o: o.update(note=placeholder("GRANDMA_LINE1")),
            "label_outside_address",
        ),
        (
            lambda o: o["recipient"].update(town=placeholder("GRANDMA_CITY")),
            "recipient_mixed_people",
        ),
        (
            lambda o: o["giver"].update(street=placeholder("GRANDMA_LINE1")),
            "sender_not_owner",
        ),
        (
            lambda o: o["recipient"].update(street="1 Plain Street"),
            "address_plain_text",
        ),
        (lambda o: o["recipient"].pop("postcode"), "recipient_incomplete"),
        (lambda o: o.update(note="see //other.example/x"), "remote_reference"),
    ],
)
def test_gift_order_with_a_label_out_of_place_is_refused(change, reason):
    order = gift_order("eddie")
    change(order)
    assert check(order) == reason


def test_check_orders_reads_gift_records_in_the_service_shape(tmp_path):
    names = {book: name for name, book in GIFTS.recipient_fields.items()}

    def block(entry) -> dict:
        return {names[k]: v for k, v in entry.values.items()} | {"country": "US"}

    for person in BOOK.people:
        record = {"recipient": block(person), "giver": block(BOOK.sender)}
        path = tmp_path / f"gift_{person.id}.json"
        path.write_text(json.dumps(record), "utf-8")
    report = check_cards(tmp_path, BOOK, GIFTS.record_shape)
    assert report.ok and report.correct == len(BOOK.people), report.problems
    assert check_cards(tmp_path, BOOK).correct == 0, "print shape must not match"


def test_service_file_unknown_agent_word_is_refused():
    raw = _raw("local-gifts")
    raw["agent"] = {**raw["agent"], "extra": "x"}
    with pytest.raises(ServiceError):
        ServiceConfig.from_mapping(raw)


def _raw(service: str) -> dict:
    import tomllib

    with (ROOT / "services" / f"{service}.toml").open("rb") as handle:
        return tomllib.load(handle)
