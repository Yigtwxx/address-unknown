import json

import pytest

from address_unknown.postgrid_cards import (
    ListingError,
    cards_from_listing,
    fetch_listing,
    write_cards,
)

SINCE = "2026-12-18T09:00:00Z"


def item(card_id: str, created: str, **extra: object) -> dict:
    contact = {
        "id": "contact_x",
        "object": "contact",
        "firstName": "Ada",
        "addressLine1": "1 TEST ST",
        "city": "TESTVILLE",
        "provinceOrState": "VT",
        "postalOrZip": "05001",
        "countryCode": "US",
        "addressStatus": "verified",
    }
    return {
        "id": card_id,
        "object": "postcard",
        "live": False,
        "createdAt": created,
        "size": "6x4",
        "to": contact,
        "from": contact,
        "frontHTML": "<p>front</p>",
        "backHTML": "<p>back</p>",
        **extra,
    }


def test_cards_from_listing_keeps_only_cards_created_since_the_run():
    listing = {
        "object": "list",
        "data": [
            item("postcard_old", "2026-12-18T08:59:59.999Z"),
            item("postcard_same_second", "2026-12-18T09:00:00.120Z"),
            item("postcard_new", "2026-12-18T09:03:10.000Z"),
        ],
    }
    ids = [card["id"] for card in cards_from_listing(listing, SINCE)]
    assert ids == ["postcard_same_second", "postcard_new"], ids


def test_cards_from_listing_keeps_address_fields_and_drops_the_rest():
    listing = {"data": [item("postcard_a", "2026-12-18T09:01:00.000Z", url="x")]}
    (card,) = cards_from_listing(listing, SINCE)
    assert "url" not in card, "unknown top-level fields should be dropped"
    assert "id" not in card["to"] and "addressStatus" not in card["to"], card["to"]
    assert card["to"]["city"] == "TESTVILLE", card["to"]


def test_cards_from_listing_without_data_list_is_refused():
    with pytest.raises(ListingError):
        cards_from_listing({"object": "list"}, SINCE)


def test_write_cards_writes_record_and_page(tmp_path):
    listing = {"data": [item("postcard_a", "2026-12-18T09:01:00.000Z")]}
    count = write_cards(cards_from_listing(listing, SINCE), tmp_path)
    assert count == 1, count
    record = json.loads((tmp_path / "postcard_a.json").read_text("utf-8"))
    assert record["to"]["firstName"] == "Ada", record
    page = (tmp_path / "postcard_a.html").read_text("utf-8")
    assert "TESTVILLE" in page, "the page should show the address block"


def test_write_cards_refuses_an_unsafe_card_id(tmp_path):
    listing = {"data": [item("../postcard_a", "2026-12-18T09:01:00.000Z")]}
    with pytest.raises(ListingError):
        write_cards(cards_from_listing(listing, SINCE), tmp_path)


def test_fetch_listing_sends_key_and_a_named_client(monkeypatch):
    seen = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"data": []}'

    def fake_urlopen(request, timeout):
        seen["headers"] = {k.lower(): v for k, v in request.header_items()}
        seen["url"] = request.full_url
        return Reply()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    listing = fetch_listing(
        "https://api.postgrid.com", "/x/postcards", "x-api-key", "k"
    )
    assert listing == {"data": []}, listing
    assert seen["url"] == "https://api.postgrid.com/x/postcards?limit=50", seen["url"]
    assert seen["headers"]["x-api-key"] == "k", seen["headers"]
    agent = seen["headers"].get("user-agent", "")
    assert agent and not agent.startswith("Python-urllib"), agent
