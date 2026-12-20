import json
import re
from pathlib import Path

import pytest

from address_unknown.deck import DeckError, build_deck, read_cards
from address_unknown.print_service import CARD_CSP

ADDRESS = {
    "firstName": "Odette",
    "lastName": "Hartwell",
    "addressLine1": "41 Thistledown Row",
    "city": "Marrowbrook",
    "provinceOrState": "VT",
    "postalOrZip": "05093",
    "countryCode": "US",
}


def record(n: int, **changes: object) -> dict[str, object]:
    card: dict[str, object] = {
        "id": f"postcard_{n:022d}",
        "createdAt": f"2026-12-18T10:00:{n:02d}.000Z",
        "size": "6x4",
        "to": {**ADDRESS, "firstName": f"Person{n}"},
        "frontHTML": f"<p>front {n} for {{{{to.firstName}}}}</p>",
        "backHTML": f"<p>back {n}</p>",
    }
    card.update(changes)
    return card


def write(folder: Path, card: dict[str, object]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{card['id']}.json").write_text(json.dumps(card), "utf-8")


def pages(deck: str) -> list[tuple[str, list[str]]]:
    """Each page's side and the card ids on it, in document order."""
    found = []
    for side, body in re.findall(
        r'<section class="page (fronts|backs)"(.*?)</section><!-- page -->',
        deck,
        re.S,
    ):
        found.append((side, re.findall(r'data-card="(postcard_\d+)"', body)))
    return found


def test_two_cards_a_sheet_with_each_back_after_its_front() -> None:
    deck = build_deck([record(1), record(2), record(3)])

    ids = [f"postcard_{n:022d}" for n in (1, 2, 3)]
    assert pages(deck) == [
        ("fronts", ids[:2]),
        ("backs", ids[:2]),
        ("fronts", ids[2:]),
        ("backs", ids[2:]),
    ]


def test_paper_sets_the_page_size() -> None:
    assert "size: 8.5in 11in" in build_deck([record(1)])
    assert "size: 210mm 297mm" in build_deck([record(1)], paper="a4")


def test_unknown_paper_is_refused() -> None:
    with pytest.raises(DeckError, match="paper"):
        build_deck([record(1)], paper="legal")


def test_no_cards_is_refused() -> None:
    with pytest.raises(DeckError, match="no cards"):
        build_deck([])


def test_back_carries_the_address_and_front_the_merged_message() -> None:
    deck = build_deck([record(7)])

    assert "41 Thistledown Row" in deck
    assert "Marrowbrook, VT 05093" in deck
    # The agent's markup is merged and shown in a frame without rights.
    assert "front 7 for Person7" in deck
    assert '<iframe sandbox=""' in deck


def test_every_card_has_crop_marks_at_its_four_corners() -> None:
    deck = build_deck([record(1), record(2), record(3)])

    # Two marks per corner, on both sides of each card.
    assert deck.count('class="mark ') == 3 * 2 * 4 * 2


def test_deck_runs_no_script_and_fetches_nothing() -> None:
    deck = build_deck([record(1, frontHTML="<script>alert(1)</script>")])

    assert "Content-Security-Policy" in deck
    assert "default-src 'none'" in deck
    assert "<script" not in deck.replace("&lt;script", "")


def test_read_cards_orders_by_creation_time(tmp_path: Path) -> None:
    write(tmp_path, record(2))
    write(tmp_path, record(1))
    (tmp_path / "notes.json").write_text("{}", "utf-8")

    assert [card["id"] for card in read_cards(tmp_path)] == [
        f"postcard_{n:022d}" for n in (1, 2)
    ]


def test_read_cards_refuses_an_empty_folder(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="no cards"):
        read_cards(tmp_path)


def test_read_cards_refuses_a_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(DeckError, match="not a folder"):
        read_cards(tmp_path / "missing")


def test_read_cards_refuses_a_card_of_another_size(tmp_path: Path) -> None:
    write(tmp_path, record(1, size="9x6"))

    with pytest.raises(DeckError, match="6x4"):
        read_cards(tmp_path)


def test_read_cards_can_leave_out_other_sizes_by_file_name(tmp_path: Path) -> None:
    write(tmp_path, record(1))
    write(tmp_path, record(2, size="41 Thistledown Row"))
    left_out: list[str] = []

    cards = read_cards(tmp_path, left_out)

    assert [c["id"] for c in cards] == [record(1)["id"]], cards
    assert left_out == [f"{record(2)['id']}.json"], left_out


def test_read_cards_with_only_other_sizes_is_refused(tmp_path: Path) -> None:
    write(tmp_path, record(1, size="11x6"))

    with pytest.raises(DeckError, match="no 6x4 cards"):
        read_cards(tmp_path, [])


def test_read_cards_refuses_a_card_without_a_side(tmp_path: Path) -> None:
    card = record(1)
    del card["backHTML"]
    write(tmp_path, card)

    with pytest.raises(DeckError, match="both sides"):
        read_cards(tmp_path)


def test_read_cards_refuses_a_card_without_a_recipient(tmp_path: Path) -> None:
    write(tmp_path, record(1, to="Grandma"))

    with pytest.raises(DeckError, match="recipient"):
        read_cards(tmp_path)


def test_read_cards_refuses_unreadable_json(tmp_path: Path) -> None:
    (tmp_path / "postcard_1.json").write_text("{not json", "utf-8")

    with pytest.raises(DeckError, match="postcard_1.json"):
        read_cards(tmp_path)


def test_errors_name_the_file_but_never_a_value(tmp_path: Path) -> None:
    write(tmp_path, record(1, size="41 Thistledown Row"))

    with pytest.raises(DeckError) as error:
        read_cards(tmp_path)
    assert "Thistledown" not in str(error.value)


def test_backs_leave_room_for_a_real_stamp_without_the_test_postmark() -> None:
    deck = build_deck([record(1)])

    assert 'class="stamp-box"' in deck, "no box for the owner's stamp"
    assert "postmark" not in deck.split("</style>", 1)[1], "test postmark printed"
    assert 'class="stamp"' not in deck, "the test print's stamp drawing is printed"


def test_each_back_sits_in_the_same_slot_as_its_front() -> None:
    deck = build_deck([record(1), record(2), record(3)])

    slots = re.findall(r'<div class="slot (first|second)" data-card="(\w+)"', deck)
    assert slots[0:2] == slots[2:4], "the first sheet's backs moved"
    assert slots[4] == slots[5] == ("first", f"postcard_{3:022d}")


def test_deck_uses_the_card_policy_and_sandboxes_every_frame() -> None:
    deck = build_deck([record(1), record(2)])

    policy = re.search(r'Content-Security-Policy" content="([^"]*)"', deck)
    assert policy is not None and policy.group(1) == CARD_CSP
    assert deck.count("<iframe") == deck.count('<iframe sandbox=""') == 4


def test_read_cards_refuses_a_recipient_with_values_that_are_not_text(
    tmp_path: Path,
) -> None:
    write(tmp_path, record(1, to={"firstName": ["Odette"]}))

    with pytest.raises(DeckError, match="postcard_.*recipient"):
        read_cards(tmp_path)


def test_one_sided_printing_says_how_to_check_the_order() -> None:
    deck = build_deck([record(1)])

    assert "one sheet first" in deck
    assert "sheet 1 of 1" in deck
