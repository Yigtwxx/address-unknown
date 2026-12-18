"""The OpenShell names this project created, so it never deletes anyone else's.

One name per line in a private file. `load` and the scripts that create a
sandbox add to it; `setup.sh --uninstall` deletes only what it lists.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

OWNED_ENV = "ADDRESS_UNKNOWN_OWNED"


def owned_path() -> Path:
    override = os.environ.get(OWNED_ENV)
    if override:
        return Path(override)
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "address-unknown" / "owned"


def read_owned(path: Path) -> frozenset[str]:
    return frozenset(_lines(path))


def record_owned(path: Path, names: Iterable[str]) -> None:
    lines = _lines(path)
    for name in names:
        if name not in lines:
            lines.append(name)
    _write(path, lines)


def forget_owned(path: Path, names: Iterable[str]) -> None:
    gone = set(names)
    _write(path, [line for line in _lines(path) if line not in gone])


def _lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [line for line in path.read_text("utf-8").splitlines() if line]


def _write(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("".join(f"{line}\n" for line in lines))
    os.replace(temp, path)
