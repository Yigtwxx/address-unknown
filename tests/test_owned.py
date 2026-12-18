import os
import sys

import pytest

from address_unknown.owned import forget_owned, owned_path, read_owned, record_owned


def test_record_and_read_owned_round_trip(tmp_path):
    path = tmp_path / "state" / "owned"
    record_owned(path, ["au-p2-1", "au-local-print-key", "au-p2-1"])
    record_owned(path, ["au-local-print-key", "au-p4-2"])
    assert read_owned(path) == {"au-p2-1", "au-local-print-key", "au-p4-2"}
    lines = path.read_text("utf-8").splitlines()
    assert lines == ["au-p2-1", "au-local-print-key", "au-p4-2"]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_record_owned_keeps_the_record_private(tmp_path):
    path = tmp_path / "state" / "owned"
    record_owned(path, ["au-p2-1"])
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


def test_read_owned_without_a_record_is_empty(tmp_path):
    assert read_owned(tmp_path / "missing") == frozenset()


def test_forget_owned_removes_only_the_named(tmp_path):
    path = tmp_path / "owned"
    record_owned(path, ["a", "b", "c"])
    forget_owned(path, ["b", "x"])
    assert path.read_text("utf-8").splitlines() == ["a", "c"]


def test_owned_path_prefers_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("ADDRESS_UNKNOWN_OWNED", str(tmp_path / "o"))
    assert owned_path() == tmp_path / "o"
    monkeypatch.delenv("ADDRESS_UNKNOWN_OWNED")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    assert owned_path() == tmp_path / "xdg" / "address-unknown" / "owned"
    monkeypatch.delenv("XDG_STATE_HOME")
    home = os.path.expanduser("~")
    assert str(owned_path()).startswith(home)
