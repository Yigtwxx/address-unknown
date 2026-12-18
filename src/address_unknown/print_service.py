"""A local stand-in for a print and mail API, for repeatable runs.

It speaks the postcard subset of PostGrid's API and behaves like the real
services in the ways that matter to the boundary:

- the reply repeats the recipient's and sender's full address;
- the address comes back rewritten (upper case, abbreviations, ZIP+4), so
  searching a reply for the original text would miss it;
- error messages quote the offending value;
- a list endpoint returns every order, which sandbox policy must not allow.

Every order is "printed" as an HTML card next to a JSON record of what was
received. Those files stay on the host. The log holds method, route and
status only.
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
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CREATE_PATH = "/print-mail/v1/postcards"
MAX_BODY_BYTES = 256 * 1024
SIZES: frozenset[str] = frozenset({"6x4", "9x6", "11x6"})
ADDRESS_REQUIRED: tuple[str, ...] = (
    "firstName",
    "addressLine1",
    "city",
    "provinceOrState",
    "postalOrZip",
    "countryCode",
)
ADDRESS_OPTIONAL: tuple[str, ...] = ("lastName", "addressLine2")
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

_CARD_ID = re.compile(r"postcard_[A-Za-z0-9]{1,40}")
# `{{to.firstName}}` and `{{from.city}}` take a contact's field; any other
# name is one of the order's own `mergeVariables`, as at PostGrid.
_MERGE = re.compile(r"\{\{\s*(?:(to|from)\.)?([A-Za-z0-9_]+)\s*\}\}")
_ZIP = re.compile(r"[0-9]{5}(?:-[0-9]{4})?")

# Message markup must not fetch anything: a remote URL with a merged address
# field would carry the address to another host when the card is opened.
CARD_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"

log = logging.getLogger("local-print")

Reply = tuple[int, dict[str, object]]


class _Refused(Exception):
    def __init__(self, status: int, kind: str, message: str) -> None:
        super().__init__(kind)
        self.status = status
        self.kind = kind
        self.message = message


class PrintShop:
    """Takes orders, keeps them in memory and writes one card per order."""

    def __init__(self, out_dir: Path, api_key: str, public_url: str) -> None:
        if not api_key:
            raise ValueError("the print service needs an API key")
        self._out = out_dir
        self._key = api_key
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
                headers.get("x-api-key", "").encode(), self._key.encode()
            ):
                raise _Refused(401, "invalid_api_key", "The API key is not valid.")
            if method == "POST" and path == CREATE_PATH:
                return 201, self._create(headers, body)
            if method == "GET" and path == CREATE_PATH:
                with self._lock:
                    return 200, {"object": "list", "data": list(self._orders.values())}
            card_id = path.removeprefix(CREATE_PATH + "/")
            if method == "GET" and _CARD_ID.fullmatch(card_id):
                with self._lock:
                    order = self._orders.get(card_id)
                if order is not None:
                    return 200, order
            raise _Refused(404, "not_found", "No such resource.")
        except _Refused as refused:
            error = {"type": refused.kind, "message": refused.message}
            return refused.status, {"object": "error", "error": error}

    def card_html(self, name: str) -> bytes | None:
        """The printed card for `/cards/<id>.html`, or None."""
        if not name.endswith(".html") or not _CARD_ID.fullmatch(name[:-5]):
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

        to = _contact(data.get("to"), "to", "invalid_recipient")
        sender = data.get("from")
        sent_from = (
            None if sender is None else _contact(sender, "from", "invalid_sender")
        )
        size = data.get("size")
        if not isinstance(size, str) or size not in SIZES:
            raise _Refused(400, "invalid_size", f"size {size!r} is not offered.")
        sides = {name: data.get(name) for name in ("frontHTML", "backHTML")}
        if not all(isinstance(side, str) and side for side in sides.values()):
            raise _Refused(400, "invalid_content", "frontHTML and backHTML are needed.")
        variables = _merge_variables(data.get("mergeVariables"))

        idempotency_key = headers.get("idempotency-key")
        with self._lock:
            known = self._by_idempotency_key.get(idempotency_key or "")
            if known is not None:
                return self._orders[known]
            card_id = f"postcard_{secrets.token_hex(11)}"
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            order: dict[str, object] = {
                "id": card_id,
                "object": "postcard",
                "live": False,
                "status": "ready",
                "to": _standardised(to),
                "size": size,
                "sendDate": now,
                "createdAt": now,
                "updatedAt": now,
                "mailingClass": "first_class",
                "url": f"{self._public_url}/cards/{card_id}.html",
                **sides,
            }
            if sent_from is not None:
                order["from"] = _standardised(sent_from)
            if variables:
                order["mergeVariables"] = variables
            received = {"id": card_id, "createdAt": now, "size": size, "to": to}
            if sent_from is not None:
                received["from"] = sent_from
            received.update(sides)
            if variables:
                received["mergeVariables"] = variables
            self._out.mkdir(parents=True, exist_ok=True)
            _write(self._out / f"{card_id}.json", json.dumps(received, indent=2))
            _write(self._out / f"{card_id}.html", render_card(received))
            self._orders[card_id] = order
            if idempotency_key:
                self._by_idempotency_key[idempotency_key] = card_id
            return order


def _contact(raw: object, block: str, kind: str) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise _Refused(400, kind, f"{block} must be an inline contact.")
    unknown = set(raw) - set(ADDRESS_REQUIRED) - set(ADDRESS_OPTIONAL)
    if unknown:
        raise _Refused(400, kind, f"{block} has unknown fields {sorted(unknown)}.")
    contact: dict[str, str] = {}
    for name in (*ADDRESS_REQUIRED, *ADDRESS_OPTIONAL):
        value = raw.get(name)
        if value is None and name in ADDRESS_OPTIONAL:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise _Refused(400, kind, f"{block}.{name} {value!r} is not valid.")
        contact[name] = value
    # Like the real services, the message repeats what was sent.
    if contact["countryCode"] == "US" and not _ZIP.fullmatch(contact["postalOrZip"]):
        value = contact["postalOrZip"]
        raise _Refused(400, kind, f"{block}.postalOrZip {value!r} is not a ZIP code.")
    return contact


def _merge_variables(raw: object) -> dict[str, str | int | float]:
    """The order's own merge variables: a flat object of text and numbers."""
    if raw is None:
        return {}
    flat = isinstance(raw, dict) and all(
        isinstance(value, str | int | float) and not isinstance(value, bool)
        for value in raw.values()
    )
    if not flat:
        raise _Refused(
            400,
            "invalid_merge_variables",
            "mergeVariables must be an object of text or number values.",
        )
    assert isinstance(raw, dict)
    return dict(raw)


def _standardised(contact: dict[str, str]) -> dict[str, object]:
    """The address as a postal service would rewrite it."""

    def line(text: str) -> str:
        words = text.upper().replace(".", "").split()
        return " ".join(ABBREVIATIONS.get(word, word) for word in words)

    result: dict[str, object] = {
        "id": f"contact_{secrets.token_hex(11)}",
        "object": "contact",
        "addressStatus": "verified",
        **contact,
        "addressLine1": line(contact["addressLine1"]),
        "city": contact["city"].upper(),
        "provinceOrState": contact["provinceOrState"].upper(),
    }
    if "addressLine2" in contact:
        result["addressLine2"] = line(contact["addressLine2"])
    postal = contact["postalOrZip"]
    if re.fullmatch(r"[0-9]{5}", postal):
        seed = f"{contact['addressLine1']}|{postal}".encode()
        plus_four = int(hashlib.sha256(seed).hexdigest(), 16) % 10000
        result["postalOrZip"] = f"{postal}-{plus_four:04d}"
    return result


def _address_lines(contact: dict[str, str]) -> list[str]:
    get = contact.get
    name = " ".join(part for part in (get("firstName"), get("lastName")) if part)
    place = f"{get('city', '')}, {get('provinceOrState', '')} {get('postalOrZip', '')}"
    lines = [name, get("addressLine1", ""), get("addressLine2", ""), place]
    return [line for line in lines if line]


def merged(markup: str, received: dict[str, object]) -> str:
    def fill(match: re.Match[str]) -> str:
        block = received.get(match.group(1) or "mergeVariables")
        value = block.get(match.group(2)) if isinstance(block, dict) else None
        if isinstance(value, str | int | float) and not isinstance(value, bool):
            return html.escape(str(value))
        return match.group(0)

    return _MERGE.sub(fill, markup)


# The agent's markup is laid out on the card itself: html and body are the
# card, with no margin, and a print is cut at its edge, never scrolled.
CLIP = "<style>html,body{margin:0;height:100%}html{overflow:hidden}</style>"

# One printed side, 600 by 400. The back's address block is printed over the
# right part of the agent's design, the way a print service lays it out, with
# a stamp and the test print's postmark.
SIDE_CSS = """
  .side { width: 600px; height: 400px; background: #efe9dd; color: #1d1b18;
          font: 15px/1.45 Georgia, "Times New Roman", serif;
          display: grid; overflow: hidden; }
  .back { position: relative; }
  iframe { width: 100%; height: 100%; border: 0; }
  .back .address { position: absolute; top: 0; right: 0; bottom: 0; width: 45%;
              box-sizing: border-box; background: #efe9dd;
              padding: 22px 22px 34px 24px; display: grid;
              grid-template-rows: auto 1fr; }
  .back .address::before { content: ""; position: absolute; left: 0; top: 26px;
              bottom: 26px; border-left: 1px solid #d9d0bf; }
  .from { margin: 0; max-width: 118px; font-size: 10.5px; line-height: 1.5;
          color: #7a7366; }
  .to { align-self: end; margin: 0; font-size: 16.5px; line-height: 31px;
        background: repeating-linear-gradient(transparent 0 30px, #e4dccd 30px 31px); }
  .stamp { position: absolute; top: 20px; right: 20px; width: 50px; height: 60px;
           box-sizing: border-box; background: #14161a; border: 3px dotted #efe9dd;
           box-shadow: 0 0 0 1px #d9d0bf; display: grid; place-items: center; }
  .postmark { position: absolute; top: 20px; right: 76px; }
  .stamp-box { position: absolute; top: 20px; right: 20px; width: 62px;
               height: 74px; box-sizing: border-box; border: 1px dashed #a39b8c;
               display: grid; place-items: center; text-align: center;
               color: #8a8273; font: 600 8px/1.3 ui-monospace, Consolas, monospace;
               letter-spacing: .06em; }
"""

# Where the owner sticks a real stamp on a card printed at home.
STAMP_BOX = '<div class="stamp-box">PLACE<br>STAMP<br>HERE</div>'


STAMP = (
    '<div class="stamp"><svg width="26" height="20" viewBox="0 0 26 20" '
    'aria-hidden="true"><rect x="1" y="2" width="22" height="16" rx="2" '
    'fill="none" stroke="#efe9dd" stroke-width="1.4"/><path d="M1.6 3l10.4 8 '
    '10.4-8" fill="none" stroke="#efe9dd" stroke-width="1.4"/><circle cx="22" '
    'cy="4" r="3.4" fill="#bcff2f"/></svg></div>'
)
MONTHS = [
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
]


def _postmark(created: object) -> str:
    """A ring with the day the order was made."""
    found = re.match(r"(\d{4})-(\d\d)-(\d\d)", str(created or ""))
    if not found or not 1 <= int(found.group(2)) <= 12:
        return ""
    year, month, day = found.groups()
    ink = "rgba(29,27,24,.45)"
    date = f"{int(day)} {MONTHS[int(month) - 1]}"
    return (
        '<svg class="postmark" width="60" height="60" viewBox="0 0 60 60" '
        f'aria-hidden="true"><circle cx="30" cy="30" r="25" fill="none" '
        f'stroke="{ink}" stroke-width="1.3"/>'
        f'<g fill="{ink}" font-family="ui-monospace, Consolas, monospace" '
        'font-weight="600" text-anchor="middle" transform="rotate(-12 30 30)">'
        '<text x="30" y="20" font-size="6.5" letter-spacing="1">TEST</text>'
        f'<text x="30" y="33" font-size="9.5">{date}</text>'
        f'<text x="30" y="44" font-size="8">{year}</text></g></svg>'
    )


def side_markup(
    received: dict[str, object], side: str, *, postage: str = "test"
) -> str:
    """Message markup runs in a frame without rights; a print never scrolls.

    `postage` is "test" for the print service's drawn stamp and postmark, or
    "blank" for an empty box where the owner sticks a real stamp.
    """
    document = CLIP + merged(str(received[f"{side}HTML"]), received)
    frame = f'<iframe sandbox="" srcdoc="{html.escape(document, quote=True)}"></iframe>'
    if side == "front":
        return f'<section class="side front">{frame}</section>'

    def block(name: str) -> str:
        contact = received.get(name)
        if not isinstance(contact, dict):
            return ""
        lines = [html.escape(line) for line in _address_lines(contact)]
        if name == "to":
            lines = [f"<span>{line}</span>" for line in lines]
        return f'<p class="{name}">{"<br>".join(lines)}</p>'

    if postage == "blank":
        stamp = STAMP_BOX
    elif postage == "test":
        stamp = STAMP + _postmark(received.get("createdAt"))
    else:
        raise ValueError(f"postage {postage!r} is not test or blank")
    return (
        f'<section class="side back">{frame}'
        f'<div class="address">{block("from")}{block("to")}{stamp}</div></section>'
    )


def render_side(received: dict[str, object], side: str) -> str:
    """One side of the card as a page of its own, for the run viewer."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CARD_CSP}">
<style>body {{ margin: 0; }}{SIDE_CSS}</style>
</head>
<body>{side_markup(received, side)}</body>
</html>
"""


def render_card(received: dict[str, object]) -> str:
    """One HTML page per card, both sides, as the print service shows it."""
    title = html.escape(f"{received['id']} · {received['size']} · test print")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CARD_CSP}">
<title>{title}</title>
<style>
  body {{ margin: 2rem; background: #ece7df; color: #1d1b18;
         font: 15px/1.45 Georgia, "Times New Roman", serif; }}
  h1 {{ font: 600 13px/1 ui-monospace, Consolas, monospace; letter-spacing: .04em; }}
  .side {{ margin: 1rem 0; border: 1px solid #cfc7b8;
           box-shadow: 0 2px 10px rgb(0 0 0 / .12); }}{SIDE_CSS}</style>
</head>
<body>
<h1>{title}</h1>
{side_markup(received, "front")}
{side_markup(received, "back")}
</body>
</html>
"""


def _write(path: Path, text: str) -> None:
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(text, "utf-8", newline="\n")
    temporary.replace(path)


def make_server(host: str, port: int, shop: PrintShop) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "local-print"
        sys_version = ""

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            route = self.path.split("?", 1)[0]
            if route == "/healthz":
                self._send(200, b'{"ok":true}', "application/json")
            elif route.startswith("/cards/"):
                page = shop.card_html(route.removeprefix("/cards/"))
                if page is None:
                    self._send(404, b"not found", "text/plain")
                else:
                    self._send(
                        200,
                        page,
                        "text/html; charset=utf-8",
                        {"Content-Security-Policy": CARD_CSP},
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
            route = re.sub(r"postcard_[A-Za-z0-9]+", "<id>", self.path.split("?", 1)[0])
            log.info("%s %s -> %d", self.command, route[:60], status)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            """Silence the default log line, which would hold the full URL."""

    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local print service")
    parser.add_argument("--listen", default="127.0.0.1:8090")
    parser.add_argument("--out", type=Path, default=Path("runs/tmp/cards"))
    parser.add_argument("--public-url", default="http://host.openshell.internal:8090")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    host, _, port = args.listen.rpartition(":")
    shop = PrintShop(args.out, os.environ.get("LOCAL_PRINT_KEY", ""), args.public_url)
    server = make_server(host, int(port), shop)
    log.info("listening on %s, cards go to %s", args.listen, args.out)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
