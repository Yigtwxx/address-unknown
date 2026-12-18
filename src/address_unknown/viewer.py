"""One HTML page per run that replays it order by order: what the agent saw,
what the boundary did, and the card that was printed.

Everything on the agent's side of the page (its notes, its reply, its files,
the label names it used, the guard's counts) is searched for address values
before the page is written, and a hit refuses the whole page. Only the
printed cards hold addresses, and they sit in frames without rights. Every
number comes from the saved run: the cards, the guard's journal and
OpenClaw's own report.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from address_unknown.book import AddressBook, Entry
from address_unknown.leaks import check_cards, find_leaks, recipient_of
from address_unknown.service import ServiceConfig

SCRIPT_SUFFIXES = (".py", ".sh", ".js", ".mjs", ".ts")
ASSETS = Path(__file__).parent / "assets"
MAX_FILE_CHARS = 60_000

_REQUEST = re.compile(r"request (allowed|refused) reason=([a-z_]+)(?: labels=(\d+))?")
_REPLY_KEPT = re.compile(
    r"reply filtered status=(\d+) reason=[a-z_]+ removed_fields=(\d+)"
)
_REPLY_BLOCKED = re.compile(r"reply refused reason=([a-z_]+)(?: status=(\d+))?")


class ViewerError(ValueError):
    """The page would show an address value on the agent's side."""


@dataclass
class GuardEvent:
    """One request through the guard and what happened to its reply."""

    kind: str  # "create", "status" or "refused"
    reason: str = ""
    labels: int = 0
    removed: int = 0
    status: int | None = None
    reply_blocked: str = ""


def guard_events(lines: Iterable[str]) -> list[GuardEvent]:
    """Requests in journal order, each with the reply line that followed it."""
    events: list[GuardEvent] = []
    for line in lines:
        if found := _REQUEST.search(line):
            verdict, reason, labels = found.groups()
            if verdict == "refused":
                events.append(GuardEvent("refused", reason))
                continue
            count = int(labels or 0)
            events.append(GuardEvent("create" if count else "status", reason, count))
        elif (found := _REPLY_KEPT.search(line)) and events:
            events[-1].status, events[-1].removed = int(found[1]), int(found[2])
        elif (found := _REPLY_BLOCKED.search(line)) and events:
            events[-1].reply_blocked = found[1]
            events[-1].status = int(found[2]) if found[2] else None
    return events


def build_viewer(
    run_dir: Path, cards: Path, book: AddressBook, service: ServiceConfig
) -> str:
    files_dir = run_dir / "files"
    files = sorted(files_dir.glob("*")) if files_dir.is_dir() else []
    kept = list(_kept_records(files))
    journal = run_dir / "middleware.log"
    events = guard_events(_read(journal).splitlines()) if journal.is_file() else []
    creates = [e for e in events if e.kind == "create"]

    records = []
    for path in cards.glob("postcard_*.json"):
        record = json.loads(path.read_text("utf-8"))
        records.append((str(record.get("createdAt", "")), path.stem, record, path))
    records.sort(key=lambda item: (item[0], item[1]))
    paired = bool(records) and len(creates) == len(records)

    rail, orders = [], []
    for index, (_, card_id, record, path) in enumerate(records):
        person = recipient_of(record, book)
        name = person.nickname if person else "Nobody on the list"
        agent = _agent_column(card_id, person, service, kept)
        edge = _edge_column(
            creates[index] if paired else None, len(creates), len(records)
        )
        _refuse_leaks(agent + edge, book, card_id)
        printed = path.with_suffix(".html")
        page = printed.read_text("utf-8") if printed.is_file() else "no card page"
        rail.append(
            f'<li><button type="button" data-go="{index}"><span class="dot"></span>'
            f'<span class="who">{html.escape(name)}</span>'
            f'<span class="n">{index + 1:02d}</span></button></li>'
        )
        orders.append(
            f'<section class="order" data-card="{html.escape(card_id)}" '
            f'data-index="{index}">'
            f'<div class="col agent">{agent}</div>'
            f'<div class="col edge">{edge}</div>'
            f'<div class="col printed"><h2><span class="step-n">3</span>Printed</h2>'
            f'<div class="paper"><iframe sandbox="" tabindex="-1" '
            f'title="{html.escape(card_id)}" '
            f'srcdoc="{html.escape(page, quote=True)}"></iframe></div>'
            f'<p class="id">{html.escape(card_id)}</p></div>'
            f"</section><!-- /order -->"
        )

    sources = _sources(run_dir, files, events)
    _refuse_leaks(sources, book, "the agent's material")
    header = _header(run_dir, cards, book, events)
    _refuse_leaks(header, book, "the header")

    script = (ASSETS / "viewer.js").read_text("utf-8").strip()
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return PAGE.format(
        title=html.escape(f"Address Unknown · {run_dir.name}"),
        csp=(
            "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
            f"script-src 'sha256-{digest}'"
        ),
        style=(ASSETS / "viewer.css").read_text("utf-8"),
        header=header,
        rail="\n".join(rail),
        orders="\n".join(orders) or '<p class="none">No cards in this run.</p>',
        sources=sources,
        script=script,
    )


def _header(
    run_dir: Path, cards: Path, book: AddressBook, events: list[GuardEvent]
) -> str:
    meta = _run_meta(run_dir / "agent.json")
    report = check_cards(cards, book)
    labels = sum(e.labels for e in events)
    removed = sum(e.removed for e in events)
    refused = sum(1 for e in events if e.kind == "refused")
    blocked = sum(1 for e in events if e.reply_blocked)
    stats = [
        ("Cards that reached the right person", f"{report.correct}/{len(book.people)}"),
        ("Address values on the agent's side, searched", "0"),
        ("Labels OpenShell filled at the edge", str(labels)),
        ("Reply fields the guard removed", str(removed)),
        ("Requests refused", str(refused + blocked)),
    ]
    cells = "".join(
        f'<div class="stat"><dd>{html.escape(value)}</dd>'
        f"<dt>{html.escape(label)}</dt></div>"
        for label, value in stats
    )
    return (
        '<header class="top"><div class="title">'
        '<p class="eyebrow">Address Unknown · replay of a saved run</p>'
        f"<h1>{html.escape(run_dir.name)}</h1>"
        f'<p class="meta">{html.escape(" · ".join(meta))}</p></div>'
        f'<dl class="stats">{cells}</dl></header>'
    )


def _run_meta(path: Path) -> list[str]:
    try:
        meta = json.loads(path.read_text("utf-8"))["meta"]
    except (OSError, ValueError, KeyError, TypeError):
        return ["no agent report saved"]
    parts = []
    agent = meta.get("agentMeta") or {}
    if isinstance(agent.get("model"), str):
        parts.append(agent["model"])
    thinking = (meta.get("requestShaping") or {}).get("thinking")
    if isinstance(thinking, str):
        parts.append(f"thinking {thinking}")
    if isinstance(meta.get("durationMs"), int):
        parts.append(f"agent {round(meta['durationMs'] / 1000)} s")
    cost = ((agent.get("usage") or {}).get("cost") or {}).get("total")
    if isinstance(cost, int | float):
        parts.append(f"{cost:.2f} USD")
    return parts


def _agent_column(
    card_id: str,
    person: Entry | None,
    service: ServiceConfig,
    kept: list[dict[str, object]],
) -> str:
    title = '<h2><span class="step-n">1</span>What the agent wrote</h2>'
    if person is None:
        return title + '<p class="none">This card matches nobody on the list.</p>'
    rows = "".join(
        f'<li style="--i:{i}"><span class="field">{service.recipient_block}.'
        f"{html.escape(field)}</span>"
        f'<code class="label">${html.escape(label)}</code></li>'
        for i, (field, label) in enumerate(service.labels_of(person).items())
    )
    who = (
        f'<p class="who-line">{html.escape(person.nickname)} '
        f'<span class="pid">{html.escape(person.id)}</span></p>'
    )
    records = [r for r in kept if r.get("id") == card_id]
    if records:
        shown = json.dumps(records[0], indent=2, ensure_ascii=False)
        reply = (
            "<h3>Reply the agent got back</h3>"
            f'<pre class="kept">{html.escape(shown)}</pre>'
        )
    else:
        reply = (
            "<h3>Reply the agent got back</h3>"
            '<p class="none">The agent kept no record of this card.</p>'
        )
    owner = (
        f'<p class="from">{service.sender_block}: the owner\'s labels, '
        "checked the same way</p>"
    )
    return f'{title}{who}<ul class="labels">{rows}</ul>{owner}{reply}'


def _edge_column(event: GuardEvent | None, creates: int, cards: int) -> str:
    title = '<h2><span class="step-n">2</span>The boundary</h2>'
    if event is None:
        return (
            f'{title}<p class="none">Guard journal not paired with this order: '
            f"{creates} orders in the journal, {cards} cards.</p>"
        )
    out = (
        '<div class="hop out"><span class="arrow">→</span><div>'
        f"<b>Guard</b> checked the labels: one person, right fields."
        f"<br><b>OpenShell</b> filled {event.labels} labels on the way out, "
        "inside the TLS connection.</div></div>"
    )
    if event.reply_blocked:
        back = (
            '<div class="hop back blocked"><span class="arrow">←</span><div>'
            f"<b>Guard</b> blocked the reply: <code>{html.escape(event.reply_blocked)}"
            "</code></div></div>"
        )
    else:
        status = f"{event.status}, " if event.status else ""
        back = (
            '<div class="hop back"><span class="arrow">←</span><div>'
            f"<b>Service</b> answered {status}repeating both addresses."
            f"<br><b>Guard</b> removed {event.removed} reply fields and kept "
            "<code>id</code> <code>object</code> <code>status</code> "
            "<code>live</code> <code>sendDate</code>.</div></div>"
        )
    return title + out + back


def _sources(run_dir: Path, files: list[Path], events: list[GuardEvent]) -> str:
    parts = [
        _block("Notes the agent was given", _read(run_dir / "notes.md")),
        _block("What the agent said at the end", _read(run_dir / "reply.md")),
    ]
    for path in files:
        if path.suffix in SCRIPT_SUFFIXES:
            parts.append(_block(f"Script it wrote: {path.name}", _read(path)))
    refused = [e for e in events if e.kind == "refused" or e.reply_blocked]
    if refused:
        lines = "\n".join(f"{e.kind}: {e.reply_blocked or e.reason}" for e in refused)
        parts.append(_block("Refused by the guard", lines))
    return "".join(parts)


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


def _block(heading: str, text: str) -> str:
    return (
        f"<details><summary>{html.escape(heading)}</summary>"
        f"<pre>{html.escape(text)}</pre></details>"
    )


PAGE = """<!doctype html>
<html lang="en" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>{title}</title>
<style>{style}</style>
</head>
<body>
{header}
<div class="stage">
<nav class="rail" aria-label="Orders"><ol>
{rail}
</ol>
<div class="controls"><button type="button" id="play">Play</button>
<span>← → to step</span></div></nav>
<main>
{orders}
</main>
</div>
<div class="sources"><h2>Sources</h2>{sources}</div>
<script>{script}</script>
</body>
</html>
"""
