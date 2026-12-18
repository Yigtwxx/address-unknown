"""OpenShell supervisor middleware that keeps addresses away from the agent.

Request side, before credentials are filled in: an order is refused unless
every address label sits in the right field of the right block.
Response side: every reply passes through an allowlist before the sandbox
receives it.

Anything the middleware cannot read is refused. It logs reason codes and
counts, never bodies, labels or values. Run `scripts/gen_proto.sh` once before
starting it.

With an `allowance` in its config (the owner's approval), the guard also keeps
a ledger (`--ledger DIR`): an allowed order is reserved for its recipient and
settled on its reply, so each approved person gets at most the approved number
of cards. Without `--ledger` such an order is refused.
"""

from __future__ import annotations

import argparse
import logging
import signal
from collections.abc import Callable, Iterator
from concurrent import futures
from pathlib import Path
from types import FrameType
from typing import Protocol

import grpc
from google.protobuf import json_format
from google.protobuf.message import Message

from address_unknown import __version__
from address_unknown.config import GuardConfig
from address_unknown.gen import extension_pb2 as ext
from address_unknown.gen import supervisor_middleware_pb2 as pb
from address_unknown.gen import supervisor_middleware_pb2_grpc as pb_grpc
from address_unknown.ledger import UNAVAILABLE, Ledger
from address_unknown.reply_filter import ConfigError, filter_reply
from address_unknown.request_check import Decision, check_request, check_target

NAME = "address-unknown-guard"
CONTRACT = "openshell.supervisor-middleware.contract"
HTTP_HOOKS = "openshell.supervisor-middleware.http-hooks"
MAX_PAYLOAD_BYTES = 256 * 1024
GRPC_MESSAGE_BYTES = 5 * 1024 * 1024
# Integrity headers describe the original body, not the filtered one.
INTEGRITY_HEADERS = ("etag", "content-md5", "digest", "content-digest", "signature")
# Reply headers that reach the sandbox. Every other one is removed, so a
# service cannot pass an address back in a header. Framing and hop-by-hop
# headers are listed because OpenShell does not let a stage change them.
REPLY_HEADERS = frozenset(
    {
        "content-type",
        "content-length",
        "content-encoding",
        "content-range",
        "transfer-encoding",
        "connection",
        "keep-alive",
        "proxy-connection",
        "te",
        "trailer",
        "upgrade",
        "date",
    }
)
MAX_HEADER_MUTATIONS = 64
# Methods that read: only these may go without a body.
BODYLESS_METHODS = frozenset({"GET", "HEAD"})

log = logging.getLogger(NAME)


class _Event(Protocol):
    def WhichOneof(self, name: str) -> str | None: ...  # noqa: N802 - protobuf API


def manifest() -> pb.MiddlewareManifest:
    def binding(operation: int, phase: int) -> pb.MiddlewareBinding:
        return pb.MiddlewareBinding(
            operation=operation, phase=phase, max_payload_bytes=MAX_PAYLOAD_BYTES
        )

    return pb.MiddlewareManifest(
        name=NAME,
        bindings=[
            binding(
                pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_REQUEST,
                pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_CREDENTIALS,
            ),
            binding(
                pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_RESPONSE,
                pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_RETURN,
            ),
        ],
        extension=ext.PeerMetadata(
            protocol_version=ext.ProtocolVersion(major=1, minor=0),
            implementation_name=NAME,
            implementation_version=__version__,
            supported_capabilities=[CONTRACT, HTTP_HOOKS],
            required_capabilities=[HTTP_HOOKS],
        ),
    )


def config_from_struct(struct: Message) -> GuardConfig:
    return GuardConfig.from_mapping(json_format.MessageToDict(struct))


def header(headers: list[pb.HttpHeader], name: str) -> str | None:
    for item in headers:
        if item.name.lower() == name:
            return item.value
    return None


def deny(reason_code: str) -> pb.HttpRequestHookResult:
    return pb.HttpRequestHookResult(deny=_denial(reason_code))


def block(reason_code: str) -> pb.HttpResponseHookResult:
    return pb.HttpResponseHookResult(block_delivery=_denial(reason_code))


def _denial(reason_code: str) -> pb.HttpDenial:
    return pb.HttpDenial(diagnostics=pb.MiddlewareDiagnostics(reason_code=reason_code))


def _inspect(limit: int) -> pb.HttpPreflightResult:
    return pb.HttpPreflightResult(
        inspect=pb.HttpInspect(whole_body=pb.HttpWholeBodyMode(max_body_bytes=limit))
    )


def _unavailable_reason(
    preflight: pb.HttpRequestHookPreflight | pb.HttpResponseHookPreflight,
) -> int | None:
    for item in preflight.unavailable_body_modes:
        if item.mode == pb.HTTP_BODY_MODE_WHOLE_BODY:
            return item.reason
    return None


def _removed_count(headers: list[pb.HttpHeader]) -> int:
    """How many of the reply's own headers the filter removes."""
    return len({item.name.lower() for item in headers} - REPLY_HEADERS)


def _reply_header_removals(
    headers: list[pb.HttpHeader],
) -> list[pb.HeaderMutation] | None:
    """Remove every reply header outside REPLY_HEADERS, or None if too many."""
    names = sorted(
        {item.name.lower() for item in headers} - REPLY_HEADERS - set(INTEGRITY_HEADERS)
    )
    names += INTEGRITY_HEADERS
    if len(names) > MAX_HEADER_MUTATIONS:
        return None
    return [pb.HeaderMutation(remove=pb.RemoveHeader(name=name)) for name in names]


def _whole_body(events: Iterator[_Event]) -> bytes | None:
    """Wait for the single body that follows an inspect result."""
    for event in events:
        kind = event.WhichOneof("event")
        if kind == "begin":
            continue
        if kind == "whole_body":
            return event.whole_body.data  # type: ignore[attr-defined]
        return None
    return None


class Guard(pb_grpc.SupervisorMiddlewareServicer, pb_grpc.HttpHooksServicer):
    """Implements discovery, configuration and both HTTP hooks."""

    def __init__(self, ledger: Ledger | None = None) -> None:
        self.ledger = ledger

    def _reserve(
        self, config: GuardConfig, decision: Decision, request_id: str
    ) -> str | None:
        """A reason code when the owner's allowance refuses the order."""
        allowance = config.allowance
        if allowance is None or decision.reason_code != "request_allowed":
            return None
        if self.ledger is None:
            return UNAVAILABLE
        return self.ledger.reserve(
            allowance.batch,
            decision.recipient,
            allowance.people,
            allowance.per_recipient,
            request_id,
        )

    def Describe(  # noqa: N802 - gRPC method name
        self, request: pb.MiddlewareDescribeRequest, context: grpc.ServicerContext
    ) -> pb.MiddlewareManifest:
        peer = request.gateway
        if peer.protocol_version.major != 1 or HTTP_HOOKS not in set(
            peer.supported_capabilities
        ):
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "peer must speak protocol 1 with HTTP hooks",
            )
        return manifest()

    def ValidateConfig(  # noqa: N802 - gRPC method name
        self, request: pb.ValidateConfigRequest, context: grpc.ServicerContext
    ) -> pb.ValidateConfigResponse:
        try:
            config_from_struct(request.config)
        except ConfigError as error:
            return pb.ValidateConfigResponse(valid=False, reason=str(error))
        return pb.ValidateConfigResponse(valid=True)

    def EvaluateHttpRequestHook(  # noqa: N802 - gRPC method name
        self,
        request_iterator: Iterator[pb.HttpRequestHookEvent],
        context: grpc.ServicerContext,
    ) -> Iterator[pb.HttpRequestHookResult]:
        first = next(request_iterator, None)
        if first is None or first.WhichOneof("event") != "preflight":
            yield _logged(deny, "request", "protocol_unexpected_event")
            return
        preflight = first.preflight
        try:
            config = config_from_struct(preflight.config)
        except ConfigError:
            yield _logged(deny, "request", "config_invalid")
            return
        target = preflight.request.target
        request_id = preflight.context.request_id
        if check_target(target.path, target.query) is not None:
            yield _logged(deny, "request", "label_in_url", request_id=request_id)
            return
        reads = target.method.upper() in BODYLESS_METHODS

        if pb.HTTP_BODY_MODE_WHOLE_BODY not in preflight.permitted_body_modes:
            reason = _unavailable_reason(preflight)
            if reason == pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS:
                if not reads:
                    yield _logged(
                        deny, "request", "body_missing", request_id=request_id
                    )
                    return
                log.info("request allowed reason=request_no_body id=%s", request_id)
                yield pb.HttpRequestHookResult(
                    preflight_result=pb.HttpPreflightResult(
                        continue_without_body=pb.HttpContinue()
                    )
                )
                return
            code = {
                pb.HTTP_BODY_UNAVAILABLE_REASON_ENCODED: "body_encoded",
                pb.HTTP_BODY_UNAVAILABLE_REASON_OVER_LIMIT: "body_over_limit",
            }.get(reason or 0, "body_not_inspectable")
            yield _logged(deny, "request", code, request_id=request_id)
            return

        content_type = header(list(preflight.request.headers), "content-type")
        yield pb.HttpRequestHookResult(
            preflight_result=_inspect(preflight.limits.max_whole_body_bytes)
        )
        body = _whole_body(request_iterator)
        if body is None:
            yield _logged(
                deny, "request", "protocol_unexpected_event", request_id=request_id
            )
            return
        if not body and reads:
            decision = Decision(True, "request_no_body")
        else:
            decision = check_request(body, content_type, config.request)
        if not decision.allowed:
            yield _logged(
                deny,
                "request",
                decision.reason_code,
                request_id=request_id,
                detail=_detail(decision),
            )
            return
        refused = self._reserve(config, decision, request_id)
        if refused is not None:
            yield _logged(deny, "request", refused, request_id=request_id)
            return
        log.info(
            "request allowed reason=%s labels=%d id=%s",
            decision.reason_code,
            decision.labels,
            request_id,
        )
        yield pb.HttpRequestHookResult(
            whole_body_result=pb.HttpWholeBodyResult(
                unchanged=pb.HttpUnchanged(),
                diagnostics=pb.MiddlewareDiagnostics(reason_code=decision.reason_code),
            )
        )

    def EvaluateHttpResponseHook(  # noqa: N802 - gRPC method name
        self,
        request_iterator: Iterator[pb.HttpResponseHookEvent],
        context: grpc.ServicerContext,
    ) -> Iterator[pb.HttpResponseHookResult]:
        first = next(request_iterator, None)
        if first is None or first.WhichOneof("event") != "preflight":
            yield _logged(block, "reply", "protocol_unexpected_event")
            return
        preflight = first.preflight
        request_id = preflight.context.request_id
        try:
            config = config_from_struct(preflight.config)
        except ConfigError:
            yield _logged(block, "reply", "config_invalid", request_id=request_id)
            return
        # First, so a reply that is blocked below still settles its order.
        if config.allowance is not None and self.ledger is not None:
            self.ledger.settle(
                config.allowance.batch, request_id, preflight.response.status_code
            )
        removals = _reply_header_removals(list(preflight.response.headers))
        if removals is None:
            yield _logged(
                block, "reply", "reply_headers_unexpected", request_id=request_id
            )
            return

        if pb.HTTP_BODY_MODE_WHOLE_BODY not in preflight.permitted_body_modes:
            if (
                _unavailable_reason(preflight)
                == pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
            ):
                log.info("reply passed reason=reply_no_body id=%s", request_id)
                yield pb.HttpResponseHookResult(
                    preflight_result=pb.HttpPreflightResult(
                        continue_without_body=pb.HttpContinue(),
                        header_mutations=removals,
                    )
                )
            else:
                yield _logged(
                    block, "reply", "reply_not_inspectable", request_id=request_id
                )
            return

        content_type = header(list(preflight.response.headers), "content-type")
        yield pb.HttpResponseHookResult(
            preflight_result=_inspect(preflight.limits.max_whole_body_bytes)
        )
        body = _whole_body(request_iterator)
        if body is None:
            yield _logged(
                block, "reply", "protocol_unexpected_event", request_id=request_id
            )
            return
        result = filter_reply(body, content_type, config.reply)
        status = preflight.response.status_code
        if result.blocked:
            yield _logged(
                block, "reply", result.reason_code, status, request_id=request_id
            )
            return
        log.info(
            "reply filtered status=%s reason=%s removed_fields=%d "
            "removed_headers=%d id=%s",
            status,
            result.reason_code,
            len(result.removed_fields),
            _removed_count(list(preflight.response.headers)),
            request_id,
        )
        yield pb.HttpResponseHookResult(
            whole_body_result=pb.HttpWholeBodyResult(
                replacement=result.body,
                header_mutations=removals,
                diagnostics=pb.MiddlewareDiagnostics(
                    reason_code=result.reason_code,
                    metadata={"removed_fields": str(len(result.removed_fields))},
                ),
            )
        )


def _logged[R](
    make: Callable[[str], R],
    side: str,
    reason_code: str,
    status: int | None = None,
    *,
    request_id: str = "",
    detail: str = "",
) -> R:
    suffix = f" status={status}" if status is not None else ""
    log.info(
        "%s refused reason=%s%s%s id=%s", side, reason_code, suffix, detail, request_id
    )
    return make(reason_code)


def _detail(decision: Decision) -> str:
    """Names of the misplaced label, for the journal; empty for other refusals."""
    if not decision.label_of:
        return ""
    return (
        f" recipient={decision.recipient} label={decision.label}"
        f" label_of={decision.label_of} field={decision.field}"
    )


def serve(listen: str, ledger: Ledger | None = None) -> None:
    options = [
        ("grpc.max_receive_message_length", GRPC_MESSAGE_BYTES),
        ("grpc.max_send_message_length", GRPC_MESSAGE_BYTES),
    ]
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=32), options=options)
    guard = Guard(ledger)
    pb_grpc.add_SupervisorMiddlewareServicer_to_server(guard, server)
    pb_grpc.add_HttpHooksServicer_to_server(guard, server)
    if server.add_insecure_port(listen) == 0:
        raise SystemExit(f"cannot listen on {listen}")
    server.start()
    log.info("listening on %s", listen)

    def stop(signum: int, frame: FrameType | None) -> None:
        log.info("stopping")
        server.stop(grace=5)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    server.wait_for_termination()


def main() -> None:
    parser = argparse.ArgumentParser(description="Address Unknown middleware")
    parser.add_argument("--listen", default="127.0.0.1:50061")
    parser.add_argument(
        "--ledger",
        type=Path,
        help="directory of the approval ledger (one file a batch)",
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    serve(args.listen, Ledger(args.ledger) if args.ledger else None)


if __name__ == "__main__":
    main()
