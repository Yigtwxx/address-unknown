import json

import pytest
from conftest import RAW_CONFIG, ph
from google.protobuf import struct_pb2

from address_unknown.gen import supervisor_middleware_pb2 as pb
from address_unknown.middleware import Guard, manifest

WHOLE = pb.HTTP_BODY_MODE_WHOLE_BODY
JSON_HEADER = pb.HttpHeader(name="Content-Type", value="application/json")


def struct(raw: dict) -> struct_pb2.Struct:
    message = struct_pb2.Struct()
    message.update(raw)
    return message


def request_events(body: bytes, modes=(WHOLE,), unavailable=()):
    preflight = pb.HttpRequestHookPreflight(
        request=pb.HttpRequestPreflightHead(
            target=pb.HttpRequestTarget(method="POST", path="/print-mail/v1/postcards"),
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


def response_events(body: bytes, status: int = 201):
    preflight = pb.HttpResponseHookPreflight(
        response=pb.HttpResponsePreflightHead(
            status_code=status, headers=[JSON_HEADER]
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
