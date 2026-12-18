"""Fetch the cards a PostGrid test run created, so the host can check them.

One list request returns the latest orders. Those created at or after the
run's start are written as CARD.json and CARD.html, the same files the local
print service writes, so `address-unknown check` and `viewer` read both alike.
Values stay in those files on the host; this module prints counts only.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from address_unknown.print_service import render_card

LIST_LIMIT = 50
USER_AGENT = "address-unknown-check/0.1"
CONTACT_FIELDS = (
    "firstName",
    "lastName",
    "addressLine1",
    "addressLine2",
    "city",
    "provinceOrState",
    "postalOrZip",
    "countryCode",
)
_CARD_ID = re.compile(r"postcard_[A-Za-z0-9]{1,40}")


class ListingError(ValueError):
    """The list reply is not what PostGrid documents."""


def cards_from_listing(listing: object, since: str) -> list[dict[str, object]]:
    """Cards in a list reply created at or after `since` (ISO 8601, UTC)."""
    data = listing.get("data") if isinstance(listing, dict) else None
    if not isinstance(data, list):
        raise ListingError("the list reply has no data list")
    start = _time(since)
    cards = []
    for item in data:
        if not isinstance(item, dict) or item.get("object") != "postcard":
            continue
        created = item.get("createdAt")
        if not isinstance(created, str) or _time(created) < start:
            continue
        card: dict[str, object] = {
            "id": item.get("id"),
            "createdAt": created,
            "size": item.get("size"),
            "live": item.get("live"),
            "frontHTML": item.get("frontHTML") or "",
            "backHTML": item.get("backHTML") or "",
        }
        for block in ("to", "from"):
            contact = item.get(block)
            if isinstance(contact, dict):
                card[block] = {
                    name: contact[name]
                    for name in CONTACT_FIELDS
                    if isinstance(contact.get(name), str)
                }
        cards.append(card)
    return cards


def write_cards(cards: list[dict[str, object]], out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for card in cards:
        card_id = card.get("id")
        if not isinstance(card_id, str) or not _CARD_ID.fullmatch(card_id):
            raise ListingError("a card id is not a PostGrid postcard id")
        page = render_card({**card, "to": _filled(card.get("to"))})
        (out / f"{card_id}.json").write_text(
            json.dumps(card, indent=2), "utf-8", newline="\n"
        )
        (out / f"{card_id}.html").write_text(page, "utf-8", newline="\n")
    return len(cards)


def fetch_listing(base_url: str, create_path: str, key_header: str, key: str) -> object:
    """GET the postcard list. Raises ListingError with the status only."""
    request = urllib.request.Request(
        f"{base_url}{create_path}?limit={LIST_LIMIT}",
        # PostGrid's edge refuses Python's default client name with a 403.
        headers={
            key_header: key,
            "accept": "application/json",
            "user-agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return json.loads(reply.read())
    except urllib.error.HTTPError as error:
        raise ListingError(f"list request answered {error.code}") from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ListingError(f"list request failed: {type(error).__name__}") from None


def _filled(contact: object) -> dict[str, str]:
    """The renderer needs every address line, even an empty one."""
    raw = contact if isinstance(contact, dict) else {}
    filled = {name: str(raw.get(name, "")) for name in CONTACT_FIELDS}
    if not filled["addressLine2"]:
        del filled["addressLine2"]
    return filled


def _time(text: str) -> datetime:
    try:
        return datetime.fromisoformat(text)
    except ValueError as error:
        raise ListingError("a time is not ISO 8601") from error
