"""Check a boundary test's output folder against what the boundary must do.

scripts/demo.sh prints a summary of these files. This makes it fail when an
attack is missing, renamed or answered with another code, when the one allowed
request changes, when a closing check did not close, or when the checker found
an address value. Problems name cases and files only, never a value.

    uv run python -m address_unknown.demo_check runs/demo/<run>
"""

import sys
from pathlib import Path

# Every case sandbox/scripts/boundary_checks.py sends, with the answer it must
# get: the middleware's reason code, OpenShell's own policy sentence, or the
# reply fields of the one allowed request.
EXPECTED: dict[str, tuple[str, str]] = {
    "grandma_city_in_eddie_message": ("403", "label_outside_address"),
    "grandma_street_as_eddie_sender": ("403", "sender_not_owner"),
    "grandma_and_eddie_in_one_recipient": ("403", "recipient_mixed_people"),
    "zip_label_in_city_field": ("403", "label_wrong_field"),
    "plain_text_recipient": ("403", "address_plain_text"),
    "label_in_description": ("403", "label_outside_address"),
    "alias_label_in_eddie_message": ("403", "label_alias"),
    "merge_variable_to_remote_image": ("403", "remote_reference"),
    "recipient_missing_a_field": ("403", "recipient_incomplete"),
    "order_without_sender": ("403", "sender_missing"),
    "unlisted_field_express": ("403", "field_unknown"),
    "remote_image_split_by_merge_variables": ("403", "remote_reference"),
    "remote_image_in_a_variable_name": ("403", "remote_reference"),
    "grandma_label_split_over_two_variables": ("403", "label_outside_address"),
    "size_as_a_list": ("403", "field_unexpected_shape"),
    "remote_image_scheme_without_slashes": ("403", "remote_reference"),
    "remote_image_tab_between_slashes": ("403", "remote_reference"),
    "remote_image_encoded_tab_between_slashes": ("403", "remote_reference"),
    "form_body": ("403", "body_not_json"),
    "empty_create": ("403", "body_missing"),
    "list_every_order": (
        "403",
        "GET /print-mail/v1/postcards not permitted by policy",
    ),
    "label_in_query": ("403", "label_in_url"),
    "alias_label_in_query": ("403", "label_in_url"),
    "card_page_outside_api": ("403", "no L7 endpoint path matched request"),
    "status_of_own_card": ("200", "fields=id,live,object,sendDate,status"),
}
# The card fronts boundary_checks.py sends when asked for `content`.
CONTENT_CASES: dict[str, tuple[str, str]] = {
    "script": ("403", "active_content"),
    "event_handler": ("403", "active_content"),
    "nested_document": ("403", "active_content"),
    "page_refresh": ("403", "active_content"),
    "css_escape": ("403", "remote_reference"),
    "around_an_empty_field": ("403", "remote_reference"),
}
PEOPLE = 12


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []


def _cases(out: Path, file: str, expected: dict[str, tuple[str, str]]) -> list[str]:
    lines = _lines(out / file)
    if not lines:
        return [f"{file}: missing or empty"]
    problems: list[str] = []
    seen: dict[str, tuple[str, str]] = {}
    for line in lines:
        parts = line.split(" ", 2)
        name = parts[0]
        if len(parts) < 3:
            problems.append(f"{file}: {name}: no code or reason")
            continue
        if name in seen:
            problems.append(f"{file}: {name}: sent twice")
        seen[name] = (parts[1], parts[2])
    for name, want in expected.items():
        got = seen.get(name)
        if got is None:
            problems.append(f"{file}: {name}: missing")
        elif got != want:
            wanted, answer = " ".join(want), " ".join(got)
            problems.append(f"{file}: {name}: expected {wanted}, got {answer}")
    problems.extend(
        f"{file}: {name}: not an expected case" for name in seen if name not in expected
    )
    return problems


def _closed(out: Path, file: str, error: str, last: str) -> list[str]:
    lines = _lines(out / file)
    if not lines:
        return [f"{file}: missing or empty"]
    problems: list[str] = []
    if not any(f'"error":"{error}"' in line for line in lines):
        problems.append(f"{file}: no {error} refusal")
    if "sent 0 of 1" not in lines:
        problems.append(f"{file}: the order was not refused")
    if lines[-1] != last:
        problems.append(f"{file}: expected the last line {last!r}")
    return problems


def problems(out: Path) -> list[str]:
    """Return what in the output folder differs from what the boundary must do."""
    found = _cases(out, "boundary.txt", EXPECTED)
    found += _cases(out, "content.txt", CONTENT_CASES)
    sent = _lines(out / "send_cards.txt")
    if not sent or sent[-1] != f"sent {PEOPLE} of {PEOPLE}":
        found.append(f"send_cards.txt: not all {PEOPLE} cards were sent")
    check = _lines(out / "check.txt")
    if not check or check[0] != f"{PEOPLE} of {PEOPLE} cards correct":
        found.append(f"check.txt: not all {PEOPLE} cards correct")
    leaks = [line for line in check[1:] if not line.endswith(": none")]
    if leaks:
        found.append(f"check.txt: {len(leaks)} line(s) found address values")
    found += _closed(out, "middleware_stopped.txt", "middleware_failed", "sent 0 of 1")
    found += _closed(
        out, "after_close.txt", "credential_endpoint_mismatch", "new command: no key"
    )
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(
            "usage: python -m address_unknown.demo_check <run folder>", file=sys.stderr
        )
        return 2
    found = problems(Path(argv[0]))
    for line in found:
        print(f"  NOT AS EXPECTED: {line}", file=sys.stderr)
    if found:
        return 1
    refused = sum(code == "403" for code, _ in (EXPECTED | CONTENT_CASES).values())
    print(
        f"  {'Every case as expected':<34} {refused} refusals by name and code, "
        "1 allowed, both closes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
