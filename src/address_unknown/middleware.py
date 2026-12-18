"""OpenShell supervisor middleware that keeps addresses away from the agent.

Response side: every reply from the print service passes through the reply
filter before the sandbox receives it. Anything the filter cannot read is
blocked. The service logs reason codes and counts, never bodies or values.

Run `scripts/gen_proto.sh` once before starting it.
"""

from __future__ import annotations

import argparse
import logging
import signal
from collections.abc import Iterator
from concurrent import futures
from types import FrameType

import grpc
from google.protobuf import json_format
from google.protobuf.message import Message

from address_unknown import __version__
from address_unknown.gen import extension_pb2 as ext
from address_unknown.gen import supervisor_middleware_pb2 as pb
from address_unknown.gen import supervisor_middleware_pb2_grpc as pb_grpc
from address_unknown.reply_filter import ConfigError, ReplyConfig, filter_reply

NAME = "address-unknown-guard"
CONTRACT = "openshell.supervisor-middleware.contract"
HTTP_HOOKS = "openshell.supervisor-middleware.http-hooks"
MAX_PAYLOAD_BYTES = 256 * 1024
GRPC_MESSAGE_BYTES = 5 * 1024 * 1024
# Integrity headers describe the original body, not the filtered one.
INTEGRITY_HEADERS = ("etag", "content-md5", "digest", "content-digest", "signature")

log = logging.getLogger(NAME)


def manifest() -> pb.MiddlewareManifest:
    return pb.MiddlewareManifest(
        name=NAME,
        bindings=[
            pb.MiddlewareBinding(
                operation=pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_RESPONSE,
                phase=pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_RETURN,
                max_payload_bytes=MAX_PAYLOAD_BYTES,
            )
        ],
        extension=ext.PeerMetadata(
            protocol_version=ext.ProtocolVersion(major=1, minor=0),
            implementation_name=NAME,
            implementation_version=__version__,
            supported_capabilities=[CONTRACT, HTTP_HOOKS],
            required_capabilities=[HTTP_HOOKS],
        ),
    )


def config_from_struct(struct: Message) -> ReplyConfig:
    return ReplyConfig.from_mapping(json_format.MessageToDict(struct))


def block(reason_code: str) -> pb.HttpResponseHookResult:
    return pb.HttpResponseHookResult(
        block_delivery=pb.HttpDenial(
            diagnostics=pb.MiddlewareDiagnostics(reason_code=reason_code)
        )
    )


def header(headers: list[pb.HttpHeader], name: str) -> str | None:
    for item in headers:
        if item.name.lower() == name:
            return item.value
    return None


class Guard(pb_grpc.SupervisorMiddlewareServicer, pb_grpc.HttpHooksServicer):
    """Implements discovery, configuration and the response hook."""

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

    def EvaluateHttpResponseHook(  # noqa: N802 - gRPC method name
        self,
        request_iterator: Iterator[pb.HttpResponseHookEvent],
        context: grpc.ServicerContext,
    ) -> Iterator[pb.HttpResponseHookResult]:
        first = next(request_iterator, None)
        if first is None or first.WhichOneof("event") != "preflight":
            yield block("protocol_unexpected_event")
            return
        preflight = first.preflight
        try:
            config = config_from_struct(preflight.config)
        except ConfigError:
            yield block("config_invalid")
            return

        whole_body = pb.HTTP_BODY_MODE_WHOLE_BODY
        if whole_body not in preflight.permitted_body_modes:
            bodyless = any(
                item.reason == pb.HTTP_BODY_UNAVAILABLE_REASON_BODYLESS
                for item in preflight.unavailable_body_modes
            )
            if bodyless:
                yield pb.HttpResponseHookResult(
                    preflight_result=pb.HttpPreflightResult(
                        continue_without_body=pb.HttpContinue()
                    )
                )
            else:
                log.info("blocked reason=reply_not_inspectable")
                yield block("reply_not_inspectable")
            return

        content_type = header(list(preflight.response.headers), "content-type")
        limit = preflight.limits.max_whole_body_bytes
        yield pb.HttpResponseHookResult(
            preflight_result=pb.HttpPreflightResult(
                inspect=pb.HttpInspect(
                    whole_body=pb.HttpWholeBodyMode(max_body_bytes=limit)
                )
            )
        )

        for event in request_iterator:
            kind = event.WhichOneof("event")
            if kind == "begin":
                continue
            if kind == "session_end":
                return
            if kind != "whole_body":
                yield block("protocol_unexpected_event")
                return
            result = filter_reply(event.whole_body.data, content_type, config)
            status = preflight.response.status_code
            if result.blocked:
                log.info("blocked status=%s reason=%s", status, result.reason_code)
                yield block(result.reason_code)
                return
            log.info(
                "filtered status=%s reason=%s removed_fields=%d",
                status,
                result.reason_code,
                len(result.removed_fields),
            )
            yield pb.HttpResponseHookResult(
                whole_body_result=pb.HttpWholeBodyResult(
                    replacement=result.body,
                    header_mutations=[
                        pb.HeaderMutation(remove=pb.RemoveHeader(name=name))
                        for name in INTEGRITY_HEADERS
                    ],
                    diagnostics=pb.MiddlewareDiagnostics(
                        reason_code=result.reason_code,
                        metadata={"removed_fields": str(len(result.removed_fields))},
                    ),
                )
            )
            return


def serve(listen: str) -> None:
    options = [
        ("grpc.max_receive_message_length", GRPC_MESSAGE_BYTES),
        ("grpc.max_send_message_length", GRPC_MESSAGE_BYTES),
    ]
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=32), options=options)
    guard = Guard()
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
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    serve(args.listen)


if __name__ == "__main__":
    main()
