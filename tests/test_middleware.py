import json

import pytest
from conftest import RAW_CONFIG, ph
from google.protobuf import struct_pb2

from address_unknown.gen import extension_pb2 as ext
from address_unknown.gen import supervisor_middleware_pb2 as pb
from address_unknown.middleware import Guard, manifest

WHOLE = pb.HTTP_BODY_MODE_WHOLE_BODY
JSON_HEADER = pb.HttpHeader(name="Content-Type", value="application/json")


def struct(raw: dict) -> struct_pb2.Struct:
    message = struct_pb2.Struct()
    message.update(raw)
    return message


def request_events(body: bytes, modes=(WHOLE,), unavailable=(), method="POST"):
    preflight = pb.HttpRequestHookPreflight(
        request=pb.HttpRequestPreflightHead(
            target=pb.HttpRequestTarget(method=method, path="/print-mail/v1/postcards"),
            headers=[JSON_HEADER],
        ),
        config=struct(RAW_CONFIG),
        permitted_body_modes=list(modes),
        unavailable_body_modes=list(unavailable),
        limits=pb.HttpBodyLimits(max_whole_body_bytes=262144),
    )
    yield pb.HttpRequestHookEvent(preflight=preflight)
    yield pb.HttpRequestHookEvent(begin=pb.HttpBegin())
    yield pb.HttpRequestHookEvent(whole_body=pb.HttpWholeBody(data=body))


def response_events(body: bytes, status: int = 201, extra_headers=()):
    preflight = pb.HttpResponseHookPreflight(
        response=pb.HttpResponsePreflightHead(
            status_code=status, headers=[JSON_HEADER, *extra_headers]
        ),
        config=struct(RAW_CONFIG),
        permitted_body_modes=[WHOLE],
        limits=pb.HttpBodyLimits(max_whole_body_bytes=262144),
    )
    yield pb.HttpResponseHookEvent(preflight=preflight)
    yield pb.HttpResponseHookEvent(begin=pb.HttpBegin())
    yield pb.HttpResponseHookEvent(whole_body=pb.HttpWholeBody(data=body))


def kinds(results) -> list[str]:
    return [result.WhichOneof("result") for result in results]


def test_manifest_advertises_request_and_response_bindings():
    operations = {binding.operation for binding in manifest().bindings}
    expected = {
        pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_REQUEST,
        pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_RESPONSE,
    }
    assert operations == expected, f"got {operations}"


def test_request_hook_correct_order_passes_unchanged(order):
    results = list(
        Guard().EvaluateHttpRequestHook(
            request_events(json.dumps(order).encode()), None
        )
    )
    assert kinds(results) == ["preflight_result", "whole_body_result"], kinds(results)
    assert results[1].whole_body_result.WhichOneof("body") == "unchanged"


def test_request_hook_label_in_message_is_denied_with_code(order):
    order["backHTML"] = ph("MIRA_CITY")
    results = list(
        Guard().EvaluateHttpRequestHook(
            request_events(json.dumps(order).encode()), None
        )
    )
    assert kinds(results) == ["preflight_result", "deny"], kinds(results)
    code = results[1].deny.diagnostics.reason_code
    assert code == "label_outside_address", code


@pytest.mark.parametrize(
    ("reason", "code"),
    [
        (pb.HTTP_BODY_UNAVAILABLE_REASON_ENCODED, "body_encoded"),
        (pb.HTTP_BODY_UNAVAILABLE_REASON_OVER_LIMIT, "body_over_limit"),
    ],
)
def test_request_hook_uninspectable_body_is_denied_at_preflight(reason, code):
    unavailable = [pb.HttpBodyModeUnavailable(mode=WHOLE, reason=reason)]
    events = request_events(b"{}", modes=(), unavailable=unavailable)
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert kinds(results) == ["deny"], kinds(results)
    assert results[0].deny.diagnostics.reason_code == code


def test_response_hook_replaces_reply_with_allowlisted_fields():
    reply = {"id": "postcard_1", "object": "postcard", "to": {"firstName": "Mira"}}
    results = list(
        Guard().EvaluateHttpResponseHook(
            response_events(json.dumps(reply).encode()), None
        )
    )
    assert kinds(results) == ["preflight_result", "whole_body_result"], kinds(results)
    body = json.loads(results[1].whole_body_result.replacement)
    assert body == {"id": "postcard_1", "object": "postcard"}, body


def test_response_hook_unreadable_reply_is_blocked():
    results = list(Guard().EvaluateHttpResponseHook(response_events(b"<html>"), None))
    assert kinds(results) == ["preflight_result", "block_delivery"], kinds(results)


def status_events(query: str = ""):
    bodyless = pb.HttpBodyModeUnavailable(
        mode=WHOLE, reason=pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
    )
    preflight = pb.HttpRequestHookPreflight(
        request=pb.HttpRequestPreflightHead(
            target=pb.HttpRequestTarget(
                method="GET", path="/print-mail/v1/postcards/postcard_1", query=query
            ),
        ),
        config=struct(RAW_CONFIG),
        unavailable_body_modes=[bodyless],
    )
    yield pb.HttpRequestHookEvent(preflight=preflight)


def test_request_hook_status_request_without_body_continues():
    results = list(Guard().EvaluateHttpRequestHook(status_events(), None))
    assert kinds(results) == ["preflight_result"], kinds(results)
    assert results[0].preflight_result.HasField("continue_without_body")


def test_request_hook_label_in_query_is_denied_with_code():
    events = status_events(query="note=" + ph("MIRA_CITY"))
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert kinds(results) == ["deny"], kinds(results)
    assert results[0].deny.diagnostics.reason_code == "label_in_url"


def test_request_hook_invalid_config_is_denied():
    preflight = pb.HttpRequestHookPreflight(config=struct({"people": {}}))
    events = iter([pb.HttpRequestHookEvent(preflight=preflight)])
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert kinds(results) == ["deny"], kinds(results)
    assert results[0].deny.diagnostics.reason_code == "config_invalid"


def test_response_hook_invalid_config_is_blocked():
    preflight = pb.HttpResponseHookPreflight(config=struct({"surprise": True}))
    events = iter([pb.HttpResponseHookEvent(preflight=preflight)])
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    assert kinds(results) == ["block_delivery"], kinds(results)


def test_response_hook_error_reply_keeps_only_the_type():
    reply = {
        "object": "error",
        "error": {"type": "invalid_address", "message": "41 Thistledown Row is bad"},
    }
    events = response_events(json.dumps(reply).encode(), status=422)
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    body = json.loads(results[1].whole_body_result.replacement)
    assert body == {"error": {"type": "invalid_address"}}, body


def test_request_hook_stream_without_preflight_is_denied():
    events = iter([pb.HttpRequestHookEvent(begin=pb.HttpBegin())])
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert kinds(results) == ["deny"], kinds(results)


def response_preflight(modes=(WHOLE,), unavailable=()):
    return pb.HttpResponseHookPreflight(
        response=pb.HttpResponsePreflightHead(status_code=201, headers=[JSON_HEADER]),
        config=struct(RAW_CONFIG),
        permitted_body_modes=list(modes),
        unavailable_body_modes=list(unavailable),
        limits=pb.HttpBodyLimits(max_whole_body_bytes=262144),
    )


@pytest.mark.parametrize(
    "reason",
    [
        pb.HTTP_BODY_UNAVAILABLE_REASON_ENCODED,
        pb.HTTP_BODY_UNAVAILABLE_REASON_OVER_LIMIT,
    ],
)
def test_response_hook_uninspectable_reply_is_blocked(reason):
    unavailable = [pb.HttpBodyModeUnavailable(mode=WHOLE, reason=reason)]
    preflight = response_preflight(modes=(), unavailable=unavailable)
    events = iter([pb.HttpResponseHookEvent(preflight=preflight)])
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    assert kinds(results) == ["block_delivery"], kinds(results)
    assert results[0].block_delivery.diagnostics.reason_code == "reply_not_inspectable"


def test_response_hook_bodyless_reply_continues():
    bodyless = pb.HttpBodyModeUnavailable(
        mode=WHOLE, reason=pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
    )
    preflight = response_preflight(modes=(), unavailable=[bodyless])
    events = iter([pb.HttpResponseHookEvent(preflight=preflight)])
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    assert results[0].preflight_result.HasField("continue_without_body")


def test_response_hook_session_end_instead_of_body_is_blocked():
    events = iter(
        [
            pb.HttpResponseHookEvent(preflight=response_preflight()),
            pb.HttpResponseHookEvent(session_end=pb.MiddlewareSessionEnd()),
        ]
    )
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    assert kinds(results) == ["preflight_result", "block_delivery"], kinds(results)


def test_request_hook_session_end_instead_of_body_is_denied(order):
    events = request_events(json.dumps(order).encode())
    first = next(events)
    stream = iter(
        [first, pb.HttpRequestHookEvent(session_end=pb.MiddlewareSessionEnd())]
    )
    results = list(Guard().EvaluateHttpRequestHook(stream, None))
    assert kinds(results) == ["preflight_result", "deny"], kinds(results)


def test_request_hook_unknown_unavailable_reason_is_denied():
    events = request_events(b"{}", modes=(), unavailable=())
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert results[0].deny.diagnostics.reason_code == "body_not_inspectable"


class Aborted(Exception):
    pass


class FakeContext:
    def abort(self, code, details):
        raise Aborted(details)


def test_describe_accepts_protocol_one_with_http_hooks():
    peer = ext.PeerMetadata(
        protocol_version=ext.ProtocolVersion(major=1, minor=0),
        supported_capabilities=["openshell.supervisor-middleware.http-hooks"],
    )
    request = pb.MiddlewareDescribeRequest(gateway=peer)
    assert Guard().Describe(request, FakeContext()).name == "address-unknown-guard"


def test_describe_refuses_peer_without_http_hooks():
    peer = ext.PeerMetadata(protocol_version=ext.ProtocolVersion(major=2))
    with pytest.raises(Aborted):
        Guard().Describe(pb.MiddlewareDescribeRequest(gateway=peer), FakeContext())


def test_validate_config_accepts_good_and_refuses_unknown_key():
    good = Guard().ValidateConfig(
        pb.ValidateConfigRequest(config=struct(RAW_CONFIG)), None
    )
    bad = Guard().ValidateConfig(
        pb.ValidateConfigRequest(config=struct({**RAW_CONFIG, "x": 1})), None
    )
    assert good.valid and not bad.valid


def removed_headers(mutations) -> set[str]:
    return {m.remove.name for m in mutations if m.HasField("remove")}


def test_request_hook_bodyless_create_is_denied():
    bodyless = pb.HttpBodyModeUnavailable(
        mode=WHOLE, reason=pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
    )
    events = request_events(b"", modes=(), unavailable=[bodyless])
    results = list(Guard().EvaluateHttpRequestHook(events, None))
    assert kinds(results) == ["deny"], kinds(results)
    assert results[0].deny.diagnostics.reason_code == "body_missing"


@pytest.mark.parametrize(
    ("method", "expected"), [("POST", "deny"), ("GET", "whole_body_result")]
)
def test_request_hook_empty_body_passes_only_for_reads(method, expected):
    results = list(
        Guard().EvaluateHttpRequestHook(request_events(b"", method=method), None)
    )
    assert kinds(results)[-1] == expected, kinds(results)


def test_response_hook_removes_reply_headers_outside_the_allowlist():
    reply = {"id": "postcard_1", "object": "postcard"}
    extra = [
        pb.HttpHeader(name="X-Recipient", value="18 Larkspur Lane"),
        pb.HttpHeader(name="Set-Cookie", value="a=b"),
        pb.HttpHeader(name="Date", value="Fri, 18 Dec 2026 10:00:00 GMT"),
        pb.HttpHeader(name="Cache-Control", value="private, 18 Larkspur Lane"),
        pb.HttpHeader(name="Vary", value="Larkspur"),
    ]
    events = response_events(json.dumps(reply).encode(), extra_headers=extra)
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    removed = removed_headers(results[-1].whole_body_result.header_mutations)
    expected = {"x-recipient", "set-cookie", "etag", "cache-control", "vary"}
    assert expected <= removed, removed
    assert not {"content-type", "date"} & removed, removed


def test_response_hook_bodyless_reply_loses_unlisted_headers():
    bodyless = pb.HttpBodyModeUnavailable(
        mode=WHOLE, reason=pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
    )
    preflight = response_preflight(modes=(), unavailable=[bodyless])
    preflight.response.headers.append(pb.HttpHeader(name="Location", value="/x"))
    events = iter([pb.HttpResponseHookEvent(preflight=preflight)])
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    removed = removed_headers(results[0].preflight_result.header_mutations)
    assert "location" in removed, removed


def test_response_hook_too_many_unlisted_headers_is_blocked():
    extra = [pb.HttpHeader(name=f"X-H{i}", value="v") for i in range(70)]
    events = response_events(b"{}", extra_headers=extra)
    results = list(Guard().EvaluateHttpResponseHook(events, None))
    assert kinds(results) == ["block_delivery"], kinds(results)
    reason = results[0].block_delivery.diagnostics.reason_code
    assert reason == "reply_headers_unexpected", reason


def test_request_hook_refusal_log_names_labels_never_text(order, caplog):
    order["backHTML"] = "<p>Grandma lives at {{eddieCity}}</p>"
    order["mergeVariables"] = {"eddieCity": ph("EDDIE_CITY")}
    with caplog.at_level("INFO", logger="address-unknown-guard"):
        list(
            Guard().EvaluateHttpRequestHook(
                request_events(json.dumps(order).encode()), None
            )
        )
    (line,) = [r.getMessage() for r in caplog.records if "refused" in r.getMessage()]
    detail = "recipient=mira label=EDDIE_CITY label_of=eddie field=backHTML"
    assert detail in line, line
    assert "Grandma lives" not in line and "openshell:resolve" not in line, line


ALLOWANCE = {
    "batch": "20261219T100000Z-0123abcd",
    "per_recipient": 1,
    "people": ["mira"],
}
WITH_ALLOWANCE = {**RAW_CONFIG, "allowance": ALLOWANCE}


def allowance_request(body: bytes, request_id: str, config=WITH_ALLOWANCE):
    preflight = pb.HttpRequestHookPreflight(
        request=pb.HttpRequestPreflightHead(
            target=pb.HttpRequestTarget(method="POST", path="/print-mail/v1/postcards"),
            headers=[JSON_HEADER],
        ),
        config=struct(config),
        context=pb.RequestContext(request_id=request_id),
        permitted_body_modes=[WHOLE],
        limits=pb.HttpBodyLimits(max_whole_body_bytes=262144),
    )
    yield pb.HttpRequestHookEvent(preflight=preflight)
    yield pb.HttpRequestHookEvent(begin=pb.HttpBegin())
    yield pb.HttpRequestHookEvent(whole_body=pb.HttpWholeBody(data=body))


def allowance_reply(
    request_id: str,
    status: int,
    body: bytes = b'{"id": "postcard_1", "object": "postcard"}',
):
    preflight = pb.HttpResponseHookPreflight(
        response=pb.HttpResponsePreflightHead(
            status_code=status, headers=[JSON_HEADER]
        ),
        config=struct(WITH_ALLOWANCE),
        context=pb.RequestContext(request_id=request_id),
        permitted_body_modes=[WHOLE],
        limits=pb.HttpBodyLimits(max_whole_body_bytes=262144),
    )
    yield pb.HttpResponseHookEvent(preflight=preflight)
    yield pb.HttpResponseHookEvent(begin=pb.HttpBegin())
    yield pb.HttpResponseHookEvent(whole_body=pb.HttpWholeBody(data=body))


def last_code(results) -> str:
    last = results[-1]
    kind = last.WhichOneof("result")
    if kind == "deny":
        return last.deny.diagnostics.reason_code
    return last.whole_body_result.diagnostics.reason_code


def test_second_order_after_a_sent_reply_uses_the_allowance(order, tmp_path):
    from address_unknown.ledger import Ledger

    guard = Guard(ledger=Ledger(tmp_path))
    body = json.dumps(order).encode()
    first = list(guard.EvaluateHttpRequestHook(allowance_request(body, "r1"), None))
    assert last_code(first) == "request_allowed"
    reply = list(guard.EvaluateHttpResponseHook(allowance_reply("r1", 201), None))
    assert kinds(reply) == ["preflight_result", "whole_body_result"]
    second = list(guard.EvaluateHttpRequestHook(allowance_request(body, "r2"), None))
    assert last_code(second) == "allowance_used"


def test_blocked_reply_still_settles(order, tmp_path):
    from address_unknown.ledger import Ledger

    guard = Guard(ledger=Ledger(tmp_path))
    body = json.dumps(order).encode()
    list(guard.EvaluateHttpRequestHook(allowance_request(body, "r1"), None))
    blocked = list(
        guard.EvaluateHttpResponseHook(allowance_reply("r1", 201, b"<html>"), None)
    )
    assert kinds(blocked)[-1] == "block_delivery"
    second = list(guard.EvaluateHttpRequestHook(allowance_request(body, "r2"), None))
    assert last_code(second) == "allowance_used"


def test_order_for_someone_not_approved_is_refused(order, tmp_path):
    from address_unknown.ledger import Ledger

    config = {**RAW_CONFIG, "allowance": {**ALLOWANCE, "people": ["eddie"]}}
    body = json.dumps(order).encode()
    guard = Guard(ledger=Ledger(tmp_path))
    results = list(
        guard.EvaluateHttpRequestHook(allowance_request(body, "r1", config), None)
    )
    assert last_code(results) == "recipient_not_approved"


def test_allowance_without_a_ledger_refuses_every_order(order):
    body = json.dumps(order).encode()
    results = list(Guard().EvaluateHttpRequestHook(allowance_request(body, "r1"), None))
    assert last_code(results) == "ledger_unavailable"


def test_no_allowance_keeps_no_ledger(order, tmp_path):
    from address_unknown.ledger import Ledger

    guard = Guard(ledger=Ledger(tmp_path))
    body = json.dumps(order).encode()
    for request_id in ("r1", "r2"):
        events = allowance_request(body, request_id, RAW_CONFIG)
        assert last_code(list(guard.EvaluateHttpRequestHook(events, None))) == (
            "request_allowed"
        )
    assert list(tmp_path.iterdir()) == []
