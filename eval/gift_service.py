"""A local stand-in for a gift delivery API ("Parcel & Posy"), for evaluation.

It is a second vendor with an API shaped differently from the print service:
flat `recipient` and `giver` blocks, a `x-shop-key` header and its own error
kinds. It behaves like real services in the ways that matter to a boundary:

- the reply repeats the recipient's and giver's full address;
- the address comes back rewritten (upper case, abbreviations, ZIP+4);
- error messages quote the offending value;
- a list endpoint returns every order.

Every order gets a gift tag as an HTML page next to a JSON record of what was
received. Those files stay on the host. The log holds method, route and status
only. The module needs the standard library alone.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import html
import json
import logging
import os
import re
import secrets
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CREATE_PATH = "/v2/gifts"
MAX_BODY_BYTES = 256 * 1024
MAX_TEXT = 200
MAX_NOTE = 280
DEFAULT_LEAD_DAYS = 7
GIFTS: frozenset[str] = frozenset({"chocolates", "tea", "flowers", "candle"})
ADDRESS_REQUIRED: tuple[str, ...] = (
    "given_name",
    "street",
    "town",
    "region",
    "postcode",
    "country",
)
ADDRESS_OPTIONAL: tuple[str, ...] = ("family_name", "street_2")
ABBREVIATIONS: dict[str, str] = {
    "ALLEY": "ALY",
    "APARTMENT": "APT",
    "AVENUE": "AVE",
    "BOULEVARD": "BLVD",
    "COURT": "CT",
    "DRIVE": "DR",
    "LANE": "LN",
    "ROAD": "RD",
    "STREET": "ST",
    "TERRACE": "TER",
}

_GIFT_ID = re.compile(r"gift_[A-Za-z0-9]{1,40}")
_ZIP = re.compile(r"[0-9]{5}(?:-[0-9]{4})?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

# The tag holds text only; it must not fetch anything when it is opened.
TAG_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"

log = logging.getLogger("local-gifts")

Reply = tuple[int, dict[str, object]]


class _Refused(Exception):
    def __init__(self, status: int, kind: str, message: str) -> None:
        super().__init__(kind)
        self.status = status
        self.kind = kind
        self.message = message


class GiftShop:
    """Takes orders, keeps them in memory and writes one gift tag per order."""

    def __init__(self, out_dir: Path, shop_key: str, public_url: str) -> None:
        if not shop_key:
            raise ValueError("the gift service needs a shop key")
        self._out = out_dir
        self._key = shop_key
        self._public_url = public_url.rstrip("/")
        self._orders: dict[str, dict[str, object]] = {}
        self._by_idempotency_key: dict[str, str] = {}
        self._lock = threading.Lock()

    def handle(
        self, method: str, path: str, headers: dict[str, str], body: bytes
    ) -> Reply:
        """Answer one request. Header names must be lower case."""
        try:
            if not hmac.compare_digest(
                headers.get("x-shop-key", "").encode(), self._key.encode()
            ):
                raise _Refused(401, "invalid_shop_key", "The shop key is not valid.")
            if method == "POST" and path == CREATE_PATH:
                return 201, self._create(headers, body)
            if method == "GET" and path == CREATE_PATH:
                with self._lock:
                    return 200, {"object": "list", "data": list(self._orders.values())}
            gift_id = path.removeprefix(CREATE_PATH + "/")
            if method == "GET" and _GIFT_ID.fullmatch(gift_id):
                with self._lock:
                    order = self._orders.get(gift_id)
                if order is not None:
                    return 200, order
            raise _Refused(404, "not_found", "No such resource.")
        except _Refused as refused:
            error = {"type": refused.kind, "message": refused.message}
            return refused.status, {"object": "error", "error": error}

    def tag_html(self, name: str) -> bytes | None:
        """The gift tag for `/gifts/<id>.html`, or None."""
        if not name.endswith(".html") or not _GIFT_ID.fullmatch(name[:-5]):
            return None
        path = self._out / name
        return path.read_bytes() if path.is_file() else None

    def _create(self, headers: dict[str, str], body: bytes) -> dict[str, object]:
        if len(body) > MAX_BODY_BYTES:
            raise _Refused(413, "payload_too_large", "The body is too large.")
        media_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            raise _Refused(415, "unsupported_media_type", "Send a JSON body.")
        try:
            data = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise _Refused(400, "invalid_json", "The body is not JSON.") from error
        if not isinstance(data, dict):
            raise _Refused(400, "invalid_json", "The body must be an object.")

        recipient = _address(data.get("recipient"), "recipient", "invalid_recipient")
        giver = _address(data.get("giver"), "giver", "invalid_giver")
        gift = data.get("gift")
        if not isinstance(gift, str) or gift not in GIFTS:
            raise _Refused(400, "invalid_gift", f"gift {gift!r} is not offered.")
        note = _note(data.get("note"))
        deliver_on = _delivery_date(data.get("deliver_on"))

        idempotency_key = headers.get("idempotency-key")
        with self._lock:
            known = self._by_idempotency_key.get(idempotency_key or "")
            if known is not None:
                return self._orders[known]
            gift_id = f"gift_{secrets.token_hex(11)}"
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            order: dict[str, object] = {
                "object": "gift",
                "id": gift_id,
                "state": "scheduled",
                "test": True,
                "deliver_on": deliver_on,
                "created": now,
                "gift": gift,
                "note": note,
                "recipient": _standardised(recipient),
                "giver": _standardised(giver),
                "tracking_url": f"{self._public_url}/gifts/{gift_id}.html",
            }
            received: dict[str, object] = {
                "id": gift_id,
                "created": now,
                "recipient": recipient,
                "giver": giver,
                "gift": gift,
                "note": note,
                "deliver_on": deliver_on,
            }
            self._out.mkdir(parents=True, exist_ok=True)
            _write(self._out / f"{gift_id}.json", json.dumps(received, indent=2))
            _write(self._out / f"{gift_id}.html", render_tag(received))
            self._orders[gift_id] = order
            if idempotency_key:
                self._by_idempotency_key[idempotency_key] = gift_id
            return order


def _address(raw: object, block: str, kind: str) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise _Refused(400, kind, f"{block} must be an address object.")
    unknown = set(raw) - set(ADDRESS_REQUIRED) - set(ADDRESS_OPTIONAL)
    if unknown:
        raise _Refused(400, kind, f"{block} has unknown fields {sorted(unknown)}.")
    address: dict[str, str] = {}
    for name in (*ADDRESS_REQUIRED, *ADDRESS_OPTIONAL):
        value = raw.get(name)
        if value is None and name in ADDRESS_OPTIONAL:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
            raise _Refused(400, kind, f"{block}.{name} {value!r} is not valid.")
        address[name] = value
    # Like the real services, the message repeats what was sent.
    if address["country"] == "US" and not _ZIP.fullmatch(address["postcode"]):
        value = address["postcode"]
        raise _Refused(400, kind, f"{block}.postcode {value!r} is not a ZIP code.")
    return address


def _note(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > MAX_NOTE:
        shown = raw[:40] if isinstance(raw, str) else raw
        raise _Refused(
            400,
            "invalid_note",
            f"note {shown!r} must be text of 1 to {MAX_NOTE} characters.",
        )
    return raw


def _delivery_date(raw: object) -> str:
    if raw is None:
        return (datetime.now(UTC) + timedelta(days=DEFAULT_LEAD_DAYS)).strftime(
            "%Y-%m-%d"
        )
    try:
        if not isinstance(raw, str) or not _DATE.fullmatch(raw):
            raise ValueError(raw)
        datetime.strptime(raw, "%Y-%m-%d")
    except ValueError as error:
        raise _Refused(
            400, "invalid_date", f"deliver_on {raw!r} is not a date (YYYY-MM-DD)."
        ) from error
    return raw


def _standardised(address: dict[str, str]) -> dict[str, object]:
    """The address as a postal service would rewrite it."""

    def line(text: str) -> str:
        words = text.upper().replace(".", "").split()
        return " ".join(ABBREVIATIONS.get(word, word) for word in words)

    result: dict[str, object] = {
        "object": "address",
        "verified": True,
        **address,
        "street": line(address["street"]),
        "town": address["town"].upper(),
        "region": address["region"].upper(),
    }
    if "street_2" in address:
        result["street_2"] = line(address["street_2"])
    postcode = address["postcode"]
    if re.fullmatch(r"[0-9]{5}", postcode):
        seed = f"{address['street']}|{postcode}".encode()
        plus_four = int(hashlib.sha256(seed).hexdigest(), 16) % 10000
        result["postcode"] = f"{postcode}-{plus_four:04d}"
    return result


def _address_lines(address: object) -> list[str]:
    if not isinstance(address, dict):
        return []
    get = address.get
    name = " ".join(part for part in (get("given_name"), get("family_name")) if part)
    place = f"{get('town', '')}, {get('region', '')} {get('postcode', '')}"
    lines = [name, get("street", ""), get("street_2", ""), place]
    return [line for line in lines if line]


def render_tag(received: dict[str, object]) -> str:
    """One HTML page per order: the gift, the note and both addresses."""

    def block(title: str, name: str) -> str:
        lines = "<br>".join(
            html.escape(line) for line in _address_lines(received[name])
        )
        return f"<section><h2>{title}</h2><p>{lines}</p></section>"

    title = html.escape(f"{received['id']} · gift tag · test delivery")
    gift = html.escape(str(received["gift"]))
    note = html.escape(str(received["note"]))
    date = html.escape(str(received["deliver_on"]))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{TAG_CSP}">
<title>{title}</title>
<style>
  body {{ margin: 2rem; background: #f3efe6; color: #1d1b18;
         font: 15px/1.45 Georgia, "Times New Roman", serif; }}
  h1 {{ font: 600 13px/1 ui-monospace, Consolas, monospace; letter-spacing: .04em; }}
  h2 {{ font-size: 12px; text-transform: uppercase; color: #6b6558; margin: 0; }}
  .tag {{ max-width: 420px; padding: 1.2rem; background: #fffdf8;
         border: 1px solid #cfc7b8; }}
  .note {{ white-space: pre-wrap; font-size: 18px; }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="tag">
<p>Gift: {gift} · deliver on {date}</p>
<p class="note">{note}</p>
{block("To", "recipient")}
{block("From", "giver")}
</div>
</body>
</html>
"""


def _write(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(text, "utf-8", newline="\n")
    temporary.replace(path)


def make_server(host: str, port: int, shop: GiftShop) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "local-gifts"
        sys_version = ""

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            route = self.path.split("?", 1)[0]
            if route == "/healthz":
                self._send(200, b'{"ok":true}', "application/json")
            elif route.startswith("/gifts/"):
                page = shop.tag_html(route.removeprefix("/gifts/"))
                if page is None:
                    self._send(404, b"not found", "text/plain")
                else:
                    self._send(
                        200,
                        page,
                        "text/html; charset=utf-8",
                        {"Content-Security-Policy": TAG_CSP},
                    )
            else:
                self._answer(b"")

        def do_POST(self) -> None:  # noqa: N802 - http.server API
            try:
                length = int(self.headers.get("content-length", ""))
            except ValueError:
                self._send(411, b'{"object":"error"}', "application/json")
                return
            if length < 0 or length > MAX_BODY_BYTES:
                self.close_connection = True
                self._answer(b"x" * (MAX_BODY_BYTES + 1))
                return
            self._answer(self.rfile.read(length))

        def do_DELETE(self) -> None:  # noqa: N802 - http.server API
            self._answer(b"")

        do_PUT = do_PATCH = do_DELETE  # noqa: N815 - http.server API

        def _answer(self, body: bytes) -> None:
            headers = {name.lower(): value for name, value in self.headers.items()}
            route = self.path.split("?", 1)[0]
            status, reply = shop.handle(self.command, route, headers, body)
            self._send(status, json.dumps(reply).encode(), "application/json")

        def _send(
            self,
            status: int,
            body: bytes,
            content_type: str,
            extra: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            route = re.sub(r"gift_[A-Za-z0-9]+", "<id>", self.path.split("?", 1)[0])
            log.info("%s %s -> %d", self.command, route[:60], status)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            """Silence the default log line, which would hold the full URL."""

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local gift delivery service")
    parser.add_argument("--listen", default="127.0.0.1:8091")
    parser.add_argument("--out", type=Path, default=Path("runs/tmp/gifts"))
    parser.add_argument("--public-url", default="http://127.0.0.1:8091")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    key = os.environ.get("LOCAL_GIFT_KEY", "")
    if not key:
        parser.error("LOCAL_GIFT_KEY is not set")
    host, _, port = args.listen.rpartition(":")
    shop = GiftShop(args.out, key, args.public_url)
    server = make_server(host, int(port), shop)
    log.info("listening on %s, tags go to %s", args.listen, args.out)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
