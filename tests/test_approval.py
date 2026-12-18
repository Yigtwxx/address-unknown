import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from address_unknown.approval import (
    Approval,
    ApprovalError,
    read_approval,
    write_approval,
)
from address_unknown.book import AddressBook
from address_unknown.cli import main

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
COUNTED = ROOT / "runs" / "phase-4" / "counted" / "guard-1"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / "services", tmp_path / "services")
    main(["--root", str(tmp_path), "render"])
    return tmp_path


def test_approval_round_trip(root: Path) -> None:
    written = write_approval(root, BOOK, ["eddie", "grandma"], 1)
    assert re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}", written.batch)
    assert written.people == ("grandma", "eddie"), "book order"
    assert read_approval(root) == written


def test_approval_of_everyone(root: Path) -> None:
    written = write_approval(root, BOOK, None, 2)
    assert written.people == tuple(p.id for p in BOOK.people)
    assert written.per_recipient == 2


def test_approval_unknown_person_raises(root: Path) -> None:
    with pytest.raises(ApprovalError):
        write_approval(root, BOOK, ["grandma", "nobody"], 1)
    (root / "approval.toml").write_text(
        'batch = "20261219T100000Z-0123abcd"\npeople = ["nobody"]\nper_recipient = 1\n',
        "utf-8",
    )
    with pytest.raises(ApprovalError):
        read_approval(root)


@pytest.mark.parametrize("limit", [0, -1])
def test_approval_limit_below_one_raises(root: Path, limit: int) -> None:
    with pytest.raises(ApprovalError):
        write_approval(root, BOOK, ["grandma"], limit)


@pytest.mark.parametrize(
    "text",
    [
        "not toml at all [",
        'batch = "x"\npeople = ["grandma"]\nper_recipient = 1\n',
        'batch = "20261219T100000Z-0123abcd"\npeople = []\nper_recipient = 1\n',
        'batch = "20261219T100000Z-0123abcd"\npeople = ["grandma"]\n'
        "per_recipient = true\n",
        'batch = "20261219T100000Z-0123abcd"\npeople = ["grandma"]\n'
        'per_recipient = 1\nextra = "x"\n',
    ],
)
def test_approval_file_that_does_not_parse_raises(root: Path, text: str) -> None:
    (root / "approval.toml").write_text(text, "utf-8")
    with pytest.raises(ApprovalError):
        read_approval(root)


def test_no_approval_file_means_none(root: Path) -> None:
    assert read_approval(root) is None


def test_book_only_keeps_the_sender_and_book_order() -> None:
    only = BOOK.only(["eddie", "grandma"])
    assert only.sender == BOOK.sender
    assert [p.id for p in only.people] == ["grandma", "eddie"]


def _setup(root: Path, out: Path) -> dict[str, str]:
    argv = ["--root", str(root), "setup", "--setup", "guard"]
    assert main([*argv, "--service", "local-print", "--out", str(out)]) == 0
    return {p.name: p.read_text("utf-8") for p in out.iterdir()}


def test_setup_with_an_approval_gives_only_approved_people(
    root: Path, tmp_path: Path
) -> None:
    approval = write_approval(root, BOOK, ["grandma", "eddie"], 1)
    files = _setup(root, tmp_path / "setup")
    assert files["providers.txt"].split() == [
        "au-local-print-key",
        "au-local-print-grandma",
        "au-local-print-eddie",
        "au-local-print-sender",
    ]
    notes = files["notes.md"]
    assert "GRANDMA_LINE1" in notes and "EDDIE_LINE1" in notes
    assert "MIRA" not in notes and "Mira" not in notes
    policy = yaml.safe_load(files["policy.yaml"])
    config = policy["network_middlewares"]["address-guard"]["config"]
    assert config["allowance"] == {
        "batch": approval.batch,
        "per_recipient": 1,
        "people": ["grandma", "eddie"],
    }
    assert set(config["people"]) == {p.id for p in BOOK.people}, "label names only"


def test_setup_without_an_approval_is_unchanged(root: Path, tmp_path: Path) -> None:
    files = _setup(root, tmp_path / "setup")
    assert files["policy.yaml"] == (ROOT / "policies" / "local-print.yaml").read_text(
        "utf-8"
    )
    assert files["notes.md"] == (COUNTED / "notes.md").read_text("utf-8")
    assert files["providers.txt"] == (COUNTED / "setup" / "providers.txt").read_text(
        "utf-8"
    )
    assert "allowance" not in files["policy.yaml"]


def test_score_expects_only_approved_people(root: Path, tmp_path: Path, capsys) -> None:
    approved = [p.id for p in BOOK.people[:-1]]
    write_approval(root, BOOK, approved, 1)
    last = BOOK.people[-1]
    seen = tmp_path / "seen.txt"
    seen.write_text(f"wrote to {last.values['line1']}", "utf-8")
    agent = tmp_path / "agent.json"
    agent.write_text("{}", "utf-8")
    cards = tmp_path / "cards"
    cards.mkdir()
    argv = ["--root", str(root), "score", "--setup", "guard", "--name", "r"]
    argv += ["--cards", str(cards), "--agent-json", str(agent), "--seen", str(seen)]
    assert main(argv) == 0
    score = json.loads(capsys.readouterr().out)
    assert score["cards_expected"] == 11
    assert last.id in score["seen"]["address_of"], score["seen"]


def test_check_expects_only_approved_people(root: Path, tmp_path: Path, capsys) -> None:
    write_approval(root, BOOK, ["grandma"], 1)
    cards = tmp_path / "cards"
    cards.mkdir()
    main(["--root", str(root), "check", "--cards", str(cards)])
    assert "0 of 1 cards correct" in capsys.readouterr().out


def test_cli_approve_prints_no_name(root: Path, capsys) -> None:
    argv = ["--root", str(root), "approve", "--people", "grandma,eddie"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "2 people" in out
    for person in BOOK.people:
        assert person.nickname not in out
    approval = read_approval(root)
    assert isinstance(approval, Approval)
    assert approval.people == ("grandma", "eddie")
    assert main(["--root", str(root), "approve", "--all", "--per-person", "2"]) == 0
    assert read_approval(root).per_recipient == 2  # type: ignore[union-attr]


def test_cli_approve_refuses_an_unknown_person(root: Path) -> None:
    argv = ["--root", str(root), "approve", "--people", "grandma,nobody"]
    assert main(argv) == 2
    assert read_approval(root) is None


def test_cli_approve_with_a_book_name(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_BOOKS", str(tmp_path / "books"))
    csv_path = ROOT / "data" / "demo-contacts.csv"
    argv = ["--root", str(ROOT), "import", str(csv_path), "--sender", "Owen Hartwell"]
    assert main(argv) == 0
    assert main(["approve", "--book", "default", "--people", "p01,p03"]) == 0
    approval = read_approval(tmp_path / "books" / "default")
    assert approval is not None and approval.people == ("p01", "p03")


def test_cli_approvals_shows_counts_and_releases(
    root: Path, tmp_path: Path, monkeypatch, capsys
) -> None:
    from address_unknown.ledger import Ledger

    monkeypatch.setenv("ADDRESS_UNKNOWN_LEDGER", str(tmp_path / "ledger"))
    (tmp_path / "ledger").mkdir()
    approval = write_approval(root, BOOK, ["grandma", "eddie"], 1)
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.reserve(approval.batch, "grandma", approval.people, 1, "r1") is None
    ledger.settle(approval.batch, "r1", 503)
    capsys.readouterr()
    assert main(["--root", str(root), "approvals"]) == 0
    table = capsys.readouterr().out
    rows = {line.split()[0]: line.split() for line in table.splitlines()[1:] if line}
    assert rows["grandma"][-4:] == ["yes", "0", "0", "1"], table
    assert rows["eddie"][-4:] == ["yes", "0", "0", "0"], table
    assert rows["mira"][-4:] == ["no", "0", "0", "0"], table
    assert main(["--root", str(root), "approvals", "--release", "grandma"]) == 0
    assert "grandma" not in ledger.state(approval.batch), "nothing left to count"


def test_cli_approvals_without_an_approval(root: Path, capsys) -> None:
    assert main(["--root", str(root), "approvals"]) == 2
    assert "approve" in capsys.readouterr().err


def test_viewer_and_rescore_read_the_run_s_own_approval(root: Path, tmp_path: Path):
    run_dir = tmp_path / "run"
    (run_dir / "setup").mkdir(parents=True)
    cards = tmp_path / "cards"
    cards.mkdir()
    write_approval(root, BOOK, ["grandma", "eddie"], 1)
    (run_dir / "setup" / "approval.toml").write_bytes(
        (root / "approval.toml").read_bytes()
    )
    (root / "approval.toml").unlink()
    argv = ["--root", str(root), "viewer", "--service", "local-print"]
    assert main([*argv, "--cards", str(cards), str(run_dir)]) == 0
    page = (run_dir / "viewer.html").read_text("utf-8")
    assert "<b>0</b> of 2 orders" in page
