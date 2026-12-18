"""A check for secrets and the owner's real details before evidence is published.

It reports where something was found and what kind it is, never the text
itself, so its own output is safe to show.
"""

from __future__ import annotations

import gzip
import re
import tarfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

PATTERNS: Mapping[str, re.Pattern[str]] = {
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{8,}"),
    "print_key": re.compile(r"\b(?:test|live)_(?:sk_|pk_)?[A-Za-z0-9]{16,}"),
}
MIN_ENV_VALUE = 8


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    kind: str


def forbidden_values(
    env_file: Path | None, key_files: Sequence[Path], words_file: Path | None
) -> dict[str, str]:
    """Value to kind: every .env value and key file, and each private word."""
    values: dict[str, str] = {}
    if env_file is not None and env_file.is_file():
        for line in env_file.read_text("utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            value = line.split("=", 1)[1].strip().strip("\"'")
            if len(value) >= MIN_ENV_VALUE:
                values[value] = "env_value"
    for key_file in key_files:
        if key_file.is_file():
            value = key_file.read_text("utf-8").strip()
            if len(value) >= MIN_ENV_VALUE:
                values[value] = "env_value"
    if words_file is not None and words_file.is_file():
        for word in words_file.read_text("utf-8").splitlines():
            if word.strip():
                values[word.strip()] = "private_word"
    return values


def scan_text(name: str, text: str, values: Mapping[str, str]) -> list[Finding]:
    lowered = {value.lower(): kind for value, kind in values.items()}
    found: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        kinds = {kind for kind, pattern in PATTERNS.items() if pattern.search(line)}
        low = line.lower()
        kinds.update(kind for value, kind in lowered.items() if value in low)
        found.extend(Finding(name, number, kind) for kind in sorted(kinds))
    return found


def scan_paths(paths: Sequence[Path], values: Mapping[str, str]) -> list[Finding]:
    found: list[Finding] = []
    for name, text in _texts(paths):
        found.extend(scan_text(name, text, values))
    return found


def _texts(paths: Sequence[Path]) -> Iterator[tuple[str, str]]:
    for path in paths:
        files = (
            sorted(p for p in path.rglob("*") if p.is_file())
            if path.is_dir()
            else [path]
        )
        for file in files:
            if file.name.endswith(".tar.gz"):
                with tarfile.open(file, "r:gz") as archive:
                    for member in archive.getmembers():
                        handle = archive.extractfile(member)
                        if handle is not None:
                            yield f"{file}!{member.name}", _decode(handle.read())
            elif file.suffix == ".gz":
                yield str(file), _decode(gzip.decompress(file.read_bytes()))
            else:
                yield str(file), _decode(file.read_bytes())


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")
