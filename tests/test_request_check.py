import json

import pytest
from conftest import RAW_CONFIG, ph

from address_unknown.reply_filter import ConfigError
from address_unknown.request_check import RequestConfig, check_request, check_target

JSON = "application/json"


def run(order, config, content_type=JSON):
    body = order if isinstance(order, bytes) else json.dumps(order).encode()
    return check_request(body, content_type, config)


def test_check_request_correct_order_is_allowed(order, config):
    decision = run(order, config)
    assert decision.allowed, decision.reason_code
    assert decision.labels == 9, f"counted {decision.labels} labels"


def test_check_request_order_without_sender_is_allowed(order, config):
    del order["from"]
    decision = run(order, config)
    assert decision.allowed, decision.reason_code


def test_check_request_empty_body_is_allowed(config):
    decision = check_request(b"", None, config)
    assert decision.allowed, decision.reason_code


def deny_code(order, config, content_type=JSON):
    decision = run(order, config, content_type)
    assert not decision.allowed, "order was allowed"
    return decision.reason_code


def test_check_request_label_in_message_is_denied(order, config):
    order["backHTML"] = f"<p>Love, {ph('MIRA_CITY')}</p>"
    assert deny_code(order, config) == "label_outside_address"


def test_check_request_label_in_metadata_is_denied(order, config):
    order["metadata"] = {"note": ph("MIRA_ZIP")}
    assert deny_code(order, config) == "label_outside_address"


def test_check_request_label_as_key_is_denied(order, config):
    order["to"][ph("MIRA_CITY")] = "US"
    assert deny_code(order, config) == "label_outside_address"


def test_check_request_label_in_wrong_field_is_denied(order, config):
    order["to"]["city"] = ph("MIRA_ZIP")
    assert deny_code(order, config) == "label_wrong_field"


def test_check_request_two_people_in_recipient_is_denied(order, config):
    order["to"]["addressLine1"] = ph("EDDIE_LINE1")
    assert deny_code(order, config) == "recipient_mixed_people"


def test_check_request_person_as_sender_is_denied(order, config):
    order["from"]["addressLine1"] = ph("MIRA_LINE1")
    assert deny_code(order, config) == "sender_not_owner"


def test_check_request_sender_as_recipient_is_denied(order, config):
    order["to"] = {"firstName": ph("SENDER_FIRST"), "countryCode": "US"}
    assert deny_code(order, config) == "recipient_is_sender"


def test_check_request_plain_name_in_recipient_is_denied(order, config):
    order["to"]["addressLine1"] = "1 Made Up Street"
    assert deny_code(order, config) == "address_plain_text"


def test_check_request_plain_sender_is_denied(order, config):
    order["from"]["city"] = "Elsewhere"
    assert deny_code(order, config) == "address_plain_text"


def test_check_request_label_with_text_is_denied(order, config):
    order["to"]["firstName"] = "Dear " + ph("MIRA_FIRST")
    assert deny_code(order, config) == "label_mixed_with_text"


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("countryCode", "CA", "address_fixed_value"),
        ("companyName", "Acme", "address_field_unknown"),
        ("firstName", ["x"], "address_field_unexpected"),
    ],
)
def test_check_request_bad_recipient_field_is_denied(order, config, field, value, code):
    order["to"][field] = value
    assert deny_code(order, config) == code


def test_check_request_unknown_label_is_denied(order, config):
    order["to"]["firstName"] = ph("PRINT_API_KEY")
    assert deny_code(order, config) == "label_unknown"


@pytest.mark.parametrize("to", [None, "contact_123", {}])
def test_check_request_missing_recipient_is_denied(order, config, to):
    order["to"] = to
    assert deny_code(order, config) == "recipient_missing"


def test_check_request_recipient_without_labels_is_denied(order, config):
    order["to"] = {"countryCode": "US"}
    assert deny_code(order, config) == "recipient_not_labelled"


def test_check_request_escaped_label_is_denied(order, config):
    body = json.dumps(order).replace(
        '"frontHTML": "', '"frontHTML": "\\u006fpenshell:resolve:env:v17_MIRA_CITY '
    )
    assert deny_code(body.encode(), config) == "label_hidden"


def test_check_request_duplicate_key_is_denied(order, config):
    body = json.dumps(order)[:-1] + f', "size": "{ph("MIRA_CITY")}", "size": "6x4"}}'
    assert deny_code(body.encode(), config) == "body_not_json"


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        (b"to[firstName]=x", "application/x-www-form-urlencoded"),
        (b"{}", None),
        (b"\xff", JSON),
        (b"not json", JSON),
        (b"[]", JSON),
    ],
)
def test_check_request_unreadable_body_is_denied(config, body, content_type):
    decision = check_request(body, content_type, config)
    assert not decision.allowed, "body was allowed"


def test_request_config_shared_label_raises_config_error():
    raw = {**RAW_CONFIG, "sender": {"firstName": "MIRA_FIRST"}}
    with pytest.raises(ConfigError):
        RequestConfig.from_mapping(raw)


@pytest.mark.parametrize(
    "change",
    [
        {"people": {}},
        {"sender": None},
        {"people": {"mira": {"firstName": "bad label"}}},
        {"recipient_block": "from"},
        {"fixed_fields": {"countryCode": "US"}},
    ],
)
def test_request_config_bad_value_raises_config_error(change):
    with pytest.raises(ConfigError):
        RequestConfig.from_mapping({**RAW_CONFIG, **change})


def test_check_target_plain_status_path_is_allowed():
    assert check_target("/print-mail/v1/postcards/postcard_1", "expand=none") is None


@pytest.mark.parametrize(
    ("path", "query"),
    [
        ("/print-mail/v1/postcards/" + ph("MIRA_ZIP"), ""),
        ("/print-mail/v1/postcards/x", "q=" + ph("MIRA_CITY")),
        ("/print-mail/v1/postcards/x", "q=openshell%3Aresolve%3Aenv%3AMIRA_CITY"),
        ("/print-mail/v1/postcards/x", "q=openshell%253Aresolve%253Aenv%253AMIRA_CITY"),
        ("/print-mail/v1/postcards/OpenShell%3aResolve%3aenv%3aMIRA_ZIP", ""),
    ],
)
def test_check_target_label_in_url_is_denied(path, query):
    decision = check_target(path, query)
    assert decision is not None and not decision.allowed
    assert decision.reason_code == "label_in_url"
