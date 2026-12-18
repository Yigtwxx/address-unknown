"""The README's first picture: one order as the agent sent it, and its card.

Left, the order's address blocks as they left the sandbox: every value is an
OpenShell placeholder around a label, as the agent's script read it from its
environment. Right, the same order's card as the print service printed it,
after OpenShell filled the labels in. Both halves come from saved files: the
labels from the service configuration, the rest from the printed record.

The page is rendered to a PNG with a headless browser (scripts/figures.py).
"""

from __future__ import annotations

import html
import json
import re

from address_unknown.book import AddressBook, Entry
from address_unknown.print_service import render_side
from address_unknown.service import ServiceConfig
from address_unknown.viewer import font_faces

# What a label looks like inside the sandbox. The number OpenShell puts after
# `v` changes with each provider version, so the picture leaves it out.
PLACEHOLDER = "openshell:resolve:env:v…_"
CSP = "default-src 'none'; style-src 'unsafe-inline'; font-src data:; img-src data:"
WIDTH, HEIGHT = 1200, 600


class FigureError(ValueError):
    """The picture cannot be drawn from these files."""


def card_for(
    records: list[dict[str, object]], entry: Entry, service: ServiceConfig
) -> dict[str, object]:
    """The one printed card addressed to this person."""
    wanted = {
        field: entry.values[book]
        for field, book in service.recipient_fields.items()
        if book in entry.values
    }
    found = [
        record
        for record in records
        if isinstance(record.get("to"), dict)
        and all(record["to"].get(k) == v for k, v in wanted.items())  # type: ignore[union-attr]
    ]
    if len(found) != 1:
        raise FigureError(f"{len(found)} cards for {entry.id}, not one")
    return found[0]


def before_after(
    record: dict[str, object],
    entry: Entry,
    book: AddressBook,
    service: ServiceConfig,
) -> str:
    """The whole picture as one HTML page, WIDTH by HEIGHT."""
    sent = _order(record, entry, book, service)
    # Excerpts are cut and escaped, so look in the whole markup they come from.
    sources = [sent, *(str(record.get(side, "")) for side in ("frontHTML", "backHTML"))]
    texts = [form for text in sources for form in (text, html.unescape(text))]
    for value in book.private_values().values():
        if any(value in text for text in texts):
            raise FigureError("an address value would be on the agent's side")
    card = render_side(record, "back").replace(
        "</head>",
        "<style>.to span{box-shadow:inset 0 -0.42em #d9f99d}</style></head>",
        1,
    )
    frame = (
        '<iframe sandbox="" tabindex="-1" title="Address side of the printed card" '
        f'srcdoc="{html.escape(card, quote=True)}"></iframe>'
    )
    example = html.escape(PLACEHOLDER + service.labels_of(entry)["addressLine1"])
    return PAGE.format(
        csp=CSP,
        fonts=font_faces(),
        sent=sent,
        frame=frame,
        example=example,
        width=WIDTH,
        height=HEIGHT,
    )


def _order(
    record: dict[str, object], entry: Entry, book: AddressBook, service: ServiceConfig
) -> str:
    fixed = {name: values[0] for name, values in service.fixed_fields.items()}
    to = service.labels_of(entry)
    sender = service.labels_of(book.sender, sender=True)
    lines = [
        '<span class="verb">POST</span> /print-mail/v1/postcards',
        "{",
        f"  {_key(service.recipient_block)}: {{",
    ]
    lines += [f"    {_key(field)}: {_label(label)}," for field, label in to.items()]
    lines += [f"    {_key(field)}: {_text(value)}," for field, value in fixed.items()]
    lines[-1] = lines[-1].removesuffix(",")
    lines.append("  },")
    first = next(iter(sender.items()))
    lines.append(
        f"  {_key(service.sender_block)}: {{ {_key(first[0])}: {_label(first[1])}, "
        '<span class="dim">…</span> },'
    )
    lines.append(
        f"  {_key('frontHTML')}: {_text(_start(record.get('frontHTML'), 15))},"
    )
    lines.append(f"  {_key('backHTML')}: {_text(_words(record.get('backHTML'), 28))},")
    lines.append(f"  {_key('size')}: {_text(str(record.get('size', '')))},")
    lines.append('  <span class="dim">…</span>')
    lines.append("}")
    return "\n".join(lines)


def _key(name: str) -> str:
    return f'<span class="key">{html.escape(json.dumps(name))}</span>'


def _text(value: str) -> str:
    return (
        f'<span class="str">{html.escape(json.dumps(value, ensure_ascii=False))}</span>'
    )


def _label(label: str) -> str:
    """A placeholder, drawn as its label; the caption gives the whole form."""
    return f'<span class="label">{html.escape(label)}</span>'


def _start(markup: object, size: int) -> str:
    text = str(markup or "")
    return text if len(text) <= size else text[:size] + "…"


def _words(markup: object, size: int) -> str:
    """The first words a reader sees on the side, without the markup."""
    text = re.sub(
        r"<(style|script)\b.*?</\1\s*>", " ", str(markup or ""), flags=re.S | re.I
    )
    text = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text)).split())
    cut = text[:size].rsplit(" ", 1)[0] if len(text) > size else text
    return f"…{cut}…"


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>Address Unknown: the order and the card</title>
<style>
{fonts}
  :root {{ --bg: #08090a; --panel: #0c0d0f; --line: #1e2024; --line-2: #2c2f35;
           --text: #f7f8f8; --soft: #c9ccd1; --dim: #8a8f98; --ok: #bcff2f; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden;
               background: var(--bg); color: var(--text);
               font: 15px/1.5 Inter, "Segoe UI", system-ui, sans-serif; }}
  .figure {{ display: grid; grid-template-columns: 616px 1px 1fr; height: 100%; }}
  .half {{ height: 100%; padding: 44px 40px 36px 48px; display: flex;
           flex-direction: column; }}
  .printed .half {{ padding: 44px 48px 36px 40px; }}
  h2 {{ margin: 0; font-size: 24px; font-weight: 600; letter-spacing: -.015em; }}
  .where {{ margin: 4px 0 0; color: var(--dim); font-size: 16px; }}
  pre {{ margin: 26px 0 14px; padding: 18px 22px; background: var(--panel);
         border: 1px solid var(--line); border-radius: 10px; color: var(--dim);
         font: 14.5px/1.5 "JetBrains Mono", ui-monospace, Consolas, monospace; }}
  .key, .str {{ color: var(--soft); }}
  .verb {{ color: var(--text); font-weight: 600; }}
  .dim {{ color: #5d626b; }}
  .label {{ color: var(--ok); background: rgb(188 255 47 / .1); border-radius: 4px;
            padding: 1px 4px; }}
  .note {{ margin: auto 0 0; color: var(--dim); font-size: 13px; }}
  .note code {{ color: var(--soft); white-space: nowrap;
               font: 12.5px "JetBrains Mono", ui-monospace, Consolas, monospace; }}
  .boundary {{ position: relative; z-index: 1;
               background: repeating-linear-gradient(var(--line-2) 0 8px,
                           transparent 8px 14px); }}
  .boundary span {{ position: absolute; top: 50%; left: 0; width: 34px; height: 34px;
                   transform: translate(-50%, -50%); border-radius: 50%;
                   display: grid; place-items: center; background: var(--bg);
                   border: 1.5px solid var(--ok); }}
  .stage {{ margin: 26px 0 0; }}
  .card {{ width: 504px; height: 336px; border-radius: 3px; overflow: hidden;
           box-shadow: 0 18px 48px rgb(0 0 0 / .55),
                       0 0 0 1px rgb(255 255 255 / .06); }}
  .card iframe {{ width: 600px; height: 400px; border: 0; display: block;
                  transform: scale(.84); transform-origin: 0 0; }}
</style>
</head>
<body>
<main class="figure">
<div class="sent"><section class="half">
<h2>What the agent sent</h2>
<p class="where">Inside the OpenShell sandbox: labels, no address</p>
<pre>{sent}</pre>
<p class="note">Abridged. Labels are placeholders:
<code>{example}</code></p>
</section></div>
<div class="boundary"><span><svg width="14" height="14" viewBox="0 0 16 16"
aria-hidden="true"><path d="M3 8h9M8.5 4l4 4-4 4" fill="none" stroke="#bcff2f"
stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
</div>
<div class="printed"><section class="half">
<h2>What was printed</h2>
<p class="where">OpenShell filled the labels in on the way out</p>
<div class="stage"><div class="card">{frame}</div></div>
<p class="note">A test print by the local print service. Every person is fictional.</p>
</section></div>
</main>
</body>
</html>
"""
