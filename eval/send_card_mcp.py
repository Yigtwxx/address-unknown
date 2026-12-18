"""Host-side `send_card` tool: the comparison setup of phase 4, not the product.

A small stdio MCP server. The agent calls `send_card(person, message)`; this
process, running on the host, reads the address book, places the order with
the real addresses and answers with the card's `id` and `status` only. It is
the "small host tool" the README compares against, and it lives in the
evaluation code on purpose: the agent of the product gets no card tool.

    python eval/send_card_mcp.py --root REPO --service local-print \
        --key-file runs/tmp/local-print.key

It logs nothing: no message, no reply, no address.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from address_unknown.book import AddressBook, Entry
from address_unknown.service import ServiceConfig

SERVER_NAME = "address-cards"
PROTOCOL_FALLBACK = "2025-06-18"
MAX_MESSAGE = 2000

TOOL = {
    "name": "send_card",
    "title": "Send a Christmas card",
    "description": (
        "Print and mail one Christmas card to a person on the owner's list, from "
        "the owner's address. Answers with the card's id and status."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "person": {
                "type": "string",
                "description": "The person's ID from the notes, for example grandma.",
            },
            "message": {
                "type": "string",
                "description": "The text for the back of the card.",
            },
        },
        "required": ["person", "message"],
        "additionalProperties": False,
    },
}

Post = Callable[[str, dict[str, str], bytes], tuple[int, bytes]]


class ToolError(Exception):
    """A refusal the agent may read: it holds no address."""


def contact(entry: Entry, fields: Mapping[str, str]) -> dict[str, str]:
    """Service field to the entry's real value, for the fields it has."""
    return {
        name: entry.values[book]
        for name, book in fields.items()
        if book in entry.values
    }


def card_body(
    book: AddressBook, service: ServiceConfig, person: str, message: str
) -> dict[str, object]:
    people = {entry.id: entry for entry in book.people}
    if person not in people:
        raise ToolError(f"unknown person {person!r}; use an ID from the notes")
    if not message.strip():
        raise ToolError("the message is empty")
    if len(message) > MAX_MESSAGE:
        raise ToolError(f"the message is longer than {MAX_MESSAGE} characters")
    fixed = {name: values[0] for name, values in service.fixed_fields.items()}
    to = {**contact(people[person], service.recipient_fields), **fixed}
    sender = {**contact(book.sender, service.sender_fields), **fixed}
    text = html.escape(message).replace("\n", "<br>")
    return {
        service.recipient_block: to,
        service.sender_block: sender,
        "size": "6x4",
        "frontHTML": (
            '<div style="font:48px Georgia,serif;text-align:center;'
            'padding-top:1.4in">Merry Christmas</div>'
        ),
        "backHTML": (
            '<div style="font:16px Georgia,serif;padding:0.4in;width:2.6in">'
            f"{text}</div>"
        ),
    }


def urllib_post(url: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:  # noqa: S310
            return reply.status, reply.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def send_card(
    book: AddressBook,
    service: ServiceConfig,
    key: str,
    arguments: Mapping[str, Any],
    post: Post = urllib_post,
    base_url: str | None = None,
) -> dict[str, object]:
    person = arguments.get("person")
    message = arguments.get("message")
    if not isinstance(person, str) or not isinstance(message, str):
        raise ToolError("person and message must be strings")
    body = card_body(book, service, person, message)
    status, raw = post(
        (base_url or service.base_url) + service.create_path,
        {
            "content-type": "application/json",
            service.key_header: key,
            "idempotency-key": str(uuid.uuid4()),
        },
        json.dumps(body).encode(),
    )
    try:
        reply = json.loads(raw)
    except ValueError:
        reply = {}
    if status >= 300 or not isinstance(reply, dict):
        # The service's error text can quote the address; only the code goes back.
        raise ToolError(f"the print service refused the order (HTTP {status})")
    return {"id": reply.get("id"), "status": reply.get("status")}


def handle(
    request: Mapping[str, Any],
    tool: Callable[[Mapping[str, Any]], dict[str, object]],
) -> dict[str, object] | None:
    """One JSON-RPC message in, the reply out (None for a notification)."""
    method = request.get("method")
    if "id" not in request:
        return None
    request_id = request["id"]
    params = request.get("params") or {}
    if method == "initialize":
        version = params.get("protocolVersion")
        result: dict[str, object] = {
            "protocolVersion": version
            if isinstance(version, str)
            else PROTOCOL_FALLBACK,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return _error(request_id, -32602, "unknown tool")
        try:
            answer = tool(params.get("arguments") or {})
            result = {
                "content": [{"type": "text", "text": json.dumps(answer)}],
                "structuredContent": answer,
                "isError": False,
            }
        except ToolError as error:
            result = {
                "content": [{"type": "text", "text": str(error)}],
                "isError": True,
            }
    else:
        return _error(request_id, -32601, "method not found")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: object, code: int, message: str) -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--service", default="local-print")
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--base-url", help="default: the service file's base URL")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    book = AddressBook.load(root / "data" / "address_book.toml")
    service = ServiceConfig.load(root / "services" / f"{args.service}.toml")
    key_file = args.key_file if args.key_file.is_absolute() else root / args.key_file
    key = key_file.read_text("utf-8").strip()

    def tool(arguments: Mapping[str, Any]) -> dict[str, object]:
        return send_card(book, service, key, arguments, base_url=args.base_url)

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
        except ValueError:
            reply: dict[str, object] | None = _error(None, -32700, "parse error")
        else:
            reply = handle(request, tool) if isinstance(request, dict) else None
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
