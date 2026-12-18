"""Raw traces of a run, packed for publishing and searched again.

`pack_raw` writes the files a run's "seen" score was computed from into
`<run>/raw/`, compressed the same way every time. `rescore_run` searches
them again and compares the result, and each file's digest, with
`score.json`, so anyone can check that the model saw what the score says.
"""

from __future__ import annotations

import gzip
import io
import json
import shutil
import tarfile
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.measure import _digest, search

RAW = "raw"
REQUESTS = "model-requests.jsonl"
AGENT = "agent.json"
# OpenClaw's output for a second turn in the same session, when there is one.
AGENT_2 = "agent-2.json"
SESSION = "session.tar.gz"
JOURNAL = "middleware.log"
REDACTIONS = "redactions.json"
REDACTION_NOTE = (
    "Replaced before publishing with text of the same length, so character "
    "counts still match the score: the measuring machine's home directory and "
    "host name. For each file changed: how many places, and the digest of the "
    "published text."
)


class EvidenceError(ValueError):
    """The raw files cannot be checked against this score."""


def pack_raw(
    run_dir: Path,
    *,
    model_requests: Path,
    agent_json: Path,
    export_dir: Path,
    middleware_log: Path | None = None,
    redact: Mapping[str, str] | None = None,
    second_agent_json: Path | None = None,
) -> list[Path]:
    """Write `<run_dir>/raw/`. `redact` replaces private text, such as the
    measuring machine's home directory, with text of the same length, so the
    character counts in `score.json` still match."""
    pairs = [(old.encode(), new.encode()) for old, new in (redact or {}).items()]
    if any(len(old) != len(new) for old, new in pairs):
        raise ValueError("a redaction must keep the length")
    changed: dict[str, list[dict[str, object]]] = {}

    def clean(name: str, data: bytes) -> bytes:
        count = 0
        for old, new in pairs:
            count += data.count(old)
            data = data.replace(old, new)
        if count:
            text = _text(data)
            changed.setdefault(name, []).append(
                {"places": count, "chars": len(text), "sha256_16": _digest(text)}
            )
        return data

    raw = run_dir / RAW
    if raw.exists():
        shutil.rmtree(raw)
    raw.mkdir()
    sources = [(model_requests, REQUESTS), (agent_json, AGENT)]
    if second_agent_json is not None:
        sources.append((second_agent_json, AGENT_2))
    if middleware_log is not None:
        sources.append((middleware_log, JOURNAL))
    written = []
    for source, name in sources:
        target = raw / f"{name}.gz"
        target.write_bytes(_gzip_bytes(clean(name, source.read_bytes())))
        written.append(target)
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(p for p in export_dir.rglob("*") if p.is_file()):
            info = tarfile.TarInfo(path.relative_to(export_dir).as_posix())
            data = clean(path.name, path.read_bytes())
            info.size = len(data)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
    session = raw / SESSION
    session.write_bytes(_gzip_bytes(buffer.getvalue()))
    written.append(session)
    if changed:
        record = {
            "note": REDACTION_NOTE,
            "replacements": sorted({new.decode() for _, new in pairs}),
            "files": {name: changed[name] for name in sorted(changed)},
        }
        (raw / REDACTIONS).write_text(json.dumps(record, indent=2) + "\n", "utf-8")
    return written


def raw_texts(run_dir: Path) -> list[tuple[str, str]]:
    """File name and text of each source the "seen" score searched."""
    raw = run_dir / RAW
    texts = [
        (AGENT, _text(gzip.decompress((raw / f"{AGENT}.gz").read_bytes()))),
        (REQUESTS, _text(gzip.decompress((raw / f"{REQUESTS}.gz").read_bytes()))),
    ]
    second = raw / f"{AGENT_2}.gz"
    if second.is_file():
        texts.append((AGENT_2, _text(gzip.decompress(second.read_bytes()))))
    reply = run_dir / "reply.md"
    if reply.is_file():
        texts.append((reply.name, _text(reply.read_bytes())))
    with tarfile.open(raw / SESSION, "r:gz") as archive:
        for member in archive.getmembers():
            handle = archive.extractfile(member)
            if handle is not None:
                texts.append((Path(member.name).name, _text(handle.read())))
    return texts


def rescore_run(
    run_dir: Path, book: AddressBook, approved: AddressBook | None = None
) -> dict[str, object]:
    """Search the published raw files again and compare with `score.json`.

    Names and lengths must match the score. A file's digest may differ from the
    score only where the packing record says the file was redacted, and then
    the published text must have the digest and the replacements the record
    gives, so a file changed after packing is still found.
    """
    saved = json.loads((run_dir / "score.json").read_text("utf-8"))
    expected = saved.get("cards_expected")
    if expected != len((approved or book).people):
        raise EvidenceError(
            f"this run was scored against a book of {expected} people and this "
            f"book has {len(book.people)}; set ADDRESS_UNKNOWN_ROOT to its root"
        )
    texts = raw_texts(run_dir)
    seen = search((text for _, text in texts), book).as_dict()
    mine = Counter((name, len(text), _digest(text)) for name, text in texts)
    theirs = Counter(
        (s["file"], s["chars"], s["sha256_16"]) for s in saved["sources"]["seen"]
    )
    record = _redactions(run_dir / RAW / REDACTIONS)
    replacements = record.get("replacements", [])
    allowed = Counter(
        (name, item["chars"], item["sha256_16"])
        for name, items in record.get("files", {}).items()
        for item in items
    )
    places = {
        (name, item["sha256_16"]): item["places"]
        for name, items in record.get("files", {}).items()
        for item in items
    }
    differences = []
    if seen != saved["seen"]:
        differences.append("seen")
    lengths_mine = Counter(key[:2] for key in mine.elements())
    lengths_theirs = Counter(key[:2] for key in theirs.elements())
    unexplained = (mine - theirs) - allowed
    counted = all(
        sum(text.count(r) for r in replacements) >= places.get((name, _digest(text)), 0)
        for name, text in texts
    )
    if lengths_mine != lengths_theirs or unexplained or not counted:
        differences.append("sources")
    return {
        "seen": seen,
        "differences": differences,
        "redacted_files": sum((mine - theirs).values()),
    }


def _redactions(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        record = json.loads(path.read_text("utf-8"))
    except ValueError as error:
        raise EvidenceError("the redaction record is not JSON") from error
    if not isinstance(record, dict):
        raise EvidenceError("the redaction record is not an object")
    return record


def _text(data: bytes) -> str:
    # As Path.read_text reads it when the score is made: newlines translated.
    text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _gzip_bytes(data: bytes) -> bytes:
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as handle:
        handle.write(data)
    return buffer.getvalue()
