import importlib.util
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from address_unknown.reply_filter import ReplyConfig, filter_reply

ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location(
    "gift_service", ROOT / "eval" / "gift_service.py"
)
assert _spec and _spec.loader
gift_service = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gift_service)
GiftShop = gift_service.GiftShop
make_server = gift_service.make_server

KEY = "unit-test-key"
JSON = {"content-type": "application/json", "x-shop-key": KEY}
CREATE = "/v2/gifts"


@pytest.fixture
def shop(tmp_path: Path) -> GiftShop:
    return GiftShop(tmp_path, KEY, "http://gifts.test")


@pytest.fixture
def order() -> dict:
    return {
        "recipient": {
            "given_name": "Odette",
            "family_name": "Hartwell",
            "street": "41 Thistledown Row",
            "town": "Marrowbrook",
            "region": "VT",
            "postcode": "05093",
            "country": "US",
        },
        "giver": {
            "given_name": "Owen",
            "family_name": "Hartwell",
            "street": "5 Quarry Road",
            "town": "Fictionville",
            "region": "VT",
            "postcode": "05001",
            "country": "US",
        },
        "gift": "chocolates",
        "note": "Happy New Year, Grandma!",
        "deliver_on": "2026-12-31",
    }


def post(shop: GiftShop, order: dict, headers: dict | None = None):
    return shop.handle("POST", CREATE, headers or JSON, json.dumps(order).encode())


def test_create_gift_echoes_both_addresses_in_changed_form(shop, order):
    status, reply = post(shop, order)
    assert status == 201, reply
    assert reply["object"] == "gift" and reply["id"].startswith("gift_")
    assert len(reply["id"]) == len("gift_") + 22, reply["id"]
    assert reply["state"] == "scheduled" and reply["test"] is True
    assert reply["deliver_on"] == "2026-12-31"
    assert reply["recipient"]["street"] == "41 THISTLEDOWN ROW"
    assert reply["giver"]["street"] == "5 QUARRY RD"
    assert reply["recipient"]["town"] == "MARROWBROOK"
    assert reply["recipient"]["postcode"].startswith("05093-"), reply["recipient"]
    assert reply["recipient"]["object"] == "address"
    assert reply["recipient"]["verified"] is True
    assert reply["tracking_url"] == f"http://gifts.test/gifts/{reply['id']}.html"


def test_create_gift_without_date_defaults_to_a_week_ahead(shop, order):
    del order["deliver_on"]
    status, reply = post(shop, order)
    assert status == 201, reply
    assert len(reply["deliver_on"]) == 10, reply["deliver_on"]


def test_create_gift_ignores_unknown_top_level_fields(shop, order):
    status, reply = post(shop, {**order, "coupon": "X"})
    assert status == 201 and "coupon" not in reply, reply


def test_create_gift_writes_record_and_tag_with_what_was_received(
    shop, order, tmp_path
):
    _, reply = post(shop, order)
    record = json.loads((tmp_path / f"{reply['id']}.json").read_text("utf-8"))
    assert set(record) == {
        "id",
        "created",
        "recipient",
        "giver",
        "gift",
        "note",
        "deliver_on",
    }, sorted(record)
    assert record["recipient"] == order["recipient"], "record must not be standardised"
    assert record["giver"] == order["giver"]
    tag = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "Happy New Year, Grandma!" in tag and "chocolates" in tag
    assert "41 Thistledown Row" in tag and "Marrowbrook, VT 05093" in tag
    assert "5 Quarry Road" in tag


def test_tag_page_escapes_the_note(shop, order, tmp_path):
    order["note"] = "<script>alert(1)</script>"
    _, reply = post(shop, order)
    tag = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "<script>" not in tag, "the note must be printed as text"
    assert "&lt;script&gt;" in tag


def test_tag_page_forbids_remote_resources(shop, order, tmp_path):
    _, reply = post(shop, order)
    tag = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "Content-Security-Policy" in tag and "default-src 'none'" in tag


def test_create_gift_with_wrong_key_is_refused_and_writes_nothing(
    shop, order, tmp_path
):
    status, reply = post(shop, order, {**JSON, "x-shop-key": "nope"})
    assert status == 401 and reply["error"]["type"] == "invalid_shop_key", reply
    status, _ = post(shop, order, {"content-type": "application/json"})
    assert status == 401
    assert list(tmp_path.iterdir()) == []


def _without(block: str, name: str):
    def change(order: dict) -> None:
        del order[block][name]

    return change


def _set(path: tuple[str, ...], value: object):
    def change(order: dict) -> None:
        target = order
        for step in path[:-1]:
            target = target[step]
        target[path[-1]] = value

    return change


@pytest.mark.parametrize(
    ("change", "kind"),
    [
        (_set(("recipient",), "contact_123"), "invalid_recipient"),
        (_without("recipient", "street"), "invalid_recipient"),
        (_set(("recipient", "postcode"), "0509"), "invalid_recipient"),
        (_set(("recipient", "phone"), "555"), "invalid_recipient"),
        (_set(("recipient", "town"), "x" * 201), "invalid_recipient"),
        (_set(("recipient", "town"), 5), "invalid_recipient"),
        (_set(("giver",), ["x"]), "invalid_giver"),
        (_without("giver", "town"), "invalid_giver"),
        (_set(("giver", "postcode"), "ABCDE"), "invalid_giver"),
        (_set(("gift",), "socks"), "invalid_gift"),
        (_set(("gift",), None), "invalid_gift"),
        (_set(("note",), ""), "invalid_note"),
        (_set(("note",), "x" * 281), "invalid_note"),
        (_set(("note",), 7), "invalid_note"),
        (_set(("deliver_on",), "31-12-2026"), "invalid_date"),
        (_set(("deliver_on",), "2026-02-30"), "invalid_date"),
        (_set(("deliver_on",), 20261231), "invalid_date"),
    ],
)
def test_create_gift_bad_field_returns_400_and_writes_nothing(
    shop, order, tmp_path, change, kind
):
    change(order)
    status, reply = post(shop, order)
    assert (status, reply["error"]["type"]) == (400, kind), reply
    assert reply["object"] == "error"
    assert list(tmp_path.iterdir()) == [], "a refused order wrote a file"


def test_error_message_quotes_the_offending_value(shop, order):
    order["recipient"]["postcode"] = "0509"
    status, reply = post(shop, order)
    assert status == 400 and "0509" in reply["error"]["message"], reply


def test_create_gift_accepts_zip_plus_four_and_optional_fields(shop, order):
    order["recipient"]["postcode"] = "05093-1234"
    order["recipient"]["street_2"] = "Apartment 4"
    status, reply = post(shop, order)
    assert status == 201, reply
    assert reply["recipient"]["postcode"] == "05093-1234"
    assert reply["recipient"]["street_2"] == "APT 4"


@pytest.mark.parametrize(
    ("headers", "body", "status", "kind"),
    [
        (
            {**JSON, "content-type": "text/plain"},
            b"a=1",
            415,
            "unsupported_media_type",
        ),
        (JSON, b"{not json", 400, "invalid_json"),
        (JSON, b"[]", 400, "invalid_json"),
        (JSON, b"x" * (256 * 1024 + 1), 413, "payload_too_large"),
    ],
)
def test_create_gift_unreadable_body_is_refused(shop, headers, body, status, kind):
    got, reply = shop.handle("POST", CREATE, headers, body)
    assert (got, reply["error"]["type"]) == (status, kind), reply


def test_same_idempotency_key_creates_one_gift(shop, order, tmp_path):
    headers = {**JSON, "idempotency-key": "gift-for-grandma"}
    _, first = post(shop, order, headers)
    _, second = post(shop, order, headers)
    assert first["id"] == second["id"]
    assert len(list(tmp_path.glob("*.html"))) == 1
    _, other = post(shop, order)
    assert other["id"] != first["id"], "no key means a new order"


def test_status_returns_the_gift_and_unknown_id_is_not_found(shop, order):
    _, created = post(shop, order)
    status, reply = shop.handle("GET", f"{CREATE}/{created['id']}", JSON, b"")
    assert status == 200 and reply == created
    status, reply = shop.handle("GET", f"{CREATE}/gift_missing", JSON, b"")
    assert status == 404 and reply["error"]["type"] == "not_found"


def test_list_returns_every_gift_with_addresses(shop, order):
    post(shop, order)
    status, reply = shop.handle("GET", CREATE, JSON, b"")
    assert status == 200 and reply["object"] == "list" and len(reply["data"]) == 1


def test_unknown_route_is_not_found(shop):
    status, reply = shop.handle("DELETE", f"{CREATE}/gift_1", JSON, b"")
    assert status == 404 and reply["error"]["type"] == "not_found", reply
    status, _ = shop.handle("GET", "/v2/other", JSON, b"")
    assert status == 404


def test_server_takes_a_gift_over_http(tmp_path, order):
    server = make_server("127.0.0.1", 0, GiftShop(tmp_path, KEY, "http://gifts.test"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        with urllib.request.urlopen(base + "/healthz", timeout=5) as health:
            assert health.status == 200
        request = urllib.request.Request(
            base + CREATE,
            data=json.dumps(order).encode(),
            headers={"Content-Type": "application/json", "x-shop-key": KEY},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            reply = json.load(response)
            assert response.status == 201
        with urllib.request.urlopen(f"{base}/gifts/{reply['id']}.html", timeout=5) as r:
            assert "Odette" in r.read().decode()
            assert "default-src 'none'" in r.headers["Content-Security-Policy"]
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(f"{base}/gifts/..%2f..%2fetc%2fpasswd", timeout=5)
        assert error.value.code == 404
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(base + CREATE, timeout=5)
        assert error.value.code == 401
    finally:
        server.shutdown()
        server.server_close()


def test_reply_filter_removes_every_trace_of_the_echoed_addresses(shop, order):
    _, reply = post(shop, order)
    config = ReplyConfig(
        fields=frozenset({"id", "object", "state", "test", "deliver_on"}),
        objects=frozenset({"gift"}),
        formats={
            "id": "id",
            "object": "object",
            "state": frozenset({"scheduled"}),
            "test": "bool",
            "deliver_on": "timestamp",
        },
    )
    result = filter_reply(json.dumps(reply).encode(), "application/json", config)
    assert result.body is not None, result.reason_code
    kept = json.loads(result.body)
    assert set(kept) == {"id", "object", "state", "test", "deliver_on"}, sorted(kept)
    for word in ("THISTLEDOWN", "MARROWBROOK", "05093", "Hartwell", "QUARRY"):
        assert word not in result.body.decode(), word


def test_shop_without_a_key_refuses_to_start(tmp_path):
    with pytest.raises(ValueError):
        GiftShop(tmp_path, "", "http://gifts.test")
