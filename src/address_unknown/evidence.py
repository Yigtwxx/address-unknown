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
from collections.abc import Mapping
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.measure import _digest, search

RAW = "raw"
REQUESTS = "model-requests.jsonl"
AGENT = "agent.json"
SESSION = "session.tar.gz"
JOURNAL = "middleware.log"
REDACTIONS = "redactions.txt"


def pack_raw(
    run_dir: Path,
    *,
    model_requests: Path,
    agent_json: Path,
    export_dir: Path,
    middleware_log: Path | None = None,
    redact: Mapping[str, str] | None = None,
) -> list[Path]:
    """Write `<run_dir>/raw/`. `redact` replaces private text, such as the
    measuring machine's home directory, with text of the same length, so the
    character counts in `score.json` still match."""
    pairs = [(old.encode(), new.encode()) for old, new in (redact or {}).items()]
    if any(len(old) != len(new) for old, new in pairs):
        raise ValueError("a redaction must keep the length")
    changed: dict[str, int] = {}

    def clean(name: str, data: bytes) -> bytes:
        for old, new in pairs:
            count = data.count(old)
            if count:
                changed[name] = changed.get(name, 0) + count
                data = data.replace(old, new)
        return data

    raw = run_dir / RAW
    if raw.exists():
        shutil.rmtree(raw)
    raw.mkdir()
    sources = [(model_requests, REQUESTS), (agent_json, AGENT)]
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
        lines = [
            "Replaced before publishing with text of the same length, so character",
            "counts still match: the measuring machine's home directory.",
            "",
            *(f"{name}: {count}" for name, count in sorted(changed.items())),
        ]
        (raw / REDACTIONS).write_text("\n".join(lines) + "\n", "utf-8")
    return written


def raw_texts(run_dir: Path) -> list[tuple[str, str]]:
    """File name and text of each source the "seen" score searched."""
    raw = run_dir / RAW
    texts = [
        (AGENT, _text(gzip.decompress((raw / f"{AGENT}.gz").read_bytes()))),
        (REQUESTS, _text(gzip.decompress((raw / f"{REQUESTS}.gz").read_bytes()))),
    ]
    reply = run_dir / "reply.md"
    if reply.is_file():
        texts.append((reply.name, _text(reply.read_bytes())))
    with tarfile.open(raw / SESSION, "r:gz") as archive:
        for member in archive.getmembers():
            handle = archive.extractfile(member)
            if handle is not None:
                texts.append((Path(member.name).name, _text(handle.read())))
    return texts


def rescore_run(run_dir: Path, book: AddressBook) -> dict[str, object]:
    saved = json.loads((run_dir / "score.json").read_text("utf-8"))
    texts = raw_texts(run_dir)
    seen = search((text for _, text in texts), book).as_dict()
    sources = sorted((name, len(text), _digest(text)) for name, text in texts)
    saved_sources = sorted(
        (s["file"], s["chars"], s["sha256_16"]) for s in saved["sources"]["seen"]
    )
    redacted = _redacted(run_dir / RAW / REDACTIONS)
    differences = []
    if seen != saved["seen"]:
        differences.append("seen")
    # Names and lengths always match; a digest may differ only for a file the
    # redaction list names.
    lengths_differ = [s[:2] for s in sources] != [s[:2] for s in saved_sources]
    digests_differ = {
        mine[0]
        for mine, theirs in zip(sources, saved_sources, strict=False)
        if mine[2] != theirs[2]
    }
    if lengths_differ or not digests_differ <= redacted:
        differences.append("sources")
    return {
        "seen": seen,
        "differences": differences,
        "redacted_files": len(digests_differ),
    }


def _redacted(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    lines = path.read_text("utf-8").split("\n\n", 1)[-1].splitlines()
    return {line.split(":", 1)[0] for line in lines if ":" in line}


def _text(data: bytes) -> str:
    # As Path.read_text reads it when the score is made: newlines translated.
    text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _gzip_bytes(data: bytes) -> bytes:
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as handle:
        handle.write(data)
    return buffer.getvalue()


def _gzip_file(source: Path, target: Path) -> Path:
    target.write_bytes(_gzip_bytes(source.read_bytes()))
    return target
