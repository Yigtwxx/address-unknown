import html
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.figure import FigureError, before_after, card_for
from address_unknown.service import ServiceConfig

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICE = ServiceConfig.load(ROOT / "services" / "local-print.toml")
GRANDMA = next(person for person in BOOK.people if person.id == "grandma")
EDDIE = next(person for person in BOOK.people if person.id == "eddie")


def printed(entry, n: int) -> dict[str, object]:
    """A card record as the print service saved it, for one book entry."""
    values = entry.values
    to = {
        field: values.get(book, "") for field, book in SERVICE.recipient_fields.items()
    }
    sender = {
        field: BOOK.sender.values[book]
        for field, book in SERVICE.sender_fields.items()
        if book in BOOK.sender.values
    }
    return {
        "id": f"postcard_{n:022d}",
        "createdAt": "2026-12-18T10:00:00.000Z",
        "size": "6x4",
        "to": {**{k: v for k, v in to.items() if v}, "countryCode": "US"},
        "from": {**sender, "countryCode": "US"},
        "frontHTML": '<svg xmlns="http://www.w3.org/2000/svg"><text>Hi</text></svg>',
        "backHTML": "<p>Dear {{to.firstName}}, merry Christmas!</p>",
    }


def halves(page: str) -> tuple[str, str]:
    sent = page.split('<div class="sent">', 1)[1].split('<div class="printed">', 1)[0]
    return sent, page.split('<div class="printed">', 1)[1]


def test_the_order_side_shows_labels_and_no_address_value() -> None:
    sent, _ = halves(before_after(printed(GRANDMA, 1), GRANDMA, BOOK, SERVICE))

    for label in ("GRANDMA_FIRST", "GRANDMA_LINE1", "GRANDMA_ZIP", "SENDER_FIRST"):
        assert label in sent, f"{label} missing from the order"
    assert "openshell:resolve:env:" in sent
    for value in BOOK.private_values().values():
        assert value not in sent, "an address value is on the agent's side"
        assert html.escape(value) not in sent, "an address value is on the agent's side"


def test_the_order_side_quotes_the_agents_own_markup() -> None:
    sent, _ = halves(before_after(printed(GRANDMA, 1), GRANDMA, BOOK, SERVICE))

    assert "&lt;svg xmlns=" in sent
    assert "Dear {{to.firstName}}" in sent


def test_the_printed_side_shows_the_filled_in_address() -> None:
    _, shown = halves(before_after(printed(GRANDMA, 1), GRANDMA, BOOK, SERVICE))

    assert "41 Thistledown Row" in shown
    assert "Marrowbrook, VT 05093" in shown
    assert '<iframe sandbox=""' in shown


def test_the_figure_runs_no_script() -> None:
    page = before_after(printed(GRANDMA, 1), GRANDMA, BOOK, SERVICE)

    assert "default-src 'none'" in page
    assert "<script" not in page


def test_card_for_finds_the_persons_printed_card() -> None:
    records = [printed(EDDIE, 1), printed(GRANDMA, 2)]

    assert card_for(records, GRANDMA, SERVICE)["id"] == f"postcard_{2:022d}"


def test_card_for_refuses_when_the_person_has_no_card() -> None:
    with pytest.raises(FigureError, match="grandma"):
        card_for([printed(EDDIE, 1)], GRANDMA, SERVICE)


def test_card_for_refuses_two_cards_for_one_person() -> None:
    with pytest.raises(FigureError, match="2 cards"):
        card_for([printed(GRANDMA, 1), printed(GRANDMA, 2)], GRANDMA, SERVICE)


def test_the_figure_refuses_markup_that_holds_an_address() -> None:
    card = printed(GRANDMA, 1)
    card["backHTML"] = "<p>Greetings to 41 Thistledown Row</p>"

    with pytest.raises(FigureError, match="address"):
        before_after(card, GRANDMA, BOOK, SERVICE)


def test_the_figure_refuses_an_address_cut_by_the_excerpt() -> None:
    card = printed(GRANDMA, 1)
    card["backHTML"] = "<p>" + "x" * 20 + " 41 Thistledown Row</p>"

    with pytest.raises(FigureError, match="address"):
        before_after(card, GRANDMA, BOOK, SERVICE)


def test_the_order_is_marked_as_abridged() -> None:
    sent, _ = halves(before_after(printed(GRANDMA, 1), GRANDMA, BOOK, SERVICE))

    assert sent.rstrip().count('<span class="dim">…</span>\n}') == 1
    assert "Abridged" in sent
