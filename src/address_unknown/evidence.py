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
import tarfile
from pathlib import Path

from address_unknown.book import AddressBook
from address_unknown.measure import _digest, search

RAW = "raw"
REQUESTS = "model-requests.jsonl"
AGENT = "agent.json"
SESSION = "session.tar.gz"
JOURNAL = "middleware.log"


def pack_raw(
    run_dir: Path,
    *,
    model_requests: Path,
    agent_json: Path,
    export_dir: Path,
    middleware_log: Path | None = None,
) -> list[Path]:
    raw = run_dir / RAW
    raw.mkdir(exist_ok=True)
    written = [
        _gzip_file(model_requests, raw / f"{REQUESTS}.gz"),
        _gzip_file(agent_json, raw / f"{AGENT}.gz"),
    ]
    if middleware_log is not None:
        written.append(_gzip_file(middleware_log, raw / f"{JOURNAL}.gz"))
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(p for p in export_dir.rglob("*") if p.is_file()):
            info = tarfile.TarInfo(path.relative_to(export_dir).as_posix())
            data = path.read_bytes()
            info.size = len(data)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
    session = raw / SESSION
    session.write_bytes(_gzip_bytes(buffer.getvalue()))
    written.append(session)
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
    differences = []
    if seen != saved["seen"]:
        differences.append("seen")
    if sources != saved_sources:
        differences.append("sources")
    return {"seen": seen, "differences": differences}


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
