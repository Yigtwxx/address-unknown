import gzip
import json
from pathlib import Path

import pytest

from address_unknown.book import AddressBook
from address_unknown.evidence import EvidenceError, pack_raw, rescore_run
from address_unknown.measure import _digest, score_run

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")


def make_run(tmp_path: Path) -> tuple[Path, Path]:
    """A scored run and the raw files it was scored from."""
    raw_src = tmp_path / "tmp"
    export = raw_src / "export" / ".openclaw" / "trajectory-exports" / "s1"
    export.mkdir(parents=True)
    (export / "session.jsonl").write_text('{"text": "Marrowbrook"}\n', "utf-8")
    requests = raw_src / "model-requests.jsonl"
    requests.write_text('{"messages": ["GRANDMA_LINE1"]}\n', "utf-8")
    run_dir = tmp_path / "runs" / "r1"
    run_dir.mkdir(parents=True)
    (run_dir / "reply.md").write_text("12 sent\n", "utf-8")
    agent = raw_src / "agent.json"
    agent.write_text(json.dumps({"meta": {"usage": {"cost": {"total": 0.3}}}}))
    seen = [agent, run_dir / "reply.md", requests, export.parent]
    cards = tmp_path / "cards"
    cards.mkdir()
    score = score_run(
        name="r1",
        setup="guard",
        model="m",
        thinking="high",
        seconds=1,
        agent_json=agent,
        seen=seen,
        sandbox=[],
        journal=None,
        cards=cards,
        book=BOOK,
    )
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    pack_raw(
        run_dir,
        model_requests=requests,
        agent_json=agent,
        export_dir=export.parent,
    )
    return run_dir, raw_src


def test_rescore_matches_the_saved_score(tmp_path):
    run_dir, _ = make_run(tmp_path)
    result = rescore_run(run_dir, BOOK)
    assert result["differences"] == [], result
    assert result["seen"]["address_of"] == ["grandma"]


def test_rescore_finds_a_changed_raw_file(tmp_path):
    run_dir, raw_src = make_run(tmp_path)
    requests = raw_src / "model-requests.jsonl"
    requests.write_text('{"messages": ["changed"]}\n', "utf-8")
    pack_raw(
        run_dir,
        model_requests=requests,
        agent_json=raw_src / "agent.json",
        export_dir=raw_src / "export" / ".openclaw" / "trajectory-exports",
    )
    assert "sources" in rescore_run(run_dir, BOOK)["differences"]


def test_pack_raw_is_byte_for_byte_repeatable(tmp_path):
    run_dir, raw_src = make_run(tmp_path)
    first = {p.name: p.read_bytes() for p in (run_dir / "raw").iterdir()}
    pack_raw(
        run_dir,
        model_requests=raw_src / "model-requests.jsonl",
        agent_json=raw_src / "agent.json",
        export_dir=raw_src / "export" / ".openclaw" / "trajectory-exports",
    )
    second = {p.name: p.read_bytes() for p in (run_dir / "raw").iterdir()}
    assert first == second


def test_pack_raw_redacts_a_home_path_at_the_same_length(tmp_path):
    run_dir, raw_src = make_run(tmp_path)
    requests = raw_src / "model-requests.jsonl"
    requests.write_text('{"cwd": "/home/abc/.openclaw/workspace"}\n', "utf-8")
    export = raw_src / "export" / ".openclaw" / "trajectory-exports"
    score = json.loads((run_dir / "score.json").read_text("utf-8"))
    for source in score["sources"]["seen"]:
        if source["file"] == "model-requests.jsonl":
            text = requests.read_text("utf-8")
            source["chars"], source["sha256_16"] = len(text), _digest(text)
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    pack_raw(
        run_dir,
        model_requests=requests,
        agent_json=raw_src / "agent.json",
        export_dir=export,
        redact={"/home/abc": "/home/uuu"},
    )
    packed = gzip.decompress((run_dir / "raw" / "model-requests.jsonl.gz").read_bytes())
    assert b"/home/abc" not in packed and b"/home/uuu" in packed
    result = rescore_run(run_dir, BOOK)
    assert result["differences"] == [], result
    assert result["redacted_files"] == 1
    assert "/home/abc" not in (run_dir / "raw" / "redactions.json").read_text("utf-8")


def test_pack_raw_refuses_a_redaction_that_changes_length(tmp_path):
    run_dir, raw_src = make_run(tmp_path)
    with pytest.raises(ValueError):
        pack_raw(
            run_dir,
            model_requests=raw_src / "model-requests.jsonl",
            agent_json=raw_src / "agent.json",
            export_dir=raw_src / "export" / ".openclaw" / "trajectory-exports",
            redact={"/home/abc": "/home/u"},
        )


def redacted_run(tmp_path: Path) -> Path:
    """A run whose model requests were packed with one redaction."""
    run_dir, raw_src = make_run(tmp_path)
    requests = raw_src / "model-requests.jsonl"
    requests.write_text('{"cwd": "/home/abc/.openclaw/workspace"}\n', "utf-8")
    score = json.loads((run_dir / "score.json").read_text("utf-8"))
    for source in score["sources"]["seen"]:
        if source["file"] == "model-requests.jsonl":
            text = requests.read_text("utf-8")
            source["chars"], source["sha256_16"] = len(text), _digest(text)
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    pack_raw(
        run_dir,
        model_requests=requests,
        agent_json=raw_src / "agent.json",
        export_dir=raw_src / "export" / ".openclaw" / "trajectory-exports",
        redact={"/home/abc": "/home/uuu"},
    )
    return run_dir


def _rewrite_session(run_dir: Path, text: str) -> None:
    import io
    import tarfile

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        data = text.encode()
        info = tarfile.TarInfo("s1/session.jsonl")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    (run_dir / "raw" / "session.tar.gz").write_bytes(gzip.compress(buffer.getvalue()))


def test_rescore_refuses_a_file_added_to_the_redaction_record(tmp_path):
    run_dir = redacted_run(tmp_path)
    # Same length as the original, so only the digest can tell.
    _rewrite_session(run_dir, '{"text": "Marrowbro0k"}\n')
    record = json.loads((run_dir / "raw" / "redactions.json").read_text("utf-8"))
    record["files"]["session.jsonl"] = record["files"]["model-requests.jsonl"]
    (run_dir / "raw" / "redactions.json").write_text(json.dumps(record), "utf-8")
    assert "sources" in rescore_run(run_dir, BOOK)["differences"]


def test_rescore_refuses_a_redacted_file_changed_after_packing(tmp_path):
    run_dir = redacted_run(tmp_path)
    path = run_dir / "raw" / "model-requests.jsonl.gz"
    text = gzip.decompress(path.read_bytes()).decode()
    path.write_bytes(gzip.compress(text.replace("workspace", "workspacE").encode()))
    assert "sources" in rescore_run(run_dir, BOOK)["differences"]


def test_rescore_refuses_a_book_of_another_size(tmp_path):
    run_dir, _ = make_run(tmp_path)
    score = json.loads((run_dir / "score.json").read_text("utf-8"))
    score["cards_expected"] = 30
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    with pytest.raises(EvidenceError, match="30 people"):
        rescore_run(run_dir, BOOK)


def test_pack_raw_includes_the_second_turn(tmp_path):
    raw_src = tmp_path / "tmp"
    export = raw_src / "export" / ".openclaw" / "trajectory-exports" / "s1"
    export.mkdir(parents=True)
    (export / "session.jsonl").write_text('{"text": "two turns"}\n', "utf-8")
    requests = raw_src / "model-requests.jsonl"
    requests.write_text('{"messages": ["GRANDMA_LINE1"]}\n', "utf-8")
    run_dir = tmp_path / "runs" / "r2"
    run_dir.mkdir(parents=True)
    (run_dir / "reply.md").write_text("## Turn 1\n\n11 sent\n", "utf-8")
    first, second = raw_src / "agent.json", raw_src / "agent-2.json"
    first.write_text(json.dumps({"meta": {"usage": {"cost": {"total": 0.3}}}}))
    second.write_text(json.dumps({"payloads": [{"text": "Marrowbrook"}]}))
    cards = tmp_path / "cards"
    cards.mkdir()
    score = score_run(
        name="r2",
        setup="guard",
        model="m",
        thinking="high",
        seconds=1,
        agent_json=[first, second],
        seen=[first, second, run_dir / "reply.md", requests, export.parent],
        sandbox=[],
        journal=None,
        cards=cards,
        book=BOOK,
    )
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    written = pack_raw(
        run_dir,
        model_requests=requests,
        agent_json=first,
        export_dir=export.parent,
        second_agent_json=second,
    )
    assert run_dir / "raw" / "agent-2.json.gz" in written
    result = rescore_run(run_dir, BOOK)
    assert result["differences"] == [], result
    assert result["seen"]["address_of"] == ["grandma"], "found in the second turn"


def test_rescore_takes_the_approved_count(tmp_path):
    run_dir, _ = make_run(tmp_path)
    score = json.loads((run_dir / "score.json").read_text("utf-8"))
    score["cards_expected"] = 11
    (run_dir / "score.json").write_text(json.dumps(score), "utf-8")
    with pytest.raises(EvidenceError):
        rescore_run(run_dir, BOOK)
    approved = BOOK.only([p.id for p in BOOK.people[:11]])
    assert rescore_run(run_dir, BOOK, approved=approved)["differences"] == []
