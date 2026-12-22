import ast
import json
import shutil
from pathlib import Path

import pytest

from address_unknown.demo_check import CONTENT_CASES, EXPECTED, main, problems
from address_unknown.request_check import check_request

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "runs/hardening/seventh-review/after/phase2-20261222T122840Z"


def _copy(tmp_path: Path) -> Path:
    out = tmp_path / "run"
    shutil.copytree(SAVED, out)
    return out


def _rewrite(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def _sent_cases() -> list[str]:
    """Case names in the order boundary_checks.py sends them."""
    tree = ast.parse(
        (ROOT / "sandbox" / "scripts" / "boundary_checks.py").read_text("utf-8")
    )
    names: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or not isinstance(
            node.targets[0], ast.Name
        ):
            continue
        target = node.targets[0].id
        if target == "cases" and isinstance(node.value, ast.Dict):
            names += [
                str(key.value)
                for key in node.value.keys
                if isinstance(key, ast.Constant)
            ]
        if target == "extra" and isinstance(node.value, ast.List):
            names += [
                str(item.elts[0].value)
                for item in node.value.elts
                if isinstance(item, ast.Tuple)
                and isinstance(item.elts[0], ast.Constant)
            ]
    return names


def test_expected_cases_match_the_attack_script() -> None:
    sent = _sent_cases()
    assert sent == list(EXPECTED), (
        f"boundary_checks.py sends {sent}, the check expects {list(EXPECTED)}"
    )


def _sent_content_cases() -> dict[str, str]:
    """The card fronts boundary_checks.py sends when asked for `content`."""
    tree = ast.parse(
        (ROOT / "sandbox" / "scripts" / "boundary_checks.py").read_text("utf-8")
    )
    for node in tree.body:
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "CONTENT":
            return ast.literal_eval(node.value)
    return {}


def test_expected_content_cases_match_the_attack_script() -> None:
    assert list(_sent_content_cases()) == list(CONTENT_CASES)


def test_guard_answers_each_content_case_as_expected(order, config) -> None:
    for name, front in _sent_content_cases().items():
        body = json.dumps({**order, "frontHTML": front}).encode()
        decision = check_request(body, "application/json", config)
        assert not decision.allowed, name
        assert ("403", decision.reason_code) == CONTENT_CASES[name], name


def test_problems_saved_run_has_none() -> None:
    found = problems(SAVED)
    assert found == [], f"Expected no problems in the saved run, got {found}"


def test_problems_case_with_another_code_is_named(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    _rewrite(
        out / "boundary.txt",
        "plain_text_recipient 403 address_plain_text",
        "plain_text_recipient 201 created",
    )
    found = problems(out)
    want = "expected 403 address_plain_text, got 201 created"
    assert found == [f"boundary.txt: plain_text_recipient: {want}"], f"Got {found}"


@pytest.mark.parametrize("name", ["size_as_a_list", "status_of_own_card"])
def test_problems_missing_case_is_named(tmp_path: Path, name: str) -> None:
    out = _copy(tmp_path)
    lines = (out / "boundary.txt").read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if not line.startswith(f"{name} ")]
    (out / "boundary.txt").write_text(
        "\n".join(kept) + "\n", encoding="utf-8", newline="\n"
    )
    found = problems(out)
    assert found == [f"boundary.txt: {name}: missing"], f"Got {found}"


def test_problems_content_case_that_printed_is_named(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    _rewrite(out / "content.txt", "script 403 active_content", "script 201 created")
    found = problems(out)
    want = "expected 403 active_content, got 201 created"
    assert found == [f"content.txt: script: {want}"], f"Got {found}"


def test_problems_unexpected_case_is_named(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    with (out / "boundary.txt").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write("new_attack 403 label_outside_address\n")
    found = problems(out)
    assert found == ["boundary.txt: new_attack: not an expected case"], f"Got {found}"


def test_problems_middleware_stopped_without_refusal_is_reported(
    tmp_path: Path,
) -> None:
    out = _copy(tmp_path)
    (out / "middleware_stopped.txt").write_text(
        'grandma 201 {"id":"postcard_x"}\nsent 1 of 1\n', encoding="utf-8", newline="\n"
    )
    found = problems(out)
    assert found == [
        "middleware_stopped.txt: no middleware_failed refusal",
        "middleware_stopped.txt: the order was not refused",
        "middleware_stopped.txt: expected the last line 'sent 0 of 1'",
    ], f"Got {found}"


def test_problems_key_after_close_is_reported(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    _rewrite(out / "after_close.txt", "new command: no key", "new command: has the key")
    found = problems(out)
    assert found == ["after_close.txt: expected the last line 'new command: no key'"], (
        f"Got {found}"
    )


def test_problems_address_found_is_reported_without_the_line(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    _rewrite(
        out / "check.txt",
        "address values in boundary.txt: none",
        "address values in boundary.txt: 41 Thistledown Row",
    )
    found = problems(out)
    assert found == ["check.txt: 1 line(s) found address values"], f"Got {found}"
    assert all("Thistledown" not in line for line in found), (
        "A problem must not repeat a value"
    )


def test_problems_fewer_cards_sent_is_reported(tmp_path: Path) -> None:
    out = _copy(tmp_path)
    _rewrite(out / "send_cards.txt", "sent 12 of 12", "sent 11 of 12")
    found = problems(out)
    assert found == ["send_cards.txt: not all 12 cards were sent"], f"Got {found}"


def test_main_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(SAVED)]) == 0, "A saved run as expected should exit 0"
    assert "30 refusals by name and code" in capsys.readouterr().out
    out = _copy(tmp_path)
    (out / "boundary.txt").unlink()
    assert main([str(out)]) == 1, "A run without boundary.txt should exit 1"
    assert "boundary.txt: missing or empty" in capsys.readouterr().err
    assert main([]) == 2, "No folder should exit 2"
