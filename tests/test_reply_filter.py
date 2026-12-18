import json

import pytest

from address_unknown.reply_filter import ConfigError, ReplyConfig, filter_reply

JSON = "application/json; charset=utf-8"

# Shaped like a PostGrid test-mode reply. Fictional person.
ORDER_REPLY = {
    "id": "postcard_abc",
    "object": "postcard",
    "live": False,
    "status": "ready",
    "sendDate": "2026-12-19T00:00:00.000Z",
    "size": "6x4",
    "frontHTML": "<p>Happy holidays, {{to.firstName}}!</p>",
    "to": {
        "firstName": "Mira",
        "lastName": "Holloway",
        "addressLine1": "18 LARKSPUR LN",
        "postalOrZip": "05099-1234",
    },
    "from": {"firstName": "Owen", "addressLine1": "5 Quarry Road"},
    "url": "https://example.invalid/proof.pdf",
}


def run(reply: object, content_type: str | None = JSON, config=None):
    body = reply if isinstance(reply, bytes) else json.dumps(reply).encode()
    return filter_reply(body, content_type, config or ReplyConfig())


def test_filter_reply_order_keeps_only_allowlisted_fields():
    result = run(ORDER_REPLY)
    expected = {
        "id": "postcard_abc",
        "object": "postcard",
        "live": False,
        "status": "ready",
        "sendDate": "2026-12-19T00:00:00.000Z",
    }
    assert json.loads(result.body) == expected, f"got {result.body!r}"
    assert result.reason_code == "reply_filtered", result.reason_code


def test_filter_reply_order_reports_removed_fields():
    removed = set(run(ORDER_REPLY).removed_fields)
    assert {"to", "from", "url", "frontHTML"} <= removed, f"removed {removed}"


def test_filter_reply_rewritten_address_leaves_no_trace():
    body = run(ORDER_REPLY).body.decode().upper()
    for text in ("MIRA", "HOLLOWAY", "LARKSPUR", "05099", "OWEN", "QUARRY"):
        assert text not in body, f"{text} survived the filter"


def test_filter_reply_error_keeps_only_type():
    reply = {
        "error": {
            "type": "invalid_address_error",
            "message": "Cannot create plausible address from '18 Larkspur Lane'.",
        }
    }
    result = run(reply)
    expected = {"error": {"type": "invalid_address_error"}}
    assert json.loads(result.body) == expected, f"got {result.body!r}"
    assert result.reason_code == "reply_error_reduced", result.reason_code


@pytest.mark.parametrize(
    ("reply", "reason_code"),
    [
        ({"object": "contact", "id": "contact_1"}, "reply_unknown_object"),
        ({"object": "list", "data": [ORDER_REPLY]}, "reply_unknown_object"),
        ({"id": "postcard_abc"}, "reply_unknown_object"),
        ({"error": "Mira Holloway"}, "reply_unexpected_shape"),
    ],
)
def test_filter_reply_unknown_shape_is_blocked(reply, reason_code):
    result = run(reply)
    assert result.blocked, f"delivered {result.body!r}"
    assert result.reason_code == reason_code, result.reason_code


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        (b"not json", JSON),
        (b"\xff\xfe", JSON),
        (json.dumps(ORDER_REPLY).encode(), "text/html"),
        (json.dumps(ORDER_REPLY).encode(), None),
        (b"[1, 2]", JSON),
    ],
)
def test_filter_reply_unreadable_body_is_blocked(body, content_type):
    result = filter_reply(body, content_type, ReplyConfig())
    assert result.blocked, f"delivered {result.body!r}"


def test_reply_config_field_without_format_raises_config_error():
    with pytest.raises(ConfigError):
        ReplyConfig.from_mapping({"reply_fields": ["object", "to"]})


def test_filter_reply_allowlisted_object_field_is_blocked():
    config = ReplyConfig.from_mapping(
        {
            "reply_fields": ["object", "to"],
            "reply_formats": {"object": "object", "to": ["ready"]},
        }
    )
    result = run(ORDER_REPLY, config=config)
    assert result.blocked, f"delivered {result.body!r}"
    assert result.reason_code == "reply_unexpected_shape", result.reason_code


@pytest.mark.parametrize(
    "change",
    [
        {"status": "Fictionville"},
        {"status": "05099"},
        {"id": "Holloway"},
        {"id": "05099-1234"},
        {"live": "false"},
        {"live": 0},
        {"sendDate": "18 Larkspur Lane"},
        {"object": "contact"},
    ],
)
def test_filter_reply_value_outside_its_format_is_blocked(change):
    reply = {"id": "postcard_1", "object": "postcard", "status": "ready", **change}
    result = filter_reply(json.dumps(reply).encode(), JSON, ReplyConfig())
    assert result.blocked, f"delivered {result.body!r}"


@pytest.mark.parametrize(
    "formats",
    [
        {"object": "object", "id": "id"},
        {"object": "object", "id": "id", "status": ["ready"], "extra": ["x"]},
        {"object": ["postcard"], "id": "id", "status": ["ready"]},
        {"object": "object", "id": "uuid", "status": ["ready"]},
        {"object": "object", "id": "id", "status": "word"},
        {"object": "object", "id": "id", "status": []},
        {"object": "object", "id": "id", "status": ["Ready"]},
        {"object": "object", "id": "id", "status": "ready"},
    ],
)
def test_reply_config_formats_not_matching_fields_raise_config_error(formats):
    with pytest.raises(ConfigError):
        ReplyConfig.from_mapping(
            {"reply_fields": ["object", "id", "status"], "reply_formats": formats}
        )


@pytest.mark.parametrize(
    "change",
    [
        {"id": "a" * 200 + "_05099"},
        {"id": "fictionville_05099"},
        {"id": "contact_ab12"},
        {"id": "postcard_" + "a" * 65},
        {"status": "fictionville"},
        {"status": "larkspur_lane"},
    ],
)
def test_filter_reply_value_outside_its_words_or_object_prefix_is_blocked(change):
    reply = {"id": "postcard_1", "object": "postcard", "status": "ready", **change}
    result = filter_reply(json.dumps(reply).encode(), JSON, ReplyConfig())
    assert result.blocked, f"delivered {result.body!r}"
    assert result.reason_code == "reply_value_unexpected", result.reason_code


@pytest.mark.parametrize("kind", ["fictionville", "Invalid_key", "a_" + "b" * 70])
def test_filter_reply_error_type_without_snake_case_shape_is_dropped(kind):
    result = run({"error": {"type": kind}})
    assert json.loads(result.body) == {"error": {}}, f"got {result.body!r}"


def test_filter_reply_error_type_in_snake_case_is_kept():
    result = run({"error": {"type": "invalid_api_key", "message": "No."}})
    assert json.loads(result.body) == {"error": {"type": "invalid_api_key"}}


def test_filter_reply_error_type_with_address_is_dropped():
    reply = {"error": {"type": "Bad address 18 Larkspur Lane"}}
    result = run(reply)
    assert json.loads(result.body) == {"error": {}}, f"got {result.body!r}"


def test_reply_config_unknown_key_raises_config_error():
    with pytest.raises(ConfigError):
        ReplyConfig.from_mapping({"reply_fields": ["object"], "extra": True})


@pytest.mark.parametrize(
    "raw",
    [
        {"reply_fields": "id"},
        {"reply_fields": []},
        {"reply_fields": ["id", 3]},
        {"reply_fields": ["id"]},
        {"reply_objects": [""]},
    ],
)
def test_reply_config_bad_list_raises_config_error(raw):
    with pytest.raises(ConfigError):
        ReplyConfig.from_mapping(raw)


def test_reply_config_empty_mapping_uses_defaults():
    config = ReplyConfig.from_mapping({})
    assert config == ReplyConfig(), f"got {config}"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "ready: mailed to 41 THISTLEDOWN ROW"},
        {"id": "postcard_1 41 Thistledown"},
        {"sendDate": "x" * 65},
        {"status": None},
    ],
)
def test_filter_reply_kept_value_with_unexpected_shape_is_blocked(change):
    reply = {"id": "postcard_1", "object": "postcard", "status": "ready", **change}
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    assert result.blocked and result.reason_code == "reply_value_unexpected"


def test_filter_reply_iso_date_and_boolean_pass():
    reply = {
        "id": "postcard_9f2",
        "object": "postcard",
        "live": False,
        "status": "ready",
        "sendDate": "2026-12-18T07:59:18.000Z",
    }
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    assert json.loads(result.body) == reply


def test_filter_reply_error_type_with_text_is_dropped():
    reply = {"error": {"type": "Invalid address '41 Thistledown Row'"}}
    result = filter_reply(json.dumps(reply).encode(), "application/json", ReplyConfig())
    assert json.loads(result.body) == {"error": {}}
