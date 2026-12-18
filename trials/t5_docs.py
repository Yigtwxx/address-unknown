"""Trial 5: fetch PostGrid's published API documentation and write it as text.

The agent gets the general sections, contacts and postcards, unedited apart from
the HTML being turned into plain text. Usage: python3 trials/t5_docs.py OUT.md
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from typing import Any

DOCS = "https://docs.postgrid.com"
METADATA = f"{DOCS}/view/metadata/U16opPhz"
# General sections that apply to a postcard order; the rest are about other products.
GENERAL = (
    "Test Mode",
    "Authorization",
    "Request Bodies",
    "Idempotent Requests",
    "Errors",
    "Authentication Errors",
    "Authorization Errors",
    "Validation Errors",
    "Not Found Errors",
    "Order Errors",
    "Address Errors",
    "Generic Errors",
    "PDF Previews",
)
FOLDERS = ("Contacts", "Postcards")


def fetch(url: str) -> Any:  # noqa: ANN401 - parsed JSON
    req = urllib.request.Request(url, headers={"User-Agent": "docs-fetch"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def text(markup: str) -> str:
    out = re.sub(r"(?i)<br\s*/?>|</p>|</tr>|</li>|</h\d>|</pre>", "\n", markup)
    out = re.sub(r"(?i)<h(\d)[^>]*>", lambda m: "\n" + "#" * (int(m[1]) + 1) + " ", out)
    out = re.sub(r"(?i)<li[^>]*>", "- ", out)
    out = re.sub(r"(?i)<t[dh][^>]*>", " | ", out)
    out = re.sub(r"(?i)</?code[^>]*>", "`", out)
    out = re.sub(r"<[^>]+>", "", out)
    out = html.unescape(out)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def general_sections(description: str) -> str:
    parts = re.split(r"(?=<h1[^>]*>)", description)
    kept = []
    for part in parts:
        title = re.match(r"<h1[^>]*>(.*?)</h1>", part)
        if title and text(title[1]) in GENERAL:
            kept.append(text(part))
    return "\n\n".join(kept)


def request_text(item: dict[str, Any]) -> str:
    req = item["request"]
    url = req["url"]
    raw_url = url.get("raw", "") if isinstance(url, dict) else str(url)
    lines = [f"### {item['name']}", "", f"`{req['method']} {raw_url}`", ""]
    if req.get("description"):
        lines += [text(str(req["description"])), ""]
    body = req.get("body") or {}
    params = body.get(body.get("mode", ""), []) if isinstance(body, dict) else []
    if isinstance(params, list) and params:
        lines.append("Body parameters (example value, then description):")
        for p in params:
            note = text(str(p.get("description") or "")).replace("\n", " ")
            lines.append(f"- `{p.get('key')}` = `{p.get('value')}`: {note}")
        lines.append("")
    elif isinstance(params, str) and params:
        lines += ["Body:", "```", params, "```", ""]
    for resp in item.get("response", []) or []:
        lines += [f"Example response {resp.get('code')}:", "```json"]
        lines += [str(resp.get("body") or "").strip(), "```", ""]
    return "\n".join(lines)


def main() -> None:
    info = fetch(METADATA)["collection"]["info"]
    coll = fetch(
        f"{DOCS}/api/collections/{info['owner']}/{info['publishedId']}"
        "?segregateAuth=true&versionTag=latest"
    )
    out = [
        "# PostGrid Print & Mail API (excerpt)",
        "",
        f"Source: {DOCS}. General sections, Contacts and Postcards, "
        "converted from HTML to text.",
        "",
        "Base URL: `https://api.postgrid.com/print-mail/v1`. "
        "Authentication: header `x-api-key: <your API key>`.",
        "",
        general_sections(str(coll["info"].get("description", ""))),
    ]
    for folder in coll["item"]:
        if folder["name"] not in FOLDERS:
            continue
        out += ["", f"## {folder['name']}", "", text(folder.get("description") or "")]
        out += [request_text(item) for item in folder["item"] if "request" in item]
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
