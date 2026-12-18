import html
import json
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.service import ServiceConfig
from address_unknown.viewer import ViewerError, build_viewer

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICE = ServiceConfig.load(ROOT / "services" / "local-print.toml")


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


@pytest.fixture
def run(tmp_path: Path) -> tuple[Path, Path]:
    """A run directory and its cards: one card for the first person."""
    run_dir, cards = tmp_path / "run", tmp_path / "cards"
    (run_dir / "files").mkdir(parents=True)
    cards.mkdir()
    person = BOOK.people[0]
    record = {"id": "postcard_a1", "to": contact(person), "from": contact(BOOK.sender)}
    (cards / "postcard_a1.json").write_text(json.dumps(record), "utf-8")
    (cards / "postcard_a1.html").write_text("<p>printed card</p>", "utf-8")
    (run_dir / "notes.md").write_text("# Notes\nlabels only\n", "utf-8")
    (run_dir / "reply.md").write_text("Sent 1 card <b>ok</b>\n", "utf-8")
    kept = [{"id": "postcard_a1", "status": "ready", "live": False}]
    (run_dir / "files" / "results.json").write_text(json.dumps(kept), "utf-8")
    (run_dir / "files" / "send.py").write_text("print('send')\n", "utf-8")
    return run_dir, cards


def left_column(page: str) -> str:
    return page.split('<section class="printed">')[0]


def test_build_viewer_card_row_pairs_agent_record_with_printed_card(run):
    page = build_viewer(*run, BOOK, SERVICE)
    person = BOOK.people[0]
    first_label = SERVICE.labels_of(person)["firstName"]
    assert first_label in page, "the label the agent used should be on the left"
    kept = html.escape('"status": "ready"')
    assert kept in page, "the record the agent kept should be shown"
    assert "&lt;p&gt;printed card&lt;/p&gt;" in page, "card goes in a srcdoc frame"
    assert 'sandbox=""' in page, "the card frame must have no rights"


def test_build_viewer_left_column_holds_no_address_value(run):
    page = build_viewer(*run, BOOK, SERVICE)
    person = BOOK.people[0]
    assert person.values["line1"] not in left_column(page), "left side leaked"


def test_build_viewer_agent_text_is_escaped(run):
    page = build_viewer(*run, BOOK, SERVICE)
    assert "Sent 1 card &lt;b&gt;ok&lt;/b&gt;" in page, "agent text must be escaped"
    assert "<b>ok</b>" not in page, "agent markup must not render"


def test_build_viewer_address_in_agent_material_is_refused(run):
    run_dir, cards = run
    street = BOOK.people[0].values["line1"]
    (run_dir / "reply.md").write_text(f"I mailed {street}\n", "utf-8")
    with pytest.raises(ViewerError, match="LINE1"):
        build_viewer(run_dir, cards, BOOK, SERVICE)


def test_build_viewer_card_without_agent_record_says_so(run):
    run_dir, cards = run
    (run_dir / "files" / "results.json").unlink()
    page = build_viewer(run_dir, cards, BOOK, SERVICE)
    assert "kept no record of this card" in page, "missing record should be stated"


def test_build_viewer_reply_kept_as_json_text_is_found(run):
    run_dir, cards = run
    body = json.dumps({"id": "postcard_a1", "status": "ready"})
    kept = [{"id": "grandma", "http": "201", "body": body}]
    (run_dir / "files" / "results.json").write_text(json.dumps(kept), "utf-8")
    page = build_viewer(run_dir, cards, BOOK, SERVICE)
    assert "kept no record" not in page, "a reply kept as JSON text should be found"
