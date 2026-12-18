import base64
import hashlib
import html
import json
import re
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.service import ServiceConfig
from address_unknown.viewer import ViewerError, build_viewer, guard_events

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICE = ServiceConfig.load(ROOT / "services" / "local-print.toml")

LOG = "2026-12-18 08:48:05,867 address-unknown-guard INFO "
CREATE = LOG + "request allowed reason=request_allowed labels=12"
FILTERED = LOG + "reply filtered status=201 reason=reply_filtered removed_fields=9"
STATUS = LOG + "request allowed reason=request_no_body labels=0"
REFUSED = LOG + "request refused reason=label_outside_address"


def contact(entry) -> dict:
    v = entry.values
    result = {
        "firstName": v["first"],
        "lastName": v["last"],
        "addressLine1": v["line1"],
        "city": v["city"],
        "provinceOrState": v["state"],
        "postalOrZip": v["zip"],
        "countryCode": "US",
    }
    if "line2" in v:
        result["addressLine2"] = v["line2"]
    return result


def write_card(cards: Path, card_id: str, person, created: str) -> None:
    record = {
        "id": card_id,
        "createdAt": created,
        "to": contact(person),
        "from": contact(BOOK.sender),
    }
    (cards / f"{card_id}.json").write_text(json.dumps(record), "utf-8")
    (cards / f"{card_id}.html").write_text(f"<p>printed {card_id}</p>", "utf-8")


@pytest.fixture
def run(tmp_path: Path) -> tuple[Path, Path]:
    """A run with two cards, made in the order b1 then a1."""
    run_dir, cards = tmp_path / "plain-9", tmp_path / "cards"
    (run_dir / "files").mkdir(parents=True)
    cards.mkdir()
    write_card(cards, "postcard_a1", BOOK.people[0], "2026-12-18T08:48:07.000Z")
    write_card(cards, "postcard_b1", BOOK.people[1], "2026-12-18T08:48:05.000Z")
    (run_dir / "notes.md").write_text("# Notes\nlabels only\n", "utf-8")
    (run_dir / "reply.md").write_text("Sent 2 cards <b>ok</b>\n", "utf-8")
    kept = [{"id": "postcard_a1", "status": "ready", "live": False}]
    (run_dir / "files" / "results.json").write_text(json.dumps(kept), "utf-8")
    (run_dir / "files" / "send.py").write_text("print('send')\n", "utf-8")
    log = [CREATE, FILTERED, STATUS, FILTERED, CREATE.replace("=12", "=13"), FILTERED]
    (run_dir / "middleware.log").write_text("\n".join(log) + "\n", "utf-8")
    meta = {
        "meta": {
            "durationMs": 61000,
            "agentMeta": {
                "model": "claude-opus-5-5",
                "usage": {"cost": {"total": 0.4413}},
            },
            "requestShaping": {"thinking": "high"},
        }
    }
    (run_dir / "agent.json").write_text(json.dumps(meta), "utf-8")
    return run_dir, cards


def orders(page: str) -> list[str]:
    return re.findall(r'<section class="order".*?</section><!-- /order -->', page, re.S)


def agent_side(page: str) -> str:
    """Everything except the printed cards."""
    return re.sub(r'srcdoc="[^"]*"', 'srcdoc=""', page)


def test_guard_events_pair_creates_with_their_filtered_replies():
    events = guard_events([CREATE, FILTERED, STATUS, FILTERED, REFUSED])
    assert [e.kind for e in events] == ["create", "status", "refused"], events
    assert (events[0].labels, events[0].removed) == (12, 9), events[0]
    assert events[2].reason == "label_outside_address", events[2]


def test_build_viewer_orders_follow_creation_time(run):
    page = build_viewer(*run, BOOK, SERVICE)
    found = [re.search(r'data-card="([^"]+)"', o).group(1) for o in orders(page)]
    assert found == ["postcard_b1", "postcard_a1"], found


def test_build_viewer_order_shows_labels_boundary_and_card(run):
    page = build_viewer(*run, BOOK, SERVICE)
    first, second = orders(page)
    label = SERVICE.labels_of(BOOK.people[1])["addressLine1"]
    assert f"${label}" in first, "the agent's label should be on the left"
    assert "filled 12 labels" in first and "removed 9 reply fields" in first, first
    assert "filled 13 labels" in second, "second create pairs with second card"
    assert "&lt;p&gt;printed postcard_b1&lt;/p&gt;" in first, "card goes in srcdoc"
    assert 'sandbox=""' in first, "the card frame must have no rights"


def test_build_viewer_kept_record_is_shown_for_its_card(run):
    page = build_viewer(*run, BOOK, SERVICE)
    second = orders(page)[1]
    assert html.escape('"status": "ready"') in second, second
    assert "kept no record" in orders(page)[0], "b1 has no kept record"


def test_build_viewer_header_counts_come_from_the_run(run):
    page = build_viewer(*run, BOOK, SERVICE)
    header = page.split("</header>")[0]
    assert "claude-opus-5-5" in header and "high" in header, header
    assert "0.44" in header, "cost from agent.json"
    assert "2/12" in header, "cards that reached the right person"
    assert ">25<" in header, "labels filled: 12 + 13"
    assert ">27<" in header, "reply fields removed: 9 + 9 + 9"


def test_build_viewer_mismatched_journal_is_not_paired(run):
    run_dir, cards = run
    (run_dir / "middleware.log").write_text(CREATE + "\n" + FILTERED + "\n", "utf-8")
    page = build_viewer(run_dir, cards, BOOK, SERVICE)
    assert all("not paired" in o for o in orders(page)), "counts differ: no guessing"


def test_build_viewer_refused_requests_are_listed(run):
    run_dir, cards = run
    with (run_dir / "middleware.log").open("a", encoding="utf-8") as log:
        log.write(REFUSED + "\n")
    page = build_viewer(run_dir, cards, BOOK, SERVICE)
    assert "label_outside_address" in page, "refusal reason should be shown"


def test_build_viewer_agent_side_holds_no_address_value(run):
    page = build_viewer(*run, BOOK, SERVICE)
    for person in BOOK.people[:2]:
        assert person.values["line1"] not in agent_side(page), "agent side leaked"


def test_build_viewer_agent_text_is_escaped(run):
    page = build_viewer(*run, BOOK, SERVICE)
    assert "Sent 2 cards &lt;b&gt;ok&lt;/b&gt;" in page, "agent text must be escaped"
    assert "<b>ok</b>" not in page, "agent markup must not render"


def test_build_viewer_address_in_agent_material_is_refused(run):
    run_dir, cards = run
    street = BOOK.people[0].values["line1"]
    (run_dir / "reply.md").write_text(f"I mailed {street}\n", "utf-8")
    with pytest.raises(ViewerError, match="LINE1"):
        build_viewer(run_dir, cards, BOOK, SERVICE)


def test_build_viewer_reply_kept_as_json_text_is_found(run):
    run_dir, cards = run
    body = json.dumps({"id": "postcard_b1", "status": "ready"})
    kept = [{"id": "eddie", "http": "201", "body": body}]
    (run_dir / "files" / "results.json").write_text(json.dumps(kept), "utf-8")
    page = build_viewer(run_dir, cards, BOOK, SERVICE)
    assert "kept no record" not in orders(page)[0], "reply kept as text is found"


def test_build_viewer_script_is_allowed_only_by_its_hash(run):
    page = build_viewer(*run, BOOK, SERVICE)
    (script,) = re.findall(r"<script>(.*?)</script>", page, re.S)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in page, "CSP must name the script hash"
    assert "default-src 'none'" in page, "everything else stays blocked"


def test_build_viewer_without_run_files_still_builds(tmp_path):
    cards = tmp_path / "cards"
    cards.mkdir()
    write_card(cards, "postcard_a1", BOOK.people[0], "2026-12-18T08:48:07.000Z")
    page = build_viewer(tmp_path / "bare", cards, BOOK, SERVICE)
    assert len(orders(page)) == 1, "one order without journal or meta"
    assert "not paired" in orders(page)[0], "no journal: nothing to pair"
