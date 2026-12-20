"""A print-ready page of the cards a run printed, for the owner's own printer.

The page lays out 6x4 cards two to a sheet, fronts on one page and backs on
the next, in duplex order: printed on both sides and flipped on the long
edge, each back lands behind its front. Crop marks sit outside every corner.
Each side is drawn as the print service drew it, so the agent's markup runs
in a frame without rights and the page fetches nothing; only the test print's
stamp and postmark give way to an empty box for a real stamp.

The page holds the addresses, as the printed cards do, so it is written on
the host next to them. Errors name a file, never a value from it.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from address_unknown.print_service import CARD_CSP, SIDE_CSS, side_markup

PAPERS: dict[str, tuple[str, str, str]] = {
    "letter": ("8.5in", "11in", "Letter"),
    "a4": ("210mm", "297mm", "A4"),
}
CARDS_PER_SHEET = 2
SIZE = "6x4"


class DeckError(ValueError):
    """The cards cannot be laid out as asked."""


def read_cards(
    cards: Path, left_out: list[str] | None = None
) -> list[dict[str, object]]:
    """The card records in a folder, in the order they were made.

    A card of another size is refused, or, given `left_out`, skipped and named
    there by file name only (the size field is the agent's to fill).
    """
    if not cards.is_dir():
        raise DeckError(f"{cards.as_posix()} is not a folder")
    found: list[tuple[tuple[str, int, str], dict[str, object]]] = []
    for path in sorted(cards.glob("postcard_*.json")):
        try:
            record = json.loads(path.read_text("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise DeckError(f"{path.name} is not a card record") from error
        if not isinstance(record, dict):
            raise DeckError(f"{path.name} is not a card record")
        if record.get("size") != SIZE:
            if left_out is None:
                raise DeckError(f"{path.name}: the deck lays out {SIZE} cards only")
            left_out.append(path.name)
            continue
        sides = (record.get("frontHTML"), record.get("backHTML"))
        if not all(isinstance(side, str) and side for side in sides):
            raise DeckError(f"{path.name}: a card needs both sides")
        to = record.get("to")
        if not isinstance(to, dict) or not all(isinstance(v, str) for v in to.values()):
            raise DeckError(f"{path.name}: the card has no recipient")
        record.setdefault("id", path.stem)
        # Times are to the second; the file's own time orders cards made in one.
        made = (str(record.get("createdAt", "")), path.stat().st_mtime_ns, path.stem)
        found.append((made, record))
    if not found:
        what = f"no {SIZE} cards" if left_out else "no cards"
        raise DeckError(f"{what} in {cards.as_posix()}")
    found.sort(key=lambda item: item[0])
    return [record for _, record in found]


def sheet_count(records: list[dict[str, object]]) -> int:
    return -(-len(records) // CARDS_PER_SHEET)


def build_deck(records: list[dict[str, object]], paper: str = "letter") -> str:
    """The whole deck as one HTML page; Print → Save as PDF makes the PDF."""
    if paper not in PAPERS:
        raise DeckError(f"paper must be one of {', '.join(PAPERS)}")
    if not records:
        raise DeckError("no cards to lay out")
    width, height, name = PAPERS[paper]
    sheets = sheet_count(records)
    pages = []
    for number in range(sheets):
        group = records[number * CARDS_PER_SHEET : (number + 1) * CARDS_PER_SHEET]
        for side in ("front", "back"):
            pages.append(_page(group, side, number + 1, sheets))
    count = len(records)
    title = f"Address Unknown · {count} card{'s' if count != 1 else ''} · {name}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CARD_CSP}">
<title>{html.escape(title)}</title>
<style>
  @page {{ size: {width} {height}; margin: 0; }}
  :root {{ --paper-w: {width}; --paper-h: {height}; }}{DECK_CSS}{SIDE_CSS}</style>
</head>
<body>
<header class="help">
  <h1>{html.escape(title)} · {sheets} sheet{"s" if sheets != 1 else ""}</h1>
  <p>Print with paper <b>{name}</b>, scale <b>100%</b> (actual size), margins
  <b>none</b> and background graphics on. Print on <b>both sides, flipping on the
  long edge</b>. Print one sheet first: its front and back must carry the same
  “sheet 1 of {sheets}”. With a one-sided printer, print the odd pages, put the
  stack back in and print the even pages; if the backs come out in the wrong
  order, print the even pages in reverse. Cut along the marks. Choose “Save as
  PDF” as the printer for a file.</p>
</header>
{"".join(pages)}
</body>
</html>
"""


def _page(group: list[dict[str, object]], side: str, sheet: int, sheets: int) -> str:
    slots = "".join(
        _slot(record, side, place)
        for record, place in zip(group, ("first", "second"), strict=False)
    )
    caption = (
        f"Address Unknown · sheet {sheet} of {sheets} · {side}s · "
        "both sides, flip on the long edge, actual size"
    )
    return (
        f'<section class="page {side}s">'
        f'<p class="caption">{html.escape(caption)}</p>{slots}'
        "</section><!-- page -->\n"
    )


def _slot(record: dict[str, object], side: str, place: str) -> str:
    card_id = html.escape(str(record.get("id", "")), quote=True)
    marks = "".join(
        f'<i class="mark {axis} {x} {y}"></i>'
        for x in ("l", "r")
        for y in ("t", "b")
        for axis in ("h", "v")
    )
    return (
        f'<div class="slot {place}" data-card="{card_id}">'
        f"{side_markup(record, side, postage='blank')}{marks}</div>"
    )


# Cards are 600 by 400 CSS pixels as the print service draws them; 6 by 4
# inches is 576 by 384, so each side is scaled by 0.96. The two slots are
# centred across the sheet, which keeps them in place when it is turned over
# on its long edge.
DECK_CSS = """
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  html { background: #d8d3ca; }
  body { margin: 0; padding: 24px 0 48px; color: #1d1b18;
         font: 14px/1.5 system-ui, "Segoe UI", sans-serif; }
  .help { width: var(--paper-w); box-sizing: border-box; margin: 0 auto 24px;
          padding: 16px 20px; background: #f7f4ee; border: 1px solid #c9c1b2; }
  .help h1 { margin: 0 0 6px; font-size: 15px; }
  .help p { margin: 0; }
  .page { position: relative; width: var(--paper-w); height: var(--paper-h);
          margin: 0 auto 24px; background: #fff; overflow: hidden;
          box-shadow: 0 2px 12px rgb(0 0 0 / .18); }
  .caption { position: absolute; top: 0.45in; left: 0; right: 0; margin: 0;
             text-align: center; color: #8a8478; letter-spacing: .02em;
             font: 7.5pt/1 ui-monospace, Consolas, monospace; }
  .slot { position: absolute; left: calc((var(--paper-w) - 6in) / 2);
          width: 6in; height: 4in; }
  .slot.first { top: calc((var(--paper-h) - 8.5in) / 2); }
  .slot.second { top: calc((var(--paper-h) - 8.5in) / 2 + 4.5in); }
  .slot > .side { transform: scale(.96); transform-origin: 0 0; }
  .mark { position: absolute; border: 0 solid #1d1b18; }
  .mark.h { width: 0.15in; height: 0; border-top-width: 0.5pt; }
  .mark.v { width: 0; height: 0.15in; border-left-width: 0.5pt; }
  .mark.h.l { right: calc(100% + 0.06in); }
  .mark.h.r { left: calc(100% + 0.06in); }
  .mark.h.t { top: 0; }
  .mark.h.b { top: 100%; }
  .mark.v.t { bottom: calc(100% + 0.06in); }
  .mark.v.b { top: calc(100% + 0.06in); }
  .mark.v.l { left: 0; }
  .mark.v.r { left: 100%; }
  @media print {
    html, body { background: none; padding: 0; }
    .help { display: none; }
    .page { margin: 0; box-shadow: none; break-after: page; }
  }
"""
