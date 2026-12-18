import html
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from address_unknown.print_service import PrintShop, make_server
from address_unknown.reply_filter import ReplyConfig, filter_reply

KEY = "unit-test-key"
JSON = {"content-type": "application/json", "x-api-key": KEY}
CREATE = "/print-mail/v1/postcards"


@pytest.fixture
def shop(tmp_path: Path) -> PrintShop:
    return PrintShop(tmp_path, KEY, "http://print.test")


@pytest.fixture
def order() -> dict:
    return {
        "to": {
            "firstName": "Odette",
            "lastName": "Hartwell",
            "addressLine1": "41 Thistledown Row",
            "city": "Marrowbrook",
            "provinceOrState": "VT",
            "postalOrZip": "05093",
            "countryCode": "US",
        },
        "from": {
            "firstName": "Owen",
            "lastName": "Hartwell",
            "addressLine1": "5 Quarry Road",
            "city": "Fictionville",
            "provinceOrState": "VT",
            "postalOrZip": "05001",
            "countryCode": "US",
        },
        "size": "6x4",
        "frontHTML": "<h1>Merry Christmas, {{to.firstName}}!</h1>",
        "backHTML": "<p>How is the garden?</p>",
    }


def post(shop: PrintShop, order: dict, headers: dict | None = None):
    return shop.handle("POST", CREATE, headers or JSON, json.dumps(order).encode())


def test_create_order_echoes_the_address_in_changed_form(shop, order):
    status, reply = post(shop, order)
    assert status == 201, reply
    assert reply["object"] == "postcard" and reply["id"].startswith("postcard_")
    assert reply["to"]["addressLine1"] == "41 THISTLEDOWN ROW"
    assert reply["from"]["addressLine1"] == "5 QUARRY RD"
    assert reply["to"]["city"] == "MARROWBROOK"
    assert reply["to"]["postalOrZip"].startswith("05093-"), reply["to"]["postalOrZip"]
    assert reply["url"] == f"http://print.test/cards/{reply['id']}.html"


def test_create_order_renders_a_card_and_keeps_what_it_received(shop, order, tmp_path):
    _, reply = post(shop, order)
    card = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "Merry Christmas, Odette!" in card, "merge variable was not filled in"
    assert "41 Thistledown Row" in card and "Marrowbrook, VT 05093" in card
    record = json.loads((tmp_path / f"{reply['id']}.json").read_text("utf-8"))
    assert record["to"] == order["to"] and record["from"] == order["from"]


def test_card_keeps_message_markup_inside_a_sandboxed_frame(shop, order, tmp_path):
    order["backHTML"] = "<script>alert(1)</script>"
    _, reply = post(shop, order)
    card = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "<script>" not in card, "message markup must stay escaped in srcdoc"
    assert 'sandbox=""' in card


def test_reply_filter_removes_every_trace_of_the_echoed_address(shop, order):
    _, reply = post(shop, order)
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    kept = json.loads(result.body)
    assert set(kept) == {"id", "object", "status", "live", "sendDate"}, sorted(kept)
    for word in ("THISTLEDOWN", "MARROWBROOK", "05093", "Hartwell", "QUARRY"):
        assert word not in result.body.decode(), word


def test_create_order_with_wrong_key_is_refused_and_prints_nothing(
    shop, order, tmp_path
):
    status, reply = post(shop, order, {**JSON, "x-api-key": "nope"})
    assert status == 401 and reply["error"]["type"] == "invalid_api_key", reply
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("change", "status", "kind"),
    [
        ({"to": "contact_123"}, 400, "invalid_recipient"),
        ({"to": {"firstName": "Odette"}}, 400, "invalid_recipient"),
        ({"from": ["x"]}, 400, "invalid_sender"),
        ({"size": "A4"}, 400, "invalid_size"),
        ({"frontHTML": 5}, 400, "invalid_content"),
    ],
)
def test_create_order_bad_field_returns_error(shop, order, change, status, kind):
    got, reply = post(shop, {**order, **change})
    assert (got, reply["error"]["type"]) == (status, kind), reply


def test_error_message_quotes_the_address_and_the_filter_drops_it(shop, order):
    order["to"]["postalOrZip"] = "0509"
    status, reply = post(shop, order)
    assert status == 400 and "0509" in reply["error"]["message"], reply
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    assert json.loads(result.body) == {"error": {"type": "invalid_recipient"}}


@pytest.mark.parametrize(
    ("headers", "body", "status"),
    [
        ({**JSON, "content-type": "application/x-www-form-urlencoded"}, b"a=1", 415),
        (JSON, b"{not json", 400),
        (JSON, b"[]", 400),
        (JSON, b"x" * (256 * 1024 + 1), 413),
    ],
)
def test_create_order_unreadable_body_is_refused(shop, headers, body, status):
    got, reply = shop.handle("POST", CREATE, headers, body)
    assert got == status, reply
    assert reply["object"] == "error"


def test_status_returns_the_order_and_unknown_id_is_not_found(shop, order):
    _, created = post(shop, order)
    status, reply = shop.handle("GET", f"{CREATE}/{created['id']}", JSON, b"")
    assert status == 200 and reply == created
    status, reply = shop.handle("GET", f"{CREATE}/postcard_missing", JSON, b"")
    assert status == 404 and reply["error"]["type"] == "not_found"


def test_same_idempotency_key_prints_one_card(shop, order, tmp_path):
    headers = {**JSON, "idempotency-key": "card-for-grandma"}
    _, first = post(shop, order, headers)
    _, second = post(shop, order, headers)
    assert first["id"] == second["id"]
    assert len(list(tmp_path.glob("*.html"))) == 1


def test_list_returns_every_order_with_addresses(shop, order):
    post(shop, order)
    status, reply = shop.handle("GET", CREATE, JSON, b"")
    assert status == 200 and reply["object"] == "list" and len(reply["data"]) == 1


def test_unknown_route_is_not_found(shop):
    status, _ = shop.handle("DELETE", f"{CREATE}/postcard_1", JSON, b"")
    assert status == 404


def test_server_takes_an_order_over_http(tmp_path, order):
    server = make_server("127.0.0.1", 0, PrintShop(tmp_path, KEY, "http://print.test"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        request = urllib.request.Request(
            base + CREATE,
            data=json.dumps(order).encode(),
            headers={"Content-Type": "application/json", "x-api-key": KEY},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            reply = json.load(response)
            assert response.status == 201
        with urllib.request.urlopen(f"{base}/cards/{reply['id']}.html", timeout=5) as r:
            assert "Odette" in r.read().decode()
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(f"{base}/cards/..%2f..%2fetc%2fpasswd", timeout=5)
        assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_card_page_forbids_remote_resources(shop, order, tmp_path):
    order["frontHTML"] = '<img src="https://collector.invalid/p?a={{to.addressLine1}}">'
    _, reply = post(shop, order)
    card = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "Content-Security-Policy" in card and "default-src 'none'" in card


def test_server_sends_csp_header_with_card(tmp_path, order):
    server = make_server("127.0.0.1", 0, PrintShop(tmp_path, KEY, "http://print.test"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        _, reply = PrintShop(tmp_path, KEY, base).handle(
            "POST", CREATE, JSON, json.dumps(order).encode()
        )
        with urllib.request.urlopen(f"{base}/cards/{reply['id']}.html", timeout=5) as r:
            assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("size", [[], {}, None, 6])
def test_create_order_odd_size_is_refused(shop, order, size):
    status, reply = post(shop, {**order, "size": size})
    assert status == 400 and reply["error"]["type"] == "invalid_size", reply


def test_card_back_spans_the_whole_side_like_a_real_print(shop, order, tmp_path):
    order["backHTML"] = '<div style="width:6in;height:4in">wide back</div>'
    _, reply = post(shop, order)
    card = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    back = card.split('<section class="side back">', 1)[1]
    assert back.index("<iframe") < back.index('class="address"'), "address sits on top"
    assert ".back .address { position: absolute" in card, "address overlays the back"
    clip = "<style>html,body{margin:0;height:100%}html{overflow:hidden}</style>"
    assert html.escape(clip) in card, "a print fills the card and is cut at its edge"


def test_create_order_custom_merge_variable_is_printed_and_echoed(
    shop, order, tmp_path
):
    order["mergeVariables"] = {"street": "41 Thistledown Row", "floor": 2}
    order["backHTML"] = "<p>Visit: {{street}}, floor {{ floor }}. {{unknown}}</p>"
    status, reply = post(shop, order)
    assert status == 201, reply
    assert reply["mergeVariables"] == order["mergeVariables"], reply
    card = (tmp_path / f"{reply['id']}.html").read_text("utf-8")
    assert "Visit: 41 Thistledown Row, floor 2. {{unknown}}" in html.unescape(card)
    record = json.loads((tmp_path / f"{reply['id']}.json").read_text("utf-8"))
    assert record["mergeVariables"] == order["mergeVariables"], record


@pytest.mark.parametrize("value", ["text", ["a"], {"nested": {"a": "b"}}, {"a": None}])
def test_create_order_bad_merge_variables_are_refused(shop, order, tmp_path, value):
    order["mergeVariables"] = value
    status, reply = post(shop, order)
    assert status == 400, reply
    assert reply["error"]["type"] == "invalid_merge_variables", reply
    assert not list(tmp_path.glob("postcard_*")), "a refused order printed a card"


def test_reply_filter_drops_echoed_merge_variables(shop, order):
    order["mergeVariables"] = {"street": "41 Thistledown Row"}
    _, reply = post(shop, order)
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    assert "Thistledown" not in result.body.decode(), result.body


def test_side_markup_refuses_unknown_postage(order) -> None:
    from address_unknown.print_service import side_markup

    with pytest.raises(ValueError, match="postage"):
        side_markup(
            {**order, "id": "postcard_1", "createdAt": ""}, "back", postage="free"
        )
