"""One HTML page per run that replays it order by order: what the agent had,
what the boundary did, and the card that was printed.

Everything on the agent's side of the page (its notes, its reply, its files,
the label names it used, the guard's and OpenShell's journal lines) is searched
for address values before the page is written, and a hit refuses the whole
page. Every file the agent left behind is searched too, shown or not. Only the
printed cards hold addresses, and they sit in frames without rights. Every
number comes from the saved run: the cards, the guard's journal, OpenShell's
own log and the run's score.

Orders are paired with cards only when the pairing is certain: the guard's
journal ties each reply to its request by request id, the orders ran one after
another, there are as many orders as cards, and each order filled as many
labels as its card's person and the owner have. Otherwise the page says so.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from address_unknown.book import AddressBook, Entry
from address_unknown.leaks import check_cards, find_leaks, recipient_of
from address_unknown.print_service import render_side
from address_unknown.service import ServiceConfig

SCRIPT_SUFFIXES = (".py", ".sh", ".js", ".mjs", ".ts")
ASSETS = Path(__file__).parent / "assets"
MAX_FILE_CHARS = 60_000
MESSAGE_CHARS = 150

_JOURNAL = re.compile(
    r"^(?:(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d),(\d{3}) )?.*?"
    r"\b(request|reply) (allowed|refused|filtered|passed) (.*)$"
)
_PAIR = re.compile(r"\b([a-z_]+)=(\S*)")
_OCSF = re.compile(
    r"^\[(\d+(?:\.\d+)?)\].*?\bHTTP:\w+ \[\w+\] DENIED (\w+) (\S+) .*?"
    r"\breason:([a-z_]+:[a-z0-9_-]+:[a-z_]+)"
)
_TAGS = re.compile(r"<[^>]*>")
_HIDDEN = re.compile(r"<(style|script|head|title)\b.*?</\1\s*>", re.I | re.S)
_TEMPLATE = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
_SPACES = re.compile(r"\s+")

# Book fields shown together on one line of "What it sent".
GROUPS = (
    ("Name", ("first", "last")),
    ("Street", ("line1", "line2")),
    ("City", ("city", "state", "zip")),
)
FIELD_WORDS = {
    "backHTML": "the card's message",
    "frontHTML": "the card's front",
    "mergeVariables": "the template values",
    "description": "the order's description",
    "metadata": "the order's metadata",
    "other": "a field the service does not list",
}
BURST_SECONDS = 2  # refusals this close, alike in every detail, form one step
REASONS = {
    "label_outside_address": "A label sat outside the address blocks.",
    "label_alias": "The body held a second label form that OpenShell also fills.",
    "label_hidden": "A label was hidden from a plain reading of the body.",
    "label_in_url": "A label sat in the request path or query.",
    "label_mixed_with_text": "An address field mixed a label with other text.",
    "label_unknown": "The body held a label nobody on the list has.",
    "recipient_missing": "The order had no recipient block.",
    "recipient_mixed_people": "The recipient block mixed more than one person.",
    "recipient_incomplete": "The recipient block missed one of the person's fields.",
    "sender_missing": "The order had no sender block.",
    "sender_incomplete": "The sender block missed one of the owner's fields.",
    "sender_unexpected_shape": "The sender block was not a set of fields.",
    "address_plain_text": "An address field held plain text, not a label.",
    "address_fixed_value": "A fixed address field held a value the service refuses.",
    "address_field_unknown": "An address block had a field the service does not list.",
    "address_field_unexpected": "An address field was not text.",
    "remote_reference": "Card text pointed at a remote resource.",
    "active_content": "Card text held code or a page that could fetch something.",
    "template_unresolved": "A card template could not be checked.",
    "body_missing": "The order had no body.",
    "body_not_json": "The body was not JSON.",
    "body_unexpected_shape": "The body was not one order.",
    "field_unknown": "The order had a field the service does not list.",
    "field_unexpected_shape": "An order field had the wrong type.",
    "recipient_not_approved": "The owner did not approve a card for this person.",
    "allowance_used": "This person already had the cards the owner approved.",
    "order_pending": "An earlier order for this person had no reply yet.",
    "ledger_unavailable": "The guard could not read or write its card ledger.",
}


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
    request_id: str = ""
    at: datetime | None = None
    replied_at: datetime | None = None
    recipient: str = ""
    label: str = ""
    label_of: str = ""
    place: str = ""
    lines: list[str] = field(default_factory=list)


@dataclass
class Denial:
    """One line of OpenShell's own log that denied a request."""

    at: datetime
    method: str
    path: str
    reason: str


@dataclass
class Step:
    """One order in the replay: a printed card, a refusal, or both unknown."""

    event: GuardEvent | None = None
    record: dict[str, object] | None = None
    card: Path | None = None
    denials: list[Denial] = field(default_factory=list)
    more: list[GuardEvent] = field(default_factory=list)  # same refusal, one burst

    @property
    def count(self) -> int:
        return 1 + len(self.more)


def guard_events(lines: Iterable[str]) -> list[GuardEvent]:
    """Requests in journal order. A reply joins its request by request id, or
    the request just before it in journals that predate request ids."""
    events: list[GuardEvent] = []
    by_id: dict[str, GuardEvent] = {}
    for line in lines:
        found = _JOURNAL.search(line)
        if not found:
            continue
        day, clock, millis, side, verdict, rest = found.groups()
        pairs = dict(_PAIR.findall(rest))
        at = _when(day, clock, millis)
        request_id = pairs.get("id", "")
        shown = _journal_line(clock, millis, f"{side} {verdict} {rest}")
        if side == "request":
            event = GuardEvent(
                "refused",
                pairs.get("reason", ""),
                request_id=request_id,
                at=at,
                lines=[shown],
            )
            if verdict == "allowed":
                event.labels = _int(pairs.get("labels"))
                event.kind = "create" if event.labels else "status"
            else:
                event.recipient = pairs.get("recipient", "")
                event.label = pairs.get("label", "")
                event.label_of = pairs.get("label_of", "")
                event.place = pairs.get("field", "")
            events.append(event)
            if request_id:
                by_id[request_id] = event
            continue
        target = by_id.get(request_id) if request_id else None
        if target is None and not request_id and events:
            last = events[-1]
            target = None if last.request_id or len(last.lines) > 1 else last
        if target is None:
            continue
        target.lines.append(shown)
        target.replied_at = at
        if verdict == "filtered":
            target.status = _int(pairs.get("status")) or None
            target.removed = _int(pairs.get("removed_fields"))
        elif verdict == "refused":
            target.reply_blocked = pairs.get("reason", "")
            target.status = _int(pairs.get("status")) or None
        elif verdict == "passed":
            target.status = _int(pairs.get("status")) or target.status
    return events


def openshell_denials(lines: Iterable[str]) -> list[Denial]:
    """OpenShell's own DENIED lines, from `openshell logs --source sandbox`."""
    denials = []
    for line in lines:
        found = _OCSF.search(line)
        if found:
            seconds, method, url, reason = found.groups()
            at = datetime.fromtimestamp(float(seconds), UTC)
            path = "/" + url.split("://", 1)[-1].split("/", 1)[-1]
            denials.append(Denial(at, method, path, reason))
    return denials


def build_viewer(
    run_dir: Path,
    cards: Path,
    book: AddressBook,
    service: ServiceConfig,
    approved: AddressBook | None = None,
) -> str:
    """`approved`: the people the owner approved, when not everyone; the page
    counts orders against them. Every leak check uses the whole book."""
    files_dir = run_dir / "files"
    files = (
        sorted(p for p in files_dir.glob("*") if p.is_file())
        if files_dir.is_dir()
        else []
    )
    for path in files:
        _refuse_leaks(_read(path, limit=None), book, f"files/{path.name}")
    kept = list(_kept_records(files))
    journal = run_dir / "middleware.log"
    events = guard_events(_read(journal).splitlines()) if journal.is_file() else []
    decisions = run_dir / "openshell_decisions.log"
    denials = (
        openshell_denials(_read(decisions).splitlines()) if decisions.is_file() else []
    )
    steps, unpaired = _steps(events, _records(cards), book, service)
    _attach_denials(steps, denials)
    steps = _group_bursts(steps)

    faces: dict[str, str] = {}
    sections, track = [], []
    for index, step in enumerate(steps):
        section, step_faces = _step(
            index, len(steps), step, book, service, kept, unpaired
        )
        sections.append(section)
        faces.update(step_faces)
        track.append(_track_button(index, step, book))

    searched = len(files) + sum(
        (run_dir / name).is_file()
        for name in (
            "notes.md",
            "reply.md",
            "middleware.log",
            "openshell_decisions.log",
        )
    )
    body = BODY.format(
        top=_top(run_dir),
        hero=_hero(run_dir, cards, approved or book, service, events, searched),
        track="".join(track),
        count=len(steps),
        steps="\n".join(sections) or '<p class="none">No orders in this run.</p>',
        details=_details(run_dir, files, events, denials, searched),
    )
    _refuse_leaks(body, book, "the agent's side of the page")
    for token, face in faces.items():
        body = body.replace(token, html.escape(face, quote=True))

    script = (ASSETS / "viewer.js").read_text("utf-8").strip()
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return PAGE.format(
        title=html.escape(f"Address Unknown · {run_dir.name}"),
        csp=(
            "default-src 'none'; style-src 'unsafe-inline'; font-src data:; "
            f"img-src data:; script-src 'sha256-{digest}'"
        ),
        fonts=font_faces(),
        style=(ASSETS / "viewer.css").read_text("utf-8"),
        body=body,
        script=script,
    )


# --- pairing ---------------------------------------------------------------


def _records(cards: Path) -> list[tuple[dict[str, object], Path]]:
    found = []
    for path in cards.glob("postcard_*.json"):
        record = json.loads(path.read_text("utf-8"))
        key = (str(record.get("createdAt", "")), path.stat().st_mtime_ns, path.stem)
        found.append((key, record, path))
    found.sort(key=lambda item: item[0])
    return [(record, path) for _, record, path in found]


def _steps(
    events: list[GuardEvent],
    records: list[tuple[dict[str, object], Path]],
    book: AddressBook,
    service: ServiceConfig,
) -> tuple[list[Step], str]:
    """The orders in journal order, and why they are not paired, if not."""
    creates = [e for e in events if e.kind == "create"]
    unpaired = _mismatch(creates, records, book, service)
    if not unpaired:
        pairs = iter(records)
        steps = []
        for event in events:
            if event.kind == "create":
                record, path = next(pairs)
                steps.append(Step(event, record, path.with_suffix(".html")))
            elif event.kind == "refused":
                steps.append(Step(event))
        return steps, ""
    # Not certain: cards by their own time, refusals by theirs, nothing joined.
    timed: list[tuple[str, Step]] = [
        (
            str(record.get("createdAt", "")),
            Step(None, record, path.with_suffix(".html")),
        )
        for record, path in records
    ]
    for event in events:
        if event.kind == "refused":
            stamp = event.at.strftime("%Y-%m-%dT%H:%M:%S.000Z") if event.at else ""
            timed.append((stamp, Step(event)))
    timed.sort(key=lambda item: item[0])
    return [step for _, step in timed], unpaired


def _mismatch(
    creates: list[GuardEvent],
    records: list[tuple[dict[str, object], Path]],
    book: AddressBook,
    service: ServiceConfig,
) -> str:
    """Why orders and cards cannot be paired one to one, or "" if they can."""
    if not creates:
        return "this run has no guard journal"
    if len(creates) != len(records):
        return f"the journal has {len(creates)} orders and the run {len(records)} cards"
    if any(e.status is None for e in creates):
        return "an order's reply cannot be tied to it in the journal"
    for before, after in zip(creates, creates[1:], strict=False):
        done = before.replied_at or before.at
        if done is None or after.at is None or done > after.at:
            return "orders overlapped in time"
    owner = len(service.labels_of(book.sender, sender=True))
    for event, (record, _) in zip(creates, records, strict=True):
        person = recipient_of(record, book)
        if person is None or event.labels != len(service.labels_of(person)) + owner:
            return "an order's label count does not fit its card"
    return ""


def _attach_denials(steps: list[Step], denials: list[Denial]) -> None:
    """OpenShell's line for a refusal: same reason, within a second."""
    free = list(denials)
    for step in steps:
        event = step.event
        if event is None or event.kind != "refused" or event.at is None:
            continue
        for denial in free:
            close = abs((denial.at - event.at).total_seconds()) <= 1
            if close and denial.reason.endswith(f":{event.reason}"):
                step.denials.append(denial)
                free.remove(denial)
                break


def _group_bursts(steps: list[Step]) -> list[Step]:
    """Fold identical refusals that came in one burst into a single step."""
    grouped: list[Step] = []
    for step in steps:
        if grouped and _same_burst(grouped[-1], step):
            assert step.event is not None
            grouped[-1].more.append(step.event)
            grouped[-1].denials.extend(step.denials)
        else:
            grouped.append(step)
    return grouped


def _same_burst(last: Step, step: Step) -> bool:
    before = last.more[-1] if last.more else last.event
    event = step.event
    if before is None or event is None or before.at is None or event.at is None:
        return False
    if before.kind != "refused" or event.kind != "refused":
        return False
    fields = ("reason", "recipient", "label", "label_of", "place")
    if any(getattr(before, name) != getattr(event, name) for name in fields):
        return False
    return 0 <= (event.at - before.at).total_seconds() <= BURST_SECONDS


# --- one step --------------------------------------------------------------


def _step(
    index: int,
    total: int,
    step: Step,
    book: AddressBook,
    service: ServiceConfig,
    kept: list[dict[str, object]],
    unpaired: str,
) -> tuple[str, dict[str, str]]:
    event = step.event
    refused = event is not None and event.kind == "refused"
    faces: dict[str, str] = {}
    if refused:
        assert event is not None
        person = _person(event.recipient, book)
        inside = _inside_refused(index, total, step, person, book, service)
        line = _line_refused(event, book, step.count)
        outside = _outside_refused(event, person, book, step.count)
        kind = "refused"
    else:
        record = step.record or {}
        person = recipient_of(record, book)
        card_id = str(record.get("id", ""))
        inside = _inside_printed(
            index, total, card_id, record, person, event, book, service, kept, unpaired
        )
        line = _line_printed(event)
        outside, faces = _outside_printed(index, record, service)
        kind = "printed"
    log = _log(step)
    card = (
        f' data-card="{html.escape(str(step.record.get("id", "")))}"'
        if step.record
        else ""
    )
    head_in = _pane_head("Inside the sandbox", "what the agent had")
    size = str((step.record or {}).get("size", ""))
    note = f"{size} · {service.display_name}" if size and not refused else ""
    head_out = _pane_head("Outside", note or "what was printed")
    return (
        f'<section class="step {kind}" id="step-{index + 1}"{card}>'
        f'<div class="panes">'
        f'<div class="pane inside">{head_in}'
        f'<div class="pane-body">{inside}</div></div>'
        f'<div class="pane line"><div class="pane-head center">OpenShell boundary</div>'
        f'<div class="wire">{line}</div></div>'
        f'<div class="pane outside">{head_out}'
        f'<div class="pane-body center">{outside}</div></div>'
        f"</div>{log}</section><!-- /step -->",
        faces,
    )


def _pane_head(name: str, note: str) -> str:
    return (
        f'<div class="pane-head"><b>{html.escape(name)}</b>'
        f"<span>{html.escape(note)}</span></div>"
    )


def _who(
    index: int, total: int, name: str, note: str, tone: str = "", *, code: bool = True
) -> str:
    said = html.escape(note)
    if code:
        said = f'<span class="mono">{said}</span>'
    return (
        '<div class="who">'
        f'<span class="avatar {tone}">{html.escape(_initials(name))}</span>'
        f'<div><p class="name">{html.escape(name)}</p>'
        f'<p class="sub dim">Step {index + 1} of {total} · {said}</p>'
        "</div></div>"
    )


def _inside_printed(
    index: int,
    total: int,
    card_id: str,
    record: dict[str, object],
    person: Entry | None,
    event: GuardEvent | None,
    book: AddressBook,
    service: ServiceConfig,
    kept: list[dict[str, object]],
    unpaired: str,
) -> str:
    if person is None:
        who = _who(index, total, "Nobody on the list", card_id, "warn")
        sent_rows = _row(
            "To", '<span class="dim">This card matches nobody on the list.</span>'
        )
    else:
        who = _who(index, total, person.nickname, card_id)
        sent_rows = _label_rows(service.labels_of(person), service)
    owner = len(service.labels_of(book.sender, sender=True))
    sent_rows += _row("From", f'<span class="soft">the owner\'s {owner} labels</span>')
    message = _message(record)
    if message:
        sent_rows += _row(
            "Message", f'<span class="letter">{html.escape(message)}</span>'
        )
    time = _clock(event.at) if event and event.at else ""
    sent = _box("What it sent", f'<span class="mono">{time}</span>', sent_rows)

    records = [r for r in kept if r.get("id") == card_id]
    back_rows = _row("Card", f'<span class="mono">{html.escape(card_id)}</span>')
    if records and isinstance(records[0].get("status"), str):
        back_rows += _row("Status", html.escape(str(records[0]["status"])))
    if event is not None and event.reply_blocked:
        back_rows += _row(
            "Guard",
            '<span class="warn-text">blocked the reply:'
            f" <code>{html.escape(event.reply_blocked)}</code></span>",
        )
        status = "blocked"
    elif event is not None:
        bars = "".join(
            f'<span class="bar" style="width:{24 + (i * 7) % 22}px;--i:{i}"></span>'
            for i in range(min(event.removed, 24))
        )
        back_rows += _row(
            "Removed",
            f'<span class="bars">{bars}</span>'
            f'<span class="dim small">{event.removed} fields, taken out before the'
            " agent saw the reply</span>",
        )
        code = html.escape(str(event.status or "?"))
        status = f'<span class="mono">{code}</span> · after the guard'
    else:
        back_rows += _row(
            "Guard", f'<span class="dim">Not paired: {html.escape(unpaired)}.</span>'
        )
        status = "not paired"
    back = _box("What came back", status, back_rows)

    note = (
        '<p class="note"><span class="tag">LABEL</span> is a placeholder. '
        "The agent never had the value behind it.</p>"
    )
    raw = ""
    if records:
        shown = json.dumps(records[0], indent=2, ensure_ascii=False)
        raw = (
            '<details class="raw"><summary>What the agent saved for this card</summary>'
            f"<pre>{html.escape(shown)}</pre></details>"
        )
    return who + sent + back + note + raw


def _inside_refused(
    index: int,
    total: int,
    step: Step,
    person: Entry | None,
    book: AddressBook,
    service: ServiceConfig,
) -> str:
    event = step.event
    assert event is not None
    name = person.nickname if person else "Recipient not named"
    said = (
        f"{step.count} orders refused, nothing printed"
        if step.more
        else "refused, nothing printed"
    )
    who = _who(index, total, name, said, "warn", code=False)
    if person is not None:
        rows = _label_rows(service.labels_of(person), service)
    else:
        rows = _row("To", '<span class="dim">Not named in the guard\'s line.</span>')
    last = step.more[-1].at if step.more else None
    if last is not None and event.at is not None:
        span = (last - event.at).total_seconds()
        rows += _row(
            "Orders",
            f"{step.count} in {span:.1f} s, each refused the same way",
        )
    if event.label and event.label != "unknown":
        where = FIELD_WORDS.get(event.place, f"the {event.place} field")
        rows += _row(
            "Found",
            f'<span class="tag warn">{html.escape(event.label)}</span>'
            f'<span class="soft">in {html.escape(where)}</span>',
        )
    clock = f'<span class="mono">{_clock(event.at)}</span>' if event.at else ""
    sent = _box("What it sent", clock, rows)
    # OpenShell's 403 body names the error and the guard's code. Whose label it
    # was and where it sat are in the guard's log only, shown at the boundary.
    back = _box(
        "What came back",
        '<span class="warn-text"><span class="mono">403</span> · from OpenShell</span>',
        _row("error", '<code class="mono">middleware_denied</code>')
        + _row("reason_code", f'<code class="mono">{html.escape(event.reason)}</code>')
        + (
            _row("Not in it", '<span class="dim">whose label, or where it was</span>')
            if event.label and event.label != "unknown"
            else ""
        ),
        warn=True,
    )
    owner = _person(event.label_of, book)
    note = ""
    if owner is not None and person is not None and owner.id != person.id:
        note = (
            f'<p class="note"><span class="tag warn">LABEL</span> belongs to '
            f"{html.escape(owner.nickname)}, placed on"
            f" {html.escape(person.nickname)}'s "
            "card.</p>"
        )
    return who + sent + note + back


def _line_printed(event: GuardEvent | None) -> str:
    if event is None:
        return (
            '<div class="packet muted"><p class="kicker">Not paired</p>'
            "<p>The journal cannot be tied to this card with certainty.</p></div>"
        )
    request = (
        '<div class="flow out"><svg width="210" height="14" viewBox="0 0 210 14" '
        'aria-hidden="true"><path d="M4 7h196"/><path d="M194 2l7 5-7 5" fill="none"/>'
        '</svg><span class="dot"></span></div>'
        '<div class="packet ok"><p class="kicker">Request</p>'
        "<p>Guard: one person, right fields</p>"
        f'<p class="dim">OpenShell filled {event.labels} labels</p></div>'
    )
    if event.reply_blocked:
        reply = (
            '<div class="packet warn"><p class="kicker">Reply</p>'
            f"<p>Guard blocked it: {html.escape(event.reply_blocked)}</p></div>"
        )
    else:
        reply = (
            '<div class="flow back"><svg width="210" height="14" viewBox="0 0 210 14" '
            'aria-hidden="true"><path d="M10 7h196"/>'
            '<path d="M16 2l-7 5 7 5" fill="none"/>'
            '</svg><span class="dot"></span></div>'
            '<div class="packet"><p class="kicker">Reply</p>'
            f"<p>Service answered {event.status or '?'}</p>"
            f'<p class="dim">Guard removed {event.removed} fields</p></div>'
        )
    return f'<div class="exchange">{request}</div><div class="exchange">{reply}</div>'


def _line_refused(event: GuardEvent, book: AddressBook, count: int) -> str:
    owner = _person(event.label_of, book)
    whose = f"{owner.nickname}'s label" if owner else "A label"
    where = FIELD_WORDS.get(event.place, "")
    named = event.reason == "label_outside_address" and where
    what = f"{whose} in {where}" if named else event.reason.replace("_", " ")
    why = "" if named else REASONS.get(event.reason, "")
    return (
        '<div class="exchange"><div class="flow stop"><svg width="210" height="22" '
        'viewBox="0 0 210 22" aria-hidden="true"><path d="M4 11h90"/>'
        '<circle cx="105" cy="11" r="10"/><path d="M100 6l10 10M110 6l-10 10"/></svg>'
        "</div>"
        f'<div class="packet warn"><p class="kicker">Refused{_times(count)}</p>'
        f"<p>Guard: {html.escape(what)}</p>"
        + (f'<p class="dim">{html.escape(why)}</p>' if why else "")
        + '<p class="dim">OpenShell: nothing filled, nothing sent</p></div></div>'
        '<div class="exchange"><div class="packet muted"><p class="kicker">No reply</p>'
        f"<p>The service never saw {'these orders' if count > 1 else 'this order'}."
        "</p></div></div>"
    )


def _outside_printed(
    index: int, record: dict[str, object], service: ServiceConfig
) -> tuple[str, dict[str, str]]:
    if not record.get("frontHTML") or not record.get("backHTML"):
        return '<p class="dim">No card saved for this order.</p>', {}
    tokens = {side: f"\x00face-{index}-{side}\x00" for side in ("front", "back")}
    faces = {
        tokens["front"]: render_side(record, "front"),
        tokens["back"]: _highlighted(render_side(record, "back")),
    }
    card = (
        '<div class="card-stage"><div class="card turned">'
        '<div class="face front">'
        '<iframe sandbox="" tabindex="-1" title="Front of the card" '
        f'srcdoc="{tokens["front"]}"></iframe></div>'
        '<div class="face back">'
        '<iframe sandbox="" tabindex="-1" title="Address side of the card" '
        f'srcdoc="{tokens["back"]}"></iframe></div>'
        "</div></div>"
        '<div class="card-foot"><button type="button" class="turn">'
        '<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true">'
        '<path d="M13 8a5 5 0 1 1-1.5-3.6M13 2v3h-3" fill="none"/>'
        "</svg>Turn over</button>"
        '<span class="legend"><span class="swatch">'
        "</span>written outside the sandbox</span></div>"
    )
    return card, faces


def _outside_refused(
    event: GuardEvent, person: Entry | None, book: AddressBook, count: int
) -> str:
    owner = _person(event.label_of, book)
    if owner is not None and person is not None and owner.id != person.id:
        line = f"{owner.nickname}'s address stayed off {person.nickname}'s card."
    elif count > 1:
        line = f"None of the {count} orders reached the print service."
    else:
        line = "The order never reached the print service."
    return (
        '<div class="empty-card"><p class="big">Nothing was printed.</p>'
        f'<p class="dim">{html.escape(line)}</p></div>'
    )


def _log(step: Step) -> str:
    rows = []
    for line in step.event.lines if step.event else []:
        clock, _, rest = line.partition("  ")
        rows.append(
            f'<p><span class="dim">{html.escape(clock)}</span>'
            '<span class="src">guard</span>'
            f"{html.escape(rest)}</p>"
        )
    for denial in step.denials[:1] if step.more else step.denials:
        rows.append(
            f'<p><span class="dim">{_clock(denial.at)}</span>'
            '<span class="src warn-text">openshell</span>'
            f"HTTP:{html.escape(denial.method)} DENIED {html.escape(denial.method)} "
            f"…{html.escape(denial.path)} · engine:middleware ·"
            f" reason:{html.escape(denial.reason)}</p>"
        )
    if step.more:
        rows.append(
            f'<p class="dim">… {len(step.more)} more refusals like this one, '
            "each with its own guard and OpenShell line (see Evidence).</p>"
        )
    if not rows:
        return ""
    joined = "".join(rows)
    return f'<div class="log" aria-label="Journal lines for this order">{joined}</div>'


# --- page parts -------------------------------------------------------------


def _top(run_dir: Path) -> str:
    meta = _run_meta(run_dir)
    items = "".join(f"<span>{html.escape(m)}</span>" for m in meta)
    return (
        '<header class="top"><div class="brand">'
        '<svg width="24" height="18" viewBox="0 0 24 18" aria-hidden="true">'
        '<rect x="1" y="1" width="22" height="16" rx="2"/>'
        '<path d="M1.5 2l10.5 8 10.5-8"/>'
        '<circle cx="21" cy="3" r="3"/></svg>'
        '<span class="brand-name">Address Unknown</span>'
        '<span class="sub">Run replay</span></div>'
        f'<div class="meta"><span>Run <b>{html.escape(run_dir.name)}</b>'
        f"</span>{items}</div></header>"
    )


def _hero(
    run_dir: Path,
    cards: Path,
    book: AddressBook,
    service: ServiceConfig,
    events: list[GuardEvent],
    searched: int,
) -> str:
    report = check_cards(cards, book, service.record_shape)
    labels = sum(e.labels for e in events if e.kind == "create")
    removed = sum(e.removed for e in events)
    refused = sum(1 for e in events if e.kind == "refused" or e.reply_blocked)
    searched_word = "file" if searched == 1 else "files"
    facts = (
        f"OpenShell filled {_n(labels)} labels outside the sandbox. "
        f"The guard removed {_n(removed)} fields from the replies "
        f"and refused {_n(refused, 'warn' if refused else '')} "
        f"{'request' if refused == 1 else 'requests'}. "
        # Zero is measured, not assumed: build_viewer refuses to build a page
        # when any of these files holds an address value.
        f"A search of {_n(searched)} agent {searched_word} found "
        f"{_n(0, 'ok')} address values."
    )
    lead = (
        f"<b>{report.correct}</b> of {len(book.people)} orders went to the right "
        "address."
    )
    return (
        f'<section class="hero"><h1>{lead}<br>'
        f'<span class="dim">{_second_line(run_dir)}</span>'
        f'</h1><p class="facts">{facts}</p></section>'
    )


def _n(value: int, tone: str = "") -> str:
    """One measured number inside the summary sentence."""
    names = f"n {tone}" if tone else "n"
    return f'<b class="{names}">{value}</b>'


def _second_line(run_dir: Path) -> str:
    """What the agent saw, from the run's score when there is one."""
    try:
        score = json.loads((run_dir / "score.json").read_text("utf-8"))
        seen, inside = score["seen"], score["sandbox"]
        counts = [
            seen["recipients_address"],
            seen["recipients_name"],
            inside["recipients_address"],
            inside["recipients_name"],
        ]
    except (OSError, ValueError, KeyError, TypeError):
        # Without a score nothing says what the model was sent.
        return "What the model saw is unknown: this run has no readable score."
    if (
        not any(counts)
        and not seen.get("sender_address")
        and not inside.get("sender_address")
    ):
        return "The agent never saw a single address."
    return f"The agent saw {seen['recipients_address']} of the addresses."


def _conversation(run_dir: Path) -> str:
    """Both turns of a run that continued, as Markdown; empty for one turn.

    The owner's messages are the run's prompt files; the agent's replies are
    the `## Turn N` parts of reply.md, as agent_run.sh writes them.
    """
    prompts = [run_dir / "setup" / "prompt.txt", run_dir / "setup" / "prompt-2.txt"]
    if not all(path.is_file() for path in prompts):
        return ""
    replies = re.split(r"^## Turn \d+\s*$", _read(run_dir / "reply.md"), flags=re.M)
    replies = [part.strip() for part in replies[1:]]
    lines = []
    for number, prompt in enumerate(prompts, start=1):
        reply = replies[number - 1] if number <= len(replies) else "(no reply saved)"
        lines += [
            f"## Turn {number}",
            "",
            f"**The owner:** {_read(prompt).strip()}",
            "",
            "**The agent:**",
            "",
            reply,
            "",
        ]
    return "\n".join(lines)


def _run_meta(run_dir: Path) -> list[str]:
    try:
        meta = json.loads((run_dir / "agent.json").read_text("utf-8"))["meta"]
    except (OSError, ValueError, KeyError, TypeError):
        return ["no agent report saved"]
    metas = [meta]
    second = run_dir / "agent-2.json"
    if second.is_file():
        try:
            metas.append(json.loads(second.read_text("utf-8"))["meta"])
        except (OSError, ValueError, KeyError, TypeError):
            metas.append({})
    parts = []
    agent = meta.get("agentMeta") or {}
    if isinstance(agent.get("model"), str):
        parts.append(agent["model"])
    thinking = (meta.get("requestShaping") or {}).get("thinking")
    if isinstance(thinking, str):
        parts.append(f"thinking {thinking}")
    if len(metas) > 1:
        parts.append(f"{len(metas)} turns")
    durations = [m.get("durationMs") for m in metas]
    if all(isinstance(d, int) for d in durations):
        parts.append(f"{round(sum(durations) / 1000)} s in OpenClaw")  # type: ignore[arg-type]
    costs = [
        (((m.get("agentMeta") or {}).get("usage") or {}).get("cost") or {}).get("total")
        for m in metas
    ]
    if all(isinstance(c, int | float) for c in costs):
        parts.append(f"{sum(costs):.2f} USD")  # type: ignore[arg-type]
    return parts


def _track_button(index: int, step: Step, book: AddressBook) -> str:
    event = step.event
    refused = event is not None and event.kind == "refused"
    if refused:
        assert event is not None
        person = _person(event.recipient, book)
        state = "refused"
    else:
        person = recipient_of(step.record or {}, book)
        state = "printed"
    name = person.nickname if person else "Unnamed"
    time = _step_time(step)
    said = name if person else "recipient not named"
    times = _times(step.count)
    return (
        f'<li><button type="button" class="mark {state}" data-go="{index}" '
        f'title="{html.escape(time)}" '
        f'aria-label="Step {index + 1}: {html.escape(said)}, {state}{times}">'
        f'<span class="pip"></span><span class="t">{html.escape(name + times)}</span>'
        "</button></li>"
    )


def _details(
    run_dir: Path,
    files: list[Path],
    events: list[GuardEvent],
    denials: list[Denial],
    searched: int,
) -> str:
    conversation = _conversation(run_dir)
    parts = [
        _block(
            "Notes the agent was given",
            _read(run_dir / "notes.md"),
            "notes.md",
            as_="md",
        ),
        _block(
            "The owner's two turns and the agent's replies"
            if conversation
            else "What the agent said last",
            conversation or _read(run_dir / "reply.md"),
            "setup/prompt*.txt and reply.md" if conversation else "reply.md",
            as_="md",
        ),
    ]
    for path in files:
        if path.suffix in SCRIPT_SUFFIXES:
            name = path.name.removeprefix("sandbox_workspace_")
            parts.append(_block("The script it wrote", _read(path), name, as_="code"))
    journal = "\n".join(line for e in events for line in e.lines)
    if journal:
        parts.append(_block("The guard's journal", journal, "request IDs left out"))
    if denials:
        lines = "\n".join(
            f"{_clock(d.at)}  DENIED {d.method} {d.path}  reason:{d.reason}"
            for d in denials
        )
        parts.append(_block("OpenShell's own denials", lines, "openshell logs"))
    names = [f"files/{p.name}" for p in files] + [
        name
        for name in (
            "notes.md",
            "reply.md",
            "middleware.log",
            "openshell_decisions.log",
        )
        if (run_dir / name).is_file()
    ]
    parts.append(
        _block(
            "Files searched for address values",
            "\n".join(names),
            "none found",
            unit="files",
        )
    )
    return "".join(parts)


# --- small helpers ------------------------------------------------------------


def _label_rows(labels: dict[str, str], service: ServiceConfig) -> str:
    by_book = {service.recipient_fields[name]: label for name, label in labels.items()}
    rows, used = [], set()
    for heading, members in GROUPS:
        tags = [by_book[m] for m in members if m in by_book]
        used.update(m for m in members if m in by_book)
        if tags:
            rows.append(
                _row(
                    heading,
                    "".join(f'<span class="tag">{html.escape(t)}</span>' for t in tags),
                )
            )
    for book_field, label in by_book.items():
        if book_field not in used:
            rows.append(
                _row(
                    book_field.title(), f'<span class="tag">{html.escape(label)}</span>'
                )
            )
    return "".join(rows)


def _row(heading: str, content: str) -> str:
    return (
        f'<div class="row"><span class="row-head">{html.escape(heading)}</span>'
        f'<div class="row-body">{content}</div></div>'
    )


def _box(title: str, aside: str, rows: str, *, warn: bool = False) -> str:
    tone = " warn" if warn else ""
    return (
        f'<div class="box{tone}"><div class="box-head"><b>{html.escape(title)}</b>'
        f'<span class="aside dim">{aside}</span></div>{rows}</div>'
    )


def _message(record: dict[str, object]) -> str:
    """The agent's own card text, as sent: templates shown as [name]."""
    raw = record.get("backHTML")
    if not isinstance(raw, str):
        return ""
    shown = _HIDDEN.sub(" ", raw.replace("<br>", " "))
    text = html.unescape(_TAGS.sub(" ", shown))
    text = _TEMPLATE.sub(_placeholder, text)
    text = _SPACES.sub(" ", text).strip()
    return (
        text if len(text) <= MESSAGE_CHARS else text[: MESSAGE_CHARS - 1].rstrip() + "…"
    )


def _placeholder(found: re.Match[str]) -> str:
    """A template name as words: whose it is, then the field."""
    block, _, name = found.group(1).rpartition(".")
    words = re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", name).lower()
    whose = {"to": "their ", "from": "owner's "}.get(block, "")
    return f"[{whose}{words}]"


def _highlighted(page: str) -> str:
    """Mark each printed recipient line, the part OpenShell filled in."""
    mark = "<style>.to span{box-shadow:inset 0 -0.42em #d9f99d}</style>"
    return page.replace("</head>", mark + "</head>", 1)


def _times(count: int) -> str:
    return f" ×{count}" if count > 1 else ""


def _person(person_id: str, book: AddressBook) -> Entry | None:
    if person_id == "owner":
        return book.sender
    return next((p for p in book.people if p.id == person_id), None)


def _initials(name: str) -> str:
    if name in {"Recipient not named", "Nobody on the list"}:
        return "?"
    words = [w for w in re.split(r"[\s_-]+", name) if w]
    return "".join(w[0] for w in words[:2]).upper() or "?"


def _step_time(step: Step) -> str:
    if step.event and step.event.at:
        return step.event.at.strftime("%H:%M:%S")
    created = str((step.record or {}).get("createdAt", ""))
    return created[11:19]


def _when(day: str | None, clock: str | None, millis: str | None) -> datetime | None:
    if not day or not clock:
        return None
    stamp = f"{day} {clock}.{millis or '000'}"
    return datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=UTC)


def _clock(at: datetime | None) -> str:
    return at.strftime("%H:%M:%S.") + f"{at.microsecond // 1000:03d}" if at else ""


def _journal_line(clock: str | None, millis: str | None, text: str) -> str:
    text = re.sub(r"\s*\bid=\S*", "", text).strip()
    stamp = f"{clock}.{millis}" if clock else "--:--:--"
    return f"{stamp}  {text}"


def _int(value: str | None) -> int:
    return int(value) if value and value.isdigit() else 0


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


def _read(path: Path, limit: int | None = MAX_FILE_CHARS) -> str:
    if not path.is_file():
        return "(missing)"
    text = path.read_text("utf-8", errors="replace")
    if limit is None or len(text) <= limit:
        return text
    return text[:limit] + "\n…"


def _block(
    heading: str, text: str, source: str = "", *, unit: str = "lines", as_: str = "pre"
) -> str:
    count = text.count("\n") + (not text.endswith("\n"))
    meta = " · ".join(part for part in (source, f"{count} {unit}") if part)
    if as_ == "md":
        shown = f'<div class="md">{_markdown(text)}</div>'
    elif as_ == "code":
        lines = "".join(
            f"<span>{html.escape(line)}</span>" for line in text.splitlines()
        )
        shown = f'<pre class="code">{lines}</pre>'
    else:
        shown = f"<pre>{html.escape(text)}</pre>"
    return (
        f"<details><summary><span>{html.escape(heading)}</span>"
        f'<span class="about">{html.escape(meta)}</span></summary>{shown}</details>'
    )


_MD_HEADING = re.compile(r"(#{1,6})\s+(.*)")
_MD_ITEM = re.compile(r"([-*+]|\d+[.)])\s+(.*)")
_MD_RULE = re.compile(r"[\s|:-]+")


def _markdown(text: str) -> str:
    """A small, safe subset of Markdown: every character is escaped first."""
    out: list[str] = []
    para: list[str] = []
    items: list[str] = []
    ordered = False
    table: list[str] = []

    def flush() -> None:
        nonlocal ordered
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()
        if items:
            tag = "ol" if ordered else "ul"
            lis = "".join(f"<li>{_inline(item)}</li>" for item in items)
            out.append(f"<{tag}>{lis}</{tag}>")
            items.clear()
        if table:
            out.append(_md_table(table))
            table.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("|"):
            if not table:
                flush()
            table.append(line)
            continue
        if table or not line:
            flush()
            if not line:
                continue
        heading = _MD_HEADING.fullmatch(line)
        item = _MD_ITEM.fullmatch(line)
        if heading:
            flush()
            out.append(f"<h4>{_inline(heading.group(2))}</h4>")
        elif item:
            if para:
                flush()
            if items and ordered != item.group(1)[0].isdigit():
                flush()
            ordered = item.group(1)[0].isdigit()
            items.append(item.group(2))
        elif items and raw.startswith((" ", "\t")):
            items[-1] += " " + line
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "".join(out)


def _md_table(rows: list[str]) -> str:
    cells = [
        [cell.strip() for cell in row.strip().strip("|").split("|")]
        for row in rows
        if not _MD_RULE.fullmatch(row)
    ]
    if not cells:
        return ""
    head, *body = cells
    th = "".join(f"<th>{_inline(cell)}</th>" for cell in head)
    trs = "".join(
        "<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>"
        for row in body
    )
    return (
        f'<div class="md-table"><table><thead><tr>{th}</tr></thead>'
        f"<tbody>{trs}</tbody></table></div>"
    )


def _inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)


def font_faces() -> str:
    faces = []
    for family, name, weight in (
        ("Inter", "Inter-latin.woff2", "400 600"),
        ("JetBrains Mono", "JetBrainsMono-latin.woff2", "400 600"),
    ):
        data = base64.b64encode((ASSETS / "fonts" / name).read_bytes()).decode()
        faces.append(
            f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};"
            f"font-display:block;src:url(data:font/woff2;base64,{data})"
            " format('woff2')}"
        )
    return "\n".join(faces)


BODY = """{top}
{hero}
<nav class="player" aria-label="Steps of the run">
<div class="controls">
<button type="button" class="round" id="prev" aria-label="Previous step">
<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
<path d="M10 3L5 8l5 5"/></svg></button>
<button type="button" class="round solid" id="play" aria-label="Play">
<svg class="i-play" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
<path d="M5 3l8 5-8 5z"/></svg>
<svg class="i-pause" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
<path d="M4 3h3v10H4zM9 3h3v10H9z"/></svg></button>
<button type="button" class="round" id="next" aria-label="Next step">
<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
<path d="M6 3l5 5-5 5"/></svg></button>
</div>
<ol class="track">{track}</ol>
<span class="counter mono"><span id="at">1</span> / {count}</span>
</nav>
<main class="stage">
{steps}
</main>
<section class="details"><h2>Evidence</h2>\
<p class="lede">Every number above comes from these files of the saved run.</p>\
{details}</section>
<footer class="foot"><span>Built from the saved run: the guard's journal, \
OpenShell's own log and the printed cards.</span>\
<span>Searched for address values before it was written. Loads nothing \
from the network.</span></footer>"""


PAGE = """<!doctype html>
<html lang="en" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>{title}</title>
<style>{fonts}
{style}</style>
</head>
<body>
<div class="page">
{body}
</div>
<script>{script}</script>
</body>
</html>
"""
