from pathlib import Path

import pytest
import yaml

from address_unknown.book import AddressBook
from address_unknown.config import GuardConfig
from address_unknown.service import ServiceConfig, ServiceError, render, to_yaml

ROOT = Path(__file__).parent.parent
BOOK = AddressBook.load(ROOT / "data" / "address_book.toml")
SERVICES = ["postgrid", "local-print"]
# The second service differs in every name, so only the tests that hold for
# any service file run on it.
EVERY_SERVICE = [*SERVICES, "local-gifts"]


def load(name: str) -> ServiceConfig:
    return ServiceConfig.load(ROOT / "services" / f"{name}.toml")


def raw(**changes) -> dict:
    import tomllib

    data = tomllib.loads((ROOT / "services" / "postgrid.toml").read_text("utf-8"))
    return {**data, **changes}


@pytest.mark.parametrize("name", SERVICES)
def test_guard_config_is_accepted_by_the_middleware(name):
    config = load(name).guard_config(BOOK)
    guard = GuardConfig.from_mapping(config)
    assert len(guard.request.people) == 12, sorted(guard.request.people)
    assert guard.request.people["theo"]["addressLine2"] == "THEO_LINE2"
    assert "addressLine2" not in guard.request.people["grandma"]
    assert guard.request.sender["postalOrZip"] == "SENDER_ZIP"
    assert guard.reply.fields == {"id", "object", "status", "live", "sendDate"}


@pytest.mark.parametrize("name", EVERY_SERVICE)
def test_profile_binds_every_label_to_one_endpoint(name):
    service = load(name)
    profile = service.profile(BOOK)
    credentials = profile["credentials"]
    assert len(credentials) == 1 + len(BOOK.secrets()), len(credentials)
    placed = [c["name"] for c in credentials if "auth_style" in c]
    assert placed == ["api_key"], f"only the API key may have a placement: {placed}"
    (endpoint,) = profile["endpoints"]
    assert endpoint["host"] == service.host and endpoint["port"] == service.port
    assert endpoint["enforcement"] == "enforce"
    assert endpoint["request_body_credential_rewrite"] is True


@pytest.mark.parametrize("name", SERVICES)
def test_profile_allows_create_and_status_paths_only(name):
    (endpoint,) = load(name).profile(BOOK)["endpoints"]
    rules = [(r["allow"]["method"], r["allow"]["path"]) for r in endpoint["rules"]]
    expected = [
        ("POST", "/print-mail/v1/postcards"),
        ("GET", "/print-mail/v1/postcards/*"),
    ]
    assert rules == expected, rules
    assert "access" not in endpoint and "deny_rules" not in endpoint


@pytest.mark.parametrize("name", EVERY_SERVICE)
def test_policy_fails_closed_and_grants_no_network_of_its_own(name):
    service = load(name)
    policy = service.policy(BOOK)
    assert policy["network_policies"] == {}
    (entry,) = policy["network_middlewares"].values()
    assert entry["on_error"] == "fail_closed"
    assert entry["endpoints"] == {"include": [service.host]}
    assert policy["landlock"] == {"compatibility": "hard_requirement"}


@pytest.mark.parametrize("name", EVERY_SERVICE)
def test_rendered_files_parse_as_yaml_and_hold_no_address(name):
    service = load(name)
    files = render(service, BOOK)
    assert yaml.safe_load(files["profile"]) == service.profile(BOOK)
    assert yaml.safe_load(files["policy"]) == service.policy(BOOK)
    text = "".join(files.values())
    leaked = [label for label, v in BOOK.private_values().items() if v in text]
    assert not leaked, f"values of {leaked} are in the rendered files"


@pytest.mark.parametrize("name", EVERY_SERVICE)
def test_committed_files_match_the_address_book(name):
    files = render(load(name), BOOK)
    paths = {
        "profile": ROOT / "openshell" / "profiles" / f"{name}.yaml",
        "policy": ROOT / "policies" / f"{name}.yaml",
        "labels": ROOT / "labels" / f"{name}.json",
    }
    for kind, path in paths.items():
        assert path.read_text("utf-8") == files[kind], f"render again: {path}"


def test_labels_document_names_labels_without_values():
    import json

    labels = json.loads(render(load("local-print"), BOOK)["labels"])
    assert labels["base_url"] == "http://host.openshell.internal:8090"
    assert labels["people"]["grandma"]["fields"]["city"] == "GRANDMA_CITY"
    assert labels["sender"]["addressLine1"] == "SENDER_LINE1"
    assert labels["fixed_fields"] == {"countryCode": "US"}


@pytest.mark.parametrize(
    "changes",
    [
        {"token": "x"},
        {"host": "*.postgrid.com"},
        {"host": "127.0.0.1"},
        {"scheme": "ftp"},
        {"port": 0},
        {"create_path": "print-mail"},
        {"status_path": "/print-mail/**"},
        {"key_header": "x api key"},
        {"recipient_fields": {"firstName": "phone"}},
        {"recipient_fields": {}},
        {"reply": {"fields": ["id"], "objects": ["postcard"], "extra": 1}},
        {"sender_block": "to"},
        {"request": {}},
        {"request": {"fields": []}},
        {"request": {"fields": ["to", "size"]}},
        {"request": {"fields": ["size"], "template_values": "mergeVariables"}},
        {"request": {"fields": ["size"], "extra": 1}},
        {
            "reply": {
                "fields": ["id", "object"],
                "objects": ["postcard"],
                "formats": {"id": "id"},
            }
        },
        {
            "reply": {
                "fields": ["id", "object"],
                "objects": ["postcard"],
                "formats": {"id": "uuid", "object": "object"},
            }
        },
    ],
)
def test_service_config_bad_value_raises_service_error(changes):
    with pytest.raises(ServiceError):
        ServiceConfig.from_mapping(raw(**changes))


@pytest.mark.parametrize(
    "data",
    [
        {"a": 1, "b": [1, "two"], "c": {}},
        {"list": [{"k": "v: with colon", "n": [1, 2]}, {"deep": {"x": [{"y": True}]}}]},
        {"/weird key": 'quote " and # hash', "empty": [], "none": {"a": {"b": "c"}}},
    ],
)
def test_to_yaml_round_trips(data):
    assert yaml.safe_load(to_yaml(data)) == data


def test_gift_profile_allows_its_own_create_and_status_paths_only():
    (endpoint,) = load("local-gifts").profile(BOOK)["endpoints"]
    rules = [(r["allow"]["method"], r["allow"]["path"]) for r in endpoint["rules"]]
    assert rules == [("POST", "/v2/gifts"), ("GET", "/v2/gifts/*")], rules


def test_gift_guard_config_is_accepted_by_the_middleware():
    guard = GuardConfig.from_mapping(load("local-gifts").guard_config(BOOK))
    assert guard.request.recipient_block == "recipient"
    assert guard.request.sender_block == "giver"
    assert guard.request.people["theo"]["street_2"] == "THEO_LINE2"
    assert guard.reply.fields == {"id", "object", "state", "test", "deliver_on"}
    assert guard.reply.objects == {"gift"}


@pytest.mark.parametrize("name", EVERY_SERVICE)
def test_guard_config_lists_the_order_fields_and_reply_formats(name):
    service = load(name)
    guard = GuardConfig.from_mapping(service.guard_config(BOOK))
    assert guard.request.fields == set(service.request_fields), guard.request.fields
    expected = {
        k: v if isinstance(v, str) else frozenset(v)
        for k, v in service.reply_formats.items()
    }
    assert dict(guard.reply.formats) == expected, guard.reply.formats
