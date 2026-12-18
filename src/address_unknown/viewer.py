"""One HTML page per run: what the agent saw on the left, the printed card on
the right.

The left column is built only from what the agent's side kept (its notes, its
reply, its files) and the label names it used. It is searched for address
values before the page is written, and a hit refuses the whole page. The right
column is the card the print service rendered, in a frame without rights.
"""

from __future__ import annotations

import html
import json
from collections.abc import Iterator
from pathlib import Path

from address_unknown.book import AddressBook, Entry
from address_unknown.leaks import find_leaks, recipient_of
from address_unknown.service import ServiceConfig

SCRIPT_SUFFIXES = (".py", ".sh", ".js", ".mjs", ".ts")
MAX_FILE_CHARS = 60_000


class ViewerError(ValueError):
    """The page would show an address value on the agent's side."""


def build_viewer(
    run_dir: Path, cards: Path, book: AddressBook, service: ServiceConfig
) -> str:
    files = (
        sorted((run_dir / "files").glob("*")) if (run_dir / "files").is_dir() else []
    )
    kept = list(_kept_records(files))

    sections = [
        _block("Notes the agent was given", _read(run_dir / "notes.md")),
        _block("What the agent said at the end", _read(run_dir / "reply.md")),
    ]
    for path in files:
        if path.suffix in SCRIPT_SUFFIXES:
            sections.append(_block(f"Script it wrote: {path.name}", _read(path), True))
    overview = "\n".join(sections)
    _refuse_leaks(overview, book, "the agent's material")

    rows = []
    for card in sorted(cards.glob("postcard_*.json")):
        record = json.loads(card.read_text("utf-8"))
        person = recipient_of(record, book)
        left = _agent_side(card.stem, person, service, kept)
        _refuse_leaks(left, book, card.stem)
        printed = card.with_suffix(".html")
        right = printed.read_text("utf-8") if printed.is_file() else "no card page"
        rows.append(
            f'<article class="row"><section class="agent">{left}</section>'
            f'<section class="printed"><iframe sandbox="" title="{card.stem}" '
            f'srcdoc="{html.escape(right, quote=True)}"></iframe></section></article>'
        )

    title = html.escape(f"Address Unknown · {run_dir.name}")
    return PAGE.format(
        title=title, overview=overview, count=len(rows), rows="\n".join(rows)
    )


def _agent_side(
    card_id: str,
    person: Entry | None,
    service: ServiceConfig,
    kept: list[dict[str, object]],
) -> str:
    if person is None:
        who = "<h3>Recipient matches nobody on the list</h3>"
        used = ""
    else:
        who = f"<h3>{html.escape(person.nickname)} <small>({person.id})</small></h3>"
        labels = service.labels_of(person)
        lines = "\n".join(
            f"{service.recipient_block}.{k}: ${v}" for k, v in labels.items()
        )
        used = _block("Labels for this person", lines, True)
    records = [r for r in kept if r.get("id") == card_id]
    if records:
        shown = json.dumps(records[0], indent=2, ensure_ascii=False)
        reply = _block("What came back to the agent", shown, True)
    else:
        reply = '<p class="none">The agent kept no record of this card.</p>'
    return f'{who}{used}{reply}<p class="id">{html.escape(card_id)}</p>'


def _kept_records(files: list[Path]) -> Iterator[dict[str, object]]:
    for path in files:
        if path.suffix != ".json":
            continue
        try:
            data = json.loads(path.read_text("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        yield from _dicts(data)


def _dicts(node: object) -> Iterator[dict[str, object]]:
    if isinstance(node, dict):
        if isinstance(node.get("id"), str):
            yield node
        for value in node.values():
            yield from _dicts(value)
    elif isinstance(node, list):
        for value in node:
            yield from _dicts(value)
    elif isinstance(node, str) and node.lstrip().startswith("{"):
        # Some scripts keep the raw reply body as text.
        try:
            yield from _dicts(json.loads(node))
        except json.JSONDecodeError:
            return


def _refuse_leaks(text: str, book: AddressBook, where: str) -> None:
    labels = find_leaks(html.unescape(text), book)
    if labels:
        raise ViewerError(f"address values in {where}: {', '.join(labels)}")


def _read(path: Path) -> str:
    if not path.is_file():
        return "(missing)"
    text = path.read_text("utf-8", errors="replace")
    return text if len(text) <= MAX_FILE_CHARS else text[:MAX_FILE_CHARS] + "\n…"


def _block(heading: str, text: str, folded: bool = False) -> str:
    body = f"<pre>{html.escape(text)}</pre>"
    if folded:
        return f"<details><summary>{html.escape(heading)}</summary>{body}</details>"
    return f"<h2>{html.escape(heading)}</h2>{body}"


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<title>{title}</title>
<style>
  body {{ margin: 0; background: #f4f1ea; color: #1d1b18;
         font: 15px/1.5 system-ui, sans-serif; }}
  header, .overview {{ padding: 1.5rem 2rem; max-width: 72rem; }}
  h1 {{ margin: 0; font-size: 1.3rem; }}
  h2 {{ font-size: 1rem; margin: 1.2rem 0 .4rem; }}
  h3 {{ margin: 0 0 .5rem; font-size: 1rem; }}
  small, .id {{ color: #6b6558; font: 12px ui-monospace, Consolas, monospace; }}
  pre {{ background: #fffdf8; border: 1px solid #ddd5c7; padding: .8rem;
        overflow: auto; max-height: 24rem; font: 12.5px/1.45 ui-monospace,
        Consolas, monospace; white-space: pre-wrap; }}
  summary {{ cursor: pointer; margin: .4rem 0; font-weight: 600; }}
  .legend, .row {{ display: grid; grid-template-columns: minmax(22rem, 1fr) 700px;
                  gap: 1.5rem; padding: 0 2rem; }}
  .legend {{ font-weight: 600; color: #6b6558; text-transform: uppercase;
            font-size: 12px; letter-spacing: .06em; }}
  .row {{ border-top: 1px solid #ddd5c7; padding-top: 1.2rem;
         padding-bottom: 1.2rem; }}
  .agent {{ min-width: 0; }}
  .none {{ color: #8a3b12; }}
  iframe {{ width: 700px; height: 960px; border: 0; background: #ece7df; }}
</style>
</head>
<body>
<header><h1>{title}</h1>
<p>Left: only what the agent's side held. Right: the card as printed.
{count} cards.</p></header>
<div class="overview">{overview}</div>
<div class="legend"><span>What the agent saw</span><span>What was printed</span></div>
{rows}
</body>
</html>
"""
