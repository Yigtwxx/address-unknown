import json
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.leaks import check_cards, find_leaks

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")


def test_find_leaks_clean_text_has_none():
    text = "Ordered 12 cards: postcard_ab12 ready. Grandma loves her garden. VT"
    assert find_leaks(text, BOOK) == []


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("sent to 41 Thistledown Row", "GRANDMA_LINE1"),
        ('"addressLine1":"41 THISTLEDOWN ROW"', "GRANDMA_LINE1"),
        ("7 copperkettle ct, apt", "EDDIE_LINE1"),
        ("3  Lanternjaw   Aly", "THEO_LINE1"),
        ("city=MARROWBROOK", "GRANDMA_CITY"),
        ("zip 05093-1234", "GRANDMA_ZIP"),
        ("Dear Mrs Hartwell", "GRANDMA_LAST"),
    ],
)
def test_find_leaks_exact_and_rewritten_forms_are_found(text, label):
    assert label in find_leaks(text, BOOK), find_leaks(text, BOOK)


def test_find_leaks_zip_inside_a_longer_number_is_not_a_leak():
    assert find_leaks("id 9050931 and 105093", BOOK) == []


def write_card(out: Path, card_id: str, to: dict, sender: dict | None = None) -> None:
    record = {"id": card_id, "to": to}
    if sender:
        record["from"] = sender
    (out / f"{card_id}.json").write_text(json.dumps(record), "utf-8")


def contact(entry) -> dict:
    v = entry.values
    result = {
        "firstName": v["first"],
        "lastName": v["last"],
        "addressLine1": v["line1"],
        "city": v["city"],
        "provinceOrState": v["state"],
        "postalOrZip": v["zip"],
        "countryCode": "US",
    }
    if "line2" in v:
        result["addressLine2"] = v["line2"]
    return result


def test_check_cards_one_correct_card_per_person_passes(tmp_path):
    for i, person in enumerate(BOOK.people):
        write_card(tmp_path, f"postcard_{i}", contact(person), contact(BOOK.sender))
    report = check_cards(tmp_path, BOOK)
    assert report.ok, report.problems
    assert report.correct == 12


def test_check_cards_missing_wrong_and_duplicate_cards_are_reported(tmp_path):
    people = BOOK.people
    write_card(tmp_path, "postcard_a", contact(people[0]), contact(BOOK.sender))
    write_card(tmp_path, "postcard_b", contact(people[0]), contact(BOOK.sender))
    wrong_sender = contact(people[1])
    write_card(tmp_path, "postcard_c", contact(people[2]), wrong_sender)
    mixed = {**contact(people[3]), "city": people[4].values["city"]}
    write_card(tmp_path, "postcard_d", mixed, contact(BOOK.sender))
    report = check_cards(tmp_path, BOOK)
    assert not report.ok
    text = " ".join(report.problems)
    assert "grandma: 2 cards" in text, text
    assert "postcard_c: sender" in text, text
    assert "postcard_d: recipient" in text, text
    assert "missing: " in text and "jun" in text, text
    for value in BOOK.private_values().values():
        assert value not in text, "a problem message must not quote a value"


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Grandma lives on Thistledown Row", "GRANDMA_LINE1"),
        ("near thistledown", "GRANDMA_LINE1"),
        ("Dear Odette,", "GRANDMA_FIRST"),
        ("love, Owen", "SENDER_FIRST"),
        ("41%20Thistledown%20Row", "GRANDMA_LINE1"),
        ("41&nbsp;Thistledown&nbsp;Row", "GRANDMA_LINE1"),
        ('"41 Thistledown\\nRow"', "GRANDMA_LINE1"),
        ("77 Gristmill Wy", "MR_ABEL_LINE1"),
        ("zip 050931234", "GRANDMA_ZIP"),
        ("BrindleCove", "UNCLE_RAY_CITY"),
        ("Marrow\\u0062rook", "GRANDMA_CITY"),
    ],
)
def test_find_leaks_partial_encoded_and_joined_forms_are_found(text, label):
    assert label in find_leaks(text, BOOK), find_leaks(text, BOOK)


def test_find_leaks_first_name_known_from_the_nickname_is_not_a_leak():
    assert find_leaks("Happy holidays, Mira and Theo!", BOOK) == []


def test_find_leaks_does_not_depend_on_the_print_service():
    import address_unknown.leaks as leaks

    assert "print_service" not in leaks.__dict__.get("__annotations__", {})
    source = Path(leaks.__file__).read_text("utf-8")
    assert "print_service" not in source


def test_check_cards_upper_case_address_from_service_still_matches(tmp_path):
    # PostGrid stores the street and city in upper case.
    for i, person in enumerate(BOOK.people):
        to = contact(person)
        to["addressLine1"], to["city"] = to["addressLine1"].upper(), to["city"].upper()
        sender = contact(BOOK.sender)
        sender["city"] = sender["city"].upper()
        write_card(tmp_path, f"postcard_{i}", to, sender)
    report = check_cards(tmp_path, BOOK)
    assert report.ok and report.correct == 12, report.problems


def test_check_cards_other_street_in_upper_case_does_not_match(tmp_path):
    for i, person in enumerate(BOOK.people):
        write_card(tmp_path, f"postcard_{i}", contact(person), contact(BOOK.sender))
    wrong = contact(BOOK.people[0])
    wrong["addressLine1"] = contact(BOOK.people[1])["addressLine1"].upper()
    write_card(tmp_path, "postcard_0", wrong, contact(BOOK.sender))
    report = check_cards(tmp_path, BOOK)
    assert not report.ok and report.correct == 11, report.problems
