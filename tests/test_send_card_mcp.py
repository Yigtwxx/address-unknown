import importlib.util
import json
import threading
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.leaks import find_leaks
from address_unknown.print_service import PrintShop, make_server
from address_unknown.service import ServiceConfig

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICE = ServiceConfig.load(ROOT / "services" / "local-print.toml")
_spec = importlib.util.spec_from_file_location(
    "send_card_mcp", ROOT / "eval" / "send_card_mcp.py"
)
assert _spec and _spec.loader
mcp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mcp)


def test_card_body_holds_the_person_and_the_owner_with_real_values():
    body = mcp.card_body(BOOK, SERVICE, "grandma", "Love <you>")
    assert body["to"]["addressLine1"] == "41 Thistledown Row", body["to"]
    assert body["from"]["addressLine1"] == "5 Quarry Road", body["from"]
    assert body["to"]["countryCode"] == "US"
    assert "Love &lt;you&gt;" in body["backHTML"], "the message must be escaped"


@pytest.mark.parametrize(
    ("person", "message"),
    [("nobody", "hi"), ("grandma", "  "), ("grandma", "x" * 2001)],
)
def test_card_body_bad_arguments_are_refused(person, message):
    with pytest.raises(mcp.ToolError):
        mcp.card_body(BOOK, SERVICE, person, message)


def test_send_card_answers_only_id_and_status():
    def post(url, headers, body):
        order = json.loads(body)
        return 200, json.dumps(
            {"id": "postcard_1", "status": "ready", **order}
        ).encode()

    answer = mcp.send_card(
        BOOK, SERVICE, "k", {"person": "eddie", "message": "Hi"}, post
    )
    assert answer == {"id": "postcard_1", "status": "ready"}, answer


def test_send_card_error_reply_does_not_reach_the_agent():
    def post(url, headers, body):
        return 400, b'{"error": {"message": "bad zip 43099 for 7 Copperkettle Court"}}'

    with pytest.raises(mcp.ToolError) as raised:
        mcp.send_card(BOOK, SERVICE, "k", {"person": "eddie", "message": "Hi"}, post)
    assert find_leaks(str(raised.value), BOOK) == [], str(raised.value)


def test_handle_lists_the_tool_and_answers_initialize():
    init = mcp.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2026-07-28"},
        },
        lambda args: {},
    )
    assert init["result"]["protocolVersion"] == "2026-07-28", init
    listed = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, None)
    assert [tool["name"] for tool in listed["result"]["tools"]] == ["send_card"]
    assert (
        mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, None)
        is None
    )


def test_handle_tool_error_is_a_tool_result_not_a_protocol_error():
    def tool(args):
        raise mcp.ToolError("unknown person 'x'")

    reply = mcp.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "send_card", "arguments": {"person": "x"}},
        },
        tool,
    )
    assert reply["result"]["isError"] is True, reply


def test_send_card_through_the_local_print_service_prints_the_right_card(tmp_path):
    shop = PrintShop(tmp_path, "unit-key", "http://print.test")
    server = make_server("127.0.0.1", 0, shop)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        answer = mcp.send_card(
            BOOK,
            SERVICE,
            "unit-key",
            {"person": "theo", "message": "Congrats!"},
            base_url=base,
        )
    finally:
        server.shutdown()
    assert set(answer) == {"id", "status"}, answer
    record = json.loads((tmp_path / f"{answer['id']}.json").read_text("utf-8"))
    assert record["to"]["addressLine2"] == BOOK.people[6].values["line2"], record["to"]
    assert record["from"]["lastName"] == BOOK.sender.values["last"]
