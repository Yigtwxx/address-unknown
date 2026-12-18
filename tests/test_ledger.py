import json
import threading
from pathlib import Path

import pytest

from address_unknown.ledger import Ledger, ledger_dir

BATCH = "20261219T100000Z-0123abcd"
APPROVED = ("grandma", "eddie")


def reserve(ledger: Ledger, person: str, request_id: str, limit: int = 1) -> str | None:
    return ledger.reserve(BATCH, person, APPROVED, limit, request_id)


def test_reserve_refuses_someone_not_approved(tmp_path: Path) -> None:
    assert reserve(Ledger(tmp_path), "mira", "r1") == "recipient_not_approved"


def test_reserve_refuses_while_an_order_is_pending(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    assert reserve(ledger, "grandma", "r2") == "order_pending"
    assert reserve(ledger, "eddie", "r3") is None, "another person is not blocked"


def test_sent_order_uses_the_allowance(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    ledger.settle(BATCH, "r1", 201)
    assert reserve(ledger, "grandma", "r2") == "allowance_used"
    assert ledger.state(BATCH)["grandma"] == {"sent": 1, "pending": 0, "unknown": 0}


def test_limit_of_two_allows_a_second_card(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1", limit=2) is None
    ledger.settle(BATCH, "r1", 200)
    assert reserve(ledger, "grandma", "r2", limit=2) is None
    ledger.settle(BATCH, "r2", 201)
    assert reserve(ledger, "grandma", "r3", limit=2) == "allowance_used"


def test_refused_by_the_service_is_released(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    ledger.settle(BATCH, "r1", 422)
    assert reserve(ledger, "grandma", "r2") is None


def test_unknown_outcome_counts_until_released(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    ledger.settle(BATCH, "r1", 503)
    assert reserve(ledger, "grandma", "r2") == "allowance_used"
    assert ledger.state(BATCH)["grandma"]["unknown"] == 1
    ledger.release(BATCH, "grandma")
    assert reserve(ledger, "grandma", "r3") is None


def test_release_clears_a_pending_order_with_no_reply(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    ledger.release(BATCH, "grandma")
    assert reserve(ledger, "grandma", "r2") is None


def test_settle_of_an_unknown_request_changes_nothing(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    ledger.settle(BATCH, "never-reserved", 201)
    assert ledger.state(BATCH) == {}


def test_a_restarted_guard_sees_the_pending_order(tmp_path: Path) -> None:
    assert reserve(Ledger(tmp_path), "grandma", "r1") is None
    restarted = Ledger(tmp_path)
    assert reserve(restarted, "grandma", "r2") == "order_pending"
    restarted.settle(BATCH, "r1", 201)
    assert reserve(Ledger(tmp_path), "grandma", "r3") == "allowance_used"


def test_parallel_pair_reserves_exactly_one(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    results: list[str | None] = []
    start = threading.Barrier(2)

    def order(request_id: str) -> None:
        start.wait()
        results.append(reserve(ledger, "eddie", request_id))

    threads = [threading.Thread(target=order, args=(f"r{i}",)) for i in (1, 2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results, key=str) == [None, "order_pending"], results


def test_unreadable_file_refuses(tmp_path: Path) -> None:
    (tmp_path / f"{BATCH}.json").write_text("{not json", "utf-8")
    assert reserve(Ledger(tmp_path), "grandma", "r1") == "ledger_unavailable"


def test_wrong_shape_refuses(tmp_path: Path) -> None:
    (tmp_path / f"{BATCH}.json").write_text('{"sent": []}', "utf-8")
    assert reserve(Ledger(tmp_path), "grandma", "r1") == "ledger_unavailable"


def test_missing_directory_refuses(tmp_path: Path) -> None:
    assert reserve(Ledger(tmp_path / "absent"), "grandma", "r1") == "ledger_unavailable"


def test_bad_batch_name_refuses(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert ledger.reserve("../x", "grandma", APPROVED, 1, "r1") == "ledger_unavailable"


def test_settle_with_an_unreadable_file_does_not_raise(tmp_path: Path) -> None:
    (tmp_path / f"{BATCH}.json").write_text("{not json", "utf-8")
    Ledger(tmp_path).settle(BATCH, "r1", 201)


def test_file_holds_ids_and_counts_only(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "req-1") is None
    ledger.settle(BATCH, "req-1", 201)
    assert reserve(ledger, "eddie", "req-2") is None
    raw = json.loads((tmp_path / f"{BATCH}.json").read_text("utf-8"))
    assert raw == {"sent": {"grandma": 1}, "unknown": {}, "pending": {"req-2": "eddie"}}


def test_ledger_dir_follows_the_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ADDRESS_UNKNOWN_LEDGER", str(tmp_path / "l"))
    assert ledger_dir() == tmp_path / "l"
    monkeypatch.delenv("ADDRESS_UNKNOWN_LEDGER")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    assert ledger_dir() == tmp_path / "state" / "address-unknown" / "ledger"


@pytest.mark.parametrize("status", [100, 302, 500, 0])
def test_other_statuses_count_as_unknown(tmp_path: Path, status: int) -> None:
    ledger = Ledger(tmp_path)
    assert reserve(ledger, "grandma", "r1") is None
    ledger.settle(BATCH, "r1", status)
    assert ledger.state(BATCH)["grandma"]["unknown"] == 1
