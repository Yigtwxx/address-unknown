"""The guard's record of approved cards: one JSON file per approval batch.

    {"sent": {person: n}, "unknown": {person: n}, "pending": {request_id: person}}

An allowed order is reserved before it leaves (`pending`) and settled on its
reply: 2xx sent, 4xx released, anything else unknown. An unknown outcome may
have been printed, so it counts as used until the owner runs
`address-unknown approvals --release ID`. A refusal by the guard, or by
OpenShell's policy before the guard sees the order, never reaches the ledger,
because that order never left. OpenShell fills in the labels after the guard
has allowed an order; if it refuses then (the owner closed ordering, say), no
reply comes and the order stays pending until released.

The file holds person IDs, request IDs and counts, never a value. Anything
that cannot be read or written refuses the order (`ledger_unavailable`).
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
from collections.abc import Collection
from pathlib import Path

LEDGER_ENV = "ADDRESS_UNKNOWN_LEDGER"
UNAVAILABLE = "ledger_unavailable"
_BATCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,63}")
_COUNTS = ("sent", "unknown")

log = logging.getLogger("address-unknown-guard")

State = dict[str, dict[str, object]]


def ledger_dir() -> Path:
    """Where the guard keeps its ledger on the host."""
    configured = os.environ.get(LEDGER_ENV)
    if configured:
        return Path(configured)
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "address-unknown" / "ledger"


class Ledger:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._lock = threading.Lock()

    def reserve(
        self,
        batch: str,
        person: str,
        approved: Collection[str],
        per_recipient: int,
        request_id: str,
    ) -> str | None:
        """A reason code, or None when the order is reserved."""
        if person not in approved:
            return "recipient_not_approved"
        if not request_id:
            return UNAVAILABLE
        with self._lock:
            try:
                state = self._read(batch)
                pending = _pending(state)
                if person in pending.values():
                    return "order_pending"
                used = sum(_count(state, kind).get(person, 0) for kind in _COUNTS)
                if used >= per_recipient:
                    return "allowance_used"
                pending[request_id] = person
                self._write(batch, state)
            except (OSError, ValueError):
                return UNAVAILABLE
        return None

    def settle(self, batch: str, request_id: str, status_code: int) -> None:
        """Record the reply to a reserved order; nothing for other requests."""
        with self._lock:
            try:
                state = self._read(batch)
                person = _pending(state).pop(request_id, None)
                if person is None:
                    return
                if 200 <= status_code <= 299:
                    outcome = "sent"
                elif 400 <= status_code <= 499:
                    outcome = "released"
                else:
                    outcome = "unknown"
                if outcome != "released":
                    counts = _count(state, outcome)
                    counts[person] = counts.get(person, 0) + 1
                self._write(batch, state)
            except (OSError, ValueError):
                log.info("ledger %s id=%s", UNAVAILABLE, request_id)
                return
        log.info("ledger %s id=%s", outcome, request_id)

    def release(self, batch: str, person: str) -> None:
        """The owner checked: drop the person's pending and unknown orders."""
        with self._lock:
            state = self._read(batch)
            pending = _pending(state)
            for request_id in [r for r, p in pending.items() if p == person]:
                del pending[request_id]
            _count(state, "unknown").pop(person, None)
            self._write(batch, state)

    def state(self, batch: str) -> dict[str, dict[str, int]]:
        """Person to their sent, pending and unknown counts."""
        with self._lock:
            state = self._read(batch)
        result: dict[str, dict[str, int]] = {}

        def entry(person: str) -> dict[str, int]:
            return result.setdefault(person, {"sent": 0, "pending": 0, "unknown": 0})

        for kind in _COUNTS:
            for person, count in _count(state, kind).items():
                entry(person)[kind] = count
        for person in _pending(state).values():
            entry(person)["pending"] += 1
        return result

    def _path(self, batch: str) -> Path:
        if not _BATCH.fullmatch(batch):
            raise ValueError("batch must be a plain name")
        return self.directory / f"{batch}.json"

    def _read(self, batch: str) -> State:
        path = self._path(batch)
        if not self.directory.is_dir():
            raise OSError("ledger directory missing")
        if not path.exists():
            return {"sent": {}, "unknown": {}, "pending": {}}
        raw = json.loads(path.read_text("utf-8"))
        if not isinstance(raw, dict) or set(raw) != {"sent", "unknown", "pending"}:
            raise ValueError("ledger file has another shape")
        for kind in _COUNTS:
            counts = raw[kind]
            if not isinstance(counts, dict) or not all(
                isinstance(k, str) and type(v) is int and v >= 0
                for k, v in counts.items()
            ):
                raise ValueError("ledger counts have another shape")
        pending = raw["pending"]
        if not isinstance(pending, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in pending.items()
        ):
            raise ValueError("ledger pending has another shape")
        return raw

    def _write(self, batch: str, state: State) -> None:
        path = self._path(batch)
        handle, temporary = tempfile.mkstemp(
            dir=self.directory, prefix=f".{batch}.", suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(state, stream, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


def _pending(state: State) -> dict[str, str]:
    pending = state["pending"]
    assert isinstance(pending, dict)
    return pending  # type: ignore[return-value]


def _count(state: State, kind: str) -> dict[str, int]:
    counts = state[kind]
    assert isinstance(counts, dict)
    return counts  # type: ignore[return-value]
